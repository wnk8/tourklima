---
name: design-system-tourklima
description: Design-System von tourklima (open-design warm-editorial plus Projektregeln) mit Tokens, Komponenten-Zuständen, Planer-Muster und QA-Checkliste. Verwenden bei jeder Änderung an src/tk/ui, an Texten der Oberfläche oder an Screenshots. Danach typeui-fundamentals als Prüfliste laden.
---

<!-- TYPEUI_SH_MANAGED_START -->

# tourklima Design-System

## Mission
Eine ruhige, redaktionell wirkende Website, auf der Disponentinnen und Studierende ohne Vorwissen Sendungen erfassen, Regeln setzen und drei Transportszenarien vergleichen. Die Oberfläche führt, statt zu erklären: Erklärungen stehen nur auf der Seite „So funktioniert's“ (`/info`).

## Brand
- Produkt: tourklima (klein geschrieben); Name `BRAND`, Zeichen und Wortmarke (Jost) in `src/tk/ui/brand.py`
- Zielgruppe: Seminar BLO513/WPML733, Logistikplanung, Prüfende
- Oberfläche: Website mit Startseite, Planer, Ergebnis, So funktioniert's; NiceGUI und Quasar

## Style Foundations
- Quelle: `docs/design-system/tokens.css` (open-design warm-editorial, unverändert), `docs/design-system/tk-overrides.css` (dunkel, Standard) und `docs/design-system/tk-light.css` (nur die Werte, die hell abweichen). Werte nie im Code wiederholen; `src/tk/ui/theme.py` lädt alle drei. `TOKENS` folgt der Ansicht der Seite, deshalb nie als Modulkonstante festhalten.
- Zwei Ansichten, umschaltbar in der Kopfzeile. Hell: weißer Grund, ein leuchtendes Blau führt (Hauptaktion, gewählter Plan, besser, Bahn), Rot heißt schlechter; kein Pastell, kein Grün, keine dunklen Felder.
- Dunkle Ansicht „Nacht“ auf allen Seiten: Grund `--ground` (fast schwarz), alle Flächen `--bg` wie auf der Startseite, auch Landkarten; `--surface` und `--canvas` nur für Hover und kleine Teile, keine Fläche in der Fläche; weiße Schrift. Gewähltes trägt einen weißen Rahmen oder eine weiße Linie. Start und Planer haben je Ansicht eine Hauptaktion als weiße Fläche mit dunkler Schrift, Ergebnis keine. Kein Orange, kein Gelb, keine hellen Felder (Abweichungen 9 und 10).
- Schrift: Montserrat (variabel, lokal) für alles; Überschriften 500 mit enger Laufweite, Satzanfang groß, Zahlen mit `tabular-nums`.
- Skala (wächst von 1440 bis 1920 px mit, für den Beamer): `--text-xs` 13, `--text-sm` 14 bis 16, `--text-md` 15 bis 17, `--text-base` 16 bis 18, `--text-lg` 18 bis 20, `--text-xl` 24 bis 28, `--text-2xl` 32. Inhalte mindestens `--text-sm`; `--text-xs` nur für Seitenleiste und Schritte auf dem Telefon, Tastenhinweise, Kartennachweis und kleine Nebenzeilen unter 1440 px. Ergebnis und Planer sind eine Stufe kleiner (Tokens in `.rs`: `--text-sm` 13 bis 14, `--text-base` 14 bis 16, Zahlen der Kacheln 22 bis 30). Keine festen Schriftgrößen unter 15 px im UI-Code (`test_font_sizes_come_from_the_type_scale`). Titel wachsen mit der Breite: Startseite 34 bis 116 px, Arbeitsseiten und Planer-Schritt 30 bis 60 px.
- Farben (semantisch): `--bg`, `--surface`, `--canvas`, `--line`, `--line-strong`, `--text`, `--text-soft`, `--muted`; `--brand` (Tangerine, auf Start, Planer und Ergebnis nicht verwendet); `--accent` (Reduktion, Lkw im Plan); `--base` (Ist, Zunahme); `--info` (Bahn); `--good` und `--bad` (besser und schlechter als Einzelversand, dunkel mint und rosa, hell blau und rot); `--act` (Hauptaktion, gewählter Plan); `--plan-1`, `--plan-2` (die anderen Pläne); `--stage-*` (Bildfolge der Startseite); `--violet` (Servicegrad); `--note-*`, `--danger-*`.
- Desktop zuerst: Die Seite Ergebnis ist ein Dashboard. Kopf, Kacheln und Hauptreihe passen ab 1280 × 800 px auf einen Bildschirm, ab 1920 × 1080 px auch die zweite Reihe (`test_dashboard_fits_the_screen`). Im Bereich Karte passen Karte und Liste ab 1280 × 800 px (`--pane-h`, `test_map_and_list_fit_on_one_desktop_screen`).
- Breite: Alle Seiten nutzen denselben Rahmen (`--gutter`, höchstens `--page-max` 1920 px); Kopfzeile, Inhalt und Fußzeile beginnen an derselben Kante. Nur Fließtext bleibt auf etwa 68 Zeichen begrenzt.
- Abstände: `--space-1` bis `--space-12` (4 bis 48 px), Abschnitte `--section-y-*`; innen immer kleiner als außen.
- Form: `--radius-sm` 4 (Buttons, Felder), `--radius-md` und `--radius-lg` 6 (Flächen), `--radius-pill` (Pillen). Keine Rahmen und keine Schatten in Ruhe: `--elev-ring` und `--elev-soft` sind `none`; Flächen trennt ein Tonschritt (`--ground`, `--bg`, `--surface`, `--canvas`); Felder haben einen Rahmen in `--line-strong` (3 : 1); `--elev-raised` nur für Menüs. Farben: kühles Grau als einzige Tonleiter, dazu nur Farben mit fester Bedeutung. Kein Kicker über Überschriften, keine 01/02/03, keine Icons in getönten Kreisen; Icons aus `ui/icons.py` (Lucide).
- Bewegung: `--motion-fast` 150 ms, `--motion-base` 240 ms, `--ease-standard`.

## Accessibility
- Ziel: WCAG 2.2 AA.
- Text muss mindestens 4,5 : 1 erreichen, Kartenlinien mindestens 3 : 1 (`tests/test_contrast.py` ist Abnahme).
- Fokus muss sichtbar sein: `--focus-ring` oder 2 px Outline in `--text`, nie entfernen.
- Alles muss per Tastatur erreichbar sein; Umschalter nutzen `aria-pressed`, der Stepper `aria-current="step"`.
- Farbe darf nie die einzige Information sein: Bahn gestrichelt, Delta mit Vorzeichen, Status mit Text.
- Touch-Ziele müssen mindestens 44 × 44 px groß sein (`pointer: coarse`); mit der Maus dürfen Listenzeilen und Icon-Schaltflächen 36 px haben.
- `prefers-reduced-motion: reduce` muss jede Bewegung abschalten.

## Writing Tone
Deutsch, knapp, handlungsorientiert. Überschriften als Frage oder Aufforderung („Woher kommen deine Sendungen?“). Keine Gedankenstriche, keine Auslassungspunkte, keine Floskeln, keine Erklärsätze auf Start, Planer und Ergebnis. Satzanfang groß, sonst Satzschreibung (kein Title Case).

## Rules: Do
- Komponenten müssen nur `var(--…)` verwenden.
- Start und Planer sollen je Ansicht genau eine weiß gefüllte Hauptaktion haben, die Seite Ergebnis keine.
- Jeder Button muss die Zustände default, hover, focus-visible, active, disabled und loading haben; Felder zusätzlich error.
- Leere Zustände müssen eine nächste Aktion anbieten.
- Lange Inhalte (Tabellen, Ortsnamen) müssen umbrechen oder horizontal im eigenen Container scrollen, nie die Seite.

## Rules: Don't
- Keine Verläufe, keine Emojis, keine Glas- oder Neumorphismus-Effekte.
- Keine Radien über 6 px (außer Pillen und Punkten).
- Keine Tooltips oder Hilfetexte, die Formeln, Quellen oder Zellen erklären: Das gehört nach `/info`.
- Keine verschachtelten Tab-Ebenen; höchstens eine Tab-Ebene je Seite (auf Ergebnis die Seitenleiste).
- Keine Platzhaltertexte (`tests/test_no_placeholders.py`).

## Komponenten
- **Navigation:** Wortmarke links, Seitenlinks Start, Planer, So funktioniert's, als Gruppe rechts; das Ergebnis öffnet erst nach dem Planer, aktive Seite unterstrichen. Bleibt beim Scrollen stehen. Unter 700 px feste Leiste unten mit Icon und Text. Davor ein Sprunglink zu `#inhalt` (`layout.main_area`).
- **Planer (`ui/app.py`, Klassen `pl-*`):** Rahmen des Dashboards, zwei Schritte in der Seitenleiste. Sendungen: Kacheln, Quelle, Monate, Startorte. Regeln: drei Regler, Verteilung der Distanzen, weitere Regeln offen. `?schritt=2` öffnet die Regeln. Beide Schritte passen ab 1920 × 1080 px auf einen Bildschirm, darunter bleibt die Hauptaktion sichtbar (`test_planner_fits_the_screen`). Schließen die Regeln die Bahn aus, steht der Grund über dem Diagramm.
- **Hauptaktion im Planer:** oben rechts, ohne gültige Sendung gesperrt. Rückmeldungen und fehlerhafte Zeilen stehen zwischen Auswahl und Eingabe.
- **Bildfolge der Startseite (`lp-story`, `lp-show`):** folgt dem Scrollen, bei `prefers-reduced-motion` stehen alle Schritte still nebeneinander lesbar. Zahlen der Vorschau kommen aus `ui/landing_preview.py`. Orte und Sendungen der Karte sind Beispiele (`PLACES`), höchstens drei kleine Fahrzeuge, ein Ziel ist offen, bis geliefert ist; Pausenknopf „Fahrten anhalten“.
- **Hero-Szene (`ui/landing_scene.py`):** Einzelfahrten zuerst, dann zwei oder drei Routen mit je einem zufälligen Fahrzeug. Jedes fährt einmal vorwärts und verschwindet am Ziel.
- **Regel (`tk-rule`):** Name und Standard links, Zahl zum Tippen rechts, Regler darunter (rechnet beim Loslassen). Das Zahlenfeld nimmt auch Werte jenseits des Reglers.
- **Auswahlkarte:** Titel, bei Bedarf eine Zeile Kontext, ganze Fläche klickbar, mit Icon; ausgewählt mit weißem Rahmen, Haken und `aria-pressed="true"`.
- **Kennzahlkarte:** Beschriftung, Zahl, Delta-Pille; optional ein Link „Herleitung“ nach `/info?tab=erklaerung&k=…`.
- **Seitenleiste (`rs-side`):** Bereiche mit Icon und Name, der gewählte weiß mit weißer Linie und `aria-current`. Unter 900 px eine Zeile zum Wischen über dem Inhalt. Ein Eintrag nur für Bereiche mit eigener Frage: Übersicht, Karte, Touren, Sendungen; im Planer Sendungen und Regeln.
- **Plan-Umschalter (`rs-plan`):** drei Schaltflächen mit dem Linienschema der Startseite (`landing_page.scheme`), die gewählte mit weißem Rahmen. Steht nur dort, wo er etwas ändert, also nicht auf Touren und Straße.
- **Dashboard-Karte (`db-card`, `ui/dashboard.py`):** kurzer Titel, genau eine Aussage, kein Erklärtext, keine Zahl doppelt. Kachel (`db-tile`): Name, große Zahl, Änderung gegen den Einzelversand. Diagramme: gewählter Plan in `--act`, die anderen in `--plan-1` und `--plan-2`, Bahn in `--info`; genaue Werte im Tooltip. Relation in der Kurzliste: ein Klick hebt sie auf der Karte hervor, ein zweiter löst sie.
- **Eigener Plan (`OwnPlan`):** zwei Regler, rechnet beim Loslassen mit `Session.variant`, ändert Planer und Pläne nicht; bis zu drei Pläne lassen sich merken. Auf dem Telefon wird jede Tabellenzeile ein Block.
- **Umschalter (`components.Segment`):** Fläche `--bg`, aktiv weiß gefüllt mit dunkler Schrift; der Browser markiert sofort, Python folgt.
- **Relationsliste:** Kopfzeile sortiert, Kopf und Zeilen teilen ein Raster. Die Auswahl öffnet `tk-detail` über der Karte, die Liste bleibt stehen. Tastatur: `/` sucht, Pfeile gehen durch die Liste, Enter öffnet, Esc schließt.
- **Karte:** Bahn gestrichelt entlang der Gleise, in der Legende „Bahn, möglicher Verlauf“, nie als echte Trasse bezeichnen. Bedienelemente auf `--surface` mit Linie. Der Ausschnitt umfasst Orte und ganze Straßenroute, Ortsnamen wachsen mit der Breite. Das Detail liegt mit feiner Linie über der Karte, der Kartennachweis bleibt daneben sichtbar.
- **Diagramme (ECharts):** Titel hell und über der Legende, Schrift mindestens 14 px (auf der Übersicht 13), Beschriftungen stoßen nie aneinander, eigenes Layout bis 520 px mit Rückkehr zum Standard. Namen von Routen auf farbigen Pillen sind dunkel (`ink`).
- **Tabelle neben der Karte (`tk-side-table`):** Lange Namen brechen um, alle Zahlenspalten bleiben sichtbar.
- **Bedienelemente einer Ansicht (`tk-map-bar`):** eine Zeile über dem Inhalt des Bereichs.

## QA-Checkliste
- [ ] `make lint test` grün, insbesondere `test_contrast` und `test_no_placeholders`
- [ ] Keine Hex-Werte in `src/tk/ui` außerhalb des Token-Loaders
- [ ] Jede Ansicht: eine Hauptaktion (im Planer „Weiter zu den Regeln“ und „Ergebnis zeigen“, auf Ergebnis keine), eine Tab-Ebene, kein Erklärsatz außerhalb von `/info`
- [ ] Alle Zustände der Buttons und Felder sichtbar geprüft (hover, focus-visible, disabled, loading, error)
- [ ] Jede Ansicht dunkel und hell geprüft
- [ ] 390, 1440 und 1920 px (Beamer): keine horizontale Scrollleiste, Touch-Ziele ≥ 44 px, Aktionszeile bedienbar
- [ ] Tastatur: Sprunglink zuerst, Tab-Reihenfolge logisch, Fokus immer sichtbar, Tabellenköpfe und Tourzeilen mit Enter und Leertaste
- [ ] Attribution OSM und GeoNames sichtbar
- [ ] Danach `typeui-fundamentals` als zweite Prüfliste durchgehen

<!-- TYPEUI_SH_MANAGED_END -->
