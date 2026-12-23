from datetime import datetime

import pytest

from custom_components.sprachschatz.sprache import NichtSprechbar, sprich, zahlwort


@pytest.mark.parametrize(
    ("n", "wort"),
    [
        (0, "null"),
        (1, "eins"),
        (16, "sechzehn"),
        (21, "einundzwanzig"),
        (30, "dreißig"),
        (101, "einhunderteins"),
        (732, "siebenhundertzweiunddreißig"),
    ],
)
def test_zahlwort(n, wort):
    assert zahlwort(n) == wort


@pytest.mark.parametrize(
    ("minuten", "wen", "seit"),
    [
        (1, "eine Minute", "einer Minute"),
        (5, "fünf Minuten", "fünf Minuten"),
        (15, "eine Viertelstunde", "einer Viertelstunde"),
        (24, "eine knappe halbe Stunde", "einer knappen halben Stunde"),
        (30, "eine halbe Stunde", "einer halben Stunde"),
        (45, "eine Dreiviertelstunde", "einer Dreiviertelstunde"),
        (55, "fast eine Stunde", "fast einer Stunde"),
        (60, "eine Stunde", "einer Stunde"),
        (65, "gut eine Stunde", "gut einer Stunde"),
        (90, "eineinhalb Stunden", "eineinhalb Stunden"),
        (100, "knapp zwei Stunden", "knapp zwei Stunden"),
        (150, "zweieinhalb Stunden", "zweieinhalb Stunden"),
        (550, "gut neun Stunden", "gut neun Stunden"),
        (1440, "einen ganzen Tag", "einem ganzen Tag"),
        (4320, "drei Tage", "drei Tagen"),
    ],
)
def test_dauer(minuten, wen, seit):
    assert sprich("dauer", minuten) == wen
    assert sprich("dauer", minuten, "seit") == seit


@pytest.mark.parametrize(
    ("zeit", "wort"),
    [
        ("09:30", "halb zehn"),
        ("07:12", "sieben Uhr zwölf"),
        ("15:15", "Viertel nach drei"),
        ("17:45", "drei viertel sechs"),
        ("12:00", "zwölf"),
        ("00:00", "Mitternacht"),
        ("19:50", "zehn vor acht"),
        ("08:25", "fünf vor halb neun"),
        ("01:03", "ein Uhr drei"),
        ("12:30", "halb eins"),
    ],
)
def test_uhrzeit(zeit, wort):
    assert sprich("uhrzeit", f"2026-12-23T{zeit}:00") == wort


@pytest.mark.parametrize(
    ("grad", "wort", "gefuehl"),
    [
        (-1.3, "ein Grad unter null", "kalt"),
        (0, "null Grad", "kalt"),
        (1, "ein Grad", "kalt"),
        (9.6, "zehn Grad", "frisch"),
        (31, "einunddreißig Grad", "heiß"),
        (-0.4, "null Grad", "kalt"),
    ],
)
def test_grad(grad, wort, gefuehl):
    assert sprich("grad", grad) == wort
    assert sprich("grad", grad, "gefuehl") == gefuehl


def test_grad_im_wemfall():
    assert sprich("grad", -1, "bei") == "einem Grad unter null"
    assert sprich("grad", 3, "bei") == "drei Grad"


def test_datum_und_ab_wann():
    z = datetime(2026, 12, 23, 15)
    assert sprich("datum", z) == "dreiundzwanzigste Dezember"
    assert sprich("datum", datetime(2026, 1, 7), "wem") == "siebten Jänner"
    assert sprich("ab_wann", z) == "ab drei am Nachmittag"
    assert sprich("ab_wann", datetime(2026, 12, 23, 12)) == "ab Mittag"
    assert sprich("ab_wann", datetime(2026, 12, 23, 6, 30)) == "ab halb sieben in der Früh"


def test_termine():
    t = [
        {"titel": "Zahnarzt", "beginn": "2026-12-23T09:30:00", "ganztags": False},
        {"titel": "Feiertag", "beginn": "2026-12-23", "ganztags": True},
    ]
    assert sprich("termine", t, "anzahl") == "zwei Termine"
    assert sprich("termine", t[:1], "anzahl") == "ein Termin"
    assert sprich("termine", t, "erster") == "halb zehn"
    assert sprich("termine", t, "liste") == "um halb zehn Zahnarzt und Feiertag"
    with pytest.raises(NichtSprechbar):
        sprich("termine", t[1:], "erster")


@pytest.mark.parametrize("wert", [None, "", "unknown", "unavailable", "abc"])
def test_fehlende_werte_werden_nie_gesprochen(wert):
    with pytest.raises(NichtSprechbar):
        sprich("grad", wert)


def test_beispiele_fuer_jede_form():
    from custom_components.sprachschatz.sprache import UMWANDLER, beispiel

    for name, (_, formen) in UMWANDLER.items():
        for form in formen:
            assert beispiel(name, form)
