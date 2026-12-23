"""Vorhersage, Ortszeit, Beispiele beim Ausprobieren, Lautsprecher."""

from datetime import timedelta

from homeassistant.core import SupportsResponse
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.sprachschatz.const import DOMAIN
from custom_components.sprachschatz.db import Ungueltig

BOX = "assist_satellite.a"


async def test_vorhersage(hass, kern):
    mittag = dt_util.now().replace(hour=12, minute=0)

    async def wetter(ruf):
        assert ruf.data["type"] == "daily"
        return {
            "weather.a": {
                "forecast": [
                    {"datetime": (mittag - timedelta(days=1)).isoformat(), "temperature": 1},
                    {"datetime": mittag.isoformat(), "temperature": 8, "wind_speed": 40},
                    {"datetime": (mittag + timedelta(days=1)).isoformat(), "condition": "snowy"},
                ]
            }
        }

    hass.services.async_register("weather", "get_forecasts", wetter, supports_response=SupportsResponse.ONLY)
    for was, umwandler in (
        ("hoch", "grad"),
        ("wind", "zahl"),
        ("morgen_zustand", "wetter"),
        ("tief", "grad"),
    ):
        kern.db.speichern(
            "wert",
            {
                "name": was,
                "art": "vorhersage",
                "quelle": "weather.a",
                "attribut": was,
                "umwandler": umwandler,
            },
        )
    w = await kern.async_werte({"hoch", "wind", "morgen_zustand", "tief"})
    assert {n: x.roh for n, x in w.items()} == {
        "hoch": 8,
        "wind": 40,
        "morgen_zustand": "snowy",
        "tief": None,
    }
    with pytest.raises(Ungueltig, match="kennt nur"):
        kern.db.speichern(
            "wert", {"name": "x", "art": "vorhersage", "quelle": "weather.a", "attribut": "gibtsnicht"}
        )


async def test_zeiten_in_ortszeit(hass, kern):
    await hass.config.async_set_time_zone("Europe/Vienna")
    hass.states.async_set("sun.a", "above", {"unter": "2026-12-23T15:04:30+00:00", "name": "x"})
    kern.db.speichern(
        "wert",
        {"name": "sonne", "art": "attribut", "quelle": "sun.a", "attribut": "unter", "umwandler": "uhrzeit"},
    )
    kern.db.speichern("wert", {"name": "roh", "art": "attribut", "quelle": "sun.a", "attribut": "unter"})
    w = await kern.async_werte({"sonne", "roh"})
    assert (w["sonne"].roh.hour, w["sonne"].roh.minute) == (16, 4)
    assert w["roh"].roh == "2026-12-23T15:04:30+00:00"


async def test_beispiele_beim_ausprobieren(hass, kern, hass_ws_client):
    hass.states.async_set(BOX, "idle")
    hass.states.async_set("sensor.draussen", "2")
    ansagen = async_mock_service(hass, "assist_satellite", "announce")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": f"{DOMAIN}/ausprobieren", "anlass_id": "heimkommen", "ziel": BOX})
    assert (await ws.receive_json())["result"]["gesprochen"]
    assert "ineinhalb Stunden weg" in ansagen[0].data["message"]

    # Ein Wort aus den Bedingungen, damit eine Reaktion auch ohne echte Antwort etwas sagt
    kern.db.speichern("wert", {"name": "antwort", "art": "mitgegeben"})
    kern.db.speichern(
        "baustein",
        {
            "fach_id": "heimkommen.gruss",
            "text": "Gern.",
            "zustand": "freigegeben",
            "bedingungen": [{"wert": "antwort", "vergleich": "ist", "soll": ["ja"]}],
        },
    )
    assert await kern.async_beispiele("heimkommen") == {"weg_dauer": 90, "antwort": "ja"}
    assert await kern.async_beispiele("gibtsnicht") == {}


async def test_frage_nie_an_lautsprecher(hass, kern):
    hass.states.async_set("sensor.raum", "vorzimmer")
    kern.db.einstellen(
        {"raum_quelle": "sensor.raum", "boxen": {"vorzimmer": "media_player.v"}, "standard_box": BOX}
    )
    einst = kern.db.einstellungen()
    assert kern._box(einst) == "media_player.v"
    assert kern._box(einst, hoert_zu=True) == BOX


async def test_anspielen_auf_lautsprecher(hass, kern):
    spielt = async_mock_service(hass, "media_player", "play_media")
    await kern.async_vorspielen("media_player.v", "media-source://tts/x")
    assert spielt[0].data["entity_id"] == "media_player.v" and spielt[0].data["announce"] is True
    with pytest.raises(Ungueltig):
        await kern.async_vorspielen("light.a", "x")
