# Änderungen

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [0.5.1] - 2026-12-23

### Behoben
- Eine Antwort, die mit „Nein“ anfängt, gilt auch in freien Worten als Nein
- Vor der Nachfrage wartet Sprachschatz kurz, damit die Box die zweite Antwort sicher hört

## [0.5.0] - 2026-12-23

### Neu
- Wert „Wettervorhersage für heute und morgen“: Höchst- und Tiefstwert, Wetter, Wind und Regenmenge
- Ausprobieren setzt Beispiele für Angaben ein, die sonst die Automation mitgibt (etwa wie lange jemand weg war)
- Hörproben auch auf Lautsprechern, die in den Einstellungen einem Raum zugeordnet sind

### Geändert
- Ist im Raum nur ein Lautsprecher, stellt die Standard-Box die Frage, denn ein Lautsprecher hört keine Antwort

### Behoben
- Zeiten aus Entitäten (etwa der Sonnenuntergang) werden in Ortszeit gesprochen
- Kein Fehler mehr im Protokoll, wenn der Browser das Panel nach einem Update erneut lädt

## [0.4.1] - 2026-12-23

### Neu
- Hörproben lassen sich auf einer Box deiner Wahl anspielen, in Probe, Baustein, Werkstatt, Anlass und bei den Rollen

### Geändert
- Ausprobieren am Anlass spricht auch dann, wenn die Pause seit der letzten Ansage noch läuft

## [0.4.0] - 2026-12-23

### Neu
- Sprechweise je Rolle: ein kurzer Regiehinweis für Tonlage, Tempo und Akzent, wenn die Sprachausgabe das kann
- Tempo je Rolle, und eine Stimme lässt sich um bis zu 20 Prozent tiefer machen

## [0.3.0] - 2026-12-23

### Neu
- Aktion `sprachschatz.fragen`: Die Box im richtigen Raum stellt eine Frage und liefert die Antwort. Schweigen oder Unklares zählt nie als Ja
- Schlagzeilen aus RSS-Quellen als Wert, mit Sperrwörtern gegen schlechte Nachrichten und ohne Wiederholungen
- Private Werte: Anlässe und Rollen, bei denen andere zuhören, bekommen sie nie. Kalender sind von selbst privat
- Anlass am Panel über die Box ausprobieren, Stimmen für Rollen auswählen und anhören

### Geändert
- Fremdsprachige Sätze brauchen eine deutsche Übersetzung. Sie steht auch in Probe, Verlauf und beim Notsatz

## [0.2.0] - 2026-12-23

### Neu
- Probe nimmt auf Wunsch Entwürfe mit und füllt auf Knopfdruck Beispielwerte ein
- Wetter, Ja/Nein, Uhrzeiten und Termine lassen sich in der Probe auswählen oder eintippen
- Alle Entwürfe eines Anlasses auf einmal freigeben
- Vorschau im Baustein mit den Werten von jetzt, sonst mit einem Beispiel

### Geändert
- Bedingungen und Gründe in Alltagssprache („Regen“ statt „rainy“, „ja“ statt „on“)
- Werte unterscheiden zwischen „heute nichts im Kalender“, „kein Regen in Sicht“ und einer Entität, die es nicht gibt

## [0.1.1] - 2026-12-23

### Neu
- Eigene Sprache und Stimme je Anlass, Notiz oder Übersetzung je Baustein

## [0.1.0] - 2026-12-23

### Neu
- Datenbank mit Anlässen, Fächern, Bausteinen und Werten
- Umwandler für Zahlen, Temperatur, Dauer, Uhrzeit, Datum, Wetter und Termine
- Auswahl mit Bedingungen, Gewicht, Sperrfrist, Notsatz und Rollen
- Aktionen `sprachschatz.sprechen` und `sprachschatz.text`
- Panel mit Anlässen, Werkstatt, Werten, Probe, Verlauf und Einstellungen
- Pakete einlesen und sichern
