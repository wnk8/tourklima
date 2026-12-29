# Prompt-Log

Werkzeug: Claude Code (Modell Claude Opus 5.5). Jeder Eintrag nennt Prompt, Ergebnis, Gate und Prüfung.

## Start
Prompt: Gesamtpaket lesen, Projektordner anlegen, S0 bis S18 nacheinander ausführen.
Ergebnis: Projektordner `transportkonzept-artefakt` angelegt, Excel-Dateien nach `data/excel` kopiert (schreibgeschützt, nicht versioniert), mitgelieferte Referenzdateien nach `data/reference/given`.
Entscheidungen der Gruppe: nur lokales git, kein Remote; Agent wird ohne Schlüssel mit Ersatzanbieter und Demo-Modus getestet.

## S0 GitHub-Setup
Ergebnis: `.gitignore`, `.env.example`, PR-Vorlage, `ci.yml`, `THIRD_PARTY.md`, dieses Log.
Action-Versionen geprüft am 20.10.2026 über die GitHub-API: `actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.3.0.
Vorschlag Branch-Schutz für `main` (im GitHub-Interface zu setzen):
1. Require a pull request before merging, 1 approval, dismiss stale approvals.
2. Require status checks to pass: `ci / test`, branches up to date.
3. Require conversation resolution.
4. Block force pushes und Löschen von `main`.
5. Regeln auch für Administratoren.
Gate G0: ohne Remote nicht prüfbar. Ersatz: dieselben Befehle wie in `ci.yml` lokal (siehe G1).

## S1 Projektgerüst
Ergebnis: uv-Projekt (Python 3.12 gepinnt), `pyproject.toml` mit ruff, mypy (strict für `tk.*`), pytest; Makefile (run, test, lint, reference); Paket `src/tk` mit Modulen laut Abschnitt 6.
Gate G1: `ruff check`, `mypy src`, `pytest` grün.

## S2 Referenz erzeugen
Ergebnis: `scripts/make_reference.py` liest die Beispieldaten-Mappe mit openpyxl (`read_only`, `data_only=True`, ohne Speichern) und schreibt `expected.json`, `snapshot.json` (14 Zeilen: Basisfall und 13 Szenarien), `sendungen_ref.csv` (2.266 Zeilen, Spalten A bis BK), `touren_ref.csv` (1.715 Zeilen) und `routen_ref.csv` (45 Relationen). Jeder Zellbezug steht im Skript.
Prüfung: Abgleich mit Abschnitt 2.5 ohne Abweichung; Abgleich mit der mitgelieferten `referenz_v11_kennzahlen.json` mit relativer Abweichung höchstens 4,3e-14.
Befunde für die Gruppe:
- Die aktive Bahn-Traktion ist laut Blatt Assumptions (A04) "elektrisch" mit 10,8 g/tkm (B3.5). Abschnitt 2.4 des Gesamtpakets nennt "Diesel" für 10,8 g/tkm; Diesel hat laut B3.6 30,7 g/tkm. Maßgeblich ist die Excel.
- M2 ist in der Excel kein eigener Lauf ohne Bahn: Overview C11 = Plan der Sendungen ohne Bahn plus Ist der Bahn-Sendungen. Die Tourbildung läuft nur einmal auf den Lkw-Sendungen nach der Bahnprüfung. Der Port übernimmt diese Definition.
- Die Datensätze der Tests T01 bis T10 liegen nicht vor, nur ihr Protokoll (`testprotokoll_v11.json`).
- Die CSV-Referenzen enthalten Sendungsdaten und sind deshalb nicht versioniert (`.gitignore`); `expected.json` und `snapshot.json` enthalten nur Summen und sind versioniert.
Gate G2: bestanden.

## S3 bis S11 Rechenkern
Vorgehen: Vor der Umsetzung wurden alle Zellformeln der Blätter Input (Zeile 14), Touren (Zeilen 14 und 15), Routen (Zeile 14), Overview & Results (Abschnitte 1, 5, 6) und Assumptions (A bis K, insbesondere J2 Schnittstelle und K2 Formelregister) mit openpyxl ausgelesen. Die Python-Funktionen übertragen die Zellformeln in derselben Rechenreihenfolge.

S3 Modelle und Parameterlader: `models.py` (pydantic v2: `Shipment` nach Input!A:H, `Assumptions`, `Vehicle`, `Tour`, `ScenarioKpis`, `Route`, `CheckResult`; Rechenzeilen als Dataclass `ShipmentRow`), `workbook.py` (Lesen der Mappe, nie Speichern, lokaler Cache), `assumptions.py` (alle Parameter über die benannten Bereiche `p_*` und `v_*`, mit ID, Einheit, Typ, Quelle und Zelle; keine Standardwerte im Code), `excelfn.py` (Excel-Semantik: TRIM, MATCH ohne Groß-/Kleinschreibung mit Platzhaltern, ROUND kaufmännisch über Decimal, ROUNDUP und Kriterien mit 15 Stellen, Datumslogik).
S4 Geodaten und Distanz: `geo.py` (J2.1 `resolve_place`, Haversine K2.1), `distance.py` (J2.2, Priorität Eingabe, Relationstabelle, Näherung).
S5 Emissionen: `emissions.py` (K2.8, K2.9, K2.12). S6 Kosten: `costs.py` (K2.10, C04). S7 Fahrzeugwahl: `vehicle.py` (K2.3 bis K2.7, Rangregel), `validation.py` (Spalte I).
S8 Bündelung: `bundling.py` (J2.5 bis J2.7, K2.13 bis K2.16). S9 Bahn: `rail.py` (J2.4, K2.11).
S10 Szenarien: `scenarios.py` (Gesamtlauf, Kennzahlen K2.17, Cockpit-Status, Routen, Sensitivität mit Parameteränderung aus dem Text der Excel-Tabelle).
S11 Prüfungen: `checks.py` (20 Prüfungen, Gesamtstatus C162), `analysis.py` (Overview Abschnitte 3, 4, 7), `explain.py` (Formel, Parameter, Quelle, Systemgrenze, Verifikation je Kennzahl).

Ergebnisse:
- Zeilenvergleich: alle 2.266 Sendungen, alle 55 Rechenspalten I bis BK, keine Abweichung über 1e-13 (Abnahme 1e-9).
- Blatt Touren: 1.715 Zeilen und 428 Tourköpfe ohne Abweichung; 318 gebündelte Touren, 1.488 Sendungen in Sammeltouren. Blatt Routen: 45 Relationen ohne Abweichung.
- Kennzahlen Ist, M2, M3 innerhalb 1e-9; C04 = 0,646527; 551 Bahn-Sendungen; Cockpit "Plan zulässig".
- Snapshot: 14 Zeilen (Basisfall und 13 Szenarien), größte absolute Abweichung 1,6e-10 (Abnahme 1e-8). Der gespeicherte Basisfall weicht selbst um 1,5e-10 von der Live-Zeile der Excel ab (Momentaufnahme aus LibreOffice).
- 20 Prüfungen mit Soll, Ist und Status wie Excel; Gesamtstatus "Alle Prüfungen bestanden".
- T01 bis T10: Die Datensätze liegen nicht vor. Die Tests bauen Datensätze nach der Beschreibung in Assumptions K4 nach und prüfen das beschriebene Verhalten (gültige Zeilen, Meldungen, Überlauf, Parameterfälle, Next-Fit). Die Ergebniszahlen aus `testprotokoll_v11.json` sind damit nicht nachgerechnet.
- Eigenschaftstests (hypothesis): keine Tour über Nutzlast oder Paletten, jede gültige Sendung genau einer Tour, der Bahn oder dem Einzelversand mit mehreren Fahrzeugen zugeordnet, Summe der Zuordnung gleich Tourwert, Rangregel monoton.
Technischer Befund: macOS markiert die `.pth`-Datei der Editable-Installation im Ordner Desktop als versteckt; Python 3.12 überspringt sie. Lösung: `PYTHONPATH=src` im Makefile und `pythonpath` in der pytest-Konfiguration.
Gates G3, G4, G5: bestanden.

## S12 Design-System
Ergebnis: `ui/theme.py` (Farbtokens 7.2, Kartenlinien, Status-Chip, Szenario-Umschalter, CSS mit `tk-card`, `tk-label`, `tk-kpi`, Fokus-Ring, 150 ms Übergänge, Kachelfilter), `ui/format.py` (deutsches Zahlenformat mit schmalem Leerzeichen und echtem Minuszeichen), `ui/components.py` (Kennzahlenkachel, Zustände leer, lädt, Fehler, Erfolg, Hinweis), `ui/preview.py` (Seite `/vorschau`), Schrift Inter 4.1 lokal (Regular, Medium, SemiBold; Lizenz SIL OFL 1.1 beigelegt; Quelle: GitHub-Release rsms/inter v4.1).
Prüfung: `tests/test_contrast.py` rechnet alle Text-Hintergrund-Paare (mindestens 4,5 : 1), alle Status-Chips und die Kartenlinien gegen eine entsättigte Kachelfläche `#E5E5E5` und gegen Weiß (mindestens 3 : 1). Die in 7.2 genannten Kontrastwerte sind nachgerechnet und stimmen. `tests/test_no_placeholders.py` sucht die vier in Gesamtpaket 7.6 genannten Platzhalterwörter; das Wort für Musterdaten zählt nur alleinstehend, damit der Dateiname der Excel ("Beispieldaten") erlaubt bleibt.
Gate G6 (Teil): bestanden.

## S13 Eingabe, Kennzahlen, Tabellen
Ergebnis: `ui/app.py` nach Layout 7.4: Kopfzeile mit Szenario-Umschalter und Status-Chip (Abbild von Input!R8), Eingabepanel (Formular mit Ortszuordnung beim Verlassen des Feldes, Einfügen aus Excel, CSV- und XLSX-Upload, Freitext), Parameterpanel (A01, A02, A05, A08, A10, A09, I01, A04 mit C01; Standardwerte und Namen aus Assumptions; Zurücksetzen; Sofortberechnung im Hintergrund-Thread), vier Kennzahlenkacheln mit Delta und "Wie berechnet?", Tabs Sendungen (Filter Verkehrsträger und Tour), Touren, Szenarien (Tabelle, ein gruppiertes Balkendiagramm, Sensitivität mit Nachrechnung), Erklärung, Prüfungen (mit Referenzabgleich gegen Excel), Agent-Spur; Fußzeile mit Attributionen und Datenstand. `inputs.py` übernimmt Zahlen in Textform wie beim Einfügen in Excel (Dezimalkomma und Tausenderpunkt).
Beim Start sind die Beispieldaten der Excel geladen. Fehlt die Mappe, zeigt die Seite Ursache und nächsten Schritt.
Prüfung im Browser (Playwright): Kennzahlen M3 −53,3 %, −24,9 %, −67,7 %, Servicegrad 75,7 %, Status "Plan zulässig". Parameteränderung A01 = 400 ergibt sofort 945 Bahn-Sendungen, −67,8 % CO₂e, −16,1 % Kosten, −78,4 % Lkw-km, wie Zeile "Bahn-Mindestdistanz 400 km" der Sensitivitätstabelle.
Korrektur während der Prüfung: Einheiten und Typ der Fahrzeugkennwerte (C2) wurden in der Erklärung falsch zugeordnet; jetzt aus den Spaltenköpfen der Fahrzeugtabelle.

## S14 Karte
Spike (vor der Umsetzung, Testseite außerhalb des Repos): `ui.leaflet` mit Polylinie (`generic_layer`), Linienstärke, Strichmuster (`dashArray`), Popup und synchronem Zoom zweier Karten. Ergebnis: alles möglich. Einschränkung: `bindPopup` wirkt erst, wenn die Ebene im Browser existiert (nach `initialized()`). Kein Rückfall auf FastAPI nötig.
Ergebnis: `ui/map_view.py` mit zwei Karten (Vorher Ist, Nachher gewähltes Szenario), Luftlinien aus Blatt Routen, Kodierung Farbe plus Linienstärke plus Muster (Bahn gestrichelt und seitlich versetzt), Popup je Relation, Legende mit "Luftlinie, schematisch", OSM-Attribution, Kachelfilter. Rückfall: Knoten-Kanten-Ansicht als SVG, automatisch, wenn eine Kachel desselben Servers nicht innerhalb von 10 s lädt, und jederzeit umschaltbar.
Befunde aus der Browserprüfung: (1) Leaflet misst den Container beim Anlegen; im Flex-Layout war die Kartenebene versetzt. Lösung: nach der Initialisierung `invalidateSize` und `setView`. (2) Gegenseitiger Zoomabgleich erzeugte ein Echo; Abgleich nur bei Abweichung. (3) Kacheln laden im Testbrowser teils langsam; die Prüfzeit der Kachelprobe wurde von 4 s auf 10 s erhöht.
Gate G6: UI, Karte, Kontrasttest und Platzhaltertest bestanden.

## S15 Agent
Dokumentation geprüft am 20.10.2026: google-genai 2.31 (installiert), Doku v2.30 über Context7: manuelle Funktionsaufrufe mit `FunctionDeclaration(parameters_json_schema=...)`, `AutomaticFunctionCallingConfig(disable=True)`, Rückgabe über `Part.from_function_response`. Modellname über `GEMINI_MODEL`, sonst Alias `gemini-flash-latest`. Die Limits der kostenlosen Stufe sind in keiner offiziellen, aktuellen Tabelle auffindbar (Websuche: Flash-Modelle etwa 15 Anfragen je Minute; Pro laut Drittquelle seit 2026 nicht mehr kostenlos, nicht bestätigt). Vor der Demo in Google AI Studio prüfen.
Ergebnis: `agent/provider.py` (Schnittstelle `LLMProvider`, `GeminiProvider`, `ScriptedProvider`), `agent/tools.py` (parse_shipments, validate_shipments, plan_scenarios, get_route_summary, compare_scenarios, explain_result), `agent/orchestrator.py` (manuelle Schleife, höchstens 8 Schritte, Zahlenprüfung per Regex gegen Werkzeugausgaben und Anfrage, Wiederholung mit 2, 4, 8 s Wartezeit bei HTTP 429, danach Demo-Modus), `agent/trace.py`, `ui/agent_panel.py` (Freitext, Übernahme in die Eingabe, Agent-Spur).
Schlüssel nur aus `GEMINI_API_KEY` (lokal `.env`, von git ausgeschlossen).
Tests mit Ersatzanbieter: Zahlenprüfung, unbekannter Ort, Gewicht 0, fehlende Pflichtfelder, Aufforderung zum Schätzen (Antwort verworfen), Aufforderung den Kern zu umgehen (Antwort verworfen), Ratenlimit mit Wiederholung und Wechsel in den Demo-Modus, Protokoll jedes Aufrufs.
Nicht geprüft: ein Lauf mit dem echten Gemini-Modell (kein Schlüssel vorhanden). Das bleibt ein manueller Schritt der Gruppe; der Code-Pfad `GeminiProvider` ist ungetestet.
Gate G7 (Teil): bestanden mit dieser Einschränkung.

## S16 Export und Demo-Modus
Ergebnis: `export.py` (CSV mit Semikolon und Dezimalkomma, XLSX mit Blatt "Sendungen", jeweils nur Spalten A bis H; `write_into_template` schreibt in eine Kopie der Vorlage nach Input!A14:H, das Original bleibt unverändert), `ui/export_panel.py`, `agent/demo.py` (drei aufgezeichnete Fälle: Einzelsendung, Bündelung, Bahnfall; Zahlen werden aus den Werkzeugausgaben eingesetzt; andere Anfragen werden im Demo-Modus nicht beantwortet), `docs/Demo_Skript.md`.
Prüfung: Round Trip CSV und XLSX (Export, Import, Neuberechnung) ergibt identische Kennzahlen; Schreiben in eine Testkopie der Excel-Vorlage mit identischen Eingabezellen und unverändertem Original.
Befund: Der XLSX-Export hieß zuerst "Input" und wurde beim Wiedereinlesen wie die Modellmappe ab Zeile 14 gelesen; jetzt Blatt "Sendungen", die Modellmappe wird am Blatt "Assumptions" erkannt.
Nicht automatisierbar: Neuberechnung der Testkopie in Microsoft Excel (openpyxl rechnet keine Formeln). Manueller Schritt: Kopie in Excel öffnen, neu berechnen, Overview C10:L12 mit der App vergleichen.
Gate G7: bestanden mit den genannten Einschränkungen (kein Live-Gemini, Excel-Neuberechnung manuell).

## S17 Dokumentation und Prompt-Log
Ergebnis: `README.md` (Start in fünf Schritten, Befehle ohne make, Assistent, Aufbau, Abnahme, Lizenzen), `docs/Annahmen.md` (alle Parameter mit Wert, Einheit, Beleg und Quelle aus Assumptions; Formeln in LaTeX; Systemgrenze; Verifikationsstatus; unsichere Quellen als **unbelegt** oder **Sekundärquelle** markiert), `THIRD_PARTY.md` final, dieses Log.

## Übersicht der Werkzeuge
| Werkzeug | Einsatz |
|---|---|
| Claude Code (Claude Opus 5.5) | Lesen des Gesamtpakets und der Excel-Formeln, Umsetzung S0 bis S17, Tests, Browserprüfung (Playwright), Review S18 |
| Context7, Websuche | Prüfung der Gemini-Dokumentation und der Limits der kostenlosen Stufe |
| GitHub-API (`gh`) | aktuelle Versionen der GitHub Actions und der Schrift Inter |
| Excel v11 | fachliche Referenz; gespeicherte Werte über openpyxl |

## Prüfung durch die Gruppe (offen)
Die folgenden Punkte sind nicht durch Claude Code erledigbar und gehören zur Abnahme durch die Gruppe:
1. Code-Review jedes Merges durch ein anderes Gruppenmitglied (lokal ohne Pull Request gemergt, weil kein Remote vereinbart war).
2. Excel-Mappe in Microsoft Excel neu berechnen und `make reference` wiederholen (die gespeicherten Werte stammen aus LibreOffice).
3. Ein Lauf des Assistenten mit echtem Gemini-Schlüssel, inklusive der Negativfälle aus Abschnitt 10.
4. Belege für die als **unbelegt** markierten Parameter (P4, P5).
5. Freigabe der Seminardaten, bevor die Excel in ein Remote-Repository kommt.

## Kritische Reflexion der KI-Nutzung
- Nutzen: Der Port der rund 60 Rechenspalten, der Tourbildung und der 20 Prüfungen entstand in einer Sitzung. Der Abgleich gegen alle Zellen der Excel (statt nur gegen Summen) hat gezeigt, dass die Übertragung bis 1e-13 genau ist. Ohne diesen Abgleich wäre Vertrauen in die KI-Ausgabe nicht begründbar.
- Grenzen der Kontrolle: Die Genauigkeit belegt nur, dass Python dieselbe Rechnung wie die Excel ausführt. Sie belegt nicht, dass die Excel fachlich richtig ist. Fachliche Annahmen (A01, A05, A10, I01, Verbrauchswerte, Dieselfaktor) bleiben Setzungen der Gruppe; die KI hat sie nicht geprüft und nicht verbessert.
- Fehler der KI, die erst durch Prüfung sichtbar wurden: falsche Zuordnung von Einheit und Typ der Fahrzeugkennwerte in der Erklärung; XLSX-Export, der beim Wiedereinlesen falsch erkannt wurde; Testdatensatz mit Start gleich Ziel; ein Demo-Modus, der zunächst bei freien Anfragen einen fremden aufgezeichneten Fall abgespielt hätte. Alle wurden durch Tests oder Browserprüfung gefunden und behoben.
- Tests der KI über eigene Arbeit: Die Tests T01 bis T10 sind Nachbauten nach Beschreibung, nicht die Originaldatensätze. Die Agent-Tests prüfen den Orchestrator mit einem Ersatzanbieter, nicht das Sprachmodell. Diese Grenzen stehen in den Testdateien.
- Sprachmodell im Produkt: Der Assistent rechnet nicht. Die Zahlenprüfung verwirft jede Antwort mit Zahlen ohne Werkzeugquelle. Sie erkennt keine falsch zitierten Texte und keine sinnentstellende Auswahl von Zahlen; die Agent-Spur bleibt deshalb sichtbar.
- Datenschutz: Die kostenlose Gemini-Stufe darf Eingaben verwenden. Nur synthetische Daten eingeben; die Demo läuft lokal.

## S18 Unabhängiger Review
Ergebnis: `docs/Pruefprotokoll.md`. Alle Rechen-Gates bestanden; G0 ohne Remote nur lokal simuliert; Befunde B1 bis B7.
Danach getrennt vom Review behoben: B1 (Ordner `data/excel` im Klon) und B2 (einspaltiges Layout unter 1.280 px). Offen für die Gruppe: B4 (Gemini live), B5 (Neuberechnung in Microsoft Excel), Review durch ein Gruppenmitglied, Remote-Repository mit Schutzregeln.

## Push auf GitHub (Nachtrag)
Remote: `github.com/wnk8/Transportoptimierung` (privat). Der vorhandene Initial-Commit mit MIT-Lizenz wurde zusammengeführt, nicht überschrieben; README nennt die Lizenz.
Befund: `astral-sh/setup-uv` hat keinen Major-Tag `v10`, der erste CI-Lauf schlug deshalb fehl. Jetzt `v10.3.0` fest. Danach CI grün (ruff, mypy, pytest ohne Excel-Daten).
Gate G0: CI grün. Branch-Schutz für `main` setzt die Gruppe im GitHub-Interface (Vorschlag unter S0).

## Karte ausbauen (R1 bis R6)
Auftrag: Straßenrouten im Vergleich zur Luftlinie, Vergleich der Routenaufteilung, Begründung der Fahrzeugwahl, Klick auf eine Route mit Ist gegen Plan. Entscheidungen der Gruppe: OpenRouteService mit Profil driving-hgv; Straßen-km werden angezeigt und können optional über die Relationstabelle gerechnet werden.

R1 Spike: Ein Klick auf eine Polylinie lässt sich über `layer.run_method(':on', "'click'", "() => emitEvent(...)")` an Python melden (die NiceGUI-Komponente wertet Argumente mit Präfix `:` als JavaScript aus). Kein Rückfall über `map-click` nötig.
R2 Routing: `src/tk/routing.py` (ORS-Client mit 1,6 s Abstand und Wiederholung bei 429, Cache `data/routes/routes.json`, Linienvereinfachung, Reihenfolge der Tourstopps "nächster Nachbar" nur zur Darstellung), `scripts/make_routes.py`, `make routes`. Limits laut openrouteservice.org: 2.000 Directions je Tag, 40 je Minute. Kein Schlüssel vorhanden: getestet mit nachgebauten ORS-Antworten (httpx.MockTransport), noch kein Live-Abruf.
R3 Vergleich: `src/tk/compare.py` (Fahrzeugalternativen je Ladung, Tourvergleich mit den vier Bedingungen, Relation Ist gegen Plan, Straße gegen Luftlinie). Prüfung: die gewählte Alternative entspricht für alle 2.266 Sendungen und 428 Touren der Excel; die Summen je Relation ergeben die Kennzahlen Ist, M2 und M3.
R4 Variante: `with_road_km` ergänzt die Relationstabelle um Straßen-km; Quelle wird "Relationstabelle" wie in der Excel; Export für PLZ_Orte R:T. Die Standardrechnung bleibt unverändert.
R5 Oberfläche: `ui/map_area.py` mit Tabs "Vorher / Nachher", "Straße gegen Luftlinie" und "Touren" sowie dem Relationsdetail (Ist gegen Plan, beteiligte Touren, "Warum dieses Fahrzeug?"). Klick auf eine Linie öffnet das Detail, Klick auf eine Zeile der Touren-Tabelle oder eine Tour-Schaltfläche öffnet den Tourvergleich (Stern der Einzelfahrten gegen Sammeltour, Bedingungen mit Werten, Fahrzeugalternativen). Schalter für die Variante "Straßen-km" und Export der Relationstabelle im Parameterpanel.
Browserprüfung: Stuttgart > Mainz zeigt 63 Einzelfahrten, davon 49 in Sammeltouren und 14 bleiben einzeln, CO₂e −26,4 %, Kosten −25,7 %; Tour 1 mit Lkw 7,5t, alle Bedingungen erfüllt, 3 Sprinter wären 860,3 kg statt 478,0 kg CO₂e. Befunde: 39 Tour-Schaltflächen waren zu viele (jetzt 8 und eine aufklappbare Liste); die Fahrzeugtabelle der Tour war in der Seitenspalte zu schmal (jetzt volle Breite); die Vorschauseite brach mit den neuen Linienarten ab (Beschriftung ergänzt).
R6 Doku: THIRD_PARTY (ORS, httpx), Annahmen Abschnitt 6, Demo-Skript Schritt 5a, `.env.example` mit `ORS_API_KEY`.
Offen: Live-Abruf der Straßenrouten (kein ORS-Schlüssel vorhanden); danach `make routes` und Sichtprüfung der Ansicht mit echten Routen.

## Live-Test mit echten Schlüsseln (20.10.2026)
Schlüssel lagen zunächst in `.env.example` (versioniert, noch nicht committet). Sie wurden in die ignorierte `.env` verschoben, `.env.example` ist wieder leer; in der Git-Historie stehen sie nicht (geprüft).
Gemini, Befunde aus dem ersten Live-Lauf:
1. HTTP 503 (Modell überlastet) brach ab; jetzt wie ein Ratenlimit: Wiederholung mit Wartezeit, danach Demo-Modus.
2. HTTP 400 "missing thought_signature": Neuere Modelle verlangen die Werkzeugaufrufe unverändert zurück. Der Verlauf führt jetzt den Originalinhalt der Antwort mit (`Message.raw`).
3. `gemini-2.5-flash` ist für neue Nutzer abgeschaltet (404), `gemini-flash-latest` war überlastet. Standard ist jetzt `gemini-flash-lite-latest`.
Ergebnis: Einzelsendung Stuttgart > Hamburg mit den Werkzeugen parse_shipments, validate_shipments, plan_scenarios; Antwort von der Zahlenprüfung akzeptiert. Aufforderung "Schätz mal" ohne Datum: Der Agent lehnt die Schätzung ab und fragt nach dem Datum.
OpenRouteService: Schlüssel gültig (Stuttgart > Mainz 211,4 km Straße gegen 185,0 km Rechnung). Befund: Für PLZ-Schwerpunkte abseits Lkw-tauglicher Straßen findet ORS mit dem Standardradius 350 m keine Route (Fehler 2009, Freiburg). Jetzt Fangradius 5 km; nicht routbare Relationen werden übersprungen und gemeldet.
Weitere Befunde beim Erstellen der Screenshots (22.10.2026):
- ORS-Tageskontingent des Schlüssels war nach etwa 210 Anfragen erschöpft ("Quota exceeded"). Stand im Cache: 43 von 45 Relationen, 223 Tourrouten (viele Touren teilen sich dieselben Stopps); 99 Tourrouten fehlen noch und lassen sich mit `make routes` nachholen.
- Für Freiburg im Breisgau kennt das Lkw-Netz von ORS keine Route (2009 auch mit Fangradius). Rückfall auf das Pkw-Profil, in der Karte gekennzeichnet.
- Gemini: Ein Aufruf hing ohne Zeitlimit; jetzt 60 s je Anfrage. Ein Lauf mit vier Modellschritten dauerte in der kostenlosen Stufe bis zu 2 Minuten.
- Antworten des Modells enthalten Markdown; die Oberfläche zeigt sie jetzt als Markdown, HTML im Modelltext wird maskiert.
- ECharts-Beschriftungen jetzt im deutschen Zahlenformat.
Gemessener Straßenfaktor aus 43 Relationen: Σ Straße / Σ Luftlinie = 1,265 (Median 1,255) gegen I01 = 1,22. Tour 12: Straßenroute 990,7 km gegen Modell-Tourstrecke 720,1 km (+37,6 %).

## Oberfläche neu geordnet: Schritte, klare Zahlenfelder, Seite Analyse (22.10.2026)
Auftrag: Layout mit Fokus auf Nutzerführung und eindeutige Eingaben; Ergebnisse direkt neben den Eingaben. Entscheidung der Gruppe: Schritte auf einer Seite mit fester Kennzahlenleiste statt Assistent mit Weiter/Zurück; alle Detailtabs auf eine eigene Seite Analyse.
Umsetzung: Seite Eingabe mit Schritt 1 Sendungen erfassen und Schritt 2 Parameter anpassen links, Kennzahlenleiste und Karte rechts, darunter eine Zusammenfassung mit Link zur Analyse. Zahlenfelder mit Beschriftung über dem Feld, Einheit im Feld, Hilfetext mit Standardwert und Tooltip (Typ, Quelle, Zelle aus Assumptions). Anteile (A08, A09, A10) als Prozent, Umrechnung gerundet (`to_display`, `from_display`). Parameter in Gruppen Bahnverlagerung, Bündelung, Kosten, Distanz; geänderte Felder mit Fläche und Text "Geändert". Seite Analyse (`/analyse?tab=...`) mit den sechs bisherigen Tabs, Inhalt unverändert. Beide Seiten teilen den Stand je Browser (`SESSIONS`), die Agent-Spur liegt jetzt in der Sitzung.
Gate: ruff und mypy grün, pytest 151 bestanden (neu `tests/test_ui_units.py`).
Browserprüfung (1440 × 900 und 1024 × 768): A10 = 40 % ergibt CO₂e M3 −42,9 %, Kosten −10,2 %, Lkw-km −51,2 % wie Zeile "Umweg-Zuschlag 40 %" der Sensitivität. Nach Zurücksetzen Referenzabgleich 26 von 26 bestanden. Szenario und Parameter bleiben beim Wechsel zwischen den Seiten erhalten; `/?tour=5` öffnet Tour 5 in der Karte; Agent-Spur aus dem Demo-Modus auf der Seite Analyse sichtbar.
Befunde: Leaflet-Ebenen überdeckten die feste Kennzahlenleiste (jetzt z-index 1100). Unter 1280 px oder 800 px Höhe ist die Leiste nicht fest, sonst verdeckt sie die Karte. Im automatisierten Browser malt Leaflet die Karte beim ersten Laden erst nach einem Scrollen; derselbe Effekt tritt mit dem unveränderten Stand von main auf.

## Gestaltung: weiß, Pastell, professionell (22.10.2026)
Auftrag: ansprechendere, professionelle Optik mit weißer Grundfläche und Pastelltönen. Entscheidung der Gruppe: Designregeln lockern (Pastell je Kennzahl und Schritt, weiche Schatten) und Gesamtpaket 7 sowie CLAUDE.md anpassen; Akzent bleibt Tiefgrün `#1F6F5F`.
Umsetzung: Seite `#FFFFFF`, neue Tokens `--canvas`, `--line-strong`, `--violet`, `--violet-tint`, Tints neu abgestimmt (Mint, Himmelblau, Pfirsich, Lavendel, Butter, Rosé). Kennzahlenkacheln je Ton (CO₂e Mint, Kosten Himmelblau, Fahrzeug-km Pfirsich, Servicegrad Lavendel), Label und Link in der Tonfarbe, Delta-Chip weiß. App-Leiste in einer Zeile mit Marke, Seitennavigation als Pillen, Szenario-Umschalter als Segment auf `--canvas`. Karten Radius 16 px mit weichem Schatten, Eingaben Radius 10 px. Tabellenkopf `--canvas`, Balken mit runden Enden. Feste Farbwerte in Karte und Diagramm durch Tokens ersetzt.
Gate: ruff und mypy grün, pytest bestanden (Kontrasttest mit acht neuen Paaren, alle mindestens 4,5 : 1; knappstes Paar `--info` auf `--info-tint` 4,6 : 1).
Browserprüfung (1440 × 900, 1024 × 768): Kennzahlen unverändert (M3 CO₂e −53,3 %), Referenzabgleich 26 von 26 bestanden, Fokusring bei Tastaturbedienung sichtbar, keine Konsolenfehler.

## Minimaler Website-Look: Editorial-Layout, Geist, Pastellsystem, Animationen (22.10.2026)
Auftrag: Gestaltung wie eine minimale Website (Vorlagen: Agentur- und Portfolio-Seiten), bessere Schrift, übersichtliches Layout. Entscheidungen der Gruppe: Editorial-Abschnitte, Schrift Geist, dezent abgestimmte Pastelltöne, Animationen erlaubt.
Umsetzung: Off-White `#FAF8F5`, Haarlinien statt Karten. Geist 1.8.2 (variabel, SIL OFL) lokal in `src/tk/assets/fonts`, Inter bleibt als Rückfall. Seite Eingabe: feste Leiste (Wortmarke, Seiten-Pillen, kompakte Kennzahlen, CTA), Headline mit dem Ergebnis aus dem Rechenkern je Szenario, Kennzahlenreihe, Abschnitte 01 Sendungen, 02 Parameter (Dreierraster), 03 Karte, Abschluss mit Link zur Analyse. Seite Analyse: Headline, Tabs als nummerierte Pillen. Primäre Schaltflächen als dunkle Pille mit Pfeil. Bewegung: Einblenden der Abschnitte, Einblenden neu berechneter Zahlen, Hover an Pfeilen und Unterstrichen; `prefers-reduced-motion` schaltet alles ab. Kicker ohne Gedankenstrich, die Linie zeichnet CSS. Keine Großschreibung bei Beschriftungen mit CO₂e.
Gate: ruff und mypy grün, pytest 164 bestanden (Kontrasttest mit allen neuen Paaren, knappstes Paar `--info` auf `--info-tint` 4,6 : 1).
Browserprüfung (1440 × 900, 1024 × 768): A10 = 40 % ändert Headline und feste Leiste sofort auf −42,9 % CO₂e, −10,2 % Kosten, −51,2 % Fahrzeug-km; Zurücksetzen und Referenzabgleich 26 von 26 bestanden; kein horizontales Scrollen bei 1024 px; keine Konsolenfehler. Befund: Im automatisierten Browser laufen CSS-Animationen nicht weiter, solange der Tab nicht im Vordergrund ist; Screenshots daher mit reduzierter Bewegung.

## Drei Seiten im siiimple-Stil: Rechnen, Ergebnis, Info (22.10.2026)
Auftrag: Gestaltung nach den weißen Minimal-Websites auf siiimple.com; Hauptseite ohne unnötige Information, Rechnen und Info trennen, Ergebnisse und Karten auf einer Seite, auf die nach dem Rechnen weitergeleitet wird. Entscheidungen der Gruppe: drei Seiten, Parameter nur auf Rechnen, Weiß und Schwarz mit Serif-Akzent.
Umsetzung: Rechnen (`/`) mit 01 Sendungen, 02 Parameter (Hilfetext nur Standardwert, Wirkung und Quelle im Tooltip) und schwebender Leiste (Sendungen, Szenario, CO₂e-Wirkung, "Berechnen"). "Berechnen" öffnet `/ergebnis?tab=karte`. Ergebnis (`src/tk/ui/results_page.py`): Headline, Kennzahlen, Tabs Karte, Sendungen, Touren, Szenarien; Klick auf eine Tour öffnet sie im Tab Karte; `?tour=N`. Info (`src/tk/ui/info_page.py`, vorher `analysis_page.py`): Erklärung (`?k=`), Annahmen und Quellen (neu, alle Parameter aus Assumptions), Prüfungen, Sensitivität, Agent-Spur. `/analyse` leitet auf `/ergebnis`. Instrument Serif 5.3.0 (OFL) lokal für ein kursives Wort je Headline; das Serif-Wort enthält kein tiefgestelltes ₂, weil die Schrift das Zeichen nicht hat. Hintergrund reines Weiß.
Gate: ruff und mypy grün, pytest 164 bestanden.
Browserprüfung (1440 × 900, 1024 × 768): A10 = 40 % zeigt in der Leiste −42,9 %, "Berechnen" öffnet Ergebnis mit −42,9 % und gezeichneter Karte; Tour-Klick und `?tour=5` öffnen die Tour; "Wie berechnet?" öffnet Info mit der Kennzahl; Prüfungen 26 von 26 bestanden; Annahmen 47 Parameter; Agent-Spur aus dem Demo-Modus; kein horizontales Scrollen; keine Konsolenfehler. Befunde: Button in der Leiste brach bei 1024 px um (jetzt nicht schrumpfbar); halbtransparente Kopfzeile ließ Inhalt durchscheinen (jetzt deckend).

## README mit neuen Bildschirmfotos (22.10.2026)
Auftrag: Repository auf GitHub pushen und die Darstellung des Repositorys mit besseren Bildern aller Seiten aktualisieren.
Umsetzung: Alle Bilder in `docs/images` neu aufgenommen im weißen Drei-Seiten-Design, mit doppelter Pixeldichte (2880 px breit) und auf den relevanten Ausschnitt zugeschnitten: Ergebnis mit Karte, Relation Stuttgart > Mainz, Tour 12, Straße gegen Luftlinie, Erklärung, Szenarien, Assistent mit echter Gemini-Antwort, neu Rechnen, Prüfungen und zwei Smartphone-Ansichten (390 px). Farben auf 256 reduziert, Dateigröße etwa halbiert. README: Übersicht der drei Seiten als Bildreihe, Abschnitt "Auf dem Smartphone", Schriften korrigiert (Geist, Instrument Serif, Rückfall Inter).
Gate: ruff und mypy grün, pytest 164 bestanden.
Befund: Der Assistent braucht mit Gemini bis zu 80 s für eine Antwort; die Oberfläche zeigt so lange "Agent arbeitet".

## Karte Phase 1: Vorher/Nachher vergleichbar (23.10.2026)
Auftrag: Audit der Kartenansicht; Vorher und Nachher sahen gleich aus. Plan mit sechs Phasen von der Gruppe freigegeben (Routenvergleich, Farbcodierung, eigene Gruppen, Open-Source-Bausteine).
Befund: Bei Szenario Ist zeichnete die rechte Karte erneut Ist. Bei M2 und M3 maß die Linienbreite links Sendungen und rechts tkm, also zwei verschiedene Größen.
Umsetzung: Bei Ist zeigt die rechte Seite einen Hinweis statt einer Kopie. Linienbreite links und rechts jetzt Lkw-km je Relation mit gemeinsamem Maximum; die Bahnlinie zeigt die verlagerten Lkw-km. Tooltip mit Lkw-Fahrten und Lkw-km Ist gegen Plan. `RelationView` nutzt `relation_detail`, damit es keine zweite Rechenlogik gibt. Fehler behoben: `set_visibility` auf `ui.leaflet` löschte die von Leaflet gesetzten Klassen, die Karte blieb danach ohne Kacheln; jetzt wird ein umschließender Container umgeschaltet.
Gate: ruff und mypy grün, pytest 169 bestanden (neu: kein Nachher bei Ist, Σ Lkw-km je Relation = Kennzahl Fahrzeug-km für Ist, M2, M3, gemeinsame Breitenskala).
Browserprüfung (1400 × 1000): M3 zeigt dünnere Lkw-Linien und gestrichelte Bahn, Ist zeigt den Hinweis, Wechsel Ist zu M2 zeigt die rechte Karte mit Kacheln und gleichem Ausschnitt.

## Karte Phase 2: Farbcodierung und Lesbarkeit (23.10.2026)
Auftrag: Linien farbcodiert und zuordenbar, bestehende Karten behalten.
Umsetzung: Linienfarbe je Startort (fünf Töne, Startorte alphabetisch), Bahn über das Strichmuster. Umschalter "Farbe nach: Startort | Szenario"; "Szenario" zeigt die bisherigen Farben Ist, Lkw, Bahn. Relationen als Bézier-Bögen $P(t)=(1-t)^2A+2t(1-t)C+t^2B$ (Lkw Bogenhöhe 0,12, Bahn 0,24), damit Linien aus demselben Startort und Lkw und Bahn einer Relation nicht übereinander liegen. Startorte als farbige Punkte mit Namen, Ziele als kleine Punkte mit Namen. Filter "Alle Startorte | Mannheim | Stuttgart | Karlsruhe". Hervorhebung ausgewählter Relationen vorbereitet (übrige Linien Deckkraft 0,15). Knoten-Kanten-Ansicht nutzt dieselben Linien.
Abweichung vom Plan: Leaflet.PolylineOffset und Leaflet.TextPath nicht eingebunden. Die Bögen trennen Lkw und Bahn bereits, und die Beschriftung leisten Leaflet-Tooltips; damit entfällt eine Abhängigkeit, und die Knoten-Kanten-Ansicht bleibt deckungsgleich.
Gate: ruff und mypy grün, pytest 184 bestanden (neu: Farben Startorte und Auswahl mindestens 3 : 1 gegen Kachel und Weiß, Bogen beginnt und endet an den Knoten, Filter, Hervorhebung).
Browserprüfung (1400 × 1000): M3 mit allen Startorten und nur Stuttgart, Knoten-Kanten und zurück zur Karte mit geladenen Kacheln, keine Konsolenfehler.

## Karte Phase 3: Differenzansicht (23.10.2026)
Auftrag: Vorher und Nachher auf einer Karte vergleichen, ohne die Nebeneinander-Ansicht zu ersetzen.
Umsetzung: Umschalter "Nebeneinander | Differenz | Knoten-Kanten", Standard bleibt Nebeneinander. Differenz: eine Karte (520 px), je Relation ein heller Ist-Bogen (Breite Ist-Lkw-km), darüber der Plan-Bogen (Breite Plan-Lkw-km) in der Farbe seiner Veränderungsklasse: weniger km grün, unverändert grau gepunktet (Änderung unter 0,5 %), mehr km rot; Bahn blau gestrichelt mit der verlagerten Lkw-km als Breite. Startort-Filter und Hervorhebung wirken auch hier. Bei Ist erscheint ein Hinweis.
Gate: ruff und mypy grün, pytest 186 bestanden (neu: Veränderungsklassen, Differenz mit 45 Ist-Bögen und je Bahnrelation einem Bahnbogen).
Browserprüfung (1400 × 1000): Differenz bei M3 mit allen Startorten, Kacheln geladen.

## Karte Phase 4: Routenvergleich mit Varianten (23.10.2026)
Auftrag: Routen auswählen und einzeln mit Fahrzeugalternativen und Bahn vergleichen, sodass sofort sichtbar ist, was anders ist.
Umsetzung: `route_options` in `src/tk/compare.py` rechnet je Relation Ist, jede Lkw-Klasse für alle Sendungen (je Sendung $n_v=\max(1,\lceil p/p_v\rceil,\lceil kg/kg_v\rceil)$, summiert; Kosten Modell mal C04), Bahn für alle Sendungen (K2.12, Kosten $K(1+A_{07})$, Zusatzlaufzeit A05, Grund der Ablehnung durch die Bahnprüfung) und Plan M2 und M3 aus `relation_detail`. Neues Modul `src/tk/ui/route_compare.py`: Auswahl von bis zu acht Routen über Liste oder Klick auf eine Linie, farbige Chips, Farbe je Route in Karte, Diagramm und Tabelle gleich und beim Entfernen anderer Routen stabil. ECharts-Balken CO₂e und Kosten in Prozent von Ist (kurze und lange Relationen auf einer Skala), Tabelle je Route mit Minimum je Spalte, Sankey "Verbleib der Sendungen" (Lkw einzeln, Sammeltour, Bahn) je Route oder ohne Auswahl je Startort. Auswahl in der Adresse `?routen=70173-55116,…`. Demo-Skript ergänzt.
Befund: Die Ist-Kosten nutzen die eingegebene Fracht, wo vorhanden; die Fahrzeugklassen-Varianten können nur Modellkosten zeigen. Deshalb kann "Alle mit Sprinter" günstiger als Ist erscheinen (Mannheim > Hamburg). Die Erklärung unter der Tabelle nennt die Kostenbasis.
Gate: ruff und mypy grün, pytest 194 bestanden (neu: Ist-Zeile gleich `relation_detail`, gewählte Klasse je Sendung ergibt Ist-km und Ist-CO₂e exakt, Bahn mit Grund, Summe Plan-CO₂e über alle Relationen gleich Kennzahl M2 und M3, URL-Kodierung, Balken in Prozent, Sankey zählt jede Sendung einmal und 551 Bahnsendungen in M3, stabile Farben).
Browserprüfung (1400 × 1000): Direktlink mit zwei Routen, Klick auf Karlsruhe > Berlin fügt die dritte hinzu und aktualisiert die Adresse, Entfernen per Chip.

## Karte Phase 5: Bündelung automatisch und eigen (23.10.2026)
Auftrag: Gruppen wie bisher automatisch bilden und zusätzlich für frei gewählte Routen; Bündelung an einem Tag oder über mehrere Tage, als Option wählbar.
Umsetzung: Im Routenvergleich Abschnitt "Bündelung der gewählten Routen" mit Umschalter "Automatisch | Eigene Gruppe". Automatisch listet die Excel-Touren mit Sendungen der gewählten Routen und öffnet sie in der Tourenansicht. Eigene Gruppe: `custom_bundle` in `src/tk/compare.py` bildet Touren nur aus Kopien der Sendungen der gewählten Relationen mit derselben Tourbildung (`assign_groups`, `build_tours`: Next-Fit, Tour-km $d_{\max}(1+A_{10}(s-1))$, Entscheidung K2.15). Bündelungsregel "Gleicher Tag" oder "Zeitfenster" mit Regler 1 bis 5 Tage; das Datum wird dafür auf Blöcke von $w+1$ Tagen gerastert, $\lfloor \text{Datum}/(w+1)\rfloor(w+1)$ (neuer Parameter `window_days` in `assign_groups`, Standard 0 = Excel unverändert). Tabelle Ist, Automatisch, Eigene Gruppe mit Lkw-Fahrten, Lkw-km, CO₂e, Kosten und Δ CO₂e; Servicefolge als maximale und mittlere Verschiebung (Sendung wartet bis zum letzten Versandtag ihrer Tour); Hinweis bei mehreren Startorten. Eigene Touren auf einer Karte, gezeichnet mit `draw_tour` (aus der Tourenansicht herausgezogen, Verhalten unverändert).
Befund: "Gleicher Tag" mit allen 15 Relationen eines Startorts ergibt exakt die Excel-Touren (106 gebündelt, CO₂e gleich). Teilmengen bündeln schlechter als die Excel, weil Partner fehlen; das Zeitfenster gleicht das aus (Stuttgart nach Mainz, Frankfurt und Köln, M3: Excel 10.252,7 kg, eigene Gruppe gleicher Tag 10.790,4 kg, Zeitfenster 2 Tage 9.640,5 kg bei bis zu 2 Tagen Verschiebung).
Gate: ruff und mypy grün, pytest 199 bestanden (neu: gleicher Tag reproduziert Excel für M2 und M3, Ergebnis der Excel unverändert, Zeitfenster senkt Lkw-km bei Verschiebung bis zum Fenster, getrennte Startorte).
Browserprüfung (1400 × 1000): drei Stuttgart-Routen, Eigene Gruppe mit gleichem Tag und Zeitfenster, Karte der eigenen Tour.

## Phase 6: Open-Source-Bausteine jenseits der Karte (23.10.2026)
Auftrag: von der Gruppe gewählte Repositories einbinden: Excel automatisch nachrechnen (formulas oder pycel), Eingabeschemas (pandera), Sensitivität (SALib), Browser- und Snapshot-Tests (pytest-playwright, syrupy).
Umsetzung: `src/tk/sensitivity.py` mit Morris-Screening über elf stetige Parameter, $\mu^*_i=\frac1r\sum_j|EE_i^{(j)}|$ und $\sigma_i$; Bandbreiten mit Begründung in `data/sensitivity_bounds.json` (A01 300 bis 700 km, A10 0,1 bis 0,3, I01 1,1 bis 1,4, sonst fachlich oder ±20 %). `scripts/make_sensitivity.py` (`make sensitivity`, 240 Rechnungen, etwa 35 s) speichert `data/reference/sensitivity_morris.json`. Info, Tab Sensitivität: unter der Excel-Tabelle Tornado-Diagramm ($\mu^*$ und $\sigma$) je Zielgröße (Δ CO₂e M3, Δ Kosten M3, Servicegrad M3), Tabelle mit Bandbreite, Intervall und Begründung, "Für den aktuellen Stand neu rechnen". Ergebnis Beispieldaten: stärkster Treiber für CO₂e und Servicegrad ist A01, für Kosten A10. Browsertests `tests/e2e/test_browser.py` (Marker `e2e`, `make e2e`): Ist-Hinweis und Kacheln nach Wiedereinblenden, Bahn gestrichelt in M3, Routenauswahl per Adresse, Klick und Chip, eigene Gruppe mit gleichem Tag und Zeitfenster. Snapshots `tests/test_snapshots.py` für Linien, Differenz, Knoten-Kanten, Varianten und eigene Bündelung.
Verworfen nach Prüfung: formulas scheitert beim Laden an einem dynamischen Namensbereich (`PLZ_Orte!$A$6:INDEX(…)`); pycel lädt, gibt ohne Neuberechnung nur gespeicherte Werte zurück und bricht beim Neuberechnen ab (openpyxl-Namens-API, Tabellenbezüge wie `i_CO2Plan` unbekannt). Beide Pakete entfernt; `expected.json` bleibt die Referenz aus der Excel. pandera entfernt: der Code hat keine pandas-Grenze, die Eingabeprüfung ist Excel-Spalte I in `checks.py`. Kein CI-Job für Browsertests, weil die Excel nicht im Repository liegt und alle Browsertests dort übersprungen würden.
Korrektur: Der Eintrag zu Phase 5 enthielt ein Wort aus der Platzhalterliste und ließ `test_no_placeholders` fehlschlagen (im Commit zu Phase 5 enthalten); umformuliert.
Gate: ruff und mypy grün, pytest 207 bestanden, Browsertests 4 bestanden.

## Redesign TK. TourKlima: Startseite, volle Breite, geführter Ablauf (23.10.2026)
Auftrag: Website nach Squarespace „Popular Designs“ und Lovable-Templates auditieren, professionell wie eine Routenoptimierungs-Website gestalten, volle Bildschirmbreite nutzen, Landing Page mit Marke ergänzen, Auswertungen und Info-Seite erhalten. Vorgabe nach Rückfrage: heller White-Mode bleibt, feine Schriftabstufung, keine Blöcke ohne Aufgabe.
Audit: `docs/UX_Audit.md` (P1: kein Einstieg, Inhalt auf 1280 px begrenzt; P2: Leiste verdeckt Inhalt, keine Orientierung im Ablauf, Marke fehlt).
Umsetzung: Marke „TK. TourKlima“ (`BRAND` in `ui/layout.py`). Neue Startseite `ui/landing_page.py` auf `/` mit Headline, zwei Einstiegen, Knoten-Kanten-Netz der Beispieldaten (Vorher Ist, Nachher M3), Kennzahlen M3 gegen Ist, Ablauf, Funktionen, Methodik; alle Zahlen aus `BaseData.result`. Rechnen zieht nach `/rechnen` und erhält ab 1100 px eine mitlaufende Zusammenfassung statt der schwebenden Leiste. Kopfzeile mit Hauptaktion rechts und Haarlinie nach dem Scrollen, Schrittleiste auf Rechnen, Ergebnis und Info, vierspaltiger Footer mit Attribution. Ergebnis mit mitlaufender Werkzeugleiste (Szenario, Status, Parameter ändern), Karten wachsen mit der Fensterhöhe. Info mit Seitennavigation links. Neues Token `--text-soft` (9,6 : 1 auf Weiß) für Fließtext. Schaltflächen reagieren auf Hover, Druck und Rechnung (`is-loading`, `aria-busy`).
Befund: Die schwebende Leiste stand schon vorher rechts versetzt, weil ihre Einblendanimation das `translateX(-50 %)` überschrieb; jetzt zentriert über `left`, `right` und `margin`. Die Knoten-Kanten-Grafik wird nun mittig gezeichnet, deshalb ist der SVG-Snapshot neu erzeugt.
Gate: ruff, ruff format und mypy grün, pytest 210 bestanden, Browsertests 4 bestanden.
Browserprüfung (1024, 1440, 1920 px): kein horizontales Scrollen, Start mit Beispieldaten öffnet das Ergebnis mit Karte, Zusammenfassung und Leiste je nach Breite.

## README-Bilder neu und Smartphone-Ansicht (23.10.2026)
Auftrag: alle Bilder der README an das neue Design anpassen.
Umsetzung: Alle zwölf Bilder in `docs/images` neu aufgenommen, Desktop 1440 px mit doppelter Pixeldichte, Smartphone 390 px mit dreifacher Dichte; Assistent im Demo-Modus (aufgezeichneter Ablauf, kein Aufruf an Gemini).
Befund: Unter 700 px war die Kopfzeile mit vier Links und Hauptaktion breiter als der Bildschirm (Seite 449 statt 390 px breit, herausgezoomt), die Schrittleiste brach in drei Zeilen. Neu: Hauptaktion und Schrittstatus unter 700 px ausgeblendet, Leiste "Berechnen" zeigt nur die CO₂e-Wirkung, Umschalter dürfen umbrechen. Seitenbreite jetzt 390 px auf Start, Rechnen, Ergebnis und Info.
Gate: ruff, ruff format und mypy grün, pytest 210 bestanden.

## Benutzerhandbuch für Einsteiger als LaTeX (23.10.2026)
Auftrag: kompletter User Guide der Website für Laien, als kopierbarer LaTeX-Code mit Bildschirmfotos, auf denen die gemeinten Elemente je nach Kontext umkreist und nummeriert sind.
Umsetzung: `docs/handbuch/handbuch.tex` (scrreprt, pdfLaTeX, Overleaf-tauglich) mit 13 Kapiteln und Anhang: Begriffe, Start, Orientierung, Sendungen erfassen, Parameter, Ergebnis, Detailansichten, Tabellen, Info-Seite, Export in die Excel, Smartphone, Probleme und Lösungen, Formeln, Kurzreferenz. 19 Bilder in `docs/handbuch/bilder` frisch aufgenommen (Playwright, Desktop 1440 px doppelte Dichte, Smartphone 390 px dreifache Dichte). Markierungen sind gemessen, nicht geschätzt: je Element `getBoundingClientRect()` auf Bildkoordinaten 0 bis 1 umgerechnet und als TikZ-Overlay gesetzt, Ellipse (`\kreis`) für Knöpfe und kleine Elemente, abgerundeter Rahmen (`\rahmen`) für Tabellen, Karten und Blöcke; Nummern-Plaketten mit Legende unter jedem Bild.
Befund: Nach einem Klick auf einen Ergebnis-Reiter blieb die Maus darüber, der aktive Reiter wirkte im Bild leer; vor der Aufnahme wird die Maus weggeführt. Der Assistent wurde nicht live aufgerufen (keine Anfrage an Gemini), das Bild zeigt den Freitext mit Vorlage vor dem Senden.
Gate: Vorschau aller Markierungen mit denselben Koordinaten gerendert und geprüft; keine Gedankenstriche, keine Auslassungspunkte, keine Zeichen außerhalb Latin-1 im Text. PDF lokal mit Tectonic 0.17 (Homebrew) kompiliert: `docs/handbuch/handbuch.pdf`, 36 Seiten, keine Fehler, keine Overfull-Warnungen, keine fehlenden Zeichen. Befund dabei: Tectonic arbeitet mit XeTeX, die pdfLaTeX-Schrift setzte ß als SS; die Präambel wählt jetzt per `iftex` unter XeTeX TeX Gyre Heros (fontspec), unter pdfLaTeX (Overleaf) weiter Helvetica.

## Redesign: geführter Ablauf, warm-editorial, Erklärungen auf eigener Seite (02.11.2026)
Auftrag: natürliche Website, die die Kernnutzung ohne Erklärungen zeigt; Schritt-für-Schritt-Führung, wann was einzugeben ist; Erklärungen auf einem eigenen Tab; Hero und Struktur wie eine echte Website. Nach Rückfrage: ein Schritt je Ansicht, neue Farb- und Schriftwelt, open-design (nexu-io) und typeui (bergside) einbinden, beide ohne Daemon oder gehosteten Dienst.
Umsetzung: Paket „warm-editorial“ aus open-design unverändert nach `docs/design-system` (Commit 5a0c477, Apache 2.0), Projektergänzungen nur in `tk-overrides.css` mit Begründung je Wert; `ui/theme.py` liest beide Dateien, im UI-Code stehen keine Farbwerte mehr. typeui `skills/fundamentals` als Projekt-Skill `.claude/skills/typeui-fundamentals` (Commit efc5f21, MIT), eigener Skill `design-system-tourklima` nach dem typeui-Blueprint mit QA-Checkliste, Marketing-Wireframes als Vorlage in `docs/design-system/typeui-prompts`. Herkunft in `PROVENANCE.md`. Seiten: Start mit Hero, Netz, Kennzahlen, drei Schritt-Karten und Schluss-Aktion; Planer (`/rechnen?schritt=1..3`) als Wizard mit Stepper, Auswahlkarten für die Eingabeart, Prüfschritt mit fehlerhaften Zeilen und Entfernen, Regeln mit drei Hauptwerten und „Weitere Regeln“, feste Leiste mit Zurück, Live-Wirkung und Weiter (gesperrt ohne gültige Sendung, Grund als Text); Ergebnis mit Kernzahl, Szenario-Umschalter, Kennzahlkarten mit Link „Herleitung“, eine Tab-Ebene (Karte, Touren, Straße, Szenarien, Sendungen), Kartenmodi im Menü „Ansicht“, Abschlussleiste mit „Regeln ändern“ und Export; So funktioniert's (`/info`) mit Ablauf, Funktionen, Methodik und Fragen (alle von Start, Planer und Karte entfernten Erklärungen), Kennzahlen, Annahmen, Prüfungen, Sensitivität, Assistent-Protokoll.
Abweichungen vom Paket: `--muted` und `--success` für 4,5 : 1 abgedunkelt; Datenfarben für Ist, Lkw, Bahn, Servicegrad ergänzt; Ist nicht mehr im Markenbraun. `tokens.css` ist kanonisch und weicht von der Prosa in `DESIGN.md` ab (Akzent #9b5b32 statt #C0512F, Georgia und Inter statt GT Sectra und Söhne).
Befunde: Quasar liegt in einer Cascade-Layer, deshalb gewinnt dessen `!important` gegen jedes eigene `!important`; Outline-Schaltflächen nutzen jetzt die Quasar-Farbe `dark` (= `--text`), der Hover der Primäraktion dunkelt per Inset-Schatten ab. Pfeile in Schaltflächen standen im zugänglichen Namen („Weiter →“); jetzt `content: "→" / ""`. Die Routenauswahl schrieb die Adresse immer mit `tab=karte`; jetzt bleibt der aktive Tab in der Adresse. Das Flussdiagramm im Relationsdetail nutzte einen Farbverlauf; jetzt Zielfarbe.
Gate: ruff, ruff format und mypy grün; pytest 218 bestanden (neu `test_design_tokens.py`: Paket vorhanden, Overrides auflösbar, kein Hex im UI-Code; Kontrastwerte auf die neuen Tokens umgestellt; Snapshot neu erzeugt, mit maskierten Farben zeilengleich, also nur Farben geändert); Browsertests 4 bestanden. Rechenkern und Referenzabgleich unverändert.
Browserprüfung (1440 und 390 px): Start, Planer mit leerem Bestand (Weiter gesperrt), Einfügen einer gültigen und einer fehlerhaften Zeile, Prüfen, A01 auf 400 km, Berechnen, Ergebnis mit geänderter Regel; Touren mit Tour 12, Herleitung, Fragen; keine horizontale Scrollleiste, Touch-Ziele mindestens 44 px. README-Text und alle zwölf Bilder in `docs/images` neu.
Offen: Das Benutzerhandbuch `docs/handbuch` beschreibt noch die frühere Oberfläche (Bilder und Markierungen).

## Planer als eine Seite mit Begleitweg (02.11.2026)
Auftrag: animierter Begleitweg, der beim Scrollen durch die Aufgaben führt; bessere Struktur, Zusammengehöriges auf eine Seite. Vorher am selben Tag: volle Bildschirmbreite (Abweichung 4 in `tk-overrides.css`).
Entscheidung nach Rückfrage: Planer mit 01 Sendungen, 02 Prüfen, 03 Regeln und 04 Ergebnis im Überblick auf einer Seite; Detailanalyse bleibt auf `/ergebnis`. Linie zeichnet sich mit, gesperrte Abschnitte gedimmt, nach Weiter sanftes Scrollen.
Umsetzung: `ui/journey.py` mit der reinen Funktion `stage_states` (ohne gültige Sendung nur 01 offen, sonst der erste nicht erledigte Abschnitt aktiv) und der Komponente `Journey` (Knoten, Linie, `inert` für gesperrte Abschnitte, Skript für die Füllung je Frame bis zur Bildschirmmitte, begrenzt auf den erreichten Knoten). `ui/result_summary.py` mit Kernzahl und Kennzahlkarten für Planer und Ergebnis. Planer ohne feste Leiste und ohne Stepper; jeder Abschnitt hat eine eigene Aktion, nur die des aktiven Abschnitts in Markenfarbe. `?schritt=n` zählt die Schritte davor als erledigt und scrollt hin. Stepper nur noch auf `/ergebnis`.
Befund: Der erste Entwurf von `scroll_to` setzte `}}` außerhalb des f-Strings und erzeugte einen Syntaxfehler im Browser; korrigiert. Erfolgsmeldung nannte „2266 Sendung(en)“; jetzt mit Tausenderpunkt und Einzahl oder Mehrzahl.
Gate: ruff, ruff format und mypy grün; pytest 222 bestanden (neu `tests/test_journey.py`); Browsertests 4 bestanden.
Browserprüfung (1440 und 390 px): Laden mit 01 aktiv und 02 bis 04 gedimmt; Weiter scrollt zu 02, Linie bis Knoten 2; über 03 zu 04 mit Kernzahl, Kennzahlen und Netz; `?schritt=4` springt direkt zu 04; „Alle Sendungen entfernen“ sperrt 02 bis 04, Linie läuft auf 0 zurück; keine horizontale Scrollleiste. README-Text und Bilder neu.

## Ruhigere Oberfläche: Schrift, keine Rahmen, Planer Schritt für Schritt, animierte Startkarte (02.11.2026)
Auftrag: Oberfläche einfacher und minimalistischer; Ergebnis im Planer nicht vorab zeigen; ein Schritt öffnet sich erst nach dem vorigen; bessere Karte auf der Startseite; schönere Schrift; keine Rahmen um Kästen.
Entscheidung nach Rückfrage: Instrument Serif und Geist (lagen bereits bei), animierte SVG-Karte statt Video.
Umsetzung: `tk-overrides.css` Abweichung 5 (`--font-display`, `--font-body`, `--elev-ring: none`). Kennzahlen als vier freie Spalten unter einer Haarlinie, Delta als farbiger Text statt Pille, Status ohne Fläche. Planer: gesperrte Abschnitte zeigen nur Nummer und Titel, Hinweis „Erst Schritt n abschließen“ entfällt; Schritt 4 baut Kernzahl, Kennzahlen und Karte erst, wenn er offen ist, und räumt sie beim erneuten Sperren ab. Startseite: `svg_story` in `ui/map_view.py` auf dem Umriss Deutschlands (Natural Earth, gemeinfrei), beschriftet nur Startorte und fünf Ziele; in 12 s blenden Einzelfahrten aus, gebündelte Touren zeichnen sich ein, Bahn und Einsparung erscheinen; ohne Bewegung und im Planer steht das Nachher-Bild. Vorher/Nachher-Umschalter und Kartenrahmen entfallen, „Ablauf“ als nummerierte Liste ohne Karten.
Gate: ruff, ruff format und mypy grün; pytest 222 bestanden.
Browserprüfung (1440 px): Start mit Karte und reduzierter Bewegung; Planer beim Laden nur Schritt 1 offen, Schritt 4 ohne Zahlen im DOM; Klick durch 1 bis 3 öffnet 4 mit Ergebnis. Schriften Geist und Instrument Serif geladen.

## Inter, Weiß und Pastellbraun, zentriert und kleiner skaliert (02.11.2026)
Auftrag: Inter als Schrift, minimalistisch und überschaubar, Farben Weiß und Pastellbraun, Überschriften normal und ordentlich statt fett, zentriert, Größen wie in den Vorlagen der Gruppe.
Entscheidung nach Rückfrage: Hero zentriert mit Karte darunter, weiße Flächen mit weichem Schatten, Grün und Blau nur gedämpft für Kartenlinien.
Umsetzung: `tk-overrides.css` Abweichungen 4 und 5 neu (Breite 1120 px, Inter, `--bg` #f7f2ec, `--surface` #ffffff, `--brand` #7d6048, `--elev-soft`, gedämpfte Kartenfarben). `theme.py`: Überschriften Inter 500, kleinere Skala, Seitenkopf, Abschnittstitel, Kennzahlen, Ergebniskopf und Ablauf zentriert, Abschnitte als weiße Flächen, Deltas neutral mit Vorzeichen, Schaltflächen 46 px. Startseite als eine zentrierte Spalte.
Befund: `--brand` #8b6b4f erreichte auf der Seitenfläche nur 4,37 : 1; jetzt #7d6048 (5,2 : 1, auf Weiß 5,8 : 1). Dokumentierte Kontrastwerte in `test_contrast.py` angepasst; Snapshots neu erzeugt, mit maskierten Farben zeilengleich, also nur Farben geändert.
Gate: ruff, ruff format und mypy grün; pytest 222 bestanden.
Browserprüfung (1440 und 390 px): Start, Planer (Schritt 4 ohne Zahlen bis Schritt 3 erledigt), Ergebnis; nur Inter geladen; keine horizontale Scrollleiste.

## Design-Skills installiert, Neugestaltung nach taste-skill (02.11.2026)
Auftrag: Skills aus acht Repositorien installieren (taste-skill, dembrandt, design-extract, react-bits, gsap-skills, playwright-cli, impeccable, transitions.dev); die Seite soll nicht mehr nach KI aussehen; Pastellbraun verworfen, eigenes Design; neue Schrift, Icons neu, Startseite ohne doppelte Information, Logo und Marke neu. Der verlinkte Indie-Hackers-Artikel war nicht lesbar (HTTP 403); nach Rückfrage gelten die Regeln von taste-skill und impeccable.
Installation: Klone in ~/.claude/skill-repos, Symlinks in ~/.claude/skills (design-taste-frontend = taste-skill v2, alte Fassung nach skill-repos/_backup verschoben; impeccable; gsap-core, -timeline, -scrolltrigger, -performance, -plugins, -utils; playwright-cli; extract-design; transitions-dev, -polish, -ui-generation, -agent). dembrandt (CLI über npx) und react-bits (React-Bibliothek) als Referenz geklont, keine Skills.
Richtung: taste-skill draw.mjs, Sektor saas, gewählt "The quiet instrument" (Zurückhaltung, genaue kleine Demonstrationen), Palette "Navy on white", Schrift Jost; App-Blatt "Accent ladder" (analytics). Neu gezogen: die Rahmenform der App-Seiten (Seitenleiste statt Kopfzeile), weil vier Seiten und ein einseitiger Planer keine Seitenleiste tragen; die Anzeigeschrift in Gewicht 500 und Satzanfang groß statt 700 Versalien, weil die Richtung mittleres Gewicht verlangt und die Gruppe normale statt fette Überschriften wollte.
Umsetzung: Tokens in tk-overrides.css (Abweichung 5 neu), Jost variabel lokal, Lucide-Icons (ui/icons.py) statt ✓, → und Quasar-Material-Glyphen, Marke in ui/brand.py mit Favicon, Kopf- und Fußzeile neu (eine Zeile, Attribution sichtbar, Bildnachweise auf /info), Kicker und 01/02-Nummern entfernt. Startseite neu: Fotos der Rangierbahnhöfe Mannheim und Kornwestheim mit Überblendung, Leiste in der Bildmitte, die zur Kopfzeile andockt; dunkles Feld mit fünf echten Ausschnitten (Karte, Tour 47, Karlsruhe nach Hamburg, Eingabe prüfen, Distanz); Zahlenzeilen mit Umschalter M2/M3; drei Schritte mit festgehaltenem Ausschnitt; Rechengrundlagen; Satz mit Aktion neben einem Güterzug-Film. Jede Zahl steht einmal.
Gates: taste-skill inspect.mjs auf / ohne FAIL (2 begründete WARN: der gezogene Karussell-Streifen und die Leiste über den Fotos sind Vorgaben des Blatts), --app auf /rechnen ohne Befund, /ergebnis 1 begründete WARN (Ergebniszahl 40 px als h1), /info 1 WARN (ungleiche Kartenhöhen statt leerer Bänder). impeccable detect auf allen vier Seiten ohne Befund. ruff, ruff format, mypy grün; pytest 221 bestanden (ein Kontrastpaar weniger: Tangerine ist keine Schrift mehr); Snapshots neu, mit maskierten Farben zeilengleich.
Offen: transitions-agent fix braucht eine Lizenz des Anbieters und wurde nicht ausgeführt; Fotos und Bildnachweise vor einer Veröffentlichung prüfen.

## Startseite ohne Hintergrundfoto, Ausschnitte untereinander (02.11.2026)
Auftrag: Hintergrundfoto im Hero entfernen, Hero mit Logo behalten; waagerechtes Scrollen durch senkrechte Anordnung ersetzen.
Umsetzung: Leiste über dem Foto und Überblendung entfernt; Kopfzeile mit Logo und drei Links; Hero mit Zeichen, Titel "Transportplanung, die Fahrten bündelt.", einem Satz (einzige Stelle für -53,3 % CO2e), einer Aktion und der animierten Karte der Beispieldaten (ohne eigene Beschriftung, `svg_story(captions=False)`). Das dunkle Feld zeigt Tour 47, Karlsruhe nach Hamburg, Eingabe prüfen und Distanz untereinander, je mit Name und Satz; die Karte steht nur noch im Hero. Hero-Fotos nicht mehr verwendet (Dateien bleiben liegen), Bildnachweise entsprechend gekürzt.
Gates: taste-skill inspect ohne FAIL, impeccable detect ohne Befund, pytest 221 bestanden.

## Planer ohne eigenes Ergebnis, Startseite ohne Archivfoto (02.11.2026)
Auftrag: das Foto bei "Was sich ändert" passt nicht, ersetzen oder weglassen; im Planer bei Schritt 4 direkt zum Ergebnis weiterleiten, damit nichts doppelt erscheint.
Umsetzung: Archivfoto entfernt, Überschrift und Umschalter links, Zahlenzeilen rechts. Planer hat nur noch drei Abschnitte (Titel "In drei Schritten zum Transportplan"); "Ergebnis zeigen" in Schritt 3 wartet eine laufende Rechnung ab und öffnet /ergebnis?tab=karte; /rechnen?schritt=4 leitet ebenso weiter. Export bleibt auf /ergebnis. Ablauftext auf /info angepasst.
Gates: ruff, mypy grün, pytest 221 bestanden; taste-skill inspect / ohne FAIL (1 WARN: nur ein echtes Bild, bewusst), --app /rechnen ohne Befund.

## Startseite erklärt allgemein, Szenarien nebeneinander (02.11.2026)
Auftrag: Beschreibungen auf der Startseite allgemein statt anhand der Beispieldaten; bei "Was sich ändert" kein Umschalter, sondern eine Erklärung mit kurzen Fällen nebeneinander.
Umsetzung: Hero-Satz allgemein; "Was sich ändert" mit einem Satz und den drei Szenarien Einzelversand, Bündelung, Bahn und Bündelung nebeneinander, je mit Schema (SVG aus Tokens), Erklärung und kurzem Fall (vier Sendungen); "So entsteht der Plan" mit drei allgemeinen Schritten ohne Datenausschnitt; dunkles Feld "Was der Planer prüft und rechnet" (Eingabe, Distanz, Emissionen, Kosten und Service) mit den Rechengrundlagen. Datenausschnitte, Zahlenzeilen und Skript entfernt; die Karte im Hero ist als Schema beschriftet. Regel in CLAUDE.md angepasst: Startseite erklärt allgemein.
Gates: ruff, mypy grün; pytest grün. taste-skill inspect meldet few-pictures (zwei Bilder statt vier); bewusst, weil Fotos auf Wunsch entfernt wurden und die Schemata gezeichnet sind.

## Hero-Animation, Logo links, "Jetzt testen" (02.11.2026)
Auftrag: Fläche und Bildunterschrift der Karte im Hero entfernen; stattdessen eine auffällige Demo-Animation in Schleife, die nicht die echten Daten zeigen muss; Logo und Text der Fußzeile ganz links; Hero-Aktion heißt "Jetzt testen".
Umsetzung: `DEMO` in ui/landing_page.py zeichnet je Durchlauf ein zufälliges Netz auf einem leisen Punktraster: zwei bis drei Depots, Einzelfahrten mit mitlaufenden Punkten, danach Touren je Depot als Schleife in Winkelfolge und gestrichelte Bahnstrecken mit Paketen, Depots pulsieren; nach 9 s Überblendung zu einem neuen Netz, Pause im verborgenen Tab, ohne Bewegung ein Standbild. Farben aus den Tokens. Kopfzeile aller Seiten und Fußzeile der Startseite mit 24 px Rand links statt zentrierter Breite.
Gates: ruff, mypy grün, pytest 221 bestanden. taste-skill meldet few-pictures und focal-point, impeccable meldet "Shape-assembled illustration": bewusst, weil Fotos auf Wunsch entfernt sind und die gezeichnete Animation ausdrücklich gewünscht ist.

## Video ersetzt, Schritte nummeriert (02.11.2026)
Auftrag: Video bei "Mit eigenen Sendungen" entfernen und durch etwas Ansprechenderes ersetzen; "So entsteht der Plan" mit sichtbarer Reihenfolge und unterstrichenem Titel.
Umsetzung: statt des Films eine kleine Szene in CSS: die Datei "sendungen.xlsx" fällt in den Planer, drei Balken (Einzelversand, Bündelung, Bahn und Bündelung) wachsen in einer Schleife von 6 s; ohne Bewegung steht der Endzustand. Schritte mit großen Ziffern 1, 2, 3, Titel mit Unterstrich in Tangerine. Die Startseite zeigt kein Foto mehr; Bildnachweise erscheinen nur, wenn es welche gibt.
Gates: ruff, mypy grün, pytest 221 bestanden.

## Ergebnisseite im Stil der Startseite (02.11.2026)
Auftrag: die Ergebnisseite so einfach und übersichtlich wie die Startseite gestalten, gleiches Designschema.
Umsetzung: Kopf links bündig mit Kernaussage in großer Schrift (Einsparung des gewählten Plans), ein Satz mit der Kostenänderung in Worten, Status. Neuer Abschnitt "Drei Pläne im Vergleich": Einzelversand, Bündelung, Bahn und Bündelung nebeneinander mit CO₂e, Kosten, Lkw-km und Servicegrad als Zahl und Balken (gegen den größten Wert der Zeile); ein Klick wählt den Plan für Kernaussage und Karte. Ersetzt Stepper, Kennzahlkarten, Szenario-Umschalter und den Tab Szenarien mit Tabelle und Diagramm. "Details" mit einer Tab-Ebene (Karte, Touren, Straße, Sendungen) als ruhige Unterstreichung; Routenvergleich und Verbleib der Sendungen unter einem zugeklappten Abschnitt, der bei geteiltem Link mit Routen offen startet. Aktionen in einer Fläche am Ende.
Gates: ruff, mypy grün, pytest 221 bestanden.

## Überarbeitung zur Produktreife: neue Karte, Bedienung, Zuverlässigkeit (22.12.2026)
Auftrag: das Projekt auf Produktniveau heben: mühelose Bedienung, bessere Karte, einheitliche Oberfläche, alle bekannten Fehler und Altlasten beheben.
Umsetzung Karte: Leaflet mit drei Karten, Zeitgebern und Rasterkacheln ersetzt durch eine Karte mit MapLibre GL (lokal beigelegt, `ui/map_canvas.js`) und Vektorkacheln von OpenFreeMap. Umschalter Vorher, Nachher, Differenz; Lkw-Linien folgen den ORS-Routen, Bahn schematisch und gestrichelt; daneben durchsuchbare Relationsliste, das Detail öffnet in derselben Spalte. Ohne Netz Umrisse aus Natural Earth, ohne WebGL eine SVG-Darstellung.
Umsetzung Bedienung: Listen ersetzen, leeren oder bereinigen lässt sich rückgängig machen; Formular mit Datumsfeld, leert sich nach dem Hinzufügen; Export als ein Menü oben rechts; eine Kopfzeile für alle Seiten, auch auf dem Telefon mit allen vier Seiten; Tabellen sortieren nach Wert statt nach Text und zeigen den gewählten Plan; Kernaussage folgt dem Vorzeichen und nennt den Servicegrad.
Umsetzung Zuverlässigkeit: neue Adresse von OpenRouteService (alte seit 24.11.2026 abgeschaltet); Rechnungen laufen nacheinander und fassen schnelle Änderungen zusammen; Sitzungen begrenzt; Caches werden vollständig geschrieben und bei Beschädigung neu aufgebaut; Import mit Grenzen und verständlichen Meldungen; Fehler des Assistenten abgefangen, bei abgelehntem Schlüssel nennt er den Grund und antwortet im Demo-Modus; Linien der Karte warten nicht mehr auf den Kachelserver; App startet ohne den Ordner `photos`; Mappe wird beim Start im Hintergrund geladen. Rechenkern unverändert.
Gates: ruff, mypy grün; pytest 248 bestanden (217 im schnellen Lauf, 31 Browser- und UI-Tests), 1 übersprungen. Abweichung zur Excel unverändert höchstens 1e-9, Snapshot 1e-8.

## Gemini und Assistent aus der App entfernt (22.12.2026)
Auftrag: die Gemini-Option entfernen, nichts löschen.
Umsetzung: Eingabeart "In Worten", Assistent-Protokoll, Gemini-Anbieter, Paket google-genai und die Schlüssel in `.env.example` entfernt. Dateien unter `src/tk/agent`, `ui/agent_panel.py` und `docs/images/07_assistent.png` bleiben ungenutzt liegen, weil nichts gelöscht werden soll. E8 im Gesamtpaket als aufgehoben markiert, Demo-Skript angepasst.
Gates: ruff, mypy grün; pytest 249 bestanden (217 im schnellen Lauf, 32 Browser- und UI-Tests), 1 übersprungen.

## Desktop-Cockpit: Ergebnis, Karte und Planer verfeinert (22.12.2026)
Auftrag: das bestehende Design weiterentwickeln, Desktop zuerst: bessere Platznutzung, direktere Bedienung, Karte, Liste, Plankarten und Tabellen als ruhiges Cockpit; keine Rückschritte.
Umsetzung Ergebnis: volle Breite, Kopf und Plankarten verdichtet (vier Kennzahlen nebeneinander, neu mit Änderung gegen den Einzelversand); Karte und Liste passen ab 1280 × 800 px auf einen Bildschirm; Bedienelemente in einer Zeile mit den Tabs. Relationsliste als Tabelle mit sortierender Kopfzeile, die eingesparten kg stehen neben den Prozent, weil die Reihenfolge nach kg geht. Das Detail öffnet über der Karte, die Liste bleibt stehen; vor und zurück, Tastatur (/, Pfeile, Enter, Esc), Liste und Linie heben sich gegenseitig hervor. Straße mit Tabelle neben der Karte; Touren mit vor und zurück und markierter Zeile; Sendungen mit feststehender Kopfzeile und 50 Zeilen.
Umsetzung Planer: Eingabearten links, Eingabe rechts daneben; Formular in einer Zeile, Enter fügt hinzu und setzt den Fokus auf Von; doppelte Statuszeilen entfernt.
Rechenkern unverändert.

## Ein Rahmen für alle Seiten, Startseite und Planer gefüllt (23.12.2026)
Auftrag: die bestehende Website modern, intuitiv und visuell einheitlich machen; die 147 Vorlagen in `8b-free-templates` dienen als Referenz.
Umsetzung Rahmen: Kopfzeile, Inhalt und Fußzeile aller vier Seiten beginnen an derselben Kante (`--gutter`, `--page-max` in ui/theme.py). Fußzeile kürzer, der Dateiname der Mappe steht jetzt unter Annahmen und Quellen.
Umsetzung Start: Titel größer, Animation im Querformat und ohne sich kreuzende Touren, Schritte als Zeilen über die volle Breite, dunkles Feld mit Überschrift neben den vier Punkten, Balken der Szene die meiste Zeit gefüllt. Veralteten Hinweis auf die Eingabe in eigenen Worten entfernt.
Umsetzung Planer: Beispieldaten zeigen Zeitraum, Orte, Gewicht und die ersten vier Zeilen. Ergebnis: Relationsliste breiter, Ortsnamen bei 1280 px nicht mehr abgeschnitten; am Telefon zeigen nicht gewählte Pläne nur CO₂e und Kosten.
Umsetzung Info: keine Haarlinien, Fragen als ruhige Flächen, Themen brechen auf schmalen Bildschirmen um, breite Tabellen scrollen im eigenen Feld. Scrollbare Tabellen und Details sind per Tastatur erreichbar.
Rechenkern unverändert.
Gates: ruff, mypy grün. pytest: 256 bestanden, 4 nicht bestanden. Die vier (test_columns S7 und S10, test_tour_lines, test_tour_heads) schlugen schon vor der Änderung fehl: In der Beispielmappe ist Input!G47 (Paletten) leer, die Referenz-CSV vom Oktober hat dort 1. Offen, ob Mappe oder Referenz stimmt. Browser: 15 Ansichten bei 360, 768, 1280 und 1920 px ohne seitliches Scrollen; axe (WCAG A und AA) bei 360, 1280 und 1920 px ohne Befund.

## Redesign "Leitstand" (23.12.2026)
Auftrag: komplettes UI/UX-Redesign über Start, Planer, Ergebnis und So funktioniert's mit klarem, modernem Design-System, mobil und barrierefrei samt Tastatur; Rechenkern unverändert, `8b-free-templates` nur als Referenz.
Umsetzung System: blasses Navy als Seitengrund, weiße Arbeitsflächen, Gewähltes überall mit Navy gefüllt, Radien in drei Stufen, Feldrahmen mit 3 : 1 (Tokens und Begründung in tk-overrides.css, Abweichung 6). Jost bleibt die einzige Schrift; Geist wurde probiert und verworfen, weil beide Design-Gates es ablehnen.
Umsetzung Seiten: Navigation als Gruppe rechts, auf dem Telefon als feste Leiste unten; Eingabearten mit Icon und Haken; Plankarten, Tabs und Themen im selben Muster; Relationsliste mit festen Zahlenspalten.
Umsetzung Bedienung: Sprunglink zum Inhalt, Tabellenköpfe und Tourzeilen mit Enter und Leertaste.
Behobener Fehler: Die Karte unter Touren blieb leer, wenn die Daten vor dem Kartenstil ankamen; sie wird jetzt nachgezeichnet.
Rechenkern unverändert: In `src/tk` weichen nur Dateien unter `ui` vom Stand davor ab.
Gates: ruff, mypy grün. pytest: 267 bestanden (241 im schnellen Lauf, 26 im Browser), davon 11 neu (4 Browsertests, 7 Kontrastpaare); 4 nicht bestanden, dieselben wie zuvor (test_columns S7 und S10, test_tour_lines, test_tour_heads). axe (WCAG 2.2 A und AA) in 56 Ansichten bei 360, 768, 1280 und 1920 px ohne Befund, kein seitliches Scrollen. taste-skill inspect: Planer und Info ohne FAIL; Start meldet few-pictures (bewusst, keine Fotos auf Wunsch), eyebrow (ein Link am Ende des Abschnitts davor, kein Kicker) und covered-text; Ergebnis meldet covered-text (Text läuft beim Scrollen unter die feste Leiste). impeccable: Start (ein Hinweis auf die gezeichnete Animation), Planer und Info ohne Befund; Ergebnis meldet cramped-padding am Kartennachweis von MapLibre, offen gelassen.
Offen: Die Bilder in `docs/handbuch` und `docs/images/07_assistent.png` zeigen noch ältere Stände.

## Startseite neu: dunkel, bildschirmfüllend, einfacher (23.12.2026)
Auftrag: Startseite komplett neu gestalten, einfacher zu bedienen; Vorbild für Look, Schrift, Gefühl und Animation ist quantum-systems.com.
Quellen: Die Hauptseite sperrt automatische Browser (Cloudflare) und wurde nicht eingesehen. Grundlage sind das öffentliche Marken-Portal (Hausschrift Montserrat) und die Karriereseite der Firma (schwarzer Grund, weiße Schrift, Ecken 4 px, wenig Elemente). Übernommen sind keine Bilder, Texte oder Dateien.
Umsetzung: Hero über den ganzen Bildschirm mit Deutschland als Punktfeld in Perspektive (`ui/landing_scene.py`, Umrisse Natural Earth); Einzelfahrten steigen als Bögen auf und falten sich zu Touren und Bahnstrecken, Netz je Durchlauf neu gewürfelt; Kamera folgt Zeiger und Scrollen; Pausenknopf, bei reduzierter Bewegung ein Standbild. Titel "Gleiche Fracht. Weniger Fahrten.", Satz leuchtet beim Scrollen auf, drei Szenarien nebeneinander mit sich zeichnenden Schemata, drei Schritte mit Ziffern auf Weiß, eine Aktion für eigene Sendungen. Das Feld "Was der Planer prüft und rechnet" entfällt auf der Startseite; Methodik und Prüfungen stehen auf /info. Eigene Tokens `--night-*` (Abweichung 7), die Arbeitsseiten bleiben unverändert.
Rechenkern unverändert.
Gates: ruff, mypy grün. pytest: 276 bestanden (248 im schnellen Lauf, 28 im Browser), 4 nicht bestanden, dieselben wie zuvor. axe in 56 Ansichten ohne Befund, kein seitliches Scrollen, 60 Bilder je Sekunde bei 1280 bis 1920 px. taste-skill meldet few-pictures (bewusst, keine Fotos auf Wunsch), impeccable overused-font für Montserrat (bewusst, gewünschte Schrift).

## Trasse: dunkler Stil auf allen Seiten, Planer neu, Logo und Name (23.12.2026)
Auftrag: den Stil der Startseite auf Planer, Ergebnis und So funktioniert's übertragen, den Planer einfacher und moderner machen, Logo und Name dürfen besser werden.
Umsetzung System: ein dunkles Token-Set für alle Seiten (Abweichung 7 in tk-overrides.css, ersetzt Farben, Radien und Schrift von "Leitstand"), Montserrat überall, Karten- und Diagrammfarben für dunklen Grund neu gesetzt, Quasar im Dunkelmodus.
Umsetzung Planer: ein Schritt je Bildschirm statt einer langen Seite; aus Sendungen, Prüfen, Regeln werden Sendungen und Regeln, die Prüfung läuft beim Laden mit; Regeln mit großer Zahl und Regler; feste Aktionszeile, "Direkt zum Ergebnis"; Rückmeldungen über der Eingabe; Fokus wandert beim Wechsel auf den Titel. Alte Links mit ?schritt=3 führen zum Ergebnis.
Umsetzung Marke: Name Trasse, Zeichen mit zwei Linien, die auf eine gemeinsame Strecke einschwenken, gezeichneter Schriftzug, neues Favicon. Keine Markenrecherche gemacht. Ordner- und Skillnamen bleiben.
Angepasste Tests: test_design_tokens (Textfarbe), test_contrast (dokumentierte Werte), zwei Snapshots (geprüft: nur Farbwerte geändert). Neu: fünf Browsertests für den Planer, vier neue Kontrastpaare ersetzen die der Startseite.
Rechenkern unverändert.
Gates: ruff, mypy grün. pytest: 280 bestanden (247 im schnellen Lauf, 33 im Browser), 4 nicht bestanden, dieselben wie zuvor. axe in 56 Ansichten bei 360, 768, 1280 und 1920 px ohne Befund, kein seitliches Scrollen. taste-skill meldet font-not-dealt (Montserrat statt Jost, gewünscht), auf Start few-pictures (bewusst) und covered-text am Telefon (Text läuft unter die feste Leiste); impeccable meldet overused-font (Montserrat) und den Kartennachweis von MapLibre.
Offen: Die Bilder in `docs/handbuch` und `docs/images/07_assistent.png` zeigen ältere Stände.

## Name und Logo zurück, Hintergründe vereinheitlicht (23.12.2026)
Auftrag: bei tourklima und dem alten Logo bleiben; Hintergrundfarben überall gleichmäßig wie auf der Startseite.
Umsetzung: Name, Zeichen, Wortmarke (Jost) und Favicon aus dem Stand vor "Trasse" wiederhergestellt. Alle Seiten nutzen einen Grund (`--ground`) und eine Flächenfarbe (`--bg`), auch die Landkarten (Wasser wie Grund, Land wie Fläche). Gewählte Karten unterscheiden sich nur durch den weißen Rahmen; auf So funktioniert's entfällt die große Fläche hinter den Karten und Tabellen.
Angepasste Tests: dokumentierte Kontrastwerte und zwei Snapshots (geprüft: nur Farbwerte geändert).
Rechenkern unverändert.
Gates: ruff, mypy grün. pytest: 280 bestanden (247 im schnellen Lauf, 33 im Browser), 4 nicht bestanden, dieselben wie zuvor. axe in 56 Ansichten bei 360, 768, 1280 und 1920 px ohne Befund. Die Design-Gates (taste-skill, impeccable) wurden nach dieser Farbänderung nicht erneut ausgeführt.

## Analyse und Umsetzungsplan (28.12.2026)
Auftrag: Ordner zu Optimierung, Karte, Ablademengen, Excel und Kartendiensten prüfen, Plan und Übergabedokument erstellen, vor Code nach Freigabe fragen.
Ergebnis: `IMPLEMENTIERUNG.md` im Wurzelordner. Hauptbefunde: Tourstrecke in M2 zu kurz (A10), Einzelversand ist nicht der tatsächliche Zustand (621 Touren im Datensatz), Bahn und Lkw mit verschiedener Methode gerechnet. Kein Code geändert.
Gates (Kopie des Projekts): ruff, mypy grün. pytest: 247 bestanden, 4 nicht bestanden, dieselben wie zuvor (Input!G47 leer, laut Original_Data 1). Browsertests nicht ausgeführt.
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Excel v13 mit korrigierter Tourlogik (28.12.2026)
Auftrag: Phase 1, nur Excel. v13 als Kopie der v12, Sortierung aufsteigend, Tourstrecke als Summe der Teilstrecken ohne A10, neue Tour bei unnötigem Umweg, Bezeichnung "Ist" korrigieren, Bahn als Methodengrenze, neue Prüfung. Danach anhalten.
Umsetzung: `02_Excel-Modell/Thema1_Transportkonzept_v13.xlsx` und `..._v13_Beispieldaten.xlsx`, Änderungen in `02_Excel-Modell/Aenderungen_v13.md` und in der Mappe (Assumptions K8). v12 unverändert (SHA-256 gleich). Zusätzlich `Input!G47` auf 1 gesetzt (Original_Data I39).
Ergebnis gegen Einzelversand: CO₂e M2 -14,4 %, M3 -50,8 %, Kosten -17,9 %, Lkw-km M3 -57,9 %, 949 Touren, 402 gebündelt, Servicegrad 75,7 %.
Gates: 28 Läufe in LibreOffice gegen eine unabhängige Python-Rechnung ohne Abweichung über 0,0001, 21 Prüfungen bestanden, keine Fehlerwerte. Prüfung 21 erkennt drei absichtlich eingebaute Fehler. Nicht geprüft: Neuberechnung in Microsoft Excel.
App unverändert, sie rechnet weiter mit v11. Tests der App daher nicht erneut ausgeführt.
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## App auf Excel v13 umgestellt (28.12.2026)
Auftrag: Abschnitt 5.0, V2-0 bis V2-2, danach anhalten. Excel v13 ist maßgeblich, Excel-Dateien nicht verändern.
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_V2`, 186 Dateien, alle SHA-256 geprüft. Bisherige Referenz unter `data/reference/v11`.
Umsetzung Kern: Sortierung nach Entfernung aufsteigend, Tourstrecke als Summe der Teilstrecken, neue Tour bei Umweg oder fehlenden Koordinaten, Prüfung 21 mit zweitem Rechenweg, A10 entfernt. Die Version der Mappe steht nur in `src/tk/workbook.py`.
Umsetzung Oberfläche, nur soweit nötig: Regler A10 entfernt, Texte zu A10 und v11 angepasst, Prüfungstabelle auf /info zeigt alle Zeilen (Prüfung 21 war sonst unsichtbar). Morris-Screening ohne A10 neu gerechnet.
Tests: zuerst angepasst und scheitern gesehen. Neu: `tests/core/test_tour_legs.py`. Ganzzahlen werden exakt verglichen, weil die relative Toleranz Fehler im 13-stelligen Sortierschlüssel verdeckt hat. Vier Snapshots erneuert (geprüft: nur Planwerte geändert). Gegenprobe: vier absichtlich eingebaute Fehler werden erkannt.
Ergebnis: größte relative Abweichung 2,8e-14 (Touren und Teilstrecken), 7,5e-15 (Kennzahlen).
Befund Mappe: In `Input!AS` sind 1.171 von 1.715 gespeicherten Werten veraltet (alte Sortierung). Formel, Rang (AR) und `Touren!B` sind richtig, die Kennzahlen sind nicht betroffen. Behebung durch Neuberechnung in Microsoft Excel, danach Mappe nach `data/excel` kopieren und `make reference`.
Gates: ruff, mypy grün. pytest: 298 bestanden (264 im schnellen Lauf, 34 im Browser), 1 erwarteter Fehlschlag (der Befund zu AS).
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Abgleich mit der in Microsoft Excel gespeicherten v13 (28.12.2026)
Auftrag: Die Gruppe hat beide v13-Dateien in Microsoft Excel neu berechnet und gespeichert, Abgleich wiederholen.
Ergebnis: Formeln und Eingaben unverändert, alle 1.715 Werte in `Input!AS` aktuell, "Alle Prüfungen bestanden". Mappen nach `data/excel` kopiert, Referenz neu erzeugt. Größte relative Abweichung: Kennzahlen 4,9e-14, Touren und Teilstrecken 7,7e-16, Relationen 8,8e-15.
Der Test zu `Input!AS` ist jetzt eine feste Prüfung statt eines erwarteten Fehlschlags. Vorherige Fassung: `~/tourklima_Sicherungen/2026-12-28_v13_vor_Excel-Speichern`.
Gates: ruff, mypy grün. pytest: 299 bestanden (265 im schnellen Lauf, 34 im Browser), keine Ausnahme.

## Abladung und Restladung je Stopp (28.12.2026)
Auftrag: Abschnitt 5.0, V2-3. Abladung und Rest je Stopp in kg und Paletten, konsistent zur Excel v13. Verbindlicher Stopp nach V2-4.
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_V2-3`, 200 Dateien, alle SHA-256 gegen die Originale geprüft.
Umsetzung: neues Modul `src/tk/stops.py`, abgeleitet aus den Tourzeilen (Touren G, I, J, S, AZ), keine eigene Planung. Tabelle "Ladung je Stopp" im Tab Touren (`src/tk/ui/stop_table.py`): Teilstrecke, Abladung, Rest und Auslastung.
Festlegung: Aufeinanderfolgende Sendungen zum selben Ort sind ein Stopp. Wird ein Ort später erneut angefahren (nur mit eigenen Entfernungen möglich), ist das ein weiterer Halt, Touren V zählt dagegen verschiedene Orte. In den Beispieldaten kommt das nicht vor.
Tests: zuerst geschrieben und scheitern gesehen. Alle 949 Touren gegen `touren_ref.csv` (T, V, G, D, I, J, Q, R, W, X, AZ) mit höchstens 1e-9 Abweichung, dazu Zufallsdaten: Summe der Abladungen gleich Tourladung, Rest fällt und endet bei 0, Auslastung bei Abfahrt höchstens 100 %.
Gates: ruff, mypy grün. pytest: 309 bestanden (274 im schnellen Lauf, 35 im Browser).
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Karte und Routen in der Stoppreihenfolge der v13 (28.12.2026)
Auftrag: Abschnitt 5.0, V2-4. Karte zeigt die Tour in der Reihenfolge der v13 statt nach dem nächsten Nachbarn, FAQ anpassen, gespeicherte Straßenrouten prüfen. Danach anhalten.
Umsetzung: `tour_waypoints` (`src/tk/routing.py`), `custom_bundle` (`src/tk/compare.py`) und `tour_scene` (`src/tk/ui/map_view.py`) nutzen die Stopps aus `src/tk/stops.py`. Die Nummern auf der Karte sind die der Tabelle "Ladung je Stopp", die auch bei eigenen Touren steht. Die Funktion für den nächsten Nachbarn ist entfernt.
Wirkung: 24 der 402 gebündelten Touren haben auf der Karte eine andere Reihenfolge. Kennzahlen unverändert.
Randfälle: ein zweimal angefahrener Ort ist ein Punkt mit beiden Nummern. Ohne Koordinaten des Startorts bleibt die Karte leer, eigene Touren begannen bisher bei 0/0.
Straßenrouten: 217 gebündelte Touren haben eine passende gespeicherte Route (geprüft: sie führt in der richtigen Reihenfolge an allen Stopps vorbei), 185 sind schematisch. Es fehlen 76 verschiedene Routen. Alle 45 Relationen sind vorhanden.
Offen: `.env` mit `ORS_API_KEY` fehlt, `make routes` bricht deshalb ab. `routes.json` ist unverändert.
Tests: zuerst geschrieben und scheitern gesehen, neu `tests/test_tour_order.py`. Alle 949 Touren gegen `touren_ref.csv`.
Gates: ruff, mypy grün. pytest: 319 bestanden (283 im schnellen Lauf, 36 im Browser, auf vier Prozesse verteilt). Frühere Browserläufe brachen mit Zeitüberschreitungen ab, weil der Rechner in den Ruhezustand ging. Der Lauf ohne Ruhezustand ist vollständig grün.
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Texte und Quellen auf Stand v13 (28.12.2026)
Auftrag: Abschnitt 5.0, V2-5 (P0-2, P0-3, P0-4 mit den Zahlen der v13). Freigabe durch den Auftrag "starte v2-5".
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_V2-5` (Windows-Rechner), 213 Dateien, alle SHA-256 gegen die Originale geprüft.
Quellen: A12, A13 und B3 am GLEC-PDF gelesen (S. 77, 88, 97, 98, 100, 101), Tabellen am Seitenbild. B2 und α gegen GHG 2026 gerechnet. Bahn Diesel 30,7 steht in Tabelle 4 auf S. 97, der Text dort rundet auf 31. `emissionsfaktoren.csv` und die Quellenangaben in `02_ist_analyse.py` nachgezogen, Faktoren unverändert.
Bezug: Einzelversand heißt nirgends mehr heutiger Zustand, neue Frage auf /info. R1 bis R3 stehen in Annahmen 7.1, mit v13 neu gerechnet.
Ergebnis: Gegen die 621 gefahrenen Touren liegt M2 bei +3,1 % CO₂e, M3 bei −40,8 %. Mit Bahnfaktor für die 48 Bahn-Touren sind es +15,2 % und −33,8 %.
Korrigiert: alte Tourformel mit A10 in Annahmen, Beispiele im Demo-Skript aus v11 (A01 = 400, Relation Stuttgart nach Mainz, Tour 1), sieben Bilder der README mit Zahlen aus v11.
Tests: zuerst geschrieben und scheitern gesehen, neu `tests/core/test_limits.py`.
Offen: Quellenspalten der Excel, Bericht der Ist-Analyse (.tex) und Folien nennen noch die Sekundärquelle bzw. v11. Lkw 7,5t in S2 der Ist-Analyse nutzt 223 (Klasse 7,5 bis 12 t), Tabelle 8 nennt für 3,5 bis 7,5 t 335.
Gates: ruff, mypy grün. pytest: 324 bestanden (288 im schnellen Lauf, 36 im Browser).
Fachliche Prüfung durch ein Gruppenmitglied, auch der Seiten am PDF: offen.

## Straßenrouten vollständig (28.12.2026)
Auftrag: Die Gruppe hat den Schlüssel eingetragen und die 76 fehlenden Routen abgerufen. Vollständigkeit prüfen und Zahlen nachziehen.
Ergebnis: 414 Routen gespeichert, alle Profil `driving-hgv`. Alle 45 Relationen und alle 402 gebündelten Touren haben eine Straßenroute.
Neue Werte in Annahmen 7.1: Straße 3,5 % länger als das Modell. 64 Touren mit mehr als 9 Stunden reiner Fahrzeit, davon 13 mit mehr als 13, höchstens 15,6 Stunden. Die früheren Werte (3,7 %, 12 Touren) beruhten auf 217 Touren.
Kennzahlen unverändert. Neuer Test in `tests/core/test_limits.py`.
Gates: ruff, mypy grün. pytest: 325 bestanden (289 im schnellen Lauf, 36 im Browser).
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Design für den Beamer (28.12.2026)
Auftrag: Design aller vier Seiten verbessern, modern, klar, ruhig und in der Live-Demo bei 1920 x 1080 gut lesbar. Stil "Nacht", Name, Logo, Inhalte und Rechenkern bleiben. Vorgehen frei wählbar.
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_Design`, 202 Dateien mit SHA-256-Liste, gegen die Originale geprüft.
Schrift: eine Skala über Tokens, die von 1440 bis 1920 px mitwächst (Abweichung 8 in `tk-overrides.css`). Inhalte haben 14 bis 16 px statt 11 bis 13 px, die Werte der Pläne am Beamer 22 px. Die Änderung gegen den Einzelversand ist fett.
Seiten: Startseite mit engeren Abschnitten, je Abschnitt ein Bildschirm am Beamer. Planer mit einheitlichen Abständen, großer Zahl und Einheit direkt daneben. Ergebnis mit größeren Ortsnamen, klar abgesetzten Bedienelementen der Karte und breiterer Liste. Info mit klaren Abschnittstiteln und lesbaren Tabellen.
Behobene Fehler: Diagrammtitel waren dunkel auf dunkel, Schrift auf farbigen Routen-Pillen zu schwach, die Straßenroute einer Tour am Kartenrand abgeschnitten, der Routenvergleich auf dem Telefon 42 px zu breit, "1 Tage" beim Standardwert.
Figma: nicht genutzt. Die Regeln liegen als Tokens im Code, geprüft wurde direkt an der laufenden App. Es wurde nichts hochgeladen.
Kennzahlen unverändert: Der Vergleich mit der Sicherung zeigt nur Änderungen unter `src/tk/ui`, an Tests und Dokumenten.
Tests: 13 neue, kein bestehender angepasst. Neu geprüft werden Schrift auf Routenfarben, Diagrammtitel, Schriftgrößen aus der Skala, Kartenausschnitt mit ganzer Route, Routenvergleich ohne seitliches Scrollen und die Skala am Beamer.
Browserprüfung: zehn Ansichten bei 15 Breiten von 390 bis 1920 px ohne seitliches Scrollen, dazu die Darstellung ohne Internet.
Belege: 48 Bildpaare in `docs/images/vorher_nachher` (links vorher, rechts nachher). Alle zwölf Bilder der README neu.
Gates: ruff, mypy grün. pytest: 338 bestanden (300 im schnellen Lauf, 38 im Browser).
Fachliche Prüfung durch ein Gruppenmitglied und Probe am echten Beamer: offen.

## Bahnlinien im Schienennetz (28.12.2026)
Auftrag: Die gestrichelten Bögen der Bahn irritieren. Bahnverlauf aus offenen Daten holen, nicht nur für die 11 Strecken der Beispieldaten, sondern für alle Orte in Deutschland.
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_Bahnnetz`, 250 Dateien, alle SHA-256 gegen die Originale geprüft.
Umsetzung: Schienennetz einmal über die Overpass-API geladen (159 MB) und auf 1,1 MB verkleinert (`scripts/make_rail_network.py`). Die Wegsuche läuft in der App (`src/tk/rail_network.py`), ohne Schlüssel und Internet. Einzelabrufe schieden aus: zu viele Ortspaare, und der öffentliche Server von OpenRailRouting ist nur zum Testen gedacht. BRouter brach die Anfragen ab.
Regeln der Suche: Hauptstrecken mit Oberleitung zuerst, Schnellfahrstrecken und Nebenbahnen mit Aufschlag, kein spitzes Abbiegen an Weichen.
Prüfung: 11 Bahnstrecken gegen OpenRailRouting, Abweichung der Länge höchstens 8 %, meist unter 4 %. Von 10.329 PLZ-Orten haben 14 keine Strecke (ab Vergleichsort Stralsund und Stuttgart geprüft), fast alle auf Inseln oder am Rand der Eifel. Dort bleibt der Bogen.
Grenze: möglicher Weg, nicht die echte Trasse eines Güterzugs. So steht es in der Legende und in einer neuen Frage auf /info. Kennzahlen unverändert.
Zwischenfall: Beim Anlegen des Moduls wurde `src/tk/rail.py` (Bahnprüfung) kurz überschrieben und sofort aus der Sicherung wiederhergestellt, SHA-256 identisch.
Tests: neu `tests/test_rail_network.py` mit 7 Tests, kein bestehender angepasst.
Gates: ruff, mypy grün. pytest: 345 bestanden (307 im schnellen Lauf, 38 im Browser).
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Planer und Ergebnis als Übersicht (28.12.2026)
Auftrag: Planer und Ergebnis kompakter und leichter bedienbar, im Stil der Startseite, mit Luft und trotzdem gutem Überblick. Vorbild: Horizon UI (Figma Community, dunkles Main Dashboard), nur Raster und Abstände, keine Farben, keine Seitenleiste.
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_Dashboard`, 340 Dateien, alle SHA-256 gegen die Originale geprüft.
Planer: ein Bildschirm statt zwei Schritte. Links Sendungen, rechts Regeln, unten eine Hauptaktion. Fehlerhafte Zeilen stehen jetzt über der Eingabe. Die Regel "genau ein Schritt je Bildschirm" ist in `CLAUDE.md` und im Design-Skill ersetzt.
Ergebnis: Kopf in einer Zeile, der Satz zu Kosten und Servicegrad entfällt, weil beide auf den Plankarten stehen. Die Plankarten tragen das Linienschema der Startseite; in niedrigen Fenstern entfällt es zugunsten der Karte.
Figma: nur gelesen, nichts hochgeladen. Kennzahlen unverändert: Der Vergleich mit der Sicherung zeigt nur Änderungen unter `src/tk/ui`, an Tests und Dokumenten.
Tests: zwei Tests der Schrittfolge durch drei neue für den Planer ersetzt, der Test der Kernaussage und ein Selektor angepasst.
Offen: `src/tk/ui/journey.py` wird nur noch von `/vorschau` und `tests/test_journey.py` genutzt. Löschen erst nach Bestätigung.
Gates: ruff, mypy grün. pytest: 346 bestanden (307 im schnellen Lauf, 39 im Browser). taste-skill und impeccable nicht ausgeführt.
Fachliche Prüfung durch ein Gruppenmitglied und Probe am echten Beamer: offen.

## Ergebnis als Dashboard (28.12.2026)
Auftrag: Tab Ergebnis als echtes Dashboard nach Horizon UI (dunkles Main Dashboard), im Stil der Startseite, übersichtlich und kompakt. Nachträge der Gruppe: Bereiche in einer Seitenleiste, alle Pläne einfach aufgelistet und selbst modellierbar, alles eine Stufe kleiner mit mehr Luft, kein Orange.
Vorgehen: zwei Entwürfe mit echten Zahlen, Umbau erst nach Freigabe des zweiten.
Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_Dashboard_Reiter`, 345 Dateien, alle SHA-256 gegen die Originale geprüft.
Umsetzung: neu `src/tk/ui/dashboard.py`, `results_page.py` neu aufgebaut. Karte, Touren, Straße und Sendungen liegen in eigenen Bereichen, Suche, Filter, Routenvergleich und Export bleiben. Start und Planer führen jetzt auf die Übersicht statt auf die Karte.
Eigener Plan: zwei Regler (A01, A09), gerechnet mit dem vorhandenen Rechenkern, der Planer bleibt unverändert.
Geänderte Regeln in `CLAUDE.md` und Design-Skill: kein Orange und kein Gelb auf Ergebnis, kleinste Schrift dort 13 bis 14 px statt 14 bis 16 px, Seitenleiste statt Tabs, Kacheln statt Plankarten (Abweichung 9 in `tk-overrides.css`).
Figma: ein Screenshot gelesen, nichts hochgeladen. Kennzahlen unverändert: Der Vergleich mit der Sicherung zeigt keine Änderung am Rechenkern.
Tests: neu `tests/test_dashboard.py` und sechs Browsertests, fünf Browsertests an den neuen Aufbau angepasst, einer entfallen (kurze Plankarten auf dem Telefon). Im Snapshot der Kartenlinien änderte sich nur die Farbe.
Gates: ruff, mypy grün. pytest: 361 bestanden (317 im schnellen Lauf, 44 im Browser). taste-skill und impeccable nicht ausgeführt.
Offen: Lesbarkeit der kleineren Schrift am echten Beamer. `src/tk/ui/journey.py` wird nur noch von `/vorschau` genutzt, Löschen erst nach Bestätigung.
Fachliche Prüfung durch ein Gruppenmitglied: offen.

## Startseite, Planer und einfacheres Dashboard (28.12.2026)
Auftrag: Startseite kleiner, mit besserem Scroll-Fluss und besserer Vorschau, Hero bleibt; Planer im Stil des Dashboards; Farben angepasst; Ergebnis nur nach dem Planer erreichbar; im Dashboard nur, was wichtig ist.
Vorgehen: Entwurf in einer Kopie, Umbau nach Freigabe. Sicherung: `~/tourklima_Sicherungen/2026-12-28_vor_Startseite_Planer`, 357 Dateien, alle SHA-256 geprüft.
Startseite: Bildfolge, die dem Scrollen folgt, und eine bedienbare Vorschau mit Zahlen der Beispieldaten (neu `src/tk/ui/landing_preview.py`, gerechnet mit dem vorhandenen Rechenkern).
Planer: zwei Schritte in der Seitenleiste. `/ergebnis` leitet in den Planer, bis dort "Ergebnis zeigen" gewählt wurde.
Befund: Der Regler "Bahn darf länger brauchen" stellte A05 (Zusatzlaufzeit) statt A06 (zulässige Verspätung) ein. Ab 3 Tagen fiel die Bahn deshalb ganz weg. Jetzt stellt er A06 ein; A05 und A07 stehen unter Weitere Regeln. Schließen die Regeln die Bahn aus, nennt der Planer den Grund. Standardwerte unverändert.
Dashboard: vier statt sechs Bereiche. Vergleich ist kein eigener Eintrag mehr (liegt unten auf der Übersicht), Straße gegen Luftlinie liegt hinter Karte, Darstellung. Der Plan-Umschalter fehlt auf Touren und Straße, wo er nichts ändert. Entfallen: Diagramm "Anteil Bahn und Lkw" und die Kartenansicht "Vorher" (gleich dem Plan Einzelversand). Quelle und Prüfung stehen in der Sendungsliste nur, wenn sie Zeilen unterscheiden.
Geänderte Regeln in `CLAUDE.md` und Design-Skill: kein Orange auf Start und im Planer, Startseite darf Beispieldaten zeigen, Planer mit zwei Schritten, kein helles Feld (Abweichung 10 in `tk-overrides.css`).
Tests: Browsertests an den Weg über den Planer angepasst, neu unter anderem für Zugang zum Ergebnis, zulässige Verspätung, Vorschau und Straßenprüfung. Der Vergleich mit der Sicherung zeigt keine Änderung am Rechenkern.
Gates: ruff, mypy grün. pytest: 365 bestanden (317 im schnellen Lauf, 48 im Browser). taste-skill und impeccable nicht ausgeführt.
Offen: Lesbarkeit am echten Beamer. `src/tk/ui/journey.py` weiter ungenutzt, Löschen erst nach Bestätigung. Fachliche Prüfung durch ein Gruppenmitglied.

## GitHub-Repository aktualisiert (29.12.2026)

Auftrag: "update https://github.com/wnk8/Transportoptimierung.git"

Umsetzung: Projektstand mit Dashboard, Startseite und Planer übertragen. Excel-Mappen, Referenz-CSVs, Routen-Cache und `.env` bleiben lokal; `.gitignore` schließt jetzt auch die CSVs in `data/reference/v11` aus. README an den Planer mit zwei Schritten angepasst. `test_sankey_counts_every_shipment_once` läuft nur noch mit vorhandener Excel, wie die Nachbartests.

Offen: Pastellfarben und neue Abstände sind ein Entwurf und nicht enthalten.
Nachtrag Banner: Die README beginnt mit `docs/images/banner.png`, aufgenommen aus der Szene der Startseite. Es ersetzt dort das Bild `00_start.png`; die Datei bleibt.

## Helle Ansicht, Fahrzeuge und GitHub Pages (29.12.2026)
Auftrag: heller Modus ohne Pastell und Grün; Pastellfarben mit fester Bedeutung in der dunklen Ansicht; Abstände nach figma.com; kleine Fahrzeuge im Hero, höchstens drei, zufällig, nur vorwärts; kleine Animationen und Ortsnamen in der Bildfolge; neuer Text im Hero; Repository aktualisieren und über GitHub Pages aufrufbar machen.
Vorgehen: Entwürfe in einer Kopie, Einbau nach Freigabe. Sicherung: `~/tourklima_Sicherungen/2026-12-29_vor_Hell_und_Fahrzeuge`, 375 Dateien, alle SHA-256 geprüft.
Umsetzung: neu `docs/design-system/tk-light.css`; `theme.py` liefert Farben je Ansicht (Cookie `tk-mode`). Hero-Szene mit fünf Arten von Netzen. Bildfolge mit Beispielorten ab Karlsruhe; ein Ziel ist offen, bis geliefert ist; eigener Pausenknopf. Hero: "Muss das einzeln fahren?".
GitHub Pages: neu `scripts/export_pages.py`, Adresse https://wnk8.github.io/tourklima/ (das Repository heißt inzwischen `wnk8/tourklima`). Die Demo zeigt Start, Übersicht der drei Pläne und So funktioniert's in beiden Ansichten. Planer, eigener Plan, Karte im Detail, Touren, Sendungen und Export fehlen dort, weil sie Python brauchen. Einzelne Sendungen sind nicht enthalten.
Geänderte Regeln in `CLAUDE.md` und Design-Skill: zwei Ansichten statt nur "Nacht"; feste Bedeutung der Farben; bei 1440 x 900 muss im Ergebnis nur die Hauptreihe und im Planer nur die Hauptaktion ohne Scrollen sichtbar sein; die große Karte färbt zuerst nach Lkw und Bahn (Abweichung 11 in `tk-overrides.css`).
Tests: Kontrast für beide Ansichten, neu für Schalter, Bildfolge und Beispielorte; im Snapshot der Kartenlinien änderten sich nur Farben. Kein Unterschied am Rechenkern gegenüber der Sicherung.
Gates: ruff, mypy grün. pytest: 412 bestanden (362 im schnellen Lauf, 50 im Browser). Demo durchgeklickt, dunkel, hell und am Telefon. taste-skill und impeccable nicht ausgeführt.
Offen: Lesbarkeit am echten Beamer. `src/tk/ui/journey.py` weiter ungenutzt, Löschen erst nach Bestätigung. Fachliche Prüfung durch ein Gruppenmitglied.
