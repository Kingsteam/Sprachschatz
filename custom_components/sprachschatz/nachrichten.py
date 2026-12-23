"""Schlagzeilen aus RSS- und Atom-Feeds lesen und sieben. Rein, ohne Home Assistant."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
import html
import re
from typing import Any
from xml.etree import ElementTree

MAX_MELDUNGEN = 60


def _ohne_raum(marke: Any) -> str:
    return str(marke).rsplit("}", 1)[-1].lower()


def _sauber(text: str | None) -> str:
    ohne_html = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", html.unescape(ohne_html)).strip()


def _zeit(text: str) -> datetime | None:
    for lies in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            z = lies(text)
        except (TypeError, ValueError):
            continue
        return z if z.tzinfo else z.replace(tzinfo=UTC)
    return None


def lies_feed(inhalt: bytes) -> list[dict[str, Any]]:
    """Meldungen als {titel, text, zeit}. Wirft ValueError, wenn es kein Feed ist."""
    # Eigene XML-Entitäten braucht kein Feed, sie könnten den Speicher sprengen
    if b"<!ENTITY" in inhalt or b"<!\x00E\x00N\x00T" in inhalt:
        raise ValueError("Feed mit eigenen Entitäten")
    try:
        wurzel = ElementTree.fromstring(inhalt)
    except ElementTree.ParseError as err:
        raise ValueError("kein lesbarer Feed") from err
    meldungen = []
    for e in wurzel.iter():
        if _ohne_raum(e.tag) not in ("item", "entry"):
            continue
        felder: dict[str, str] = {}
        for kind in e:
            felder.setdefault(_ohne_raum(kind.tag), kind.text or "")
        if titel := _sauber(felder.get("title")):
            zeit = next((felder[k] for k in ("pubdate", "date", "published", "updated") if felder.get(k)), "")
            meldungen.append(
                {
                    "titel": titel,
                    "text": _sauber(felder.get("description") or felder.get("summary")),
                    "zeit": _zeit(zeit.strip()),
                }
            )
        if len(meldungen) >= MAX_MELDUNGEN:
            break
    return meldungen


def gesperrt(text: str, sperrwoerter: Iterable[str]) -> bool:
    """Lange Wörter gelten auch als Wortteil („unfall“ in „Verkehrsunfall“), kurze nur für sich allein."""
    klein = text.lower()
    for wort in (w.strip().lower() for w in sperrwoerter):
        if len(wort) > 4 and wort in klein:
            return True
        if wort and len(wort) <= 4 and re.search(rf"\b{re.escape(wort)}\b", klein):
            return True
    return False


def sprechbar(titel: str) -> str:
    """Schlagzeile ohne Schlusszeichen, damit sie in einen Satz passt."""
    return re.sub(r"[\s.!?…:;,–-]+$", "", titel).strip()
