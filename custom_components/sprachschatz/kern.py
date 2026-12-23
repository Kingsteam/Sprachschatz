"""Verbindet Datenbank und Auswahl mit Home Assistant: Werte holen, Ansage bauen, sprechen."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from random import Random
from typing import Any

from aiohttp import ClientError
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .auswahl import PLATZHALTER, Ansage, Wert, baue, klares_nein, trifft_zu, zeitwerte
from .const import (
    DOMAIN,
    FEED_ALT_STUNDEN,
    FEED_FRISCH_MIN,
    FEED_MAX_BYTES,
    FEED_WARTEN_S,
    FRAGE_S,
    MELDUNG_SPERRE_TAGE,
    MELDUNG_STUNDEN,
    TERMINE_STUNDEN,
    VORHERSAGE,
    VORSCHAU_STUNDEN,
    WARTEN_BOX_S,
)
from .db import Datenbank, Ungueltig
from .nachrichten import gesperrt, lies_feed, sprechbar
from .sprache import BEISPIELE
from .ton import async_tiefer_anbieten

_LOGGER = logging.getLogger(__name__)

ZEITEN = {"uhrzeit", "ab_wann", "datum", "wochentag", "tageszeit"}  # Umwandler, die eine Uhrzeit erwarten
NACHFRAGE_PAUSE_S = 1.0  # so lange braucht eine Box, bis sie mit dem Zuhören fertig ist
NASS = {"rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail", "snowy"}


class Kern:
    def __init__(self, hass: HomeAssistant, db: Datenbank) -> None:
        self.hass = hass
        self.db = db
        self.zufall = Random()
        self._sperren: dict[str, asyncio.Lock] = {}
        self._feeds: dict[str, tuple[datetime, list[dict[str, Any]]]] = {}

    async def lauf(self, funktion, *args: Any) -> Any:
        """Datenbank-Arbeit im Nebenthread."""
        return await self.hass.async_add_executor_job(funktion, *args)

    # --- Werte ---------------------------------------------------------------
    async def async_werte(
        self, namen: set[str] | None = None, zusatz: dict[str, Any] | None = None
    ) -> dict[str, Wert]:
        """Die verlangten Werte holen (None = alle). `zusatz` geht vor."""
        zusatz = zusatz or {}
        gefragt = [d for d in await self.lauf(self.db.werte) if namen is None or d["name"] in namen]

        async def hole(d: dict[str, Any]) -> Any:
            return zusatz[d["name"]] if d["name"] in zusatz else await self._async_roh(d)

        roh = await asyncio.gather(*(hole(d) for d in gefragt))
        return {
            d["name"]: Wert(r, d["umwandler"], d["herkunft"], bool(d["privat"]))
            for d, r in zip(gefragt, roh, strict=True)
        }

    async def _async_roh(self, d: dict[str, Any]) -> Any:
        art, quelle = d["art"], d["quelle"]
        if art == "mitgegeben":
            return None
        if art == "kalender":
            return await self._async_termine([q.strip() for q in quelle.split(",") if q.strip()])
        if art == "regen":
            return await self._async_regen(quelle)
        if art == "vorhersage":
            return await self._async_vorhersage(quelle, d["attribut"])
        if art == "nachrichten":
            return await self._async_meldungen([q.strip() for q in quelle.split(",") if q.strip()])
        zustand = self.hass.states.get(quelle)
        if zustand is None or zustand.state == "unavailable":
            return None
        if art == "attribut":
            return self._ortszeit(zustand.attributes.get(d["attribut"]), d["umwandler"])
        if art == "seit":
            return (dt_util.utcnow() - zustand.last_changed).total_seconds() / 60
        return self._ortszeit(zustand.state, d["umwandler"])

    @staticmethod
    def _ortszeit(roh: Any, umwandler: str) -> Any:
        """Zeitangaben mit Zeitzone (etwa der Sonnenuntergang) kommen in Weltzeit, gesprochen wird Ortszeit."""
        if umwandler in ZEITEN and (z := dt_util.parse_datetime(str(roh))) and z.tzinfo:
            return dt_util.as_local(z)
        return roh

    async def _async_dienst(self, domain: str, dienst: str, daten: dict[str, Any], ziel: Any) -> dict:
        """Dienst mit Antwort; ein Fehler dort macht den Wert nur unbekannt."""
        try:
            return (
                await self.hass.services.async_call(
                    domain, dienst, daten, target={"entity_id": ziel}, blocking=True, return_response=True
                )
                or {}
            )
        except (HomeAssistantError, ValueError):
            return {}

    async def _async_termine(self, quellen: list[str]) -> list[dict[str, Any]] | None:
        antwort = await self._async_dienst(
            "calendar", "get_events", {"duration": {"hours": TERMINE_STUNDEN}}, quellen
        )
        if not antwort:
            return None
        termine = []
        heute = dt_util.now().date().isoformat()
        for kalender in antwort.values():
            for e in kalender.get("events", []):
                ganztags = "T" not in str(e["start"])
                if ganztags and str(e["start"]) > heute:
                    continue  # ganztägig erst morgen
                beginn = dt_util.parse_datetime(str(e["start"])) if not ganztags else None
                termine.append(
                    {
                        "titel": e.get("summary") or "Termin",
                        "beginn": dt_util.as_local(beginn).isoformat() if beginn else str(e["start"]),
                        "ganztags": ganztags,
                    }
                )
        return sorted(termine, key=lambda t: (t["ganztags"], t["beginn"]))

    async def _async_regen(self, quelle: str) -> datetime | None:
        """Beginn des nächsten Niederschlags in den kommenden Stunden."""
        antwort = await self._async_dienst("weather", "get_forecasts", {"type": "hourly"}, quelle)
        ende = dt_util.now() + timedelta(hours=VORSCHAU_STUNDEN)
        for stunde in antwort.get(quelle, {}).get("forecast", []):
            zeit = dt_util.parse_datetime(str(stunde.get("datetime")))
            if zeit is None or zeit > ende:
                continue
            if (stunde.get("precipitation") or 0) > 0 or stunde.get("condition") in NASS:
                return dt_util.as_local(zeit)
        return None

    async def _async_vorhersage(self, quelle: str, was: str) -> Any:
        """Ein Wert aus der Tagesvorhersage für heute oder morgen."""
        tage, feld = VORHERSAGE[was]
        antwort = await self._async_dienst("weather", "get_forecasts", {"type": "daily"}, quelle)
        gesucht = dt_util.now().date() + timedelta(days=tage)
        for tag in antwort.get(quelle, {}).get("forecast", []):
            zeit = dt_util.parse_datetime(str(tag.get("datetime")))
            if zeit and dt_util.as_local(zeit).date() == gesucht:
                return tag.get(feld)
        return None

    async def _async_feed(self, adresse: str) -> list[dict[str, Any]]:
        """Ein Feed mit Zwischenspeicher. Hakt das Internet, springt der letzte Stand ein."""
        jetzt = dt_util.utcnow()
        stand = self._feeds.get(adresse)
        if stand and jetzt - stand[0] < timedelta(minutes=FEED_FRISCH_MIN):
            return stand[1]
        try:
            async with (
                asyncio.timeout(FEED_WARTEN_S),
                async_get_clientsession(self.hass).get(adresse) as antwort,
            ):
                antwort.raise_for_status()
                inhalt = bytearray()
                async for stueck in antwort.content.iter_chunked(65536):
                    inhalt += stueck
                    if len(inhalt) > FEED_MAX_BYTES:
                        raise ValueError("Feed ist zu groß")
            meldungen = await self.lauf(lies_feed, bytes(inhalt))
        except (TimeoutError, ClientError, ValueError) as err:
            _LOGGER.warning(
                "Nachrichtenquelle %s antwortet nicht richtig: %s", adresse, err or "Zeit abgelaufen"
            )
            if stand and jetzt - stand[0] < timedelta(hours=FEED_ALT_STUNDEN):
                return stand[1]
            return []
        self._feeds[adresse] = (jetzt, meldungen)
        return meldungen

    async def _async_meldungen(self, adressen: list[str]) -> list[str]:
        """Schlagzeilen von heute, ohne Sperrwörter und ohne schon Gesagtes, neueste zuerst."""
        jetzt = dt_util.utcnow()
        sperrwoerter = (await self.lauf(self.db.einstellungen))["sperrwoerter"]
        gesagt = await self.lauf(self.db.gesagt_seit, dt_util.now() - timedelta(days=MELDUNG_SPERRE_TAGE))
        alle = [m for feed in await asyncio.gather(*map(self._async_feed, adressen)) for m in feed]
        alle.sort(key=lambda m: m["zeit"] or jetzt, reverse=True)
        titel = []
        for m in alle:
            if m["zeit"] and jetzt - m["zeit"] > timedelta(hours=MELDUNG_STUNDEN):
                continue
            t = sprechbar(m["titel"])
            if t and t not in titel and t not in gesagt and not gesperrt(f"{t} {m['text']}", sperrwoerter):
                titel.append(t)
        return titel

    # --- Ansage bauen --------------------------------------------------------
    async def async_baue(
        self,
        anlass_id: str,
        zusatz: dict[str, Any] | None = None,
        rolle: str | None = None,
        jetzt: datetime | None = None,
        probe: bool = False,
        entwuerfe: bool = False,
        ohne_pause: bool = False,
    ) -> tuple[Ansage, dict[str, Any], dict[str, Any] | None]:
        """Ansage, Anlass und aktive Rolle. In der Probe zählen Schweigen und Pause nicht."""
        gefunden = await self.lauf(self.db.fuer_ansage, anlass_id, entwuerfe)
        if gefunden is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="anlass_unbekannt",
                translation_placeholders={"anlass": anlass_id},
            )
        anlass, bausteine = gefunden
        if ohne_pause:
            anlass = anlass | {"pause_min": 0}
        einst = await self.lauf(self.db.einstellungen)
        jetzt = jetzt or dt_util.now()

        namen = {b["wert"] for b in anlass["ruhe"]}
        namen |= {r["wenn"]["wert"] for r in einst["rollen"] if r.get("wenn")}
        for fach in anlass["faecher"]:
            namen |= {b["wert"] for b in fach["bedingungen"]}
            for b in bausteine[fach["id"]]:
                namen |= {n for n, _ in PLATZHALTER.findall(b["text"])} | {
                    x["wert"] for x in b["bedingungen"]
                }
        werte = zeitwerte(jetzt) | await self.async_werte(namen, zusatz)

        if rolle is None:
            aktiv = next((r for r in einst["rollen"] if r.get("wenn") and trifft_zu(r["wenn"], werte)), None)
        else:
            aktiv = next((r for r in einst["rollen"] if r["id"] == rolle), None)

        if not probe and (grund := await self._async_schweigen(anlass, werte, jetzt, aktiv)):
            return Ansage("", [], grund), anlass, aktiv
        if anlass["fuer_andere"] or (aktiv and aktiv.get("fuer_andere")):
            # Hören andere zu, gibt es private Werte schlicht nicht
            werte = {n: w for n, w in werte.items() if not w.privat}
        ansage = baue(
            anlass["faecher"], bausteine, werte, jetzt, self.zufall, aktiv["id"] if aktiv else "", entwuerfe
        )
        return ansage, anlass, aktiv

    async def _async_schweigen(
        self, anlass: dict[str, Any], werte: dict[str, Wert], jetzt: datetime, rolle: dict[str, Any] | None
    ) -> str:
        if not anlass["aktiv"]:
            return "Anlass ist aus"
        for b in anlass["ruhe"]:
            if rolle and b.get("ausser_rolle"):
                continue
            if trifft_zu(b, werte):
                return f"Ruhe: {b.get('name') or b['wert']}"
        if anlass["pause_min"]:
            zuletzt = await self.lauf(self.db.zuletzt_gesprochen, anlass["id"])
            if zuletzt and jetzt - zuletzt < timedelta(minutes=anlass["pause_min"]):
                return "Pause seit der letzten Ansage"
        return ""

    # --- Sprechen ------------------------------------------------------------
    async def async_text(self, anlass_id: str, zusatz: dict[str, Any], rolle: str | None) -> dict[str, Any]:
        """Text liefern, ohne zu sprechen. Zählt als gesagt, damit die Automation ihn verwenden kann."""
        async with self._sperren.setdefault(anlass_id, asyncio.Lock()):
            ansage, anlass, aktiv = await self.async_baue(anlass_id, zusatz, rolle)
            await self._async_merken(ansage, anlass_id, "")
        return self._antwort(ansage, anlass, aktiv, "")

    async def async_sprechen(
        self,
        anlass_id: str,
        zusatz: dict[str, Any],
        rolle: str | None,
        ziel: str | None,
        ohne_pause: bool = False,
    ) -> dict[str, Any]:
        async with self._sperren.setdefault(anlass_id, asyncio.Lock()):
            ansage, anlass, aktiv = await self.async_baue(anlass_id, zusatz, rolle, ohne_pause=ohne_pause)
            einst = await self.lauf(self.db.einstellungen)
            ziel = ziel or self._box(einst)
            if ansage.text and not ziel:
                ansage = Ansage("", ansage.teile, "keine Box eingestellt")
            if ansage.text and not await self._async_warte_auf_box(ziel):
                ansage = Ansage("", ansage.teile, "Box war besetzt")
            if ansage.text:
                try:
                    await self._async_ausgeben(ziel, ansage.text, anlass, aktiv, einst)
                except (HomeAssistantError, ValueError) as err:
                    ansage = Ansage("", ansage.teile, f"Fehler beim Sprechen: {err}")
            await self._async_merken(ansage, anlass_id, ziel or "")
        return self._antwort(ansage, anlass, aktiv, ziel or "")

    async def async_fragen(
        self,
        anlass_id: str,
        zusatz: dict[str, Any],
        rolle: str | None,
        ziel: str | None,
        ohne_pause: bool = False,
    ) -> dict[str, Any]:
        """Frage stellen und Antwort abwarten. Schweigen, Unklares und Fehler sind nie ein Ja."""
        async with self._sperren.setdefault(anlass_id, asyncio.Lock()):
            ansage, anlass, aktiv = await self.async_baue(anlass_id, zusatz, rolle, ohne_pause=ohne_pause)
            einst = await self.lauf(self.db.einstellungen)
            ziel = ziel or self._box(einst, hoert_zu=True)
            antwort, satz = "keine", ""
            if ansage.text and not anlass["antworten"]:
                ansage = Ansage("", ansage.teile, "zu diesem Anlass gibt es keine Antworten")
            if ansage.text and not ziel:
                ansage = Ansage("", ansage.teile, "keine Box eingestellt")
            if ansage.text and not ziel.startswith("assist_satellite."):
                ansage = Ansage("", ansage.teile, "fragen kann nur eine Box, die auch zuhört")
            if ansage.text and not await self._async_warte_auf_box(ziel):
                ansage = Ansage("", ansage.teile, "Box war besetzt")
            if ansage.text:
                try:
                    antwort, satz = await self._async_frage(ziel, ansage.text, anlass, aktiv, einst)
                    if antwort == "unklar" and anlass["nachfrage"]:
                        await asyncio.sleep(NACHFRAGE_PAUSE_S)
                        antwort, satz = await self._async_frage(
                            ziel, anlass["nachfrage"], anlass, aktiv, einst
                        )
                except (HomeAssistantError, ValueError, vol.Invalid) as err:
                    antwort = "keine"
                    ansage = Ansage("", ansage.teile, f"Fehler beim Fragen: {err}")
            await self._async_merken(ansage, anlass_id, ziel)
        return self._antwort(ansage, anlass, aktiv, ziel) | {"antwort": antwort, "satz": satz}

    async def _async_frage(
        self,
        ziel: str,
        text: str,
        anlass: dict[str, Any],
        rolle: dict[str, Any] | None,
        einst: dict[str, Any],
    ) -> tuple[str, str]:
        daten: dict[str, Any] = {"entity_id": ziel, "preannounce": False}
        if media_id := await self._async_media_id(text, anlass, rolle, einst):
            daten["question_media_id"] = media_id
        else:
            daten["question"] = text
        daten["answers"] = [{"id": a["id"], "sentences": a["saetze"]} for a in anlass["antworten"]]
        try:
            async with asyncio.timeout(FRAGE_S):
                r = await self.hass.services.async_call(
                    "assist_satellite", "ask_question", daten, blocking=True, return_response=True
                )
        except TimeoutError:
            return "stille", ""
        except HomeAssistantError as err:
            # so meldet Home Assistant, dass niemand etwas gesagt hat
            if str(err).startswith("No answer"):
                return "stille", ""
            raise
        satz = str((r or {}).get("sentence") or "").strip()
        if not satz:
            return "stille", ""
        return str((r or {}).get("id") or klares_nein(satz, anlass["antworten"]) or "unklar"), satz

    async def _async_merken(self, ansage: Ansage, anlass_id: str, ziel: str) -> None:
        await self.lauf(
            self.db.merken,
            dt_util.now(),
            anlass_id,
            ziel,
            ansage.text,
            ansage.bausteine if ansage.text else [],
            ansage.grund,
        )

    @staticmethod
    def _antwort(ansage: Ansage, anlass: dict, rolle: dict | None, ziel: str) -> dict[str, Any]:
        return {
            "text": ansage.text,
            "gesprochen": bool(ansage.text and ziel),
            "grund": ansage.grund,
            "bausteine": ansage.bausteine if ansage.text else [],
            "sprache": anlass["sprache"],
            "rolle": rolle["id"] if rolle else "",
            "ziel": ziel,
        }

    def _box(self, einst: dict[str, Any], hoert_zu: bool = False) -> str:
        """Die Box im Raum der Person, sonst die Standard-Box. Ein Lautsprecher kann keine Antwort hören."""
        raum = self.hass.states.get(einst["raum_quelle"]) if einst["raum_quelle"] else None
        box = einst["boxen"].get(raum.state if raum else "", "")
        if hoert_zu and not box.startswith("assist_satellite."):
            box = ""
        return box or einst["standard_box"]

    async def async_beispiele(self, anlass_id: str) -> dict[str, Any]:
        """Fürs Ausprobieren: Beispiele für Werte, die sonst die Automation mitgibt."""
        gefunden = await self.lauf(self.db.fuer_ansage, anlass_id, False)
        mitgegeben = {
            w["name"]: w["umwandler"] for w in await self.lauf(self.db.werte) if w["art"] == "mitgegeben"
        }
        if gefunden is None or not mitgegeben:
            return {}
        moeglich: dict[str, list[Any]] = {}
        for b in (b for liste in gefunden[1].values() for b in liste):
            for x in b["bedingungen"]:
                if x["wert"] in mitgegeben and x["vergleich"] == "ist":
                    soll = x["soll"]
                    moeglich.setdefault(x["wert"], []).extend(soll if isinstance(soll, list) else [soll])
        beispiele = {n: BEISPIELE[u] for n, u in mitgegeben.items() if u in BEISPIELE}
        return beispiele | {n: self.zufall.choice(liste) for n, liste in moeglich.items()}

    async def async_vorspielen(self, ziel: str, media_id: str) -> None:
        """Eine Hörprobe auf einer bestimmten Box. Ohne Ruhe, Pause und Verlauf: Jemand hat es angetippt."""
        if ziel.startswith("media_player."):
            await self._async_abspielen(ziel, media_id)
            return
        if not ziel.startswith("assist_satellite."):
            raise Ungueltig("Anspielen geht nur auf einer Box oder einem Lautsprecher")
        if not await self._async_warte_auf_box(ziel):
            raise Ungueltig("Die Box ist gerade nicht erreichbar oder besetzt")
        await self.hass.services.async_call(
            "assist_satellite",
            "announce",
            {"media_id": media_id, "preannounce": False},
            target={"entity_id": ziel},
            blocking=True,
        )

    async def _async_abspielen(self, ziel: str, media_id: str) -> None:
        daten = {"media_content_id": media_id, "media_content_type": "music", "announce": True}
        await self.hass.services.async_call(
            "media_player", "play_media", daten, target={"entity_id": ziel}, blocking=True
        )

    async def _async_warte_auf_box(self, ziel: str) -> bool:
        """Nicht in ein laufendes Gespräch sprechen."""
        if not ziel.startswith("assist_satellite."):
            return True
        frei = asyncio.Event()

        @callback
        def _geaendert(ereignis: Event[EventStateChangedData]) -> None:
            neu = ereignis.data["new_state"]
            if neu is not None and neu.state == "idle":
                frei.set()

        stop = async_track_state_change_event(self.hass, [ziel], _geaendert)
        try:
            zustand = self.hass.states.get(ziel)
            if zustand is None or zustand.state == "unavailable":
                return False
            if zustand.state == "idle":
                return True
            async with asyncio.timeout(WARTEN_BOX_S):
                await frei.wait()
            return True
        except TimeoutError:
            return False
        finally:
            stop()

    @staticmethod
    def optionen(von: dict[str, Any]) -> dict[str, Any]:
        """Was die Sprachausgabe über Stimme, Sprechweise und Tempo wissen soll."""
        optionen: dict[str, Any] = {"voice": von["stimme"]} if von.get("stimme") else {}
        if von.get("sprechweise"):
            optionen["instructions"] = von["sprechweise"]
        if von.get("tempo", 1) != 1:
            optionen["playback_speed"] = von["tempo"]
        return optionen

    @staticmethod
    def _stimme(
        anlass: dict[str, Any], rolle: dict[str, Any] | None, einst: dict[str, Any]
    ) -> tuple[str, str, dict[str, Any], bool]:
        """Sprachausgabe, Sprache, Optionen, und ob sie vom Haus abweicht. Rolle vor Anlass vor Haus."""
        von = next((x for x in (rolle, anlass) if x and x.get("tts")), einst)
        sprache = (rolle or {}).get("sprache") or anlass["sprache"]
        optionen = Kern.optionen(von)
        return von.get("tts", ""), sprache, optionen, von is not einst or sprache != "de"

    async def _async_media_id(
        self, text: str, anlass: dict[str, Any], rolle: dict[str, Any] | None, einst: dict[str, Any]
    ) -> str:
        """Ton in eigener Stimme für eine Box, leer = die Box spricht mit ihrer Stimme."""
        engine, sprache, optionen, eigen = self._stimme(anlass, rolle, einst)
        if not engine or not eigen:
            return ""
        return await self.async_ton(text, engine, sprache, optionen, self._tiefer(rolle))

    @staticmethod
    def _tiefer(rolle: dict[str, Any] | None) -> int:
        return rolle.get("tiefer", 0) if rolle and rolle.get("tts") else 0

    async def async_ton(
        self, text: str, engine: str, sprache: str, optionen: dict[str, Any], tiefer: int
    ) -> str:
        """Medien-Kennung oder Pfad der fertigen Ansage."""
        # erst hier laden: tts bringt Zusatzpakete mit, die nicht jeder braucht
        from homeassistant.components import tts

        media_id = tts.generate_media_source_id(
            self.hass, text, engine=engine, language=sprache, options=self._passend(engine, optionen)
        )
        if not tiefer:
            return media_id
        try:
            return await async_tiefer_anbieten(self.hass, media_id, tiefer)
        except (HomeAssistantError, OSError, TimeoutError, ValueError) as err:
            _LOGGER.warning("Ansage bleibt in normaler Tonhöhe: %s", err)
            return media_id

    def _passend(self, engine: str, optionen: dict[str, Any]) -> dict[str, Any]:
        """Kennt die Sprachausgabe Sprechweise oder Tempo nicht, lieber ohne sprechen als gar nicht."""
        if not (extra := {"instructions", "playback_speed"} & optionen.keys()):
            return optionen
        from homeassistant.components import tts

        instanz = tts.get_engine_instance(self.hass, engine) if tts.DATA_COMPONENT in self.hass.data else None
        if instanz is None:
            return optionen
        fremd = extra - set(instanz.supported_options or [])
        return {k: v for k, v in optionen.items() if k not in fremd}

    async def _async_ausgeben(
        self,
        ziel: str,
        text: str,
        anlass: dict[str, Any],
        rolle: dict[str, Any] | None,
        einst: dict[str, Any],
    ) -> None:
        engine, sprache, optionen, _ = self._stimme(anlass, rolle, einst)
        if ziel.startswith("assist_satellite."):
            daten: dict[str, Any] = {"preannounce": False}
            if media_id := await self._async_media_id(text, anlass, rolle, einst):
                daten["media_id"] = media_id
            else:
                daten["message"] = text  # Stimme der Box
            await self.hass.services.async_call(
                "assist_satellite", "announce", daten, target={"entity_id": ziel}, blocking=True
            )
            return
        if not engine:
            raise HomeAssistantError("Für Lautsprecher fehlt die Stimme in den Einstellungen")
        if tiefer := self._tiefer(rolle):
            ton = await self.async_ton(text, engine, sprache, optionen, tiefer)
            await self._async_abspielen(ziel, ton)
            return
        daten = {"media_player_entity_id": ziel, "message": text, "language": sprache}
        if optionen:
            daten["options"] = self._passend(engine, optionen)
        await self.hass.services.async_call(
            "tts", "speak", daten, target={"entity_id": engine}, blocking=True
        )
