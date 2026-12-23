"""Die Aktionen für Automationen: Text liefern, sprechen, fragen."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import DOMAIN
from .kern import Kern

TEXT = {
    vol.Required("anlass"): cv.string,
    vol.Optional("werte", default=dict): dict,
    vol.Optional("rolle"): cv.string,
}
SPRECHEN = TEXT | {vol.Optional("ziel"): cv.entity_id}


def kern_von(hass: HomeAssistant) -> Kern | None:
    for eintrag in hass.config_entries.async_loaded_entries(DOMAIN):
        return eintrag.runtime_data
    return None


@callback
def async_dienste_anmelden(hass: HomeAssistant) -> None:
    def kern() -> Kern:
        if (k := kern_von(hass)) is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nicht_geladen")
        return k

    async def text(ruf: ServiceCall) -> dict[str, Any]:
        return await kern().async_text(ruf.data["anlass"], ruf.data["werte"], ruf.data.get("rolle"))

    async def sprechen(ruf: ServiceCall) -> dict[str, Any]:
        d = ruf.data
        return await kern().async_sprechen(d["anlass"], d["werte"], d.get("rolle"), d.get("ziel"))

    async def fragen(ruf: ServiceCall) -> dict[str, Any]:
        d = ruf.data
        return await kern().async_fragen(d["anlass"], d["werte"], d.get("rolle"), d.get("ziel"))

    hass.services.async_register(
        DOMAIN, "fragen", fragen, schema=vol.Schema(SPRECHEN), supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "text", text, schema=vol.Schema(TEXT), supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "sprechen", sprechen, schema=vol.Schema(SPRECHEN), supports_response=SupportsResponse.OPTIONAL
    )
