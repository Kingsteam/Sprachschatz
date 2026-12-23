"""Umwandler: aus Rohwerten wird gesprochenes Deutsch. Rein, ohne Home Assistant."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

EINER = [
    "null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun",
    "zehn", "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn",
]  # fmt: skip
ZEHNER = ["", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]
WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = [
    "Jänner", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]  # fmt: skip
WETTER = {
    "clear-night": "klar",
    "cloudy": "bewölkt",
    "exceptional": "ungewöhnlich",
    "fog": "neblig",
    "hail": "hagelig",
    "lightning": "gewittrig",
    "lightning-rainy": "gewittrig und nass",
    "partlycloudy": "leicht bewölkt",
    "pouring": "sehr nass",
    "rainy": "regnerisch",
    "snowy": "verschneit",
    "snowy-rainy": "nass und matschig",
    "sunny": "sonnig",
    "windy": "windig",
    "windy-variant": "windig und bewölkt",
}


class NichtSprechbar(ValueError):
    """Der Wert fehlt oder passt nicht zum Umwandler."""


def zahlwort(n: int, vor_nomen: str = "") -> str:
    """0 bis 999 als Wort. `vor_nomen`: 'ein' oder 'eine' für die Eins vor einem Hauptwort."""
    if n < 0 or n > 999:
        return str(n)
    if n == 1 and vor_nomen:
        return vor_nomen
    if n < 20:
        return EINER[n]
    if n < 100:
        e = n % 10
        return ZEHNER[n // 10] if e == 0 else f"{'ein' if e == 1 else EINER[e]}und{ZEHNER[n // 10]}"
    h, rest = divmod(n, 100)
    return f"{'ein' if h == 1 else EINER[h]}hundert{zahlwort(rest) if rest else ''}"


def ordnung(n: int) -> str:
    """Tag im Monat, Grundform auf -te: der erste, dritte, einundzwanzigste."""
    besonders = {1: "erste", 3: "dritte", 7: "siebte", 8: "achte"}
    if n in besonders:
        return besonders[n]
    return zahlwort(n) + ("te" if n < 20 else "ste")


def liste(teile: list[str]) -> str:
    if not teile:
        raise NichtSprechbar("leere Liste")
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


def zahl(wert: Any) -> float:
    try:
        return float(wert)
    except (TypeError, ValueError) as err:
        raise NichtSprechbar(f"keine Zahl: {wert!r}") from err


def u_text(wert: Any, form: str) -> str:
    if isinstance(wert, list):
        return liste([str(w) for w in wert])
    text = str(wert).strip()
    if not text:
        raise NichtSprechbar("leer")
    return text


def u_zahl(wert: Any, form: str) -> str:
    n = round(zahl(wert))
    return ("minus " if n < 0 else "") + zahlwort(abs(n), form)


def u_grad(wert: Any, form: str) -> str:
    """Mit `bei` im Wem-Fall („bei einem Grad“), mit `gefuehl` als Eindruck („frisch“)."""
    n = round(zahl(wert))
    if form == "gefuehl":
        for grenze, wort in ((-5, "eisig"), (3, "kalt"), (10, "frisch"), (17, "mild"), (24, "angenehm warm")):
            if n <= grenze:
                return wort
        return "warm" if n <= 28 else "heiß"
    wort = zahlwort(abs(n), "einem" if form == "bei" else "ein")
    return f"{wort} Grad unter null" if n < 0 else f"{wort} Grad"


def u_dauer(wert: Any, form: str) -> str:
    """Minuten. Ohne Form im Wen-Fall („gut eine Stunde“), mit `seit` im Wem-Fall („gut einer Stunde“)."""
    m = round(zahl(wert))
    if m < 0:
        raise NichtSprechbar("negative Dauer")
    wem = form == "seit"
    eine = "einer" if wem else "eine"
    n = "n" if wem else ""
    if m < 3:
        return f"{eine if m == 1 else zahlwort(max(m, 2))} Minute{'n' if m != 1 else ''}" if m else "Sekunden"
    if m < 13:
        return f"{zahlwort(m)} Minuten"
    if m < 21:
        return f"{'einer' if wem else 'eine'} Viertelstunde"
    if m < 38:
        return f"{eine} halbe{n} Stunde" if m >= 28 else f"{eine} knappe{n} halbe{n} Stunde"
    if m < 52:
        return f"{eine} Dreiviertelstunde"
    if m >= 48 * 60:
        return f"{zahlwort(round(m / 1440))} Tage{n}"
    if 22 * 60 <= m < 27 * 60:
        return f"{'einem' if wem else 'einen'} ganzen Tag"
    std, rest = divmod(m, 60)
    if rest >= 50:
        std, vor = std + 1, "fast "
    elif 23 <= rest < 38:
        return "eineinhalb Stunden" if std == 1 else f"{zahlwort(std)}einhalb Stunden"
    elif rest >= 38:
        std, vor = std + 1, "knapp "
    else:
        vor = "gut " if rest >= 4 else ""
    return vor + (f"{eine} Stunde" if std == 1 else f"{zahlwort(std)} Stunden")


def als_zeit(wert: Any) -> datetime:
    if isinstance(wert, datetime):
        return wert
    try:
        return datetime.fromisoformat(str(wert))
    except ValueError as err:
        raise NichtSprechbar(f"keine Uhrzeit: {wert!r}") from err


def u_uhrzeit(wert: Any, form: str) -> str:
    """Umgangssprachlich: halb zehn, Viertel nach drei, zehn vor acht."""
    z = als_zeit(wert)
    h, m = z.hour, z.minute

    def stunde(x: int) -> str:
        x %= 24
        if x == 0:
            return "Mitternacht"
        return zahlwort(x if x <= 12 else x - 12)

    if m == 0:
        if h in (0, 12):
            return "Mitternacht" if h == 0 else "zwölf"
        return stunde(h)
    if h in (0, 23) or m % 5:
        return f"{zahlwort(h, 'ein')} Uhr {zahlwort(m)}"
    if m in (15, 45):
        return f"Viertel nach {stunde(h)}" if m == 15 else f"drei viertel {stunde(h + 1)}"
    if m == 30:
        return f"halb {stunde(h + 1)}"
    if m in (5, 10, 20):
        return f"{zahlwort(m)} nach {stunde(h)}"
    if m in (40, 50, 55):
        return f"{zahlwort(60 - m)} vor {stunde(h + 1)}"
    return f"fünf {'vor' if m == 25 else 'nach'} halb {stunde(h + 1)}"


def tageszeit(z: datetime) -> str:
    for bis, wort in ((5, "Nacht"), (10, "Morgen"), (12, "Vormittag"), (14, "Mittag"), (18, "Nachmittag")):
        if z.hour < bis:
            return wort
    return "Abend" if z.hour < 22 else "Nacht"


def u_ab_wann(wert: Any, form: str) -> str:
    """„ab drei am Nachmittag“, für Regen und Ähnliches."""
    z = als_zeit(wert)
    wann = {
        "Nacht": "in der Nacht",
        "Morgen": "in der Früh",
        "Vormittag": "am Vormittag",
        "Mittag": "zu Mittag",
        "Nachmittag": "am Nachmittag",
        "Abend": "am Abend",
    }[tageszeit(z)]
    if z.hour in (0, 12):
        return f"ab {'Mitternacht' if z.hour == 0 else 'Mittag'}"
    return f"ab {u_uhrzeit(z, '')} {wann}"


def u_datum(wert: Any, form: str) -> str:
    z = als_zeit(wert)
    return f"{ordnung(z.day)}{'n' if form == 'wem' else ''} {MONATE[z.month - 1]}"


def u_wochentag(wert: Any, form: str) -> str:
    return WOCHENTAGE[als_zeit(wert).weekday()]


def u_tageszeit(wert: Any, form: str) -> str:
    return tageszeit(als_zeit(wert))


def u_wetter(wert: Any, form: str) -> str:
    if str(wert) not in WETTER:
        raise NichtSprechbar(f"unbekanntes Wetter: {wert!r}")
    return WETTER[str(wert)]


def u_termine(wert: Any, form: str) -> str:
    """Liste von {titel, beginn, ganztags}. Formen: anzahl, erster, titel, liste."""
    if not isinstance(wert, list) or not wert:
        raise NichtSprechbar("keine Termine")
    n = len(wert)
    mit_zeit = [t for t in wert if not t.get("ganztags")]
    if form == "titel":
        return liste([str(t["titel"]) for t in wert[:4]])
    if form == "erster":
        if not mit_zeit:
            raise NichtSprechbar("nur ganztägige Termine")
        return u_uhrzeit(mit_zeit[0]["beginn"], "")
    anzahl = "ein Termin" if n == 1 else f"{zahlwort(n)} Termine"
    if form == "anzahl":
        return anzahl
    if form == "liste":
        return liste(
            [
                str(t["titel"]) if t.get("ganztags") else f"um {u_uhrzeit(t['beginn'], '')} {t['titel']}"
                for t in wert[:4]
            ]
        )
    raise NichtSprechbar(f"Form {form!r} gibt es bei Terminen nicht")


def u_meldungen(wert: Any, form: str) -> str:
    """Schlagzeilen: `eine` die erste, `zwei` die ersten beiden."""
    if not isinstance(wert, list) or len(wert) < (2 if form == "zwei" else 1):
        raise NichtSprechbar("zu wenige Meldungen")
    return f"{wert[0]}. Und: {wert[1]}" if form == "zwei" else str(wert[0])


UMWANDLER: dict[str, tuple[Callable[[Any, str], str], tuple[str, ...]]] = {
    "text": (u_text, ("",)),
    "zahl": (u_zahl, ("", "ein", "eine")),
    "grad": (u_grad, ("", "bei", "gefuehl")),
    "dauer": (u_dauer, ("", "seit")),
    "uhrzeit": (u_uhrzeit, ("",)),
    "ab_wann": (u_ab_wann, ("",)),
    "datum": (u_datum, ("", "wem")),
    "wochentag": (u_wochentag, ("",)),
    "tageszeit": (u_tageszeit, ("",)),
    "wetter": (u_wetter, ("",)),
    "termine": (u_termine, ("anzahl", "erster", "titel", "liste")),
    "meldungen": (u_meldungen, ("eine", "zwei")),
}


# Damit ein Satz auch dann gezeigt werden kann, wenn der Wert gerade fehlt
BEISPIELE: dict[str, Any] = {
    "zahl": 3,
    "grad": 4,
    "dauer": 90,
    "uhrzeit": "2026-01-07T09:30:00",
    "ab_wann": "2026-01-07T15:00:00",
    "datum": "2026-01-07T09:30:00",
    "wochentag": "2026-01-07T09:30:00",
    "tageszeit": "2026-01-07T09:30:00",
    "wetter": "rainy",
    "termine": [
        {"titel": "Zahnarzt", "beginn": "2026-01-07T09:30:00", "ganztags": False},
        {"titel": "Einkaufen", "beginn": "2026-01-07T17:00:00", "ganztags": False},
    ],
    "meldungen": ["Tiergarten zeigt Nachwuchs", "Neue Ausstellung eröffnet"],
}


def beispiel(umwandler: str, form: str = "") -> str:
    """Wie der Platzhalter klingen könnte."""
    return sprich(umwandler, BEISPIELE[umwandler], form) if umwandler in BEISPIELE else "Beispiel"


def sprich(umwandler: str, wert: Any, form: str = "") -> str:
    """Rohwert sprechbar machen. Wirft NichtSprechbar, wenn das nicht geht."""
    if wert is None or wert in ("unknown", "unavailable", ""):
        raise NichtSprechbar("nicht verfügbar")
    if umwandler not in UMWANDLER:
        raise NichtSprechbar(f"Umwandler {umwandler!r} gibt es nicht")
    funktion, _ = UMWANDLER[umwandler]
    return funktion(wert, form)
