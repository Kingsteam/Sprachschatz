# Sprachschatz

Home-Assistant-Integration: Ansagen aus einer Bibliothek von Textbausteinen, im Alltag ohne KI. Der Besitzer ist kein Entwickler; antworte auf Deutsch und in einfacher Sprache.

## Regeln
- Nie gegen eine echte Installation entwickeln oder testen, nur automatische Tests und `devtools/testinstanz`.
- Keine Namen, Adressen, Entitäten, Sätze oder andere Daten aus dem Haus ins Repo, auch nicht in Tests und Commits. Inhaltspakete bleiben außerhalb.
- Fehlende Werte werden nie gesprochen. Nur Freigegebenes wird gesprochen. Private Werte erreichen nie einen Anlass oder eine Rolle mit `fuer_andere`. Bei Fragen zählt nur eine erkannte Antwort, nie Schweigen. Die Tests dazu nie abschwächen.
- Auf Zweigen arbeiten, nach grüner Prüfung per Fast-Forward nach `main`. Kein Pull Request ohne Auftrag.

## Aufbau (`custom_components/sprachschatz/`)
| Datei | Inhalt |
|---|---|
| `sprache.py` | Umwandler: Werte in gesprochene Wörter, ohne Home Assistant |
| `auswahl.py` | Bedingungen, Sieb, Würfeln, Text füllen, ohne Home Assistant |
| `db.py` | SQLite-Datei `sprachschatz.db`, Prüfungen, Pakete, Verlauf |
| `kern.py` | holt Werte, beachtet Ruhe und Pause, spricht über Box oder Lautsprecher |
| `ton.py` | Ton mit ffmpeg tiefer machen und der Box unter einer unterschriebenen Adresse anbieten |
| `nachrichten.py` | RSS und Atom lesen, Sperrwörter, ohne Home Assistant |
| `dienste.py` | Aktionen `text`, `sprechen` und `fragen` |
| `websocket.py` | Befehle für das Panel, nur für Administratoren |
| `frontend/sprachschatz-panel.js` | Panel, reines JavaScript ohne Build |

## Befehle
```
python -m pytest -q
ruff check . && ruff format --check .
python devtools/testinstanz/start.py --neu   # Port 8131
```

## Stolperfallen
- `homeassistant.components.tts` erst beim Sprechen laden, es bringt Zusatzpakete mit.
- WebSocket-Feld `id` gehört Home Assistant; eigene Kennungen heißen `kennung`, `anlass_id`, `fach_id`.
- Im Panel nichts mit `position: fixed`, sonst liegt es am großen Bildschirm unter der Seitenleiste.
- Die Testinstanz fragt beim ersten Öffnen nach ihrer HTTP-Einstellung: „Bestätigen“.

## Offen
Tagesfakten als Quelle, Fragen an echten Boxen erproben (vor allem Schweigen).
