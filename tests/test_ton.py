"""Stimme tiefer machen: Umrechnen, Anbieten, Anhören."""

import io
import itertools
import math
import shutil
import struct
import wave

from homeassistant.components import tts
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.sprachschatz import ton
from custom_components.sprachschatz.const import DOMAIN
from custom_components.sprachschatz.db import Ungueltig

BOX = "assist_satellite.a"
TIEF = {"id": "butler", "name": "Butler", "tts": "tts.b", "stimme": "J", "tempo": 1.15, "tiefer": 7}


def sinus(hz: float, rate: int = 24000) -> bytes:
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(
            b"".join(
                struct.pack("<h", int(12000 * math.sin(2 * math.pi * hz * i / rate))) for i in range(rate)
            )
        )
    return puffer.getvalue()


@pytest.fixture
def aufnahme(monkeypatch):
    """Sprachausgabe und Umrechnen ersetzt; `gerufen` sammelt die Optionen."""
    gerufen = []

    def kennung(hass, text, **k):
        gerufen.append(k["options"])
        return "media-source://tts/x"

    async def tiefer(binary, daten, prozent):
        return daten + str(prozent).encode()

    async def holen(hass, media_id):
        return "mp3", b"ton"

    monkeypatch.setattr(tts, "generate_media_source_id", kennung)
    monkeypatch.setattr(tts, "async_get_media_source_audio", holen)
    monkeypatch.setattr(
        "homeassistant.components.ffmpeg.get_ffmpeg_manager", lambda hass: type("F", (), {"binary": "x"})
    )
    monkeypatch.setattr(ton, "async_tiefer", tiefer)
    return gerufen


async def rufe(hass, ziel):
    return await hass.services.async_call(
        DOMAIN,
        "sprechen",
        {"anlass": "heimkommen", "rolle": "butler", "ziel": ziel},
        blocking=True,
        return_response=True,
    )


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg fehlt")
@pytest.mark.enable_socket
async def test_umrechnen_wirklich(hass):
    import asyncio

    tief = await ton.async_tiefer("ffmpeg", sinus(200), 10)
    p = await asyncio.create_subprocess_exec(
        "ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", "24000", "-f", "s16le", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
    )  # fmt: skip
    roh, _ = await p.communicate(tief)
    werte = struct.unpack(f"<{len(roh) // 2}h", roh)
    assert 0.9 < len(werte) / 24000 < 1.15  # gleich lang
    mitte = werte[6000:18000]
    nulldurchgaenge = sum(1 for a, b in itertools.pairwise(mitte) if a < 0 <= b)
    assert nulldurchgaenge * 2 == pytest.approx(180, abs=6)
    with pytest.raises(HomeAssistantError):
        await ton.async_tiefer("ffmpeg", b"kein Ton", 10)


async def test_box_bekommt_tiefen_ton(hass, kern, aufnahme, hass_client, hass_client_no_auth):
    box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set(BOX, "idle")
    kern.db.einstellen({"rollen": [TIEF]})
    assert (await rufe(hass, BOX))["gesprochen"]
    pfad = box[0].data["media_id"]
    assert aufnahme == [{"voice": "J", "playback_speed": 1.15}]
    antwort = await (await hass_client()).get(pfad)
    assert await antwort.read() == b"ton7" and antwort.content_type == "audio/mpeg"
    assert (await (await hass_client_no_auth()).get(pfad)).status == 401
    assert (await (await hass_client()).get(f"/api/{DOMAIN}/ton/fremd.mp3")).status == 404


async def test_lautsprecher_bekommt_tiefen_ton(hass, kern, aufnahme):
    spieler = async_mock_service(hass, "media_player", "play_media")
    kern.db.einstellen({"rollen": [TIEF]})
    assert (await rufe(hass, "media_player.a"))["gesprochen"]
    assert spieler[0].data["media_content_id"].startswith(f"/api/{DOMAIN}/ton/")


async def test_fehler_beim_umrechnen_spricht_trotzdem(hass, kern, aufnahme, monkeypatch):
    async def kaputt(*_):
        raise HomeAssistantError("kaputt")

    monkeypatch.setattr(ton, "async_tiefer", kaputt)
    box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set(BOX, "idle")
    kern.db.einstellen({"rollen": [TIEF]})
    assert (await rufe(hass, BOX))["gesprochen"]
    assert box[0].data["media_id"] == "media-source://tts/x"


async def test_nur_die_letzten_aufnahmen(hass, kern, aufnahme):
    pfade = [await ton.async_tiefer_anbieten(hass, "m", 5) for _ in range(ton.TON_MERKEN + 3)]
    speicher = hass.data[ton._SPEICHER]
    assert len(speicher) == ton.TON_MERKEN and pfade[-1].rsplit("/", 1)[1] in speicher


async def test_anhoeren_im_browser(hass, kern, aufnahme, hass_ws_client, hass_client_no_auth):
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {
            "type": f"{DOMAIN}/hoeren",
            "text": "Hallo",
            "tts": "tts.b",
            "stimme": "J",
            "tempo": 1.15,
            "tiefer": 7,
        }
    )
    pfad = (await ws.receive_json())["result"]
    assert "authSig=" in pfad and aufnahme == [{"voice": "J", "playback_speed": 1.15}]
    assert await (await (await hass_client_no_auth()).get(pfad)).read() == b"ton7"


async def test_grenzen(hass, kern):
    for falsch in ({"tempo": 3}, {"tempo": "schnell"}, {"tiefer": 50}, {"tiefer": -1}, {"tiefer": True}):
        with pytest.raises(Ungueltig, match="Tempo"):
            kern.db.einstellen({"rollen": [TIEF | falsch]})


async def test_probe_auf_gewaehlter_box(hass, kern, aufnahme, hass_ws_client):
    box = async_mock_service(hass, "assist_satellite", "announce")
    ws = await hass_ws_client(hass)

    async def hoeren(ziel):
        await ws.send_json_auto_id(
            {"type": f"{DOMAIN}/hoeren", "text": "Hallo", "tts": "tts.b", "tiefer": 7, "ziel": ziel}
        )
        return await ws.receive_json()

    assert "erreichbar" in (await hoeren(BOX))["error"]["message"]
    assert "nur auf einer Box" in (await hoeren("media_player.a"))["error"]["message"]
    hass.states.async_set(BOX, "idle")
    assert (await hoeren(BOX))["success"]
    assert len(box) == 1 and box[0].data["entity_id"] == BOX
    assert box[0].data["media_id"].startswith(f"/api/{DOMAIN}/ton/")
    assert not kern.db.verlauf()


async def test_ausprobieren_trotz_pause(hass, kern, hass_ws_client):
    box = async_mock_service(hass, "assist_satellite", "announce")
    hass.states.async_set(BOX, "idle")
    kern.db.speichern("anlass", {"id": "heimkommen", "pause_min": 60})
    ws = await hass_ws_client(hass)
    for _ in range(2):
        await ws.send_json_auto_id({"type": f"{DOMAIN}/ausprobieren", "anlass_id": "heimkommen", "ziel": BOX})
        assert (await ws.receive_json())["result"]["gesprochen"]
    assert len(box) == 2
    # im Alltag gilt die Pause weiter
    r = await hass.services.async_call(
        DOMAIN, "sprechen", {"anlass": "heimkommen", "ziel": BOX}, blocking=True, return_response=True
    )
    assert not r["gesprochen"] and len(box) == 2
    hass.states.async_set("input_boolean.gaeste", "on")
    await ws.send_json_auto_id({"type": f"{DOMAIN}/ausprobieren", "anlass_id": "heimkommen", "ziel": BOX})
    assert (await ws.receive_json())["result"]["grund"] == "Ruhe: gaeste"
