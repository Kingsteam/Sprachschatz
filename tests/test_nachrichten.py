"""Schlagzeilen, Übersetzungen, Privates und Rückfragen."""

import asyncio
from datetime import UTC, datetime, timedelta
import sqlite3

from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.sprachschatz.const import DOMAIN, SPERRWOERTER
from custom_components.sprachschatz.db import Datenbank, Ungueltig
from custom_components.sprachschatz.nachrichten import gesperrt, lies_feed, sprechbar

BOX = "assist_satellite.a"
FREI = {"zustand": "freigegeben"}
FEED = "https://nachrichten.example/rss"


def rss(*meldungen):
    zeilen = "".join(
        f"<item><title><![CDATA[{t}]]></title><pubDate>{z:%a, %d %b %Y %H:%M:%S} +0000</pubDate></item>"
        for t, z in meldungen
    )
    return (
        f'<?xml version="1.0"?><rss version="2.0"><channel><title>X</title>{zeilen}</channel></rss>'.encode()
    )


async def rufe(hass, dienst, anlass, **daten):
    return await hass.services.async_call(
        DOMAIN, dienst, {"anlass": anlass, **daten}, blocking=True, return_response=True
    )


# --- Feeds -------------------------------------------------------------------
def test_feedarten():
    z = datetime(2026, 1, 7, 6, tzinfo=UTC)
    assert lies_feed(rss(("Nachwuchs &amp; mehr", z))) == [
        {"titel": "Nachwuchs & mehr", "text": "", "zeit": z}
    ]
    rdf = b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/"
      xmlns:dc="http://purl.org/dc/elements/1.1/"><item><title>A</title><dc:date>2026-01-07T07:00:00+01:00</dc:date></item></rdf:RDF>"""
    assert lies_feed(rdf)[0]["zeit"] == z
    atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><title>F</title><entry><title>B</title>
      <summary>&lt;p&gt;Kurz&lt;/p&gt;</summary><updated>2026-01-07T06:00:00Z</updated></entry></feed>"""
    assert lies_feed(atom) == [{"titel": "B", "text": "Kurz", "zeit": z}]
    for kaputt in (b"kein xml", b'<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>'):
        with pytest.raises(ValueError):
            lies_feed(kaputt)


def test_sperrwoerter():
    assert gesperrt("Schwerer Verkehrsunfall am Abend", SPERRWOERTER)
    assert gesperrt("Zwei Tote bei Lawine", SPERRWOERTER)
    assert not gesperrt("Total schöne Ausstellung eröffnet", SPERRWOERTER)
    assert not gesperrt("Alles", ["", " "])
    assert sprechbar("Neu im Tiergarten: ein Elefant!") == "Neu im Tiergarten: ein Elefant"


async def test_meldungen(hass, kern, aioclient_mock):
    jetzt = dt_util.utcnow()
    aioclient_mock.get(
        FEED,
        content=rss(
            ("Ältere Meldung.", jetzt - timedelta(hours=5)),
            ("Tiergarten zeigt Nachwuchs", jetzt - timedelta(hours=1)),
            ("Unfall auf der Autobahn", jetzt),
            ("Von voriger Woche", jetzt - timedelta(days=6)),
        ),
    )
    wert = {"name": "wien", "art": "nachrichten", "quelle": FEED, "umwandler": "meldungen"}
    kern.db.speichern("wert", wert)

    async def hole():
        return (await kern.async_werte({"wien"}))["wien"].roh

    assert await hole() == ["Tiergarten zeigt Nachwuchs", "Ältere Meldung"]
    # was schon gesagt wurde, kommt nicht noch einmal
    kern.db.merken(dt_util.now(), "heimkommen", "", "Aus Wien: Tiergarten zeigt Nachwuchs.", [])
    assert await hole() == ["Ältere Meldung"]
    assert aioclient_mock.call_count == 1  # Zwischenspeicher
    # Internet weg: der letzte Stand springt ein, aber nicht ewig
    aioclient_mock.clear_requests()
    aioclient_mock.get(FEED, exc=TimeoutError())
    zeit, meldungen = kern._feeds[FEED]
    kern._feeds[FEED] = (zeit - timedelta(hours=2), meldungen)
    assert await hole() == ["Ältere Meldung"]
    kern._feeds[FEED] = (zeit - timedelta(hours=13), meldungen)
    assert await hole() == []
    with pytest.raises(Ungueltig, match="https"):
        kern.db.speichern("wert", wert | {"name": "x", "quelle": "file:///etc/passwd"})
    with pytest.raises(Ungueltig, match="meldungen"):
        kern.db.speichern("wert", wert | {"name": "x", "umwandler": "text"})


# --- Privates und Übersetzung ---------------------------------------------------
def gast(**kopf):
    fach = {"id": "gruss", "name": "Gruß", "pflicht": True, "notsatz": "Bok.", "notiz": "Hallo.",
            "bausteine": [{"text": "Dobar dan!", "notiz": "Guten Tag!", **FREI}]}  # fmt: skip
    return {"id": "gast", "name": "Gast", "sprache": "hr-HR", "fuer_andere": True, "faecher": [fach], **kopf}


async def test_uebersetzung_ueberall(hass, kern):
    assert kern.db.einlesen({"format": 1, "anlaesse": [gast()]})["fehler"] == []
    ansage, _, _ = await kern.async_baue("gast", probe=True)
    assert (ansage.text, ansage.teile[0].notiz) == ("Dobar dan!", "Guten Tag!")
    await rufe(hass, "text", "gast")
    assert kern.db.verlauf()[0]["notiz"] == "Guten Tag!"
    with pytest.raises(Ungueltig, match="Übersetzung"):
        kern.db.speichern("baustein", {"fach_id": "gast.gruss", "text": "Hvala!"})
    kern.db.bewerten(kern.db.bausteine("gast.gruss")[0]["id"], "nie")
    ansage, _, _ = await kern.async_baue("gast", probe=True)
    assert (ansage.text, ansage.teile[0].notiz) == ("Bok.", "Hallo.")


async def test_andere_hoeren_nichts_privates(hass, kern):
    assert {w["name"] for w in kern.db.werte() if w["privat"]} == {"termine"}  # Kalender von selbst
    kern.db.speichern("anlass", {"id": "heimkommen", "fuer_andere": True})
    for d in (
        {"text": "Heute: {termine:liste}."},
        {"text": "Viel los heute.", "bedingungen": [{"wert": "termine", "vergleich": "vorhanden"}]},
    ):
        with pytest.raises(Ungueltig, match="privat"):
            kern.db.speichern("baustein", {"fach_id": "heimkommen.gruss", **d})
    with pytest.raises(Ungueltig, match="privat"):
        kern.db.speichern(
            "fach", {"id": "heimkommen.gruss", "bedingungen": [{"wert": "termine", "vergleich": "vorhanden"}]}
        )
    # auch was vorher schon da war oder die Automation mitgibt, wird nie gesagt
    kern.db.speichern("wert", {"name": "weg_dauer", "privat": True})
    hass.states.async_set("sensor.draussen", "2")
    r = await rufe(hass, "text", "heimkommen", werte={"weg_dauer": 65})
    assert r["text"] in ("Da bist du ja.", "Willkommen daheim.")


async def test_rolle_vor_gaesten_sagt_nichts_privates(hass, kern):
    kern.db.speichern(
        "baustein",
        {"fach_id": "heimkommen.bemerkung", "text": "Es ruft: {termine:titel}.", "rolle": "butler", **FREI},
    )
    termin = {"termine": [{"titel": "Arzt", "beginn": "2026-01-07", "ganztags": True}]}
    for fuer_andere in (False, True):
        kern.db.einstellen({"rollen": [{"id": "butler", "name": "Butler", "fuer_andere": fuer_andere}]})
        r = await rufe(hass, "text", "heimkommen", werte=termin, rolle="butler")
        assert ("Arzt" in r["text"]) is not fuer_andere


def test_kalender_werden_beim_umstieg_privat(tmp_path):
    alt = sqlite3.connect(tmp_path / "alt.db")
    alt.executescript(
        "CREATE TABLE wert (name TEXT PRIMARY KEY, titel TEXT NOT NULL DEFAULT '', art TEXT NOT NULL,"
        " quelle TEXT NOT NULL DEFAULT '', attribut TEXT NOT NULL DEFAULT '', umwandler TEXT NOT NULL DEFAULT 'text',"
        " herkunft TEXT NOT NULL DEFAULT 'haus');"
        "INSERT INTO wert (name, art, quelle) VALUES ('t', 'kalender', 'calendar.a'), ('w', 'zustand', 'sensor.a'); PRAGMA user_version = 2;"
    )
    alt.close()
    db = Datenbank(tmp_path / "alt.db")
    assert {w["name"]: w["privat"] for w in db.werte()} == {"t": True, "w": False}
    db.speichern("wert", {"name": "t", "privat": False})
    db.schliessen()
    db = Datenbank(tmp_path / "alt.db")  # die eigene Wahl bleibt
    assert not db.werte()[0]["privat"]
    db.schliessen()


# --- Fragen ------------------------------------------------------------------
@pytest.fixture
def frage(hass, kern):
    hass.states.async_set(BOX, "idle")
    fach = {"id": "frage", "name": "Frage", "bausteine": [{"text": "Soll ich einschalten?", **FREI}]}
    antworten = [{"id": "ja", "saetze": ["ja", "ja bitte"]}, {"id": "nein", "saetze": ["nein"]}]
    kopf = {"id": "kaffee", "name": "Kaffee", "antworten": antworten, "nachfrage": "Ja oder nein?"}
    assert kern.db.einlesen({"format": 1, "anlaesse": [kopf | {"faecher": [fach]}]})["fehler"] == []
    kern.db.einstellen({"standard_box": BOX})
    gestellt = []

    def antwortet(*folge):
        folge = list(folge)

        async def box(ruf):
            gestellt.append(dict(ruf.data))
            a = folge.pop(0)
            if isinstance(a, Exception):
                raise a
            if a is None:
                await asyncio.sleep(60)
            return a

        hass.services.async_register(
            "assist_satellite", "ask_question", box, supports_response=SupportsResponse.ONLY
        )
        return gestellt

    return antwortet


async def test_frage_ja(hass, kern, frage):
    gestellt = frage({"id": "ja", "sentence": "Ja, bitte.", "slots": {}})
    r = await rufe(hass, "fragen", "kaffee")
    assert (r["antwort"], r["satz"], r["gesprochen"]) == ("ja", "Ja, bitte.", True)
    assert gestellt[0]["question"] == "Soll ich einschalten?" and gestellt[0]["entity_id"] == BOX
    assert gestellt[0]["answers"][0] == {"id": "ja", "sentences": ["ja", "ja bitte"]}


@pytest.mark.parametrize(
    ("folge", "antwort", "mal"),
    [
        ([HomeAssistantError("No answer from question")], "stille", 1),
        ([{"id": None, "sentence": ""}], "stille", 1),
        ([None], "stille", 1),
        ([{"id": None, "sentence": "Jein"}, {"id": "nein", "sentence": "Nein"}], "nein", 2),
        ([{"id": None, "sentence": "Jein"}, {"id": None, "sentence": "Hm"}], "unklar", 2),
        ([HomeAssistantError("Box ist kaputt")], "keine", 1),
        ([{"id": None, "sentence": "Nein, bitte nicht andrehen."}], "nein", 1),
        ([{"id": None, "sentence": "Ja, aber nicht jetzt"}, {"id": None, "sentence": "Ja eh"}], "unklar", 2),
    ],
)
async def test_frage_ohne_klares_ja(hass, kern, frage, monkeypatch, folge, antwort, mal):
    monkeypatch.setattr("custom_components.sprachschatz.kern.FRAGE_S", 0.05)
    monkeypatch.setattr("custom_components.sprachschatz.kern.NACHFRAGE_PAUSE_S", 0)
    gestellt = frage(*folge)
    r = await rufe(hass, "fragen", "kaffee")
    assert r["antwort"] == antwort and len(gestellt) == mal
    if mal == 2:
        assert gestellt[1]["question"] == "Ja oder nein?"


async def test_frage_geht_nicht(hass, kern, frage):
    gestellt = frage()
    for daten, grund in (
        ({"anlass": "heimkommen"}, "keine Antworten"),
        ({"anlass": "kaffee", "ziel": "media_player.a"}, "nur eine Box"),
        ({"anlass": "kaffee", "ziel": "assist_satellite.weg"}, "besetzt"),
    ):
        r = await hass.services.async_call(DOMAIN, "fragen", daten, blocking=True, return_response=True)
        assert grund in r["grund"] and r["antwort"] == "keine" and not r["gesprochen"]
    kern.db.speichern(
        "anlass", {"id": "kaffee", "ruhe": [{"wert": "gaeste", "vergleich": "ist", "soll": "on"}]}
    )
    kern.db.einstellen({"standard_box": ""})
    assert (await rufe(hass, "fragen", "kaffee"))["grund"] == "keine Box eingestellt"
    kern.db.einstellen({"standard_box": BOX})
    hass.states.async_set("input_boolean.gaeste", "on")
    assert (await rufe(hass, "fragen", "kaffee"))["antwort"] == "keine"
    assert not gestellt


async def test_antworten_werden_geprueft(hass, kern):
    for falsch in (
        [{"id": "ja"}],
        [{"id": "stille", "saetze": ["x"]}],
        [{"id": "ja", "saetze": ["(ja"]}],
        [{"id": "ja", "saetze": ["ja"]}, {"id": "ja", "saetze": ["gern"]}],
    ):
        with pytest.raises(Ungueltig):
            kern.db.speichern("anlass", {"id": "f", "name": "F", "antworten": falsch})


async def test_frage_mit_eigener_stimme(hass, kern, frage, monkeypatch):
    monkeypatch.setattr(
        "homeassistant.components.tts.generate_media_source_id",
        lambda hass, text, **k: f"{k['engine']}|{text}",
    )
    kern.db.speichern("anlass", {"id": "kaffee", "tts": "tts.b"})
    gestellt = frage({"id": "ja", "sentence": "Ja"})
    async_mock_service(hass, "assist_satellite", "announce")
    await rufe(hass, "fragen", "kaffee")
    assert gestellt[0]["question_media_id"] == "tts.b|Soll ich einschalten?" and "question" not in gestellt[0]
