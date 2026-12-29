# Projekt: Transportplanungs-Artefakt (Seminar BLO513/WPML733)

## Auftrag
Python-Port des Excel-Modells v13 mit dunkler, ruhiger Oberfläche. Excel ist maßgeblich.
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
- Keine hartkodierten Parameter. Alles aus Assumptions (A01..A14 ohne A10, B, C, I).
- Das Sprachmodell rechnet nie. Rechnung nur in src/tk.
- Jede Berechnung weist Formel, Annahmen, Datenquelle und Systemgrenze aus.
- Emissionsfaktoren nur mit Quelle (GLEC Framework, ISO 14083, DIN EN 16258).
- Kosten und Servicegrad immer mit ausgeben, nicht nur Emissionen.
- Fehlende Daten als "nicht berechenbar, weil [Grund]" zeigen, nie schätzen.
- Rundung vor Ranking: 6 Nachkommastellen, half away from zero (Decimal).

## Definitionen v13
- Szenarien: Ist (Einzelversand, Bezug), M2 (Next-Fit je Tag und Startort, nächstes Ziel zuerst), M3 (Bahnprüfung, dann M2).
- Tourstrecke: Summe der Teilstrecken. Neue Tour, wenn Kapazität überschritten oder Weg vom letzten Stopp >= Direktfahrt. A10 entfällt.
- Mappenversion steht nur in src/tk/workbook.py (MODEL_VERSION).
- Distanz: Eingabe > Relationstabelle > Haversine * I01.
- Hauptrechnung CO2e: Fzg-km * kg/km * Auslastungsfaktor. Kontrolle: tkm * g/tkm.
- Servicegrad = 1 - Bahnanteil.

## Referenzwerte (N=2266)
Ist 306.924,11 kg | M2 -14,37 % | M3 -50,79 % | Kosten -17,91 % | Fzg-km M3 -57,87 %
551 Bahnsendungen | Servicegrad M3 75,68 % | 949 Touren, 402 gebündelt

## Design (warm-editorial)
Verbindliche Quelle: docs/design-system (open-design "warm-editorial", unverändert, Apache 2.0) plus
docs/design-system/tk-overrides.css (Projektergänzungen mit Begründung). Herkunft: docs/design-system/PROVENANCE.md.
Vor jeder UI-Änderung die Skills laden: .claude/skills/design-system-tourklima (Regeln, Komponenten, QA-Checkliste),
danach .claude/skills/typeui-fundamentals (typeui, MIT) als zweite Prüfliste.
Design-System "Nacht" (23.12.2026, Abweichung 7 in tk-overrides.css, Vorbild quantum-systems.com) auf allen vier Seiten: Grund --ground (fast schwarz),
alle Flächen --bg wie auf der Startseite, auch Karten (Wasser = Grund, Land = Fläche); --surface und --canvas nur für Hover und kleine Teile. Keine Fläche in der Fläche, weiße Schrift. Montserrat für alles (lokal), Überschriften 500, Satzanfang groß. Ecken 4 px (Bedienelemente)
und 6 px (Flächen). Navigation und Tabs mit Unterstrich. Gewähltes trägt einen weißen Rahmen (Plan, Eingabeart) oder eine weiße Linie (Seite, Tab, Thema);
nur kleine Umschalter sind weiß gefüllt. Auf Start, im Planer und auf /ergebnis gibt es kein Orange und kein Gelb (Abweichungen 9 und 10); die Hauptaktion auf Start und im Planer ist eine weiße Fläche mit dunkler Schrift. Gewählter Plan und Lkw weiß, übrige Pläne grau, Bahn blassblau, besser als Einzelversand mint, schlechter rosa;
Schrift auf Tangerine und Weiß ist dunkel (Quasar-Farbe "ink"). Bahn ist blassblau und gestrichelt. Keine hellen Felder in der dunklen Ansicht.
Zwei Ansichten (29.12.2026, Abweichung 11): dunkel ist Standard, hell über den Schalter in der Kopfzeile (Cookie tk-mode, Werte in docs/design-system/tk-light.css).
Hell: weißer Grund, ein leuchtendes Blau für Hauptaktion, gewählten Plan, Verbesserung und Bahn, Rot nur für schlechter; kein Pastell, kein Grün, keine dunklen Felder.
Farben im Python-Code immer beim Aufbau der Seite lesen (TOKENS folgt der Ansicht), nie als Modulkonstante festhalten.
Schriftgrade für den Beamer (28.12.2026, Abweichung 8): nur --text-xs bis --text-2xl, sie wachsen von 1440 bis 1920 px mit. --text-sm (14 bis 16 px) ist die
kleinste Größe für Inhalte, auf /ergebnis und im Planer eine Stufe kleiner (13 bis 14 px, Abweichung 9), feste px unter 15 sind im UI-Code nicht erlaubt (tests/test_design_tokens.py). Die Änderung gegen den Einzelversand ist auf den Kacheln
fett, mint wenn besser und rosa wenn schlechter (hell: blau und rot), immer mit Vorzeichen. Die große Karte färbt zuerst nach Lkw und Bahn, Startort ist wählbar. Schrift auf Routenfarben ist dunkel (ink), Titel in Diagrammen sind hell. Kartenausschnitt immer mit ganzer Straßenroute.
Keine Schatten in Ruhe, keine Kicker, keine 01/02/03. Icons nur Lucide (ui/icons.py). Farben nur über Tokens, kein Hex im UI-Code (tests/test_design_tokens.py).
Marke "tourklima" (klein geschrieben, Wunsch vom 23.12.2026: Name und Logo nicht ändern): BRAND, Zeichen (zwei Linien laufen in eine) und Wortmarke in Jost in ui/brand.py.
Navigation ab 700 px rechts in der Kopfzeile, darunter als feste Leiste unten (--tabbar-h). Sprunglink und Inhalt kommen aus ui/layout.py
(main_area, #inhalt); <main> liefert Quasar, kein zweites setzen.
Vier Seiten: Start (/; Hero über den ganzen Bildschirm mit Titel, einem Satz, "Jetzt testen" und der frei erfundenen Szene aus ui/landing_scene.py mit
Pausenknopf, höchstens drei zufällige Fahrzeuge (Lkw, Sprinter, Züge), jedes fährt einmal und verschwindet am Ziel; danach eine Bildfolge, die beim Scrollen stehen bleibt und aus Einzelfahrten eine Tour und Bahnstrecken macht, mit Beispielorten und höchstens drei kleinen Fahrzeugen, eine bedienbare Vorschau des Dashboards aus ui/landing_preview.py,
drei Schritte und eine Aktion für eigene Sendungen),
Planer (/rechnen, im Rahmen des Dashboards mit Seitenleiste: Schritt 1 Sendungen mit Kacheln, Liste, Monaten und Startorten, Schritt 2 Regeln (?schritt=2) mit drei Reglern, Verteilung der Distanzen und weiteren Regeln;
je Schritt genau eine Hauptaktion oben rechts, kein Ergebnis im Planer), Ergebnis (/ergebnis, öffnet erst nach "Ergebnis zeigen" im Planer, vorher leitet es dorthin; deshalb kein Link in Kopf, Leiste und Fußzeile.
Dashboard nach Horizon UI, ui/dashboard.py: Seitenleiste mit Übersicht, Karte, Touren, Sendungen; Plan-Umschalter oben, nur wo er etwas ändert (nicht auf Touren und Straße). Übersicht: vier Kacheln, Karte und
Plänevergleich, darunter CO₂e je Monat und größte Einsparungen; die Hauptreihe passt ab 1280 x 800 px auf einen Bildschirm, beide Reihen ab 1920 x 1080 px. Darunter alle Pläne als Liste (?tab=vergleich) und zwei Regler für
einen eigenen Plan, der den Planer nicht ändert. Straße gegen Luftlinie liegt hinter Karte, Darstellung (?tab=strasse). Je Karte ein kurzer Titel und eine Aussage. Karte und Relationsliste ab 1280 x 800 px auf einem Bildschirm), So funktioniert's (/info).
Gates: taste-skill inspect.mjs (Seite und --app) und impeccable detect; bewusst akzeptiert sind Montserrat statt Jost, große Titel, keine Fotos und der Kartennachweis von MapLibre.
Ein Rahmen für alle Seiten: --gutter und --page-max in ui/theme.py; Kopfzeile, Inhalt und Fußzeile beginnen an derselben Kante, keine Seite setzt eigene Ränder.
Die Startseite erklärt das Vorgehen allgemein (Szenarien, Schritte); nur die Vorschau des Dashboards zeigt Zahlen der Beispieldaten, aus dem Rechenkern und so beschriftet;
ausführliche Erklärungen auf /info; Planer und Ergebnis führen ohne Erklärsätze. Höchstens eine Tab-Ebene je Seite, auf /ergebnis ist das die Seitenleiste.
prefers-reduced-motion schaltet Bewegung ab. Keine Verläufe, keine Platzhaltertexte, Farbe nie als einzige
Information, Text mindestens 4,5 : 1, Kartenlinien mindestens 3 : 1. Lkw-Linien folgen der Straßenroute, Bahnlinien
einem möglichen Weg im Schienennetz (src/tk/rail_network.py, nur Darstellung, nie Rechnung); ohne Verlauf ein schematischer Bogen, die Legende nennt es.
Attribution OSM und GeoNames immer sichtbar.

## GitHub Pages
Pages führt kein Python aus. scripts/export_pages.py nimmt die laufende App auf und schreibt eine statische Demo (Start, Übersicht je Plan, /info, dunkel und hell);
sie liegt auf dem Zweig gh-pages und enthält keine einzelnen Sendungen, nur Summen. Nach jeder sichtbaren Änderung neu exportieren.

## Abnahme
pytest, ruff, mypy grün. Abweichung zu expected.json <= 1e-9, Snapshot <= 1e-8.
test_contrast und test_no_placeholders grün.

## Stack
Python 3.12, uv, pydantic v2, pandas, numpy, openpyxl, NiceGUI (Karte: MapLibre GL, src/tk/ui/map_canvas.js),
pytest, hypothesis, ruff, mypy. Kein Sprachmodell eingebunden.
