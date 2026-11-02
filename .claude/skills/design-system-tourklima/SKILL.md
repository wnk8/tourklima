---
name: design-system-tourklima
description: Design-System von TK. TourKlima (open-design warm-editorial plus Projektregeln) mit Tokens, Komponenten-Zuständen, Wizard-Muster und QA-Checkliste. Verwenden bei jeder Änderung an src/tk/ui, an Texten der Oberfläche oder an Screenshots. Danach typeui-fundamentals als Prüfliste laden.
---

<!-- TYPEUI_SH_MANAGED_START -->

# TK. TourKlima Design-System

## Mission
Eine ruhige, redaktionell wirkende Website, auf der Disponentinnen und Studierende ohne Vorwissen Sendungen erfassen, Regeln setzen und drei Transportszenarien vergleichen. Die Oberfläche führt, statt zu erklären: Erklärungen stehen nur auf der Seite „So funktioniert's“ (`/info`).

## Brand
- Produkt: TK. TourKlima, Wortmarke „TK.“ (Konstante `BRAND` in `src/tk/ui/layout.py`)
- Zielgruppe: Seminar BLO513/WPML733, Logistikplanung, Prüfende
- Oberfläche: Website mit Startseite, Planer (Wizard), Ergebnis, So funktioniert's; NiceGUI und Quasar

## Style Foundations
- Quelle: `docs/design-system/tokens.css` (open-design warm-editorial, unverändert) und `docs/design-system/tk-overrides.css`. Werte nie im Code wiederholen; `src/tk/ui/theme.py` lädt beide Dateien.
- Visueller Stil: warmes Papier, fast schwarze Schrift, Serif für Überschriften und wichtige Zahlen, ein Akzentelement je Ansicht.
- Schrift: Überschriften und Kennzahlen `--font-display` und Text `--font-body`: beide Jost (variabel, lokal); Überschriften 500, Satzanfang groß, fünf Größen (14 klein, 18 Text, 24 Lead, 32 Überschrift, 40 Ergebniszahl), Zahlen mit `tabular-nums`.
- Skala: `--text-xs` 12, `--text-sm` 14, `--text-base` 17, `--text-lg` 20, `--text-xl` 28, `--text-2xl` 42, `--text-3xl` 64, `--text-4xl` 88. Startseite H1 `--text-3xl` bis `--text-4xl`; Arbeitsseiten H1 höchstens `--text-2xl`; Wizard-Schritt `--text-xl`.
- Farben (semantisch): `--bg`, `--surface`, `--canvas`, `--line`, `--line-strong`, `--text`, `--text-soft`, `--muted`; `--brand` (primäre Aktion, Link, Fokus); `--accent` (Reduktion, Lkw im Plan); `--base` (Ist, Zunahme); `--info` (Bahn); `--violet` (Servicegrad); `--note-*`, `--danger-*`.
- Breite: Seiten nutzen die volle Bildschirmbreite mit Randabstand `--gutter` (bis 72 px), kein `--container-max`; nur Fließtext bleibt auf etwa 68 Zeichen begrenzt.
- Abstände: `--space-1` bis `--space-12` (4 bis 48 px), Abschnitte `--section-y-*`; innen immer kleiner als außen.
- Form: `--radius-sm` 10 (Buttons, Felder), `--radius-md` 16 (Karten), `--radius-pill` (Pillen, Umschalter). Keine Rahmen und keine Schatten in Ruhe: `--elev-ring` und `--elev-soft` sind `none`; Flächen trennt ein Tonschritt (`--bg` Weiß, `--surface` #f4f4f2, `--canvas` heller Navy-Ton); `--elev-raised` nur für Menüs. Farben: Navy als einzige Tonleiter, Tangerine (`--brand`) nur als Füllung der einen Hauptaktion mit Navy-Schrift. Kein Kicker über Überschriften, keine 01/02/03, keine Icons in getönten Kreisen; Icons aus `ui/icons.py` (Lucide).
- Bewegung: `--motion-fast` 150 ms, `--motion-base` 240 ms, `--ease-standard`.

## Accessibility
- Ziel: WCAG 2.2 AA.
- Text muss mindestens 4,5 : 1 erreichen, Kartenlinien mindestens 3 : 1 (`tests/test_contrast.py` ist Abnahme).
- Fokus muss sichtbar sein: `--focus-ring` oder 2 px Outline in `--brand`, nie entfernen.
- Alles muss per Tastatur erreichbar sein; Umschalter nutzen `aria-pressed`, der Stepper `aria-current="step"`.
- Farbe darf nie die einzige Information sein: Bahn gestrichelt, Delta mit Vorzeichen, Status mit Text.
- Touch-Ziele müssen mindestens 44 × 44 px groß sein.
- `prefers-reduced-motion: reduce` muss jede Bewegung abschalten.

## Writing Tone
Deutsch, knapp, handlungsorientiert. Überschriften als Frage oder Aufforderung („Woher kommen deine Sendungen?“). Keine Gedankenstriche, keine Auslassungspunkte, keine Floskeln, keine Erklärsätze auf Start, Planer und Ergebnis. Satzanfang groß, sonst Satzschreibung (kein Title Case).

## Rules: Do
- Komponenten müssen nur `var(--…)` verwenden.
- Jede Ansicht soll genau ein Element in `--brand` haben (primärer Button oder Kernzahl).
- Jeder Button muss die Zustände default, hover, focus-visible, active, disabled und loading haben; Felder zusätzlich error.
- Leere Zustände müssen eine nächste Aktion anbieten.
- Lange Inhalte (Tabellen, Ortsnamen) müssen umbrechen oder horizontal im eigenen Container scrollen, nie die Seite.

## Rules: Don't
- Keine Verläufe, keine Emojis, keine Glas- oder Neumorphismus-Effekte.
- Keine Radien unter 8 px oder über 24 px (außer Pillen).
- Keine Tooltips oder Hilfetexte, die Formeln, Quellen oder Zellen erklären: Das gehört nach `/info`.
- Keine verschachtelten Tab-Ebenen; höchstens eine Tab-Ebene je Seite.
- Keine Platzhaltertexte (`tests/test_no_placeholders.py`).

## Komponenten
- **Navigation:** Wortmarke links, Seitenlinks Start, Planer, Ergebnis, So funktioniert's, rechts eine Aktion. Bleibt beim Scrollen stehen.
- **Begleitweg (Planer, `ui/journey.py`):** alle Abschnitte untereinander auf einer Seite, links eine Linie, die sich beim Scrollen bis zum erreichten Schritt zeichnet. Gesperrte Abschnitte zeigen nur Nummer und Titel, Inhalt zugeklappt; Schritt 4 baut sein Ergebnis erst beim Öffnen. Knoten: gesperrt (Nummer), aktiv (`--brand`, Puls), erledigt (Haken auf `--accent-tint`). Nach „Weiter“ scrollt die Seite sanft zum nächsten Abschnitt; `prefers-reduced-motion` springt ohne Animation.
- **Abschnitt (`tk-stage`):** Titel als Frage, Statuszeile, Inhalt, eigene Aktion. Zustände: `is-locked` (Deckkraft 0,4, `inert`, Hinweis „Erst Schritt n abschließen“), `is-active` (Karte angehoben, Aktion in `--brand`), `is-done` (Aktion entfällt, bleibt bearbeitbar). Ohne gültige Sendung sind alle Abschnitte nach 01 gesperrt.
- **Stepper:** nur auf der Seite Ergebnis; Sendungen, Prüfen, Regeln, Ergebnis mit Haken. Unter 700 px nur Nummern.
- **Auswahlkarte:** Titel und eine Zeile Kontext, ganze Fläche klickbar, ausgewählt mit Rahmen in `--brand` und `aria-pressed="true"`.
- **Kennzahlkarte:** Beschriftung, Zahl in Serif, Delta-Pille; optional ein Link „Herleitung“ nach `/info?tab=erklaerung&k=…`.
- **Umschalter:** Pillen auf `--canvas`, aktiv `--surface`.

## QA-Checkliste
- [ ] `make lint test` grün, insbesondere `test_contrast` und `test_no_placeholders`
- [ ] Keine Hex-Werte in `src/tk/ui` außerhalb des Token-Loaders
- [ ] Jede Ansicht: ein Akzentelement (im Planer die Aktion des aktiven Abschnitts), eine Tab-Ebene, kein Erklärsatz außerhalb von `/info`
- [ ] Alle Zustände der Buttons und Felder sichtbar geprüft (hover, focus-visible, disabled, loading, error)
- [ ] 1440 px und 390 px: keine horizontale Scrollleiste, Touch-Ziele ≥ 44 px, Wizard-Leiste bedienbar
- [ ] Tastatur: Tab-Reihenfolge logisch, Fokus immer sichtbar
- [ ] Attribution OSM und GeoNames sichtbar
- [ ] Danach `typeui-fundamentals` als zweite Prüfliste durchgehen

<!-- TYPEUI_SH_MANAGED_END -->
