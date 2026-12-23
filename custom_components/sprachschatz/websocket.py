"""WebSocket-Befehle für das Panel. Alle nur für Administratoren."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from functools import wraps
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import DOMAIN, TIEFER_MAX
from .db import SPALTEN, WERT_ARTEN, Ungueltig
from .dienste import kern_von
from .kern import Kern
from .sprache import UMWANDLER, WETTER, NichtSprechbar, beispiel, sprich

type Handler = Callable[[HomeAssistant, Kern, dict[str, Any]], Awaitable[Any]]
BEFEHLE: list[Any] = []


def befehl(name: str, felder: dict[Any, Any] | None = None) -> Callable[[Handler], Handler]:
    def dekorieren(funktion: Handler) -> Handler:
        @wraps(funktion)
        async def huelle(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict) -> None:
            if (kern := kern_von(hass)) is None:
                verbindung.send_error(msg["id"], "nicht_geladen", "Sprachschatz ist nicht geladen")
                return
            try:
                verbindung.send_result(msg["id"], await funktion(hass, kern, msg))
            except (Ungueltig, HomeAssistantError) as err:
                verbindung.send_error(msg["id"], "ungueltig", str(err))

        schema = {vol.Required("type"): f"{DOMAIN}/{name}"} | (felder or {})
        BEFEHLE.append(
            websocket_api.websocket_command(schema)(
                websocket_api.require_admin(websocket_api.async_response(huelle))
            )
        )
        return funktion

    return dekorieren


@callback
def async_websocket_anmelden(hass: HomeAssistant) -> None:
    for b in BEFEHLE:
        websocket_api.async_register_command(hass, b)


@befehl("alles")
async def ws_alles(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    return {
        "anlaesse": await kern.lauf(kern.db.anlaesse),
        "werte": await kern.lauf(kern.db.werte),
        "zeitwerte": sorted(
            set(await kern.lauf(kern.db.umwandler)) - {w["name"] for w in await kern.lauf(kern.db.werte)}
        ),
        "einstellungen": await kern.lauf(kern.db.einstellungen),
        "umwandler": {k: list(formen) for k, (_, formen) in UMWANDLER.items()},
        "wert_arten": list(WERT_ARTEN),
        "wetter": WETTER,
    }


@befehl("bausteine", {vol.Optional("fach_id"): str, vol.Optional("zustand"): str})
async def ws_bausteine(hass: HomeAssistant, kern: Kern, msg: dict) -> list[dict[str, Any]]:
    return await kern.lauf(kern.db.bausteine, msg.get("fach_id"), msg.get("zustand"))


@befehl("speichern", {vol.Required("art"): vol.In(list(SPALTEN)), vol.Required("daten"): dict})
async def ws_speichern(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    return await kern.lauf(kern.db.speichern, msg["art"], msg["daten"])


@befehl("loeschen", {vol.Required("art"): vol.In(list(SPALTEN)), vol.Required("kennung"): vol.Any(int, str)})
async def ws_loeschen(hass: HomeAssistant, kern: Kern, msg: dict) -> bool:
    return await kern.lauf(kern.db.loeschen, msg["art"], msg["kennung"])


@befehl("freigeben", {vol.Required("anlass_id"): str, vol.Optional("rolle", default=""): str})
async def ws_freigeben(hass: HomeAssistant, kern: Kern, msg: dict) -> int:
    return await kern.lauf(kern.db.freigeben, msg["anlass_id"], msg["rolle"])


@befehl("einstellen", {vol.Required("daten"): dict})
async def ws_einstellen(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    return await kern.lauf(kern.db.einstellen, msg["daten"])


@befehl(
    "probe",
    {
        vol.Required("anlass_id"): str,
        vol.Optional("werte", default=dict): dict,
        vol.Optional("jetzt"): str,
        vol.Optional("rolle", default=""): str,
        vol.Optional("entwuerfe", default=False): bool,
    },
)
async def ws_probe(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    jetzt = None
    if msg.get("jetzt"):
        try:
            jetzt = datetime.fromisoformat(msg["jetzt"])
        except ValueError as err:
            raise Ungueltig("Der Zeitpunkt ist ungültig") from err
        if jetzt.tzinfo is None:
            jetzt = jetzt.replace(tzinfo=dt_util.get_default_time_zone())
    ansage, _, _ = await kern.async_baue(
        msg["anlass_id"], msg["werte"], msg["rolle"], jetzt, probe=True, entwuerfe=msg["entwuerfe"]
    )
    return {"text": ansage.text, "grund": ansage.grund, "teile": [vars(t) for t in ansage.teile]}


@befehl("werte_jetzt")
async def ws_werte_jetzt(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    """Was jeder Wert gerade liefert, roh und gesprochen."""
    ergebnis = {}
    for name, w in (await kern.async_werte()).items():
        formen = {}
        beispiele = {form: beispiel(w.umwandler, form) for form in UMWANDLER[w.umwandler][1]}
        for form in UMWANDLER[w.umwandler][1]:
            try:
                formen[form] = sprich(w.umwandler, w.roh, form)
            except NichtSprechbar as err:
                formen[form] = f"({err})"
        ergebnis[name] = {
            "roh": None if w.roh is None else str(w.roh)[:200],
            "formen": formen,
            "beispiel": beispiele,
        }
    return ergebnis


@befehl("verlauf", {vol.Optional("anzahl", default=60): vol.All(int, vol.Range(1, 500))})
async def ws_verlauf(hass: HomeAssistant, kern: Kern, msg: dict) -> list[dict[str, Any]]:
    return await kern.lauf(kern.db.verlauf, msg["anzahl"])


@befehl(
    "bewerten", {vol.Required("bausteine"): [int], vol.Required("urteil"): vol.In(["mehr", "weniger", "nie"])}
)
async def ws_bewerten(hass: HomeAssistant, kern: Kern, msg: dict) -> bool:
    for b in msg["bausteine"]:
        await kern.lauf(kern.db.bewerten, b, msg["urteil"])
    return True


@befehl("einlesen", {vol.Required("paket"): dict})
async def ws_einlesen(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    try:
        return await kern.lauf(kern.db.einlesen, msg["paket"])
    except (KeyError, TypeError, AttributeError) as err:
        raise Ungueltig(f"Das Paket ist unvollständig: {err}") from err


@befehl(
    "hoeren",
    {
        vol.Required("text"): str,
        vol.Required("tts"): str,
        vol.Optional("sprache", default="de"): str,
        vol.Optional("stimme", default=""): str,
        vol.Optional("sprechweise", default=""): str,
        vol.Optional("tempo", default=1): vol.All(vol.Coerce(float), vol.Range(0.5, 2)),
        vol.Optional("tiefer", default=0): vol.All(vol.Coerce(int), vol.Range(0, TIEFER_MAX)),
        vol.Optional("ziel", default=""): str,
    },
)
async def ws_hoeren(hass: HomeAssistant, kern: Kern, msg: dict) -> str:
    """Hörprobe: mit `ziel` gleich auf der Box, sonst die Adresse für den Browser."""
    from homeassistant.components import media_source
    from homeassistant.components.media_player import async_process_play_media_url

    ton = await kern.async_ton(msg["text"], msg["tts"], msg["sprache"], kern.optionen(msg), msg["tiefer"])
    if msg["ziel"]:
        await kern.async_vorspielen(msg["ziel"], ton)
        return ""
    if media_source.is_media_source_id(ton):
        ton = (await media_source.async_resolve_media(hass, ton, None)).url
    return async_process_play_media_url(hass, ton, allow_relative_url=True)


@befehl("ausprobieren", {vol.Required("anlass_id"): str, vol.Optional("ziel", default=""): str})
async def ws_ausprobieren(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    """Der Anlass wie im Alltag, nur ohne die Pause seit der letzten Ansage."""
    anlass = await kern.lauf(kern.db.anlass, msg["anlass_id"])
    tun = kern.async_fragen if anlass and anlass["antworten"] else kern.async_sprechen
    beispiele = await kern.async_beispiele(msg["anlass_id"])
    return await tun(msg["anlass_id"], beispiele, None, msg["ziel"] or None, ohne_pause=True)


@befehl("ausgeben")
async def ws_ausgeben(hass: HomeAssistant, kern: Kern, msg: dict) -> dict[str, Any]:
    return await kern.lauf(kern.db.ausgeben)
