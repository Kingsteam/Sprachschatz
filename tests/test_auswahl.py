from collections import Counter
from datetime import datetime, timedelta
from random import Random

import pytest

from custom_components.sprachschatz.auswahl import Wert, baue, fuelle, pruefe_text, trifft_zu, zeitwerte

JETZT = datetime(2026, 12, 23, 18, 0)


def b(i, text, **k):
    return {
        "id": i,
        "text": text,
        "bedingungen": [],
        "rolle": "",
        "gewicht": 1,
        "zustand": "freigegeben",
        "zuletzt": None,
    } | k


def f(**k):
    return {
        "id": "x",
        "name": "X",
        "reihenfolge": 1,
        "pflicht": True,
        "chance": 100,
        "sperre_tage": 3,
        "notsatz": "",
        "bedingungen": [],
    } | k


def test_beispiel_aus_dem_konzept():
    """Zwei scheiden aus, die anderen kommen im Verhältnis 2 zu 1."""
    bausteine = {
        "x": [
            b(1, "A", zuletzt=(JETZT - timedelta(days=2)).isoformat()),
            b(2, "B", bedingungen=[{"wert": "wetter", "vergleich": "ist", "soll": "rainy"}]),
            b(3, "C", gewicht=2),
            b(4, "D"),
        ]
    }
    werte = {"wetter": Wert("cloudy")}
    zufall = Random(1)
    n = Counter(baue([f()], bausteine, werte, JETZT, zufall).bausteine[0] for _ in range(3000))
    assert set(n) == {3, 4}
    assert 0.63 < n[3] / 3000 < 0.70


def test_alles_kuerzlich_gesagt_nimmt_das_aelteste():
    bs = {
        "x": [
            b(1, "A", zuletzt=(JETZT - timedelta(hours=1)).isoformat()),
            b(2, "B", zuletzt=(JETZT - timedelta(hours=9)).isoformat()),
        ]
    }
    assert baue([f()], bs, {}, JETZT, Random(1)).bausteine == [2]


def test_fehlender_wert_und_notsatz():
    bs = {"x": [b(1, "Es hat {temperatur}.")]}
    werte = {"temperatur": Wert("unavailable", "grad")}
    assert baue([f(notsatz="Hallo.")], bs, werte, JETZT, Random(1)).text == "Hallo."
    a = baue([f(pflicht=False)], bs, werte, JETZT, Random(1))
    assert a.text == "" and a.grund


def test_entwuerfe_und_abgelehntes_werden_nie_gesprochen():
    bs = {"x": [b(1, "A", zustand="entwurf"), b(2, "B", zustand="abgelehnt")]}
    assert baue([f()], bs, {}, JETZT, Random(1)).text == ""


def test_rolle_spricht_nur_eigene_bausteine():
    bs = {"x": [b(1, "A"), b(2, "B", rolle="butler")]}
    assert baue([f()], bs, {}, JETZT, Random(1), "butler").text == "B"
    assert baue([f(notsatz="Hallo.")], {"x": [b(1, "A")]}, {}, JETZT, Random(1), "butler").text == ""


def test_chance():
    bs = {"x": [b(1, "A")]}
    zufall = Random(1)
    n = sum(bool(baue([f(pflicht=False, chance=50)], bs, {}, JETZT, zufall).text) for _ in range(2000))
    assert 900 < n < 1100


def test_nach_doppelpunkt_klein():
    werte = {"weg_dauer": Wert(65, "dauer", "zeit")}
    assert fuelle("Weg: {weg_dauer}", werte)[1]["text"] == "gut eine Stunde"


def test_gross_am_satzanfang():
    werte = {"weg_dauer": Wert(65, "dauer", "zeit")}
    text = "".join(s["text"] for s in fuelle("{weg_dauer} weg. {weg_dauer} sind lang, {weg_dauer}.", werte))
    assert text == "Gut eine Stunde weg. Gut eine Stunde sind lang, gut eine Stunde."


@pytest.mark.parametrize(
    ("art", "soll", "ergebnis"),
    [
        ("ueber", 3, True),
        ("unter", 3, False),
        ("zwischen", [4, 6], True),
        ("ist", 5, True),
        ("ist_nicht", [4, 5], False),
        ("vorhanden", None, True),
        ("fehlt", None, False),
    ],
)
def test_bedingungen(art, soll, ergebnis):
    assert trifft_zu({"wert": "a", "vergleich": art, "soll": soll}, {"a": Wert("5")}) is ergebnis


def test_fehlender_wert_erfuellt_nichts_ausser_fehlt():
    for art, soll in (("ist_nicht", "on"), ("unter", 5), ("vorhanden", None)):
        assert not trifft_zu({"wert": "a", "vergleich": art, "soll": soll}, {"a": Wert(None)})
    assert trifft_zu({"wert": "a", "vergleich": "fehlt"}, {})


def test_zeitbedingungen_ueber_grenzen():
    w = zeitwerte(datetime(2026, 12, 31, 23, 30))
    assert trifft_zu({"wert": "stunde", "vergleich": "zwischen", "soll": [22, 5]}, w)
    assert trifft_zu({"wert": "monatstag", "vergleich": "zwischen", "soll": ["12-27", "01-06"]}, w)
    assert trifft_zu({"wert": "wochentag", "vergleich": "ist", "soll": "Donnerstag"}, w)
    assert trifft_zu({"wert": "tageszeit", "vergleich": "ist", "soll": "Nacht"}, w)
    assert trifft_zu({"wert": "wochenende", "vergleich": "ist", "soll": "off"}, w)


def test_pruefe_text():
    u = {"temperatur": "grad", "termine": "termine"}
    assert pruefe_text("Es hat {temperatur}, {termine:anzahl}.", u) == []
    assert pruefe_text("{gibtsnicht}", u)
    assert pruefe_text("{termine}", u)
    assert pruefe_text("{Temperatur}", u)
    assert pruefe_text(" ", u)
    assert pruefe_text("x" * 301, u)
