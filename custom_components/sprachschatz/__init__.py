"""Sprachschatz: das Haus spricht aus einer eigenen Bibliothek von Textbausteinen, ohne KI im Alltag."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DB_DATEI, DOMAIN
from .db import Datenbank, Ungueltig
from .dienste import async_dienste_anmelden
from .kern import Kern
from .panel import async_panel_anmelden, panel_abmelden
from .ton import async_ton_anmelden
from .websocket import async_websocket_anmelden

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type SprachschatzEntry = ConfigEntry[Kern]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_dienste_anmelden(hass)
    async_websocket_anmelden(hass)
    async_ton_anmelden(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SprachschatzEntry) -> bool:
    try:
        db = await hass.async_add_executor_job(Datenbank, hass.config.path(DB_DATEI))
    except Ungueltig as err:
        raise ConfigEntryError(str(err)) from err
    entry.runtime_data = Kern(hass, db)
    await async_panel_anmelden(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SprachschatzEntry) -> bool:
    await hass.async_add_executor_job(entry.runtime_data.db.schliessen)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: SprachschatzEntry) -> None:
    """Die Datenbank bleibt absichtlich liegen: Darin steckt die Arbeit an den Bausteinen."""
    panel_abmelden(hass)
