"""Verbindet Datenbank und Auswahl mit Home Assistant: Werte holen, Ansage bauen, sprechen."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from random import Random
from typing import Any

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .auswahl import PLATZHALTER, Ansage, Wert, baue, trifft_zu, zeitwerte
from .const import DOMAIN, TERMINE_STUNDEN, VORSCHAU_STUNDEN, WARTEN_BOX_S
from .db import Datenbank

NASS = {"rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail", "snowy"}


class Kern:
    def __init__(self, hass: HomeAssistant, db: Datenbank) -> None:
        self.hass = hass
        self.db = db
        self.zufall = Random()
        self._sperren: dict[str, asyncio.Lock] = {}

    async def lauf(self, funktion, *args: Any) -> Any:
        """Datenbank-Arbeit im Nebenthread."""
        return await self.hass.async_add_executor_job(funktion, *args)

    # --- Werte ---------------------------------------------------------------
    async def async_werte(
        self, namen: set[str] | None = None, zusatz: dict[str, Any] | None = None
    ) -> dict[str, Wert]:
        """Die verlangten Werte holen (None = alle). `zusatz` geht vor."""
        zusatz = zusatz or {}
        ergebnis: dict[str, Wert] = {}
        for d in await self.lauf(self.db.werte):
            if namen is not None and d["name"] not in namen:
                continue
            roh = zusatz[d["name"]] if d["name"] in zusatz else await self._async_roh(d)
            ergebnis[d["name"]] = Wert(roh, d["umwandler"], d["herkunft"])
        return ergebnis

    async def _async_roh(self, d: dict[str, Any]) -> Any:
        art, quelle = d["art"], d["quelle"]
        if art == "mitgegeben":
            return None
        if art == "kalender":
            return await self._async_termine([q.strip() for q in quelle.split(",") if q.strip()])
        if art == "regen":
            return await self._async_regen(quelle)
        zustand = self.hass.states.get(quelle)
        if zustand is None or zustand.state == "unavailable":
            return None
        if art == "attribut":
            return zustand.attributes.get(d["attribut"])
        if art == "seit":
            return (dt_util.utcnow() - zustand.last_changed).total_seconds() / 60
        return zustand.state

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

    # --- Ansage bauen --------------------------------------------------------
    async def async_baue(
        self,
        anlass_id: str,
        zusatz: dict[str, Any] | None = None,
        rolle: str | None = None,
        jetzt: datetime | None = None,
        probe: bool = False,
        entwuerfe: bool = False,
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
        self, anlass_id: str, zusatz: dict[str, Any], rolle: str | None, ziel: str | None
    ) -> dict[str, Any]:
        async with self._sperren.setdefault(anlass_id, asyncio.Lock()):
            ansage, anlass, aktiv = await self.async_baue(anlass_id, zusatz, rolle)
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

    def _box(self, einst: dict[str, Any]) -> str:
        """Die Box im Raum der Person, sonst die Standard-Box."""
        raum = self.hass.states.get(einst["raum_quelle"]) if einst["raum_quelle"] else None
        return einst["boxen"].get(raum.state if raum else "", "") or einst["standard_box"]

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

    async def _async_ausgeben(
        self,
        ziel: str,
        text: str,
        anlass: dict[str, Any],
        rolle: dict[str, Any] | None,
        einst: dict[str, Any],
    ) -> None:
        # Rolle vor Anlass vor Haus
        stimme_von = next((x for x in (rolle, anlass) if x and x.get("tts")), einst)
        engine, stimme = stimme_von.get("tts", ""), stimme_von.get("stimme", "")
        sprache = (rolle or {}).get("sprache") or anlass["sprache"]
        optionen = {"voice": stimme} if stimme else {}
        if ziel.startswith("assist_satellite."):
            daten: dict[str, Any] = {"preannounce": False}
            if engine and (stimme_von is not einst or sprache != "de"):
                # erst hier laden: tts bringt Zusatzpakete mit, die nicht jeder braucht
                from homeassistant.components import tts

                daten["media_id"] = tts.generate_media_source_id(
                    self.hass, text, engine=engine, language=sprache, options=optionen
                )
            else:
                daten["message"] = text  # Stimme der Box
            await self.hass.services.async_call(
                "assist_satellite", "announce", daten, target={"entity_id": ziel}, blocking=True
            )
            return
        if not engine:
            raise HomeAssistantError("Für Lautsprecher fehlt die Stimme in den Einstellungen")
        daten = {"media_player_entity_id": ziel, "message": text, "language": sprache}
        if optionen:
            daten["options"] = optionen
        await self.hass.services.async_call(
            "tts", "speak", daten, target={"entity_id": engine}, blocking=True
        )
