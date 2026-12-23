"""Simulierte Test-Instanz für Sprachschatz. Nie mit dem echten Haus verbunden.

Legt eine frische Home-Assistant-Konfiguration außerhalb des Repos an
(Vorgabe ~/testinstanz-sprachschatz) und startet Home Assistant auf Port 8131.

    python devtools/testinstanz/start.py            # anlegen (falls nötig) und starten
    python devtools/testinstanz/start.py --neu      # Ordner leeren und neu anlegen
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
PORT = 8131
MERKER = ".sprachschatz-testinstanz"

KONFIG = f"""
homeassistant:
  name: Testhaus
  unit_system: metric
  time_zone: Europe/Vienna
  country: AT
  language: de
http:
  server_port: {PORT}
  server_host: 127.0.0.1
frontend:
logger:
  default: warning
  logs:
    custom_components.sprachschatz: info
input_boolean:
  gaeste:
    name: Gäste-Modus
  hund:
    name: Hund ist daheim
    initial: true
input_number:
  temperatur:
    name: Temperatur draußen
    min: -20
    max: 40
    initial: 3
input_select:
  raum:
    name: Raum
    options: [kueche, wohnzimmer, bad]
"""


def lege_an(ordner: Path) -> None:
    (ordner / "custom_components").mkdir(parents=True)
    (ordner / MERKER).touch()
    (ordner / "custom_components" / "sprachschatz").symlink_to(REPO / "custom_components" / "sprachschatz")
    (ordner / "configuration.yaml").write_text(KONFIG.strip() + "\n")
    speicher = ordner / ".storage"
    speicher.mkdir()

    def schreibe(name: str, daten: dict, version: int = 1, minor: int = 1) -> None:
        inhalt = {"version": version, "minor_version": minor, "key": name, "data": daten}
        (speicher / name).write_text(json.dumps(inhalt, indent=1, ensure_ascii=False))

    schreibe("onboarding", {"done": ["user", "core_config", "analytics", "integration"]}, version=4)
    eintrag = {
        "created_at": "2026-01-01T00:00:00+00:00",
        "data": {},
        "disabled_by": None,
        "discovery_keys": {},
        "domain": "sprachschatz",
        "entry_id": "testinstanzsprachschatz000001",
        "minor_version": 1,
        "modified_at": "2026-01-01T00:00:00+00:00",
        "options": {},
        "pref_disable_new_entities": False,
        "pref_disable_polling": False,
        "source": "user",
        "subentries": [],
        "title": "Sprachschatz",
        "unique_id": None,
        "version": 1,
    }
    schreibe("core.config_entries", {"entries": [eintrag]}, minor=5)
    passwort = secrets.token_urlsafe(9)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "homeassistant",
            "--script",
            "auth",
            "-c",
            str(ordner),
            "add",
            "test",
            passwort,
        ],
        check=True,
    )
    zugang = ordner / "zugang.txt"
    zugang.touch(mode=0o600)
    zugang.write_text(f"http://localhost:{PORT}\nBenutzer: test\nPasswort: {passwort}\n")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--ordner", default=str(Path.home() / "testinstanz-sprachschatz"))
    p.add_argument("--neu", action="store_true", help="Ordner leeren und neu anlegen")
    a = p.parse_args()
    ordner = Path(a.ordner).expanduser()
    if REPO in ordner.resolve().parents or ordner.resolve() == REPO:
        sys.exit("Der Ordner der Test-Instanz muss außerhalb des Repos liegen.")
    if a.neu and ordner.exists():
        if not (ordner / MERKER).exists():
            sys.exit(f"{ordner} ist keine Test-Instanz von Sprachschatz, ich lösche nichts.")
        shutil.rmtree(ordner)
    if not ordner.exists():
        lege_an(ordner)
    print(f"Test-Instanz: http://localhost:{PORT}  (Zugang in {ordner / 'zugang.txt'})", flush=True)
    subprocess.run([sys.executable, "-m", "homeassistant", "-c", str(ordner)], check=False)


if __name__ == "__main__":
    main()
