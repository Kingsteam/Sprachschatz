# Sprachschatz

Eine Home-Assistant-Integration, mit der das Haus abwechslungsreich spricht: Ansagen entstehen aus einer eigenen Bibliothek von Textbausteinen. Im Alltag läuft das ohne KI und ohne Internet, nur die gewählte Sprachausgabe kann eines brauchen.

> **Stand:** frühe Fassung. Getestet mit automatischen Tests und in einer simulierten Instanz, noch nicht mit echten Lautsprechern.

## So funktioniert es

- Ein **Anlass** (zum Beispiel „Heimkommen“) besteht aus **Fächern** (Gruß, Bemerkung, Wetter).
- In jedem Fach liegen **Bausteine**: kurze Sätze mit Platzhaltern wie `{temperatur:bei}`, Bedingungen und Gewicht.
- **Werte** füllen die Platzhalter: Zustände, Attribute, Kalender, Wetter oder Angaben aus der Automation. **Umwandler** machen daraus Sprache, zum Beispiel „halb zehn“ oder „gut eine Stunde“.
- Gesprochen wird nur, was **freigegeben** ist. Kürzlich Gesagtes setzt aus. Fehlt ein Wert, scheidet der Satz aus.
- Eine **Rolle** (zum Beispiel ein Butler) hat eigene Bausteine und eine eigene Stimme.

## Aktionen

| Aktion | Was sie tut |
|---|---|
| `sprachschatz.sprechen` | baut die Ansage und spricht sie im richtigen Raum |
| `sprachschatz.fragen` | stellt eine Frage im richtigen Raum und liefert die Antwort, zum Beispiel `ja`, `nein` oder `stille` |
| `sprachschatz.text` | liefert nur den Text für die eigene Automation |

```yaml
action: sprachschatz.sprechen
data:
  anlass: heimkommen
  werte:
    weg_dauer: 65
```

## Einrichten

Integration hinzufügen, im Panel „Sprachschatz“ unter „Werkstatt“ ein Paket einlesen, Sätze freigeben und in den Einstellungen Boxen und Stimme wählen.
