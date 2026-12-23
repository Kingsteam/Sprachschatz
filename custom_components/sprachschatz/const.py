"""Kennungen und Grenzen."""

DOMAIN = "sprachschatz"
NAME = "Sprachschatz"
DB_DATEI = "sprachschatz.db"

MAX_TEXT = 300
MAX_IMPORT = 5000
VERLAUF_TAGE = 90
SPERRE_TAGE = 3
WARTEN_BOX_S = 60
VORSCHAU_STUNDEN = 12
TERMINE_STUNDEN = 16

ZUSTAENDE = ("entwurf", "freigegeben", "abgelehnt")
HERKUNFT = ("haus", "homebrain", "kalender", "nachrichten", "zeit")

# Einstellungen mit Vorgaben. Hausspezifisches kommt nur über die Oberfläche hinein.
EINSTELLUNGEN = {
    "raum_quelle": "",
    "boxen": {},
    "standard_box": "",
    "tts": "",
    "stimme": "",
    "rollen": [],
}
