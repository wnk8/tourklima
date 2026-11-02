# Projekt: Transportplanungs-Artefakt (Seminar BLO513/WPML733)

## Auftrag
Python-Port des Excel-Modells v11 mit heller, ruhiger Oberfläche. Excel ist maßgeblich.
Abweichungen von der Excel sind Fehler, bis das Gegenteil belegt ist.

## Arbeitsweise
- Vor jedem mehrschrittigen Auftrag zuerst den Plan zeigen, dann ausführen.
- Nichts löschen ohne ausdrückliche Bestätigung. Excel-Original nie überschreiben.
- API-Schlüssel nie in Chat, Code oder Repository. Nur .env.
- Jeder Schritt endet mit Gate-Prüfung und Eintrag in docs/prompt_log.md.

## Sprache und Stil
- UI und Doku: Deutsch. Code, Bezeichner, Kommentare, Commit-Texte: Englisch.
- Keine Gedankenstriche, keine Auslassungspunkte, keine Floskeln in Texten.
- Formeln in Dokus als LaTeX.

## Fachregeln
- Keine hartkodierten Parameter. Alles aus Assumptions (A01..A14, B, C, I).
- Das Sprachmodell rechnet nie. Rechnung nur in src/tk.
- Jede Berechnung weist Formel, Annahmen, Datenquelle und Systemgrenze aus.
- Emissionsfaktoren nur mit Quelle (GLEC Framework, ISO 14083, DIN EN 16258).
- Kosten und Servicegrad immer mit ausgeben, nicht nur Emissionen.
- Fehlende Daten als "nicht berechenbar, weil [Grund]" zeigen, nie schätzen.
- Rundung vor Ranking: 6 Nachkommastellen, half away from zero (Decimal).

## Definitionen v11
- Szenarien: Ist (Einzelversand), M2 (Next-Fit je Tag und Startort), M3 (Bahnprüfung, dann M2).
- Distanz: Eingabe > Relationstabelle > Haversine * I01.
- Hauptrechnung CO2e: Fzg-km * kg/km * Auslastungsfaktor. Kontrolle: tkm * g/tkm.
- Servicegrad = 1 - Bahnanteil.

## Referenzwerte (N=2266)
Ist 306.924,11 kg | M2 -16,89 % | M3 -53,31 % | Kosten -24,95 % | Fzg-km M3 -67,69 %
551 Bahnsendungen | Servicegrad M3 75,68 % | 428 Touren, 318 gebündelt

## Design (warm-editorial)
Verbindliche Quelle: docs/design-system (open-design "warm-editorial", unverändert, Apache 2.0) plus
docs/design-system/tk-overrides.css (Projektergänzungen mit Begründung). Herkunft: docs/design-system/PROVENANCE.md.
Vor jeder UI-Änderung die Skills laden: .claude/skills/design-system-tourklima (Regeln, Komponenten, QA-Checkliste),
danach .claude/skills/typeui-fundamentals (typeui, MIT) als zweite Prüfliste.
Marke "tourklima" (Wortmarke klein, BRAND in ui/layout.py, Zeichen in ui/brand.py: zwei Linien laufen in eine).
Art Direction aus taste-skill v2 (.taste-skill/direction.json, app/direction.json): "The quiet instrument", Navy auf Weiß,
Jost für alles (Überschriften 500, Satzanfang groß, fünf Größen 14/18/24/32 px), Flächen nur über einen Tonschritt,
keine Schatten in Ruhe, keine Kicker, keine 01/02/03, keine Haarlinien als Gliederung. Tangerine füllt genau eine
Hauptaktion je Ansicht und ist nie Schrift. Icons nur Lucide (ui/icons.py). Fotos aus Wikimedia Commons mit Nachweis
(assets/photos/credits.json, Bildnachweise auf /info). Gates: taste-skill inspect.mjs (Seite und --app) ohne FAIL,
impeccable detect ohne Befund. Farben nur über Tokens, kein Hex im
UI-Code (tests/test_design_tokens.py). Vier Seiten: Start (/, Hero mit Zeichen, Titel, "Jetzt testen" und frei erfundener Netz-Animation in Schleife
(DEMO in ui/landing_page.py, kein Bezug zu den Daten), Logo und Fußzeile links bündig,
Oberflächen-Ausschnitte untereinander statt Karussell, jede Zahl einmal), Planer (/rechnen, drei Schritte Sendungen, Prüfen, Regeln mit Begleitweg;
gesperrte Schritte nur mit Nummer und Titel; nach Schritt 3 öffnet sich /ergebnis, kein Ergebnis im Planer), Ergebnis (/ergebnis, Detailanalyse, eine Tab-Ebene),
So funktioniert's (/info).
Die Startseite erklärt das Vorgehen allgemein (Szenarien, Schritte, Prüfungen), nie anhand der Beispieldaten;
ausführliche Erklärungen auf /info; Planer und Ergebnis führen ohne Erklärsätze. Höchstens eine Tab-Ebene je Seite.
prefers-reduced-motion schaltet Bewegung ab. Keine Verläufe, keine Platzhaltertexte, Farbe nie als einzige
Information, Text mindestens 4,5 : 1, Kartenlinien mindestens 3 : 1. Kartenlinien: Luftlinie, schematisch.
Attribution OSM und GeoNames immer sichtbar.

## Abnahme
pytest, ruff, mypy grün. Abweichung zu expected.json <= 1e-9, Snapshot <= 1e-8.
test_contrast und test_no_placeholders grün.

## Stack
Python 3.12, uv, pydantic v2, pandas, numpy, openpyxl, NiceGUI (ui.leaflet),
pytest, hypothesis, ruff, mypy. Agent: Gemini hinter LLMProvider.
