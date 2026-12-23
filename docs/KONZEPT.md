# Konzept

**Ziel:** Ansagen sollen sofort kommen, sich nicht wiederholen und nach dem eigenen Haus klingen. Eine KI darf Vorräte schreiben, spricht aber nie direkt.

**Ablauf einer Ansage:** Anlass laden, Ruhe und Pause prüfen, Werte holen, je Fach sieben (Freigabe, Rolle, Bedingungen, fehlende Werte, Sperrfrist), nach Gewicht würfeln, Platzhalter füllen, auf die freie Box warten, sprechen, Verlauf schreiben.

**Datenmodell:** `anlass` 1:n `fach` 1:n `baustein`; `wert` beschreibt Platzhalter; `verlauf` hält 90 Tage; `einstellung` enthält Boxen, Stimme und Rollen.

**Fragen:** Ein Anlass mit `antworten` ist eine Frage. `fragen` spricht sie, vergleicht das Gehörte mit den Antworten und liefert deren Kennung, sonst `stille`, `unklar` oder `keine`. Die Folge schaltet die Automation, nicht der Sprachschatz.

**Privates:** Werte mit `privat` fehlen, sobald Anlass oder Rolle `fuer_andere` tragen.

**Pakete:** JSON mit `format: 1`, `werte` und `anlaesse`. Einlesen ergänzt nur, überschreibt nichts und legt Neues als Entwurf an.

**Stufen:** 1 Kern und Panel, 2 Werkstatt, 3 Kalender, Tagesfakten und Nachrichten, 4 Fragen, 5 Lernen aus Bewertungen.
