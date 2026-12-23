"""Gemeinsame Test-Hilfen. Alles simuliert, keine Hausdaten."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sprachschatz.const import DOMAIN
from custom_components.sprachschatz.kern import Kern


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def paket() -> dict[str, Any]:
    frei = {"zustand": "freigegeben"}
    return {
        "format": 1,
        "herkunft": "Test",
        "werte": [
            {"name": "temperatur", "art": "zustand", "quelle": "sensor.draussen", "umwandler": "grad"},
            {"name": "weg_dauer", "art": "mitgegeben", "umwandler": "dauer", "herkunft": "zeit"},
            {"name": "gaeste", "art": "zustand", "quelle": "input_boolean.gaeste", "herkunft": "homebrain"},
            {"name": "termine", "art": "kalender", "quelle": "calendar.a", "umwandler": "termine"},
        ],
        "anlaesse": [
            {
                "id": "heimkommen",
                "name": "Heimkommen",
                "ruhe": [{"wert": "gaeste", "vergleich": "ist", "soll": "on", "ausser_rolle": True}],
                "faecher": [
                    {
                        "id": "gruss",
                        "name": "Gruß",
                        "pflicht": True,
                        "notsatz": "Hallo.",
                        "bausteine": [
                            {"text": "Da bist du ja.", **frei},
                            {"text": "Willkommen daheim.", **frei},
                            {"text": "Guten Abend, die Herrschaften.", "rolle": "butler", **frei},
                        ],
                    },
                    {
                        "id": "bemerkung",
                        "name": "Bemerkung",
                        "bausteine": [
                            {
                                "text": "{weg_dauer} weg, und das bei {temperatur}.",
                                "bedingungen": [{"wert": "temperatur", "vergleich": "unter", "soll": 5}],
                                **frei,
                            },
                            "Nur ein Entwurf.",
                        ],
                    },
                ],
            }
        ],
    }


@pytest.fixture
async def kern(hass, tmp_path) -> Kern:
    hass.config.config_dir = str(tmp_path)
    eintrag = MockConfigEntry(domain=DOMAIN, title="Sprachschatz", data={})
    eintrag.add_to_hass(hass)
    assert await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    k = eintrag.runtime_data
    bericht = await hass.async_add_executor_job(k.db.einlesen, paket())
    assert bericht == {"neu": 5, "doppelt": 0, "fehler": []}
    yield k
    await hass.config_entries.async_unload(eintrag.entry_id)
