"""Die Datenbank (SQLite). Alle Funktionen laufen im Nebenthread, nie in der Ereignisschleife."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Any

from .auswahl import PLATZHALTER, norm, pruefe_antworten, pruefe_bedingung, pruefe_text, zeitwerte
from .const import (
    EINSTELLUNGEN,
    HERKUNFT,
    MAX_IMPORT,
    SPERRE_TAGE,
    TIEFER_MAX,
    VERLAUF_TAGE,
    VORHERSAGE,
    ZUSTAENDE,
)
from .sprache import UMWANDLER

SCHEMA_VERSION = 2
# Spalten, die nach Fassung 1 dazugekommen sind
TEXT, JANEIN, LISTE = "TEXT NOT NULL DEFAULT ''", "INTEGER NOT NULL DEFAULT 0", "TEXT NOT NULL DEFAULT '[]'"
NEUE_SPALTEN = {
    "anlass": {"tts": TEXT, "stimme": TEXT, "fuer_andere": JANEIN, "antworten": LISTE, "nachfrage": TEXT},
    "fach": {"notiz": TEXT},
    "baustein": {"notiz": TEXT},
    "wert": {"privat": JANEIN},
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS anlass (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, beschreibung TEXT NOT NULL DEFAULT '',
  aktiv INTEGER NOT NULL DEFAULT 1, sprache TEXT NOT NULL DEFAULT 'de',
  ruhe TEXT NOT NULL DEFAULT '[]', pause_min REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS fach (
  id TEXT PRIMARY KEY, anlass_id TEXT NOT NULL REFERENCES anlass(id) ON DELETE CASCADE,
  name TEXT NOT NULL, reihenfolge INTEGER NOT NULL DEFAULT 0, pflicht INTEGER NOT NULL DEFAULT 0,
  chance REAL NOT NULL DEFAULT 100, sperre_tage REAL NOT NULL DEFAULT 3,
  notsatz TEXT NOT NULL DEFAULT '', bedingungen TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS baustein (
  id INTEGER PRIMARY KEY AUTOINCREMENT, fach_id TEXT NOT NULL REFERENCES fach(id) ON DELETE CASCADE,
  text TEXT NOT NULL, norm TEXT NOT NULL, bedingungen TEXT NOT NULL DEFAULT '[]',
  ton TEXT NOT NULL DEFAULT '', rolle TEXT NOT NULL DEFAULT '', gewicht REAL NOT NULL DEFAULT 1,
  zustand TEXT NOT NULL DEFAULT 'entwurf', herkunft TEXT NOT NULL DEFAULT '',
  zuletzt TEXT, gesagt INTEGER NOT NULL DEFAULT 0,
  UNIQUE (fach_id, rolle, norm)
);
CREATE TABLE IF NOT EXISTS wert (
  name TEXT PRIMARY KEY, titel TEXT NOT NULL DEFAULT '', art TEXT NOT NULL, quelle TEXT NOT NULL DEFAULT '',
  attribut TEXT NOT NULL DEFAULT '', umwandler TEXT NOT NULL DEFAULT 'text', herkunft TEXT NOT NULL DEFAULT 'haus'
);
CREATE TABLE IF NOT EXISTS verlauf (
  id INTEGER PRIMARY KEY AUTOINCREMENT, zeit TEXT NOT NULL, anlass_id TEXT NOT NULL, ziel TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL DEFAULT '', bausteine TEXT NOT NULL DEFAULT '[]', gesprochen INTEGER NOT NULL DEFAULT 0,
  grund TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS verlauf_zeit ON verlauf(zeit);
CREATE TABLE IF NOT EXISTS einstellung (name TEXT PRIMARY KEY, wert TEXT NOT NULL);
"""
JSON_FELDER = {"ruhe", "bedingungen", "bausteine", "antworten"}
BOOL_FELDER = {"aktiv", "pflicht", "gesprochen", "fuer_andere", "privat"}
WERT_ARTEN = ("zustand", "attribut", "seit", "kalender", "regen", "vorhersage", "nachrichten", "mitgegeben")
# Was sich über die Oberfläche speichern lässt, je Tabelle mit Schlüssel
SPALTEN: dict[str, tuple[str, dict[str, Any]]] = {
    "anlass": (
        "id",
        {
            "id": "",
            "name": "",
            "beschreibung": "",
            "aktiv": True,
            "sprache": "de",
            "tts": "",
            "stimme": "",
            "ruhe": [],
            "pause_min": 0,
            "fuer_andere": False,
            "antworten": [],
            "nachfrage": "",
        },
    ),
    "fach": (
        "id",
        {
            "id": "",
            "anlass_id": "",
            "name": "",
            "reihenfolge": 0,
            "pflicht": False,
            "chance": 100,
            "sperre_tage": SPERRE_TAGE,
            "notsatz": "",
            "notiz": "",
            "bedingungen": [],
        },
    ),
    "baustein": (
        "id",
        {
            "fach_id": "",
            "text": "",
            "notiz": "",
            "bedingungen": [],
            "ton": "",
            "rolle": "",
            "gewicht": 1,
            "zustand": "entwurf",
            "herkunft": "",
        },
    ),
    "wert": (
        "name",
        {
            "name": "",
            "titel": "",
            "art": "zustand",
            "quelle": "",
            "attribut": "",
            "umwandler": "text",
            "herkunft": "haus",
            "privat": False,
        },
    ),
}


class Ungueltig(ValueError):
    """Eingabe passt nicht; die Meldung ist für Menschen."""


def _zahl(x: Any, von: float, bis: float) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and von <= x <= bis


def _lies(zeile: sqlite3.Row) -> dict[str, Any]:
    d = dict(zeile)
    for k in d:
        if k in JSON_FELDER:
            d[k] = json.loads(d[k])
        elif k in BOOL_FELDER:
            d[k] = bool(d[k])
    return d


def _schreib(k: str, v: Any) -> Any:
    if k in JSON_FELDER:
        return json.dumps(v, ensure_ascii=False)
    return int(v) if k in BOOL_FELDER else v


class Datenbank:
    def __init__(self, pfad: Path | str) -> None:
        self._sperre = RLock()
        self._db = sqlite3.connect(str(pfad), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            self._db.close()
            raise Ungueltig("Die Datenbank stammt aus einer neueren Fassung von Sprachschatz")
        self._db.executescript(SCHEMA)
        for tabelle, spalten in NEUE_SPALTEN.items():
            da = {z["name"] for z in self._db.execute(f"PRAGMA table_info({tabelle})")}
            for spalte, form in spalten.items():
                if spalte not in da:
                    self._db.execute(f"ALTER TABLE {tabelle} ADD COLUMN {spalte} {form}")
                    if spalte == "privat":  # Kalender gelten als privat, bis jemand es anders sagt
                        self._db.execute("UPDATE wert SET privat=1 WHERE art='kalender'")
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self._db.commit()

    def schliessen(self) -> None:
        with self._sperre:
            self._db.close()

    def _alle(self, sql: str, werte: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self._sperre:
            return [_lies(z) for z in self._db.execute(sql, tuple(werte)).fetchall()]

    # --- Lesen ---------------------------------------------------------------
    def anlaesse(self) -> list[dict[str, Any]]:
        faecher = self._alle("SELECT * FROM fach ORDER BY anlass_id, reihenfolge, id")
        zahlen = self._alle("SELECT fach_id, zustand, COUNT(*) AS n FROM baustein GROUP BY fach_id, zustand")
        letzte = {
            z["anlass_id"]: z["zeit"]
            for z in self._alle(
                "SELECT anlass_id, MAX(zeit) AS zeit FROM verlauf WHERE gesprochen=1 GROUP BY 1"
            )
        }
        for f in faecher:
            f["zahlen"] = {z["zustand"]: z["n"] for z in zahlen if z["fach_id"] == f["id"]}
        anlaesse = self._alle("SELECT * FROM anlass ORDER BY name")
        for a in anlaesse:
            a["faecher"] = [f for f in faecher if f["anlass_id"] == a["id"]]
            a["zuletzt"] = letzte.get(a["id"])
        return anlaesse

    def anlass(self, anlass_id: str) -> dict[str, Any] | None:
        treffer = self._alle("SELECT * FROM anlass WHERE id=?", (anlass_id,))
        if not treffer:
            return None
        a = treffer[0]
        a["faecher"] = self._alle(
            "SELECT * FROM fach WHERE anlass_id=? ORDER BY reihenfolge, id", (anlass_id,)
        )
        return a

    def bausteine(self, fach_id: str | None = None, zustand: str | None = None) -> list[dict[str, Any]]:
        sql, werte = "SELECT * FROM baustein WHERE 1=1", []
        if fach_id:
            sql, werte = sql + " AND fach_id=?", [*werte, fach_id]
        if zustand:
            sql, werte = sql + " AND zustand=?", [*werte, zustand]
        return self._alle(sql + " ORDER BY fach_id, id", werte)

    def fuer_ansage(
        self, anlass_id: str, entwuerfe: bool = False
    ) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]] | None:
        a = self.anlass(anlass_id)
        zustand = None if entwuerfe else "freigegeben"
        return None if a is None else (a, {f["id"]: self.bausteine(f["id"], zustand) for f in a["faecher"]})

    def werte(self) -> list[dict[str, Any]]:
        return self._alle("SELECT * FROM wert ORDER BY herkunft, name")

    def umwandler(self) -> dict[str, str]:
        """Umwandler je bekanntem Wert, samt den eingebauten Zeitwerten."""
        fest = {n: w.umwandler for n, w in zeitwerte(datetime(2026, 1, 1)).items()}
        return fest | {w["name"]: w["umwandler"] for w in self.werte()}

    def einstellungen(self) -> dict[str, Any]:
        gespeichert = {z["name"]: json.loads(z["wert"]) for z in self._alle("SELECT * FROM einstellung")}
        return EINSTELLUNGEN | {k: v for k, v in gespeichert.items() if k in EINSTELLUNGEN}

    # --- Prüfen --------------------------------------------------------------
    def _anlass_von(self, fach_id: str) -> dict[str, Any] | None:
        treffer = self._alle(
            "SELECT anlass.* FROM anlass JOIN fach ON anlass.id=anlass_id WHERE fach.id=?", (fach_id,)
        )
        return treffer[0] if treffer else None

    def _privates(self, namen: set[Any]) -> list[str]:
        """Private Werte haben in Ansagen für andere nichts verloren."""
        return [
            f"„{w['titel'] or w['name']}“ ist privat, diesen Anlass hören auch andere"
            for w in self.werte()
            if w["privat"] and w["name"] in namen
        ]

    def pruefe(self, art: str, d: dict[str, Any]) -> list[str]:
        p: list[str] = []
        if art == "baustein":
            p += pruefe_text(d["text"], self.umwandler())
            anlass = self._anlass_von(d["fach_id"])
            if anlass and not anlass["sprache"].startswith("de"):
                if PLATZHALTER.search(d["text"]):
                    p.append(
                        "Werte werden nur auf Deutsch ausgesprochen, dieser Anlass hat eine andere Sprache"
                    )
                if not d["notiz"].strip():
                    p.append("Bitte die deutsche Übersetzung dazuschreiben")
            if anlass and anlass["fuer_andere"]:
                p += self._privates({n for n, _ in PLATZHALTER.findall(d["text"])})
            if d["zustand"] not in ZUSTAENDE:
                p.append(f"Zustand {d['zustand']!r} gibt es nicht")
            if not 0 < d["gewicht"] <= 10:
                p.append("Das Gewicht liegt zwischen 0 und 10")
        elif art == "wert":
            if d["umwandler"] not in UMWANDLER:
                p.append(f"Umwandler {d['umwandler']!r} gibt es nicht")
            if d["art"] not in WERT_ARTEN:
                p.append(f"Art {d['art']!r} gibt es nicht")
            elif d["art"] != "mitgegeben" and not d["quelle"]:
                p.append("Es fehlt die Adresse" if d["art"] == "nachrichten" else "Es fehlt die Entität")
            elif d["art"] == "nachrichten":
                if not all(q.strip().startswith(("https://", "http://")) for q in d["quelle"].split(",")):
                    p.append("Die Adresse einer Nachrichtenquelle beginnt mit https://")
                if d["umwandler"] != "meldungen":
                    p.append("Nachrichten brauchen den Umwandler „meldungen“")
            elif d["art"] == "vorhersage" and d["attribut"] not in VORHERSAGE:
                p.append(f"Die Vorhersage kennt nur: {', '.join(VORHERSAGE)}")
            if d["herkunft"] not in HERKUNFT:
                p.append(f"Herkunft {d['herkunft']!r} gibt es nicht")
        elif not d["name"].strip():
            p.append("Der Name fehlt")
        if art in ("anlass", "fach", "wert"):
            kennung = d[SPALTEN[art][0]]
            erlaubt = "abcdefghijklmnopqrstuvwxyz0123456789_" + ("." if art == "fach" else "")
            if not kennung or any(c not in erlaubt for c in kennung):
                p.append("Die Kennung darf nur Kleinbuchstaben, Ziffern und _ enthalten")
        if art == "fach" and not 0 <= d["chance"] <= 100:
            p.append("Die Chance liegt zwischen 0 und 100")
        if art == "anlass" and (fehler := pruefe_antworten(d["antworten"])):
            p.append(fehler)
        if art in ("fach", "baustein"):
            anlass = self._anlass_von(d["fach_id"]) if art == "baustein" else self.anlass(d["anlass_id"])
            if anlass and anlass["fuer_andere"]:
                p += self._privates({b.get("wert") for b in d["bedingungen"] if isinstance(b, dict)})
        bedingungen = d.get("bedingungen", d.get("ruhe", []))
        bekannt = self.umwandler() if bedingungen else {}
        for b in bedingungen:
            if fehler := pruefe_bedingung(b):
                p.append(fehler)
            elif b["wert"] not in bekannt:
                p.append(f"Den Wert „{b['wert']}“ gibt es nicht")
        return p

    # --- Schreiben -----------------------------------------------------------
    def speichern(self, art: str, daten: dict[str, Any]) -> dict[str, Any]:
        """Anlegen oder ändern. Fehlende Felder behalten ihren Stand, unbekannte sind ein Fehler."""
        schluessel, vorgaben = SPALTEN[art]
        if fremd := set(daten) - set(vorgaben) - {schluessel}:
            raise Ungueltig(f"Unbekannte Felder: {', '.join(sorted(fremd))}")
        with self._sperre:
            kennung = daten.get(schluessel)
            alt = self._alle(f"SELECT * FROM {art} WHERE {schluessel}=?", (kennung,)) if kennung else []
            if art == "baustein" and kennung and not alt:
                raise Ungueltig("Diesen Baustein gibt es nicht mehr")
            d = {k: daten.get(k, alt[0][k] if alt else v) for k, v in vorgaben.items()}
            if art == "wert" and not alt and "privat" not in daten:
                d["privat"] = d["art"] == "kalender"
            if probleme := self.pruefe(art, d):
                raise Ungueltig(". ".join(probleme))
            if art == "baustein":
                d["norm"] = norm(d["text"])
            spalten = list(d)
            inhalt = [_schreib(k, d[k]) for k in spalten]
            try:
                if alt:
                    satz = ", ".join(f"{k}=?" for k in spalten)
                    self._db.execute(f"UPDATE {art} SET {satz} WHERE {schluessel}=?", [*inhalt, kennung])
                else:
                    platz = ", ".join("?" for _ in spalten)
                    cur = self._db.execute(
                        f"INSERT INTO {art} ({', '.join(spalten)}) VALUES ({platz})", inhalt
                    )
                    if art == "baustein":
                        kennung = cur.lastrowid
                self._db.commit()
            except sqlite3.IntegrityError as err:
                self._db.rollback()
                raise Ungueltig(
                    "Diesen Satz gibt es in dem Fach schon"
                    if "UNIQUE" in str(err)
                    else "Anlass oder Fach fehlt"
                ) from err
            return self._alle(f"SELECT * FROM {art} WHERE {schluessel}=?", (kennung,))[0]

    def loeschen(self, art: str, kennung: Any) -> bool:
        with self._sperre:
            n = self._db.execute(f"DELETE FROM {art} WHERE {SPALTEN[art][0]}=?", (kennung,)).rowcount
            self._db.commit()
            return n > 0

    def einstellen(self, daten: dict[str, Any]) -> dict[str, Any]:
        if fremd := set(daten) - set(EINSTELLUNGEN):
            raise Ungueltig(f"Unbekannte Einstellung: {', '.join(sorted(fremd))}")
        for k, v in daten.items():
            if type(v) is not type(EINSTELLUNGEN[k]):
                raise Ungueltig(f"Einstellung {k} hat die falsche Form")
        if not all(isinstance(w, str) for w in daten.get("sperrwoerter", [])):
            raise Ungueltig("Die Sperrwörter haben die falsche Form")
        for r in daten.get("rollen", []):
            if not isinstance(r, dict) or not r.get("id") or not r.get("name"):
                raise Ungueltig("Jede Rolle braucht id und name")
            if not isinstance(r.get("sprechweise", ""), str) or len(r.get("sprechweise", "")) > 1500:
                raise Ungueltig(f"Rolle {r['name']}: Die Sprechweise ist ein Text mit höchstens 1500 Zeichen")
            if not _zahl(r.get("tempo", 1), 0.5, 2) or not _zahl(r.get("tiefer", 0), 0, TIEFER_MAX):
                raise Ungueltig(f"Rolle {r['name']}: Tempo geht von 0,5 bis 2, tiefer von 0 bis {TIEFER_MAX}")
            if r.get("wenn") and (fehler := pruefe_bedingung(r["wenn"])):
                raise Ungueltig(f"Rolle {r['name']}: {fehler}")
        with self._sperre:
            self._db.executemany(
                "INSERT OR REPLACE INTO einstellung VALUES (?, ?)",
                [(k, json.dumps(v, ensure_ascii=False)) for k, v in daten.items()],
            )
            self._db.commit()
        return self.einstellungen()

    def freigeben(self, anlass_id: str, rolle: str = "") -> int:
        """Alle Entwürfe eines Anlasses für eine Rolle freigeben. Abgelehntes bleibt abgelehnt."""
        with self._sperre:
            n = self._db.execute(
                "UPDATE baustein SET zustand='freigegeben' WHERE zustand='entwurf' AND rolle=?"
                " AND fach_id IN (SELECT id FROM fach WHERE anlass_id=?)",
                (rolle, anlass_id),
            ).rowcount
            self._db.commit()
            return n

    def bewerten(self, baustein_id: int, urteil: str) -> None:
        """„mehr“ verdoppelt das Gewicht, „weniger“ halbiert es, „nie“ lehnt den Baustein ab."""
        with self._sperre:
            if urteil == "nie":
                self._db.execute("UPDATE baustein SET zustand='abgelehnt' WHERE id=?", (baustein_id,))
            else:
                self._db.execute(
                    "UPDATE baustein SET gewicht=MIN(8, MAX(0.25, gewicht*?)) WHERE id=?",
                    (2 if urteil == "mehr" else 0.5, baustein_id),
                )
            self._db.commit()

    # --- Verlauf -------------------------------------------------------------
    def merken(
        self, jetzt: datetime, anlass_id: str, ziel: str, text: str, bausteine: list[int], grund: str = ""
    ) -> None:
        """Eine Ansage (oder ein Schweigen mit Grund) festhalten."""
        gesprochen = not grund
        with self._sperre:
            self._db.execute(
                "INSERT INTO verlauf (zeit, anlass_id, ziel, text, bausteine, gesprochen, grund) VALUES (?,?,?,?,?,?,?)",
                (jetzt.isoformat(), anlass_id, ziel, text, json.dumps(bausteine), int(gesprochen), grund),
            )
            if gesprochen:
                self._db.executemany(
                    "UPDATE baustein SET zuletzt=?, gesagt=gesagt+1 WHERE id=?",
                    [(jetzt.isoformat(), b) for b in bausteine],
                )
            grenze = (jetzt - timedelta(days=VERLAUF_TAGE)).isoformat()
            self._db.execute("DELETE FROM verlauf WHERE zeit < ?", (grenze,))
            self._db.commit()

    def verlauf(self, anzahl: int = 100) -> list[dict[str, Any]]:
        """Die letzten Ansagen, fremdsprachige mit Übersetzung."""
        zeilen = self._alle("SELECT * FROM verlauf ORDER BY id DESC LIMIT ?", (anzahl,))
        notizen = {b["id"]: b["notiz"] for b in self._alle("SELECT id, notiz FROM baustein WHERE notiz<>''")}
        for z in zeilen:
            z["notiz"] = " ".join(notizen[b] for b in z["bausteine"] if b in notizen)
        return zeilen

    def gesagt_seit(self, seit: datetime) -> str:
        """Alles seither Gesprochene am Stück, um Schlagzeilen nicht zu wiederholen."""
        return "\n".join(
            z["text"]
            for z in self._alle(
                "SELECT text FROM verlauf WHERE gesprochen=1 AND zeit >= ?", (seit.isoformat(),)
            )
        )

    def zuletzt_gesprochen(self, anlass_id: str) -> datetime | None:
        z = self._alle(
            "SELECT MAX(zeit) AS zeit FROM verlauf WHERE anlass_id=? AND gesprochen=1", (anlass_id,)
        )
        return datetime.fromisoformat(z[0]["zeit"]) if z and z[0]["zeit"] else None

    # --- Pakete --------------------------------------------------------------
    def einlesen(self, paket: dict[str, Any]) -> dict[str, Any]:
        """Ein Paket einlesen. Vorhandenes bleibt, wie es ist; Doppelgänger (auch abgelehnte) werden übersprungen."""
        if paket.get("format") != 1:
            raise Ungueltig("Das ist kein Sprachschatz-Paket (Format 1)")
        zahl = sum(
            len(f.get("bausteine", [])) for a in paket.get("anlaesse", []) for f in a.get("faecher", [])
        )
        if zahl > MAX_IMPORT:
            raise Ungueltig(f"Mehr als {MAX_IMPORT} Bausteine auf einmal")
        bericht: dict[str, Any] = {"neu": 0, "doppelt": 0, "fehler": []}

        def versuch(art: str, d: dict[str, Any], ort: str) -> bool:
            try:
                self.speichern(art, d)
            except (Ungueltig, TypeError, KeyError) as err:
                if "gibt es in dem Fach schon" in str(err):
                    bericht["doppelt"] += 1
                else:
                    bericht["fehler"].append(f"{ort}: {err}")
                return False
            return True

        with self._sperre:
            vorhanden = {w["name"] for w in self.werte()}
            for w in paket.get("werte", []):
                if w.get("name") not in vorhanden:
                    versuch("wert", w, f"Wert {w.get('name')}")
            alle = {a["id"]: {f["id"] for f in a["faecher"]} for a in self.anlaesse()}
            for a in paket.get("anlaesse", []):
                kopf = {k: v for k, v in a.items() if k != "faecher"}
                if a["id"] not in alle and not versuch("anlass", kopf, f"Anlass {a['id']}"):
                    continue
                for i, f in enumerate(a.get("faecher", [])):
                    fach_id = f"{a['id']}.{f['id']}"
                    kopf = {k: v for k, v in f.items() if k != "bausteine"}
                    kopf |= {"id": fach_id, "anlass_id": a["id"], "reihenfolge": f.get("reihenfolge", i + 1)}
                    if fach_id not in alle.get(a["id"], ()) and not versuch("fach", kopf, f"Fach {fach_id}"):
                        continue
                    for b in f.get("bausteine", []):
                        b = {"text": b} if isinstance(b, str) else b
                        d = {"herkunft": paket.get("herkunft", "")} | b | {"fach_id": fach_id}
                        bericht["neu"] += versuch("baustein", d, f"{fach_id}: {d['text'][:40]}")
        return bericht

    def ausgeben(self) -> dict[str, Any]:
        """Alles als Paket (ohne Verlauf und Einstellungen)."""
        anlaesse = []
        for a in self.anlaesse():
            faecher = []
            for f in a["faecher"]:
                b = [
                    {k: x[k] for k in SPALTEN["baustein"][1] if k != "fach_id"}
                    for x in self.bausteine(f["id"])
                ]
                kopf = {k: f[k] for k in SPALTEN["fach"][1] if k not in ("id", "anlass_id")}
                faecher.append({"id": f["id"].split(".", 1)[-1], **kopf, "bausteine": b})
            anlaesse.append({k: a[k] for k in SPALTEN["anlass"][1]} | {"faecher": faecher})
        return {"format": 1, "werte": self.werte(), "anlaesse": anlaesse}
