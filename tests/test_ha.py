"""Datenbank, Aktionen und WebSocket in einem simulierten Home Assistant."""

from datetime import timedelta
import sqlite3
from types import SimpleNamespace

from homeassistant.components import tts
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.sprachschatz.const import DOMAIN
from custom_components.sprachschatz.db import SCHEMA, Datenbank, Ungueltig

from .conftest import paket

BOX = "assist_satellite.a"
BUTLER = {"id": "butler", "name": "Butler", "tts": "tts.b", "stimme": "James", "sprache": "en-GB",
          "wenn": {"wert": "gaeste", "vergleich": "ist", "soll": "on"}}  # fmt: skip


async def rufe(hass, dienst, **daten):
    return await hass.services.async_call(
        DOMAIN, dienst, {"anlass": "heimkommen", **daten}, blocking=True, return_response=True
    )


async def test_text(hass, kern):
    hass.states.async_set("sensor.draussen", "3.2")
    r = await rufe(hass, "text", werte={"weg_dauer": 65})
    assert r["text"].endswith("Gut eine Stunde weg, und das bei drei Grad.")
    assert len(r["bausteine"]) == 2 and not r["gesprochen"]
    # zweimal hintereinander nie derselbe Gruß
    r2 = await rufe(hass, "text", werte={"weg_dauer": 65})
    assert r2["bausteine"][0] != r["bausteine"][0]


async def test_wert_fehlt(hass, kern):
    assert len((await rufe(hass, "text"))["bausteine"]) == 1


async def test_sprechen_im_raum(hass, kern):
    rufe_box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set("sensor.raum", "kueche")
    hass.states.async_set(BOX, "idle")
    kern.db.einstellen({"raum_quelle": "sensor.raum", "boxen": {"kueche": BOX}})
    r = await rufe(hass, "sprechen")
    assert r["gesprochen"] and r["ziel"] == BOX
    assert rufe_box[0].data["message"] == r["text"]
    assert kern.db.verlauf()[0]["gesprochen"]


async def test_gaeste_schweigen_oder_butler(hass, kern):
    rufe_box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set(BOX, "idle")
    hass.states.async_set("input_boolean.gaeste", "on")
    kern.db.einstellen({"standard_box": BOX})
    r = await rufe(hass, "sprechen")
    assert not r["gesprochen"] and r["grund"] == "Ruhe: gaeste" and not rufe_box
    assert kern.db.verlauf()[0]["grund"] == "Ruhe: gaeste"
    kern.db.einstellen({"rollen": [BUTLER]})
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("homeassistant.components.tts.generate_media_source_id",
                   lambda hass, text, **k: f"{k['engine']}|{k['language']}|{k['options']['voice']}|{text}")  # fmt: skip
        r = await rufe(hass, "sprechen")
    assert r["rolle"] == "butler"
    assert rufe_box[0].data["media_id"] == "tts.b|en-GB|James|Guten Abend, die Herrschaften."


async def test_box_nicht_erreichbar(hass, kern):
    r = await rufe(hass, "sprechen", ziel=BOX)
    assert r["grund"] == "Box war besetzt"
    assert (await rufe(hass, "sprechen"))["grund"] == "keine Box eingestellt"


async def test_lautsprecher(hass, kern):
    sprache = async_mock_service(hass, "tts", "speak")
    kern.db.einstellen({"tts": "tts.x", "stimme": "M"})
    r = await rufe(hass, "sprechen", ziel="media_player.a")
    assert r["gesprochen"]
    assert sprache[0].data["options"] == {"voice": "M"} and sprache[0].data["language"] == "de"


async def test_pause_und_aus(hass, kern):
    kern.db.speichern("anlass", {"id": "heimkommen", "pause_min": 10})
    assert (await rufe(hass, "text"))["text"]
    assert (await rufe(hass, "text"))["grund"] == "Pause seit der letzten Ansage"
    kern.db.speichern("anlass", {"id": "heimkommen", "aktiv": False})
    assert (await rufe(hass, "text"))["grund"] == "Anlass ist aus"


async def test_unbekannter_anlass(hass, kern):
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(DOMAIN, "text", {"anlass": "x"}, blocking=True, return_response=True)


async def test_kalender_und_regen(hass, kern):
    beginn = dt_util.now() + timedelta(hours=2)
    heute, morgen = (dt_util.now().date().isoformat(), (dt_util.now() + timedelta(days=1)).date().isoformat())

    async def termine(ruf):
        return {
            "calendar.a": {
                "events": [
                    {"start": morgen, "summary": "Morgen"},
                    {"start": heute, "summary": "Frei"},
                    {"start": beginn.isoformat(), "summary": "Zahnarzt"},
                ]
            }
        }

    async def wetter(ruf):
        return {
            "weather.a": {
                "forecast": [
                    {"datetime": dt_util.utcnow().isoformat(), "condition": "cloudy", "precipitation": 0},
                    {"datetime": beginn.isoformat(), "condition": "rainy"},
                ]
            }
        }

    hass.services.async_register("calendar", "get_events", termine, supports_response=SupportsResponse.ONLY)
    hass.services.async_register("weather", "get_forecasts", wetter, supports_response=SupportsResponse.ONLY)
    kern.db.speichern(
        "wert", {"name": "regen_ab", "art": "regen", "quelle": "weather.a", "umwandler": "ab_wann"}
    )
    w = await kern.async_werte({"termine", "regen_ab"})
    assert [t["titel"] for t in w["termine"].roh] == ["Zahnarzt", "Frei"]
    assert w["regen_ab"].roh == beginn


async def test_datenbank_regeln(hass, kern, tmp_path):
    db = kern.db
    assert db.einlesen(paket()) == {"neu": 0, "doppelt": 5, "fehler": []}
    with pytest.raises(Ungueltig, match="gibt es in dem Fach schon"):
        db.speichern("baustein", {"fach_id": "heimkommen.gruss", "text": "da bist du ja!"})
    with pytest.raises(Ungueltig, match="gibt es nicht"):
        db.speichern("baustein", {"fach_id": "heimkommen.gruss", "text": "{quatsch}"})
    with pytest.raises(Ungueltig, match="Unbekannte Felder"):
        db.speichern("baustein", {"fach_id": "heimkommen.gruss", "text": "a", "zuletzt": "x"})
    kopie = Datenbank(tmp_path / "kopie.db")
    assert kopie.einlesen(db.ausgeben())["fehler"] == []
    assert kopie.ausgeben() == db.ausgeben()
    kopie.schliessen()


async def test_bewerten(hass, kern):
    b = kern.db.bausteine("heimkommen.gruss")[0]
    for _ in range(9):
        kern.db.bewerten(b["id"], "mehr")
    assert kern.db.bausteine("heimkommen.gruss")[0]["gewicht"] == 8
    kern.db.bewerten(b["id"], "nie")
    assert kern.db.bausteine("heimkommen.gruss")[0]["zustand"] == "abgelehnt"


async def test_websocket(hass, kern, hass_ws_client):
    ws = await hass_ws_client(hass)

    async def frage(typ, **k):
        await ws.send_json_auto_id({"type": f"{DOMAIN}/{typ}", **k})
        return await ws.receive_json()

    alles = (await frage("alles"))["result"]
    assert alles["anlaesse"][0]["faecher"][0]["zahlen"] == {"freigegeben": 3}
    assert "uhrzeit" in alles["zeitwerte"]
    probe = (
        await frage(
            "probe",
            anlass_id="heimkommen",
            werte={"weg_dauer": 30, "temperatur": -1},
            jetzt="2026-12-26T09:20",
        )
    )["result"]
    assert "Eine halbe Stunde weg, und das bei ein Grad unter null." in probe["text"]
    assert probe["teile"][1]["stuecke"][0]["herkunft"] == "zeit"
    assert (await frage("verlauf"))["result"] == []  # die Probe hinterlässt nichts
    entwurf = (await frage("bausteine", zustand="entwurf"))["result"][0]
    r = await frage("speichern", art="baustein", daten={"id": entwurf["id"], "zustand": "freigegeben"})
    assert r["result"]["text"] == "Nur ein Entwurf." and r["result"]["zustand"] == "freigegeben"
    assert not (await frage("speichern", art="baustein", daten={"id": 999, "text": "x"}))["success"]
    assert not (await frage("einlesen", paket={"format": 1, "anlaesse": [{}]}))["success"]
    assert "termine" in (await frage("werte_jetzt"))["result"]


async def test_websocket_nur_admin(hass, kern, hass_ws_client, hass_read_only_access_token):
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json_auto_id({"type": f"{DOMAIN}/alles"})
    assert (await ws.receive_json())["error"]["code"] == "unauthorized"


async def test_rollen_werden_geprueft(hass, kern):
    for falsch in ([{"id": "x"}], ["x"], [{"id": "x", "name": "X", "wenn": {"wert": "a"}}]):
        with pytest.raises(Ungueltig):
            kern.db.einstellen({"rollen": falsch})


@pytest.mark.parametrize("kann", [True, False])
async def test_sprechweise(hass, kern, monkeypatch, kann):
    sprache = async_mock_service(hass, "tts", "speak")
    rufe_box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set(BOX, "idle")
    instanz = SimpleNamespace(supported_options=["voice", "instructions"] if kann else None)
    hass.data[tts.DATA_COMPONENT] = None
    monkeypatch.setattr(tts, "get_engine_instance", lambda hass, engine: instanz)
    monkeypatch.setattr(tts, "generate_media_source_id", lambda hass, text, **k: str(k["options"]))
    kern.db.einstellen({"rollen": [BUTLER | {"sprechweise": "tief"}]})
    soll = {"voice": "James"} | ({"instructions": "tief"} if kann else {})
    await rufe(hass, "sprechen", rolle="butler", ziel="media_player.a")
    await rufe(hass, "sprechen", rolle="butler", ziel=BOX)
    assert sprache[0].data["options"] == soll and rufe_box[0].data["media_id"] == str(soll)
    del hass.data[tts.DATA_COMPONENT]
    with pytest.raises(Ungueltig, match="Sprechweise"):
        kern.db.einstellen({"rollen": [BUTLER | {"sprechweise": 5}]})


async def test_anlass_in_anderer_sprache(hass, kern, monkeypatch):
    rufe_box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set(BOX, "idle")
    monkeypatch.setattr(
        "homeassistant.components.tts.generate_media_source_id",
        lambda hass, text, **k: f"{k['engine']}|{k['language']}|{k['options']['voice']}|{text}",
    )
    kopf = {"id": "gast", "name": "Gast", "sprache": "hr-HR", "tts": "tts.cloud", "stimme": "G"}
    baustein = {"text": "Dobar dan, čovječe!", "notiz": "Guten Tag, Mensch!", "zustand": "freigegeben"}
    fach = {"id": "gruss", "name": "Gruß", "pflicht": True, "bausteine": [baustein]}
    assert kern.db.einlesen({"format": 1, "anlaesse": [kopf | {"faecher": [fach]}]})["neu"] == 1
    r = await rufe(hass, "sprechen", anlass="gast", ziel=BOX)
    assert r["gesprochen"]
    assert rufe_box[0].data["media_id"] == "tts.cloud|hr-HR|G|Dobar dan, čovječe!"
    # Umwandler sprechen nur Deutsch
    with pytest.raises(Ungueltig, match="nur auf Deutsch"):
        kern.db.speichern("baustein", {"fach_id": "gast.gruss", "text": "Vani je {temperatur}."})


def test_alte_datenbank_wird_ergaenzt(tmp_path):
    alt = sqlite3.connect(tmp_path / "alt.db")
    alt.executescript(SCHEMA)
    alt.execute("INSERT INTO anlass (id, name) VALUES ('a', 'A')")
    alt.execute("INSERT INTO fach (id, anlass_id, name) VALUES ('a.f', 'a', 'F')")
    alt.execute("INSERT INTO baustein (fach_id, text, norm) VALUES ('a.f', 'Hallo.', 'hallo')")
    alt.execute("PRAGMA user_version = 1")
    alt.commit()
    alt.close()
    for _ in range(2):  # auch beim zweiten Öffnen
        db = Datenbank(tmp_path / "alt.db")
        assert db.bausteine("a.f")[0]["text"] == "Hallo." and db.bausteine("a.f")[0]["notiz"] == ""
        assert db.anlass("a")["tts"] == ""
        db.schliessen()


async def test_probe_mit_entwuerfen_und_sammelfreigabe(hass, kern, hass_ws_client):
    ws = await hass_ws_client(hass)

    async def frage(typ, **k):
        await ws.send_json_auto_id({"type": f"{DOMAIN}/{typ}", **k})
        return (await ws.receive_json())["result"]

    kern.db._db.execute("UPDATE baustein SET zustand='entwurf'")
    ohne = await frage("probe", anlass_id="heimkommen")
    assert ohne["text"] == "Hallo." and ohne["teile"][1]["grund"] == "noch kein Satz freigegeben"
    mit = await frage("probe", anlass_id="heimkommen", entwuerfe=True)
    assert mit["text"].startswith(("Da bist du ja.", "Willkommen daheim."))
    # Entwürfe werden nie wirklich gesagt
    assert (await rufe(hass, "text"))["text"] == "Hallo."

    kern.db.speichern("baustein", {"id": 1, "zustand": "abgelehnt"})
    assert await frage("freigeben", anlass_id="heimkommen") == 3
    zustand = {b["id"]: (b["rolle"], b["zustand"]) for b in kern.db.bausteine()}
    assert zustand[1] == ("", "abgelehnt")
    assert ("butler", "entwurf") in zustand.values()  # Rollen bleiben, bis sie jemand eigens freigibt
    assert await frage("freigeben", anlass_id="heimkommen", rolle="butler") == 1


async def test_probe_mit_terminen(hass, kern, hass_ws_client):
    kern.db.speichern(
        "baustein", {"fach_id": "heimkommen.gruss", "text": "{termine:liste}.", "zustand": "freigegeben"}
    )
    for i in (1, 2):
        kern.db.speichern("baustein", {"id": i, "zustand": "abgelehnt"})
    ws = await hass_ws_client(hass)
    termin = {"titel": "Zahnarzt", "beginn": "2026-12-23T09:30:00", "ganztags": False}
    await ws.send_json_auto_id(
        {"type": f"{DOMAIN}/probe", "anlass_id": "heimkommen", "werte": {"termine": [termin]}}
    )
    assert (await ws.receive_json())["result"]["text"].startswith("Um halb zehn Zahnarzt.")
