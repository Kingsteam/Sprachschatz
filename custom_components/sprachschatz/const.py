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
FRAGE_S = 90  # Frage sprechen und Antwort abwarten, danach gilt es als Stille
FEED_WARTEN_S = 6
FEED_FRISCH_MIN = 30
FEED_ALT_STUNDEN = 12  # so lange darf ein alter Stand einspringen
FEED_MAX_BYTES = 2_000_000
MELDUNG_STUNDEN = 36
MELDUNG_SPERRE_TAGE = 7

# Schlechte Nachrichten haben beim Frühstück Pause. In den Einstellungen änderbar.
SPERRWOERTER = [
    "krieg", "angriff", "anschlag", "terror", "rakete", "drohne", "bombe", "explosion", "sprengung", "waffe",
    "mord", "getötet", "tötung", "tödlich", "todes", "tote", "toter", "toten", "tot", "leiche", "gestorben",
    "verstorben", "trauer", "begräbnis", "opfer", "verletzt", "messer", "schüsse", "schuss", "überfall", "raub",
    "einbruch", "gewalt", "missbrauch", "vergewaltig", "misshand", "belästig", "suizid", "festnahme",
    "festgenommen", "verhaftet", "prozess", "urteil", "haft", "unfall", "unglück", "absturz", "großbrand",
    "feuer", "brand", "evakuier", "katastroph", "erdbeben", "hochwasser", "unwetter", "lawine", "vermisst",
    "krebs", "seuche", "epidemie", "infektion", "betrug", "insolvenz", "pleite", "kündigung", "skandal", "illegal",
]  # fmt: skip

ZUSTAENDE = ("entwurf", "freigegeben", "abgelehnt")
# Was die Tagesvorhersage liefert: Tag (0 heute, 1 morgen) und Feld bei Home Assistant
VORHERSAGE = {
    "hoch": (0, "temperature"),
    "tief": (0, "templow"),
    "zustand": (0, "condition"),
    "wind": (0, "wind_speed"),
    "regenmenge": (0, "precipitation"),
    "morgen_hoch": (1, "temperature"),
    "morgen_tief": (1, "templow"),
    "morgen_zustand": (1, "condition"),
}
HERKUNFT = ("haus", "homebrain", "kalender", "nachrichten", "zeit")

# Einstellungen mit Vorgaben. Hausspezifisches kommt nur über die Oberfläche hinein.
EINSTELLUNGEN = {
    "raum_quelle": "",
    "boxen": {},
    "standard_box": "",
    "tts": "",
    "stimme": "",
    "rollen": [],
    "sperrwoerter": SPERRWOERTER,
}

TON_S = 20  # so lange darf das Umrechnen dauern
TON_MERKEN = 20  # so viele Aufnahmen bleiben abrufbar
TIEFER_MAX = 20  # Prozent, darüber klingt es unnatürlich
