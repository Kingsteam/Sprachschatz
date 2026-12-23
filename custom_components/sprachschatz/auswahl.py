"""Aussieben, wählen, zusammensetzen. Rein, ohne Home Assistant, damit alles testbar bleibt."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from random import Random
import re
from typing import Any

from .const import MAX_TEXT
from .sprache import UMWANDLER, NichtSprechbar, sprich, tageszeit

PLATZHALTER = re.compile(r"\{([a-z0-9_]+)(?::([a-z0-9_]+))?\}")
VERGLEICHE = ("ist", "ist_nicht", "ueber", "unter", "zwischen", "vorhanden", "fehlt")


@dataclass
class Wert:
    """Ein Rohwert mit seinem Umwandler."""

    roh: Any
    umwandler: str = "text"
    herkunft: str = "haus"
    privat: bool = False


def zeitwerte(jetzt: datetime) -> dict[str, Wert]:
    """Werte, die es immer gibt."""
    return {
        "uhrzeit": Wert(jetzt, "uhrzeit", "zeit"),
        "wochentag": Wert(jetzt, "wochentag", "zeit"),
        "datum": Wert(jetzt, "datum", "zeit"),
        "tageszeit": Wert(jetzt, "tageszeit", "zeit"),
        "stunde": Wert(jetzt.hour + jetzt.minute / 60, "zahl", "zeit"),
        "monatstag": Wert(jetzt.strftime("%m-%d"), "text", "zeit"),
        "wochenende": Wert("on" if jetzt.weekday() >= 5 else "off", "text", "zeit"),
    }


def vergleichswert(name: str, wert: Wert) -> Any:
    """Womit Bedingungen rechnen: Listen zählen, Zeiten als Wort."""
    if isinstance(wert.roh, list):
        return len(wert.roh)
    if isinstance(wert.roh, datetime):
        if name == "tageszeit":
            return tageszeit(wert.roh)
        return sprich(wert.umwandler, wert.roh)
    return wert.roh


def fehlt(wert: Wert | None) -> bool:
    return wert is None or wert.roh in (None, "", "unknown", "unavailable", [])


def trifft_zu(bedingung: dict[str, Any], werte: dict[str, Wert]) -> bool:
    """Eine Bedingung prüfen. Ein fehlender Wert erfüllt nur „fehlt“ (auch nicht „ist_nicht“)."""
    name, art, soll = bedingung["wert"], bedingung["vergleich"], bedingung.get("soll")
    wert = werte.get(name)
    if art == "fehlt":
        return fehlt(wert)
    if fehlt(wert):
        return False
    if art == "vorhanden":
        return True
    ist = vergleichswert(name, wert)
    if art in ("ist", "ist_nicht"):
        erlaubt = [str(s).lower() for s in (soll if isinstance(soll, list) else [soll])]
        return (str(ist).lower() in erlaubt) == (art == "ist")
    if art == "zwischen":
        von, bis = soll
        try:
            ist, von, bis = float(ist), float(von), float(bis)
        except (TypeError, ValueError):
            ist, von, bis = str(ist), str(von), str(bis)
        # über Mitternacht oder über den Jahreswechsel
        return von <= ist <= bis if von <= bis else ist >= von or ist <= bis
    try:
        return float(ist) > float(soll) if art == "ueber" else float(ist) < float(soll)
    except (TypeError, ValueError):
        return False


def pruefe_bedingung(b: Any) -> str | None:
    if not isinstance(b, dict) or not b.get("wert"):
        return "Bedingung ohne Wert"
    if b.get("vergleich") not in VERGLEICHE:
        return f"Vergleich {b.get('vergleich')!r} gibt es nicht"
    if b["vergleich"] == "zwischen" and not (isinstance(b.get("soll"), list) and len(b["soll"]) == 2):
        return "„zwischen“ braucht zwei Grenzen"
    if b["vergleich"] in ("ist", "ist_nicht", "ueber", "unter") and b.get("soll") in (None, ""):
        return "Bedingung ohne Vergleichswert"
    return None


def pruefe_text(text: str, umwandler: dict[str, str]) -> list[str]:
    """Probleme eines Bausteins; `umwandler` ordnet jedem bekannten Wert seinen Umwandler zu."""
    probleme = []
    if not text.strip():
        probleme.append("Der Text ist leer")
    if len(text) > MAX_TEXT:
        probleme.append(f"Länger als {MAX_TEXT} Zeichen")
    if re.search(r"[{}]", PLATZHALTER.sub("", text)):
        probleme.append("Eine geschweifte Klammer gehört zu keinem Platzhalter")
    for name, form in PLATZHALTER.findall(text):
        if name not in umwandler:
            probleme.append(f"Den Wert „{name}“ gibt es nicht")
        elif form not in UMWANDLER.get(umwandler[name], (None, ("",)))[1]:
            probleme.append(f"„{name}“ hat die Form „{form or 'ohne'}“ nicht")
    return probleme


def norm(text: str) -> str:
    """Für den Vergleich auf Doppelgänger."""
    return re.sub(r"[^a-zäöüßčćžšđ0-9{}_:]+", " ", text.lower()).strip()


def gross(text: str) -> str:
    return text[:1].upper() + text[1:]


def fuelle(text: str, werte: dict[str, Wert]) -> list[dict[str, str]]:
    """Platzhalter einsetzen. Liefert Stücke mit Herkunft. Wirft NichtSprechbar, wenn ein Wert fehlt."""
    stuecke: list[dict[str, str]] = []
    pos = 0
    for treffer in PLATZHALTER.finditer(text):
        davor = text[pos : treffer.start()]
        if davor:
            stuecke.append({"text": davor})
        name, form = treffer.group(1), treffer.group(2) or ""
        if fehlt(werte.get(name)):
            raise NichtSprechbar(f"„{name}“ fehlt")
        w = werte[name]
        gesprochen = sprich(w.umwandler, w.roh, form)
        # am Satzanfang groß
        if treffer.start() == 0 or re.search(r"[.!?]\s+$", text[: treffer.start()]):
            gesprochen = gross(gesprochen)
        stuecke.append({"text": gesprochen, "wert": name, "herkunft": w.herkunft})
        pos = treffer.end()
    if text[pos:]:
        stuecke.append({"text": text[pos:]})
    return stuecke


def klares_nein(satz: str, antworten: list[dict[str, Any]]) -> str | None:
    """Ein Satz, der mit Nein anfängt, ist ein Nein, auch in freien Worten. Ein Ja wird nie erraten."""
    worte = re.findall(r"\w+", satz.lower())
    if not worte or worte[0] not in ("nein", "nö", "nee"):
        return None
    return next((a["id"] for a in antworten if "nein" in (s.strip().lower() for s in a["saetze"])), None)


def pruefe_antworten(antworten: Any) -> str | None:
    """Antworten einer Frage: Liste von {id, saetze}."""
    if not isinstance(antworten, list):
        return "Die Antworten haben die falsche Form"
    kennungen = []
    for a in antworten:
        if not isinstance(a, dict) or not re.fullmatch(r"[a-z0-9_]+", str(a.get("id", ""))):
            return "Jede Antwort braucht einen kurzen Namen aus Kleinbuchstaben"
        if a["id"] in ("stille", "unklar", "keine"):
            return f"„{a['id']}“ ist schon vergeben"
        saetze = a.get("saetze")
        if not isinstance(saetze, list) or not saetze:
            return f"Bei der Antwort „{a['id']}“ fehlt, was man dafür sagen kann"
        for s in saetze:
            # nur Wörter: Sonderzeichen hätten beim Satzvergleich eine eigene Bedeutung
            if not isinstance(s, str) or not re.fullmatch(r"[\w]+(?:[ '’-][\w]+)*", s.strip()):
                return f"„{s}“ geht nicht, bitte nur Wörter ohne Satzzeichen"
        kennungen.append(a["id"])
    if len(set(kennungen)) != len(kennungen):
        return "Zwei Antworten haben denselben Namen"
    return None


@dataclass
class Teil:
    fach: str
    name: str
    text: str = ""
    notiz: str = ""
    baustein_id: int | None = None
    stuecke: list[dict[str, str]] = field(default_factory=list)
    grund: str = ""
    kandidaten: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Ansage:
    text: str
    teile: list[Teil]
    grund: str = ""

    @property
    def bausteine(self) -> list[int]:
        return [t.baustein_id for t in self.teile if t.baustein_id is not None]


def sieb(
    baustein: dict[str, Any], werte: dict[str, Wert], jetzt: datetime, sperre_tage: float
) -> tuple[str, list[dict[str, str]]]:
    """Grund fürs Aussieben („“ = bleibt, „kürzlich gesagt“ = nur im Notfall) und die gefüllten Stücke."""
    for b in baustein["bedingungen"]:
        if not trifft_zu(b, werte):
            return f"Bedingung „{b['wert']}“ passt nicht", []
    try:
        stuecke = fuelle(baustein["text"], werte)
    except NichtSprechbar as err:
        return str(err), []
    zuletzt = baustein.get("zuletzt")
    if zuletzt and jetzt - datetime.fromisoformat(zuletzt) < timedelta(days=sperre_tage):
        return "kürzlich gesagt", stuecke
    return "", stuecke


def waehle_fach(
    fach: dict[str, Any],
    bausteine: list[dict[str, Any]],
    werte: dict[str, Wert],
    jetzt: datetime,
    zufall: Random,
    rolle: str = "",
    entwuerfe: bool = False,
) -> Teil:
    teil = Teil(fach["id"], fach["name"])
    pflicht = bool(fach["pflicht"])
    for b in fach["bedingungen"]:
        if not trifft_zu(b, werte):
            teil.grund = f"Bedingung „{b['wert']}“ passt nicht"
            return teil
    if not pflicht and zufall.random() * 100 >= fach["chance"]:
        teil.grund = "heute nicht an der Reihe"
        return teil
    erlaubt = ("freigegeben", "entwurf") if entwuerfe else ("freigegeben",)
    frei, gesperrt = [], []
    for b in bausteine:
        if b["zustand"] not in erlaubt or b["rolle"] != rolle:
            continue
        grund, stuecke = sieb(b, werte, jetzt, fach["sperre_tage"])
        teil.kandidaten.append({"id": b["id"], "text": b["text"], "grund": grund, "gewicht": b["gewicht"]})
        if not grund:
            frei.append((b, stuecke))
        elif grund == "kürzlich gesagt":
            gesperrt.append((b, stuecke))
    if frei:
        b, stuecke = zufall.choices(frei, weights=[max(f[0]["gewicht"], 0.01) for f in frei])[0]
    elif gesperrt:
        # alles kürzlich gesagt: das am längsten nicht Gesagte
        b, stuecke = min(gesperrt, key=lambda g: g[0]["zuletzt"])
    elif pflicht and fach["notsatz"] and not rolle:
        teil.text, teil.grund = fach["notsatz"], "Notsatz"
        teil.notiz = fach.get("notiz", "")
        teil.stuecke = [{"text": fach["notsatz"]}]
        return teil
    else:
        teil.grund = "kein Satz passt gerade" if teil.kandidaten else "noch kein Satz freigegeben"
        return teil
    teil.baustein_id, teil.stuecke = b["id"], stuecke
    teil.text = "".join(s["text"] for s in stuecke)
    teil.notiz = b.get("notiz", "")
    return teil


def baue(
    faecher: list[dict[str, Any]],
    bausteine: dict[str, list[dict[str, Any]]],
    werte: dict[str, Wert],
    jetzt: datetime,
    zufall: Random,
    rolle: str = "",
    entwuerfe: bool = False,
) -> Ansage:
    """Alle Fächer der Reihe nach füllen und zu einem Text verbinden."""
    werte = zeitwerte(jetzt) | werte
    teile = [
        waehle_fach(f, bausteine.get(f["id"], []), werte, jetzt, zufall, rolle, entwuerfe)
        for f in sorted(faecher, key=lambda f: f["reihenfolge"])
    ]
    text = " ".join(t.text.strip() for t in teile if t.text)
    return Ansage(text, teile, "" if text else "kein Satz passt gerade")
