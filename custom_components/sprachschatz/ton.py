"""Fertigen Ton tiefer machen und den Boxen anbieten. Das können die Sprachausgaben selbst nicht."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from secrets import token_urlsafe

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, TON_MERKEN, TON_S

_SPEICHER = f"{DOMAIN}_ton"


class TonView(HomeAssistantView):
    """Liefert die letzten Aufnahmen. Home Assistant unterschreibt die Adresse für die Box."""

    url = f"/api/{DOMAIN}/ton/{{name}}"
    name = f"api:{DOMAIN}:ton"

    def __init__(self, speicher: OrderedDict[str, bytes]) -> None:
        self._speicher = speicher

    async def get(self, request: web.Request, name: str) -> web.Response:
        if (daten := self._speicher.get(name)) is None:
            raise web.HTTPNotFound
        return web.Response(body=daten, content_type="audio/mpeg")


@callback
def async_ton_anmelden(hass: HomeAssistant) -> None:
    hass.data[_SPEICHER] = OrderedDict()
    hass.http.register_view(TonView(hass.data[_SPEICHER]))


async def async_tiefer(binary: str, daten: bytes, prozent: int) -> bytes:
    """Tonhöhe um `prozent` senken, die Dauer bleibt gleich."""
    f = 1 - prozent / 100
    kette = f"aresample=48000,asetrate={round(48000 * f)},aresample=48000,atempo={1 / f:.4f}"
    lauf = await asyncio.create_subprocess_exec(
        binary, "-v", "error", "-i", "pipe:0", "-af", kette, "-b:a", "128k", "-f", "mp3", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    try:
        async with asyncio.timeout(TON_S):
            ton, fehler = await lauf.communicate(daten)
    except BaseException:
        if lauf.returncode is None:
            lauf.kill()
            await lauf.wait()
        raise
    if lauf.returncode or not ton:
        raise HomeAssistantError(f"Ton ließ sich nicht umrechnen: {fehler.decode(errors='replace')[:200]}")
    return ton


async def async_tiefer_anbieten(hass: HomeAssistant, media_id: str, prozent: int) -> str:
    """Ansage erzeugen, tiefer machen, Pfad zum Abspielen liefern."""
    from homeassistant.components import ffmpeg, tts

    _, daten = await tts.async_get_media_source_audio(hass, media_id)
    ton = await async_tiefer(ffmpeg.get_ffmpeg_manager(hass).binary, daten, prozent)
    speicher: OrderedDict[str, bytes] = hass.data[_SPEICHER]
    name = f"{token_urlsafe(16)}.mp3"
    speicher[name] = ton
    while len(speicher) > TON_MERKEN:
        speicher.popitem(last=False)
    return f"/api/{DOMAIN}/ton/{name}"
