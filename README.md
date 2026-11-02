# tourklima: Transportplanung, die Fahrten bündelt

tourklima ist eine Web-App für die Transportplanung. Sie nimmt eine Liste von Sendungen (Datum, Start, Ziel, Gewicht) und rechnet aus, wie viel CO₂e, Kosten und Lkw-Kilometer drei verschiedene Pläne verursachen:

1. **Einzelversand**: jede Sendung fährt allein mit dem passenden Lkw (der heutige Zustand, „Ist“).
2. **Bündelung**: Sendungen vom selben Startort am selben Tag fahren gemeinsam als Tour.
3. **Bahn und Bündelung**: lange Strecken gehen auf die Bahn, der Rest wird gebündelt.

Die App ist der Python-Nachbau des Excel-Modells v11 „Nachhaltiges Transportkonzept“ (Seminar Planungsprozesse BLO513/WPML733, HWG Ludwigshafen). Die Excel bleibt maßgeblich: Alle Kennzahlen und alle 2.266 Sendungen der Beispieldaten stimmen auf neun Nachkommastellen mit ihr überein.

![Startseite von tourklima mit Titel, Aktion „Jetzt testen“ und animiertem Netz](docs/images/00_start.png)

## Das Ergebnis der Beispieldaten auf einen Blick

| Plan | Was passiert | CO₂e | Kosten | Lkw-km | Servicegrad |
|---|---|---:|---:|---:|---:|
| Einzelversand (Ist) | jede Sendung einzeln im kleinsten passenden Fahrzeug | 306.924 kg | 841.804 € | 812.758 km | 100 % |
| Bündelung (M2) | Sendungen je Tag und Startort zu Touren zusammengefasst | −16,9 % | −24,9 % | −28,2 % | 100 % |
| Bahn und Bündelung (M3) | erst Bahn prüfen, dann die übrigen Sendungen bündeln | −53,3 % | −24,9 % | −67,7 % | 75,7 % |

Gerechnet mit den Beispieldaten der Excel-Mappe: 2.266 Sendungen ab Mannheim, Karlsruhe und Stuttgart zu 15 Zielorten. Der Servicegrad sinkt bei M3, weil die Bahn einen Tag länger braucht; das ist der Zielkonflikt, den die App sichtbar macht.

## Inhalt

1. [So benutzt du die App](#so-benutzt-du-die-app)
2. [Die Seiten im Überblick](#die-seiten-im-überblick)
3. [Installation in unter 10 Minuten](#installation-in-unter-10-minuten)
4. [Optionale Schlüssel: Straßenrouten und Assistent](#optionale-schlüssel-straßenrouten-und-assistent)
5. [Wie gerechnet wird](#wie-gerechnet-wird)
6. [Aufbau des Projekts](#aufbau-des-projekts)
7. [Tests und Abnahme](#tests-und-abnahme)
8. [Design](#design)
9. [Daten und Lizenzen](#daten-und-lizenzen)

## So benutzt du die App

Der kürzeste Weg: auf der Startseite **Jetzt testen** klicken. Die App lädt die Beispieldaten, rechnet alle drei Pläne und öffnet das Ergebnis.

Mit eigenen Sendungen geht es in drei Schritten durch den **Planer**:

| Schritt | Was du tust | Was die App macht |
|---|---|---|
| 1. Sendungen laden | Beispieldaten wählen, eine CSV- oder Excel-Datei hochladen, Zeilen aus Excel einfügen, Sendungen einzeln eintippen oder in eigenen Worten beschreiben | liest die Spalten wie im Blatt Input der Excel (A bis H) |
| 2. Prüfen | nichts, nur nachsehen | prüft jede Zeile auf Ort, Datum und Gewicht; fehlerhafte Zeilen rechnen nicht mit und werden mit Grund gelistet |
| 3. Regeln setzen | bei Bedarf Werte ändern, etwa „Bahn ab 500 km“ | rechnet sofort neu; „Auf Standard zurücksetzen“ stellt die Werte der Excel wieder her |

Ein Schritt öffnet sich erst, wenn der vorige erledigt ist. Nach Schritt 3 öffnet **Ergebnis zeigen** die Ergebnisseite.

![Planer: Schritt 1 mit den vier Wegen, Sendungen zu laden](docs/images/08_rechnen.png)

## Die Seiten im Überblick

Die App hat vier Seiten, erreichbar über die Kopfzeile.

### Start

Erklärt in wenigen Sätzen, was tourklima macht: die drei Pläne nebeneinander mit kleinem Schema, die drei Schritte und was im Hintergrund geprüft wird.

![Startseite: die drei Pläne nebeneinander mit Schema und kurzem Fall](docs/images/06_szenarien.png)

### Ergebnis

Oben steht in einem Satz, was der gewählte Plan bringt, etwa „53,3 % weniger CO₂e“. Darunter vergleichen drei Spalten Einzelversand, Bündelung und Bahn mit CO₂e, Kosten, Lkw-Kilometern und Servicegrad, jeweils als Zahl und Balken. Ein Klick auf eine Spalte stellt die Seite auf diesen Plan um.

![Ergebnis: Kernaussage und die drei Pläne im Vergleich](docs/images/01_uebersicht.png)

Unter **Details** liegen vier Ansichten:

| Ansicht | Was du siehst |
|---|---|
| Karte | alle Relationen vorher und nachher als Luftlinie; Bahn gestrichelt. Ein Klick auf eine Linie zeigt die Relation im Detail: wie viele Sendungen gebündelt fahren und was das an CO₂e und Kosten ändert |
| Touren | eine Sammeltour auf der Karte mit allen Stopps, daneben Einzelfahrten gegen Tour und die vier Bedingungen, unter denen gebündelt wird |
| Straße | echte Lkw-Routen neben der Luftlinie und der daraus gemessene Straßenfaktor |
| Sendungen | jede Sendung mit Distanz, Verkehrsträger, Tour, CO₂e und Kosten; filterbar |

Am Ende der Seite: **Regeln ändern** führt zurück in den Planer, **Als CSV exportieren** und **Als Excel exportieren** schreiben die Sendungen im Schema des Blatts Input zurück, damit sie in die Excel passen.

| Eine Relation im Detail | Eine Tour im Detail |
|---|---|
| [![Karte mit Relation Stuttgart nach Mainz](docs/images/02_relation.png)](docs/images/02_relation.png) | [![Tour 47 ab Mannheim mit 17 Sendungen](docs/images/03_tour.png)](docs/images/03_tour.png) |

![Straßenrouten gegen Luftlinie mit Tabelle der Faktoren](docs/images/04_strasse.png)

### So funktioniert's

Hier steht alles zum Nachlesen: der Ablauf, jede Kennzahl mit Formel, Parametern, Quelle und Abweichung zur Excel, alle Annahmen, die 20 Prüfungen der Excel, eine Sensitivitätsanalyse und das Protokoll des Assistenten.

| Eine Kennzahl erklärt | Die 20 Prüfungen der Excel |
|---|---|
| [![Kennzahl CO₂e mit Formel und Verifikation](docs/images/05_erklaerung.png)](docs/images/05_erklaerung.png) | [![Prüfungen gegen die Excel, alle bestanden](docs/images/09_pruefungen.png)](docs/images/09_pruefungen.png) |

### Sendungen in eigenen Worten

Im Planer unter **In Worten** beschreibst du eine Sendung als Satz, etwa „Am 05.05.2025 gehen 800 kg auf 2 Paletten von Stuttgart nach Hamburg“. Der Assistent übernimmt nur Werte, die im Satz stehen, ruft den Rechenkern auf und nennt nur Zahlen, die der Rechenkern geliefert hat. Ohne Schlüssel läuft er im Demo-Modus mit drei aufgezeichneten Fällen.

![Assistent im Demo-Modus mit übernommener Sendung](docs/images/07_assistent.png)

### Auf dem Smartphone

Alle Seiten passen sich der Bildschirmbreite an.

<p>
  <img src="docs/images/10_mobil_start.png" alt="Startseite auf dem Smartphone" width="240">
  &nbsp;
  <img src="docs/images/10_mobil_rechnen.png" alt="Planer auf dem Smartphone" width="240">
  &nbsp;
  <img src="docs/images/10_mobil_ergebnis.png" alt="Ergebnis auf dem Smartphone" width="240">
</p>

## Installation in unter 10 Minuten

Du brauchst: macOS, Linux oder Windows, Internet für die Installation und die Excel-Mappe der Gruppe.

```bash
# 1. uv installieren (bringt Python 3.12 selbst mit)
curl -LsSf https://astral.sh/uv/install.sh | sh          # macOS, Linux
# Windows (PowerShell): powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# 2. Projekt holen und Pakete installieren
git clone https://github.com/wnk8/Transportoptimierung.git
cd Transportoptimierung
uv sync

# 3. Excel-Mappen nach data/excel kopieren (sie liegen nicht im Repository)
#    Thema1_Transportkonzept_v11_Beispieldaten.xlsx   (Pflicht)
#    Thema1_Transportkonzept_v11.xlsx                 (Vorlage, nur für den Round-Trip-Test)

# 4. Referenzwerte aus der Excel erzeugen und die App starten
make reference
make run          # öffnet http://127.0.0.1:8080
```

Ohne `make` (etwa unter Windows): `PYTHONPATH=src uv run python -m tk.ui.app` startet die App, `uv run pytest -q` die Tests.

Hinweis für macOS: In synchronisierten Ordnern (etwa dem Schreibtisch mit iCloud) blendet macOS eine Installationsdatei aus und Python findet das Paket nicht. Deshalb setzen Makefile und Tests `PYTHONPATH=src`.

## Optionale Schlüssel: Straßenrouten und Assistent

Die App läuft ohne Schlüssel. Zwei kostenlose Schlüssel schalten Zusatzfunktionen frei. Sie gehören nur in die Datei `.env` (von git ausgeschlossen), nie in Code, Chat oder `.env.example`.

```bash
cp .env.example .env    # .env öffnen und die Werte eintragen
make routes             # Straßenrouten einmalig abrufen (etwa 10 Minuten), danach offline
```

| Schlüssel | Woher | Wofür |
|---|---|---|
| `ORS_API_KEY` | Konto bei openrouteservice.org, im Dashboard einen Token anlegen | echte Lkw-Routen für die Ansicht Straße und für Touren |
| `GEMINI_API_KEY` | aistudio.google.com, „Get API key“ | freie Sätze im Assistenten; ohne Schlüssel Demo-Modus |
| `GEMINI_MODEL` | optional | Standard ist `gemini-flash-lite-latest` |

Die kostenlose Gemini-Stufe darf Eingaben zur Produktverbesserung nutzen: dort nur Testdaten eingeben.

## Wie gerechnet wird

Jede Formel ist eine Zellformel der Excel (Formelregister im Blatt Assumptions, K2). Quellen und Belegstand stehen in [docs/Annahmen.md](docs/Annahmen.md) und in der App unter So funktioniert's.

| Schritt | Regel in einfachen Worten |
|---|---|
| Distanz | eingegebene Entfernung, sonst Relationstabelle, sonst Luftlinie zwischen den PLZ-Mittelpunkten mal Straßenfaktor 1,22 |
| Fahrzeug | das kleinste Fahrzeug, in das Gewicht und Paletten passen (Sprinter, Lkw 7,5 t, Lkw 12 t, Sattelzug 40 t); Paletten ohne Angabe aus Gewicht ÷ 268 kg |
| CO₂e | Fahrzeug-Kilometer × CO₂e je km der Fahrzeugklasse × Auslastungsfaktor; zur Kontrolle zusätzlich Tonnenkilometer × GLEC-Faktor |
| Bahn (M3) | ab 500 km, wenn die Zusatzlaufzeit zulässig ist und die Kosten höchstens 10 % steigen; Vor- und Nachlauf per Lkw |
| Bündelung (M2) | je Tag und Startort werden Sendungen nacheinander auf Touren verteilt (Next-Fit); eine Tour gilt, wenn sie mindestens 2 Sendungen hat, eine davon unter 50 % ausgelastet ist, CO₂e sinkt und die Kosten höchstens 10 % steigen |
| Aufteilung | Werte einer Tour werden nach Tonnenkilometern auf ihre Sendungen verteilt |
| Servicegrad | Anteil der Sendungen ohne Zusatztag, also 1 − Anteil der Bahnsendungen |

## Aufbau des Projekts

| Ordner | Inhalt |
|---|---|
| `src/tk` | Rechenkern ohne Oberfläche: Orte, Distanz, Fahrzeug, Emissionen, Kosten, Bahn, Bündelung, Szenarien, Prüfungen, Erklärungen, Export |
| `src/tk/compare.py`, `src/tk/routing.py` | Vergleiche für die Karte und Straßenrouten (OpenRouteService mit Cache) |
| `src/tk/agent` | Assistent: Werkzeuge, Ablauf mit Zahlenprüfung, Protokoll, Demo-Modus |
| `src/tk/ui` | Oberfläche (NiceGUI, Leaflet, ECharts): Startseite `landing_page.py`, Planer `app.py` und `journey.py`, Ergebnis `results_page.py`, Erklärungen `info_page.py`, Design `theme.py`, Marke `brand.py`, Icons `icons.py` |
| `scripts` | `make_reference.py` (Referenz aus der Excel), `make_routes.py` (Straßenrouten) |
| `tests` | Abnahme gegen die Excel, Eigenschaften, Assistent, Routing, Export, Kontrast, Design-Tokens, Platzhalter |
| `docs` | [Gesamtpaket](docs/Gesamtpaket.md), [Annahmen](docs/Annahmen.md), [Demo-Skript](docs/Demo_Skript.md), [Prompt-Log](docs/prompt_log.md), [Prüfprotokoll](docs/Pruefprotokoll.md), [Design-System](docs/design-system/PROVENANCE.md) |

## Tests und Abnahme

```bash
make lint test      # ruff, mypy und pytest
```

Die Abnahme ist bestanden, wenn alle Tests grün sind. Dabei weichen Kennzahlen und alle Zeilen der Sendungen, Touren und Routen höchstens 1e-9 von der Excel ab, die Sensitivität höchstens 1e-8, und die 20 Prüfungen der Excel stimmen. Tests, die die Excel-Mappe brauchen, werden ohne Mappe übersprungen (etwa in GitHub Actions). Weitere Tests prüfen, dass jeder Text mindestens 4,5 : 1 Kontrast hat und im Oberflächen-Code keine festen Farbwerte stehen.

## Design

Ruhig und reduziert: weißer Grund, Navy als einzige Farbfamilie, Tangerine nur für die eine Hauptaktion je Seite, die Schrift Jost für alles. Flächen unterscheiden sich nur durch einen leichten Tonschritt, nicht durch Schatten oder Rahmen. Die Gestaltung folgt der Richtung „The quiet instrument“ aus [taste-skill](https://github.com/Leonxlnx/taste-skill) (Blatt in `.taste-skill/direction.json`) und wurde mit dessen Browser-Prüfung und mit [impeccable](https://github.com/pbakaus/impeccable) geprüft. Farben und Größen kommen nur aus Design-Tokens (`docs/design-system/tk-overrides.css` auf Basis von open-design „warm-editorial“). Das Zeichen der Marke zeigt zwei Linien, die zu einer zusammenlaufen: Sendungen werden gebündelt. Bewegung schaltet sich bei „reduzierter Bewegung“ im Betriebssystem ab.

## Daten und Lizenzen

Code: MIT-Lizenz (`LICENSE`). Excel-Mappen, Referenz-CSVs und der Routen-Cache liegen nicht im Repository.

Postleitzahl- und Ortsdaten: GeoNames, geonames.org, CC BY 4.0. Kartendaten: © OpenStreetMap contributors (ODbL). Routen: © openrouteservice.org by HeiGIT. Umriss Deutschlands: Natural Earth (gemeinfrei). Schrift: Jost (SIL OFL 1.1). Icons: Lucide (ISC). Design-Grundlage: open-design warm-editorial (Apache 2.0), typeui (MIT). Alle Komponenten: [THIRD_PARTY.md](THIRD_PARTY.md).
