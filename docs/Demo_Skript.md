# Demo-Skript (Live-Demo, 12 bis 15 Minuten)

Rahmen: Abschlusspräsentation am 06.01.2027, 45 Minuten, davon 12 bis 15 Minuten Demo.
Die Demo läuft lokal auf dem Rechner der Vortragenden (`make run`, Browser `http://127.0.0.1:8080`).
Keine öffentliche Instanz.

## Vorbereitung (vor dem Termin)

| Punkt | Prüfung |
|---|---|
| Excel-Mappe | `data/excel/Thema1_Transportkonzept_v13_Beispieldaten.xlsx` vorhanden |
| Tests | `make test` grün, `make lint` grün |
| Start | `make run`, Seite lädt, Status "Plan zulässig" |
| Rückfall | Bildschirmvideo der Demo auf dem Rechner; Start ohne Internet geprüft (Knoten-Kanten-Ansicht) |
| Excel | Testkopie der Excel geöffnet, Export-Datei griffbereit |

## Ablauf

| Schritt | Zeit | Aktion | Was zu sagen ist | Belegt |
|---|---|---|---|---|
| 1 | 2 min | Planer: "Weiter zu den Regeln", "Ergebnis zeigen", dann oben "Einzelversand" wählen. Kacheln und Karte | 2.266 Sendungen, jede einzeln: 306.924 kg CO₂e, 841.804 € Kosten, 812.758 Lkw-km. Das ist der Rechenmaßstab, nicht der tatsächliche Zustand: Der Datensatz enthält 621 gefahrene Touren. Linien sind Luftlinien zwischen PLZ-Schwerpunkten, schematisch | Qualität der Rechnung |
| 2 | 2 min | "Bündelung" wählen, links "Touren" | Next-Fit je Tag und Startort: 949 Touren, 402 gebündelt. CO₂e −14,4 %, Kosten −17,9 %, Lkw-km −18,4 % | Funktionsfähigkeit |
| 3 | 2 min | "Bahn und Bündelung" wählen, links "Übersicht", dann "Karte" | 551 Bahn-Sendungen (gestrichelt), CO₂e −50,8 %, Lkw-km −57,9 %. Zielkonflikt: Servicegrad 75,7 %, weil die Bahn einen Tag länger braucht. Kosten gleich M2, weil A07 = 0 (Bahn kostet wie Lkw-Einzelversand) | Einordnung |
| 4 | 2 min | Planer, "Einzeln eingeben": 05.05.2025, 70173 nach 20095, 800 kg, 2 Paletten, "Sendung hinzufügen", dann Ergebnis | Jede Eingabe wird sofort geprüft und mit denselben Regeln gerechnet wie die Excel; die Änderung lässt sich rückgängig machen | Funktionsfähigkeit |
| 5 | 2 min | Planer, Regeln: "Bahn ab" auf 400, "Ergebnis zeigen"; dann "Regeln ändern", "Bahn braucht länger" auf 3 (Hinweis über dem Diagramm), "Ergebnis zeigen"; dann Zurücksetzen | A01 = 400: 945 Bahn-Sendungen, −65,3 %. A05 = 3 über A06: keine Verlagerung, M3 gleich M2, Status-Chip "Plan prüfen" (Laufzeitregel verletzt) | Nachvollziehbarkeit |
| 5a | 2 min | Ergebnis, links "Karte": Linie Stuttgart > Mainz anklicken, dann "Tour 2", dann links "Karte", "Darstellung", "Straße gegen Luftlinie" | Relationsdetail: 63 Einzelfahrten, davon 36 in Sammeltouren und 27 bleiben einzeln, CO₂e −26,7 %. Tour 2: 6 Einzelfahrten werden eine Tour mit Lkw 7,5t über Mainz, Köln und Hannover (402 statt 639 kg CO₂e); alle vier Bedingungen erfüllt; zwei Sprinter, die beide die ganze Tour fahren, kämen auf 482 kg CO₂e. Straße gegen Luftlinie: empirischer Faktor gegen I01 | Nachvollziehbarkeit |
| 6 | 2 min | Seite Ergebnis, "Wie berechnet?" an CO₂e (öffnet Info, Erklärung) | Formel, Parameter mit Quelle und Typ, Systemgrenze, Verifikation gegen Excel (Abweichung unter 1e-9) | Nachvollziehbarkeit |
| 7 | 2 min | Seite Info, Tab Prüfungen (21 Prüfungen, Referenzabgleich), dann Rechnen, Export CSV, in Excel-Testkopie einfügen, eine Zahl nachrechnen | Python ist ein Port der Excel; Abnahme 1e-9 je Kennzahl und je Zeile | Qualität der Rechnung |
| 8 | 1 min | Planer, "Datei oder Excel": eine Zeile ohne Datum einfügen | Die Zeile wird mit Grund gelistet und rechnet nicht mit; fehlende Angaben werden nie geschätzt | Verlässlichkeit |

## Routenvergleich (Ergebnis, Bereich Karte)

Direktlink mit drei vorgewählten Routen (erst den Planer einmal durchlaufen): `/ergebnis?tab=karte&routen=70173-55116,68159-20095,76131-10115`.

1. Szenario M3, Ansicht Nebeneinander: Stuttgart > Mainz bleibt Lkw (kurz), Mannheim > Hamburg geht auf die Bahn.
2. Diagramm "CO₂e in % von Ist": "Alle per Bahn" wäre für Mainz am sparsamsten, scheitert aber an A01 (Hinweis in der Tabelle).
3. Größere Fahrzeuge für alle Sendungen erhöhen CO₂e und Kosten: deshalb wählt die Rangregel das kleinste passende Fahrzeug.
4. Linie in der Karte anklicken fügt die Route hinzu; Chip mit x entfernt sie, die Farben der übrigen bleiben.

## Rückfall

| Störung | Vorgehen |
|---|---|
| Kein Internet | Karte schaltet auf Knoten-Kanten-Ansicht; alle Rechnungen laufen lokal |
| App startet nicht | Bildschirmvideo; Excel-Ergebnisse auf der Folie |
