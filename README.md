<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/banner_hell.png">
  <img src="docs/images/banner.png" alt="tourklima: Muss das einzeln fahren? Punktkarte von Deutschland mit Fahrten ab mehreren Startorten">
</picture>

# tourklima: Transportplanung, die Fahrten bündelt

**[Demo im Browser öffnen](https://wnk8.github.io/Transportoptimierung/)**, ohne Installation. Sie zeigt Startseite, Ergebnis der Beispieldaten und alle Erklärungen. Eigene Sendungen und Regeln rechnet nur die [installierte App](#installation-in-unter-10-minuten), denn GitHub Pages führt kein Python aus.

tourklima ist eine Web-App für die Transportplanung. Sie nimmt eine Liste von Sendungen (Datum, Start, Ziel, Gewicht) und rechnet aus, wie viel CO₂e, Kosten und Lkw-Kilometer drei verschiedene Pläne verursachen:

1. **Einzelversand**: jede Sendung fährt allein mit dem passenden Lkw. Das ist der Vergleichswert, in der App auch „Ist“, nicht der tatsächliche Zustand.
2. **Bündelung**: Sendungen vom selben Startort am selben Tag fahren gemeinsam als Tour.
3. **Bahn und Bündelung**: lange Strecken gehen auf die Bahn, der Rest wird gebündelt.

Die App ist der Python-Nachbau des Excel-Modells v13 „Nachhaltiges Transportkonzept“ (Seminar Planungsprozesse BLO513/WPML733, HWG Ludwigshafen). Die Excel bleibt maßgeblich: Alle Kennzahlen und alle 2.266 Sendungen der Beispieldaten stimmen auf neun Nachkommastellen mit ihr überein.

## Das Ergebnis der Beispieldaten auf einen Blick

| Plan | Was passiert | CO₂e | Kosten | Lkw-km | Servicegrad |
|---|---|---:|---:|---:|---:|
| Einzelversand (Ist) | jede Sendung einzeln im kleinsten passenden Fahrzeug | 306.924 kg | 841.804 € | 812.758 km | 100 % |
| Bündelung (M2) | Sendungen je Tag und Startort zu Touren zusammengefasst | −14,4 % | −17,9 % | −18,4 % | 100 % |
| Bahn und Bündelung (M3) | erst Bahn prüfen, dann die übrigen Sendungen bündeln | −50,8 % | −17,9 % | −57,9 % | 75,7 % |

Gerechnet mit den Beispieldaten der Excel-Mappe: 2.266 Sendungen ab Mannheim, Karlsruhe und Stuttgart zu 15 Zielorten. Der Servicegrad sinkt bei M3, weil die Bahn einen Tag länger braucht; das ist der Zielkonflikt, den die App sichtbar macht.

Die Prozentwerte gelten gegen den Einzelversand. Der Datensatz enthält auch 621 tatsächlich gefahrene Touren, in denen Sendungen schon zusammengefasst sind. Gegen sie spart M3 rund 41 % CO₂e, M2 nichts (+3 %). Diese und weitere Grenzen stehen in [docs/Annahmen.md](docs/Annahmen.md), Abschnitt 7.1.

## Inhalt

1. [So benutzt du die App](#so-benutzt-du-die-app)
2. [Die Seiten im Überblick](#die-seiten-im-überblick)
3. [Installation in unter 10 Minuten](#installation-in-unter-10-minuten)
4. [Optionaler Schlüssel: Straßenrouten](#optionaler-schlüssel-straßenrouten)
5. [Wie gerechnet wird](#wie-gerechnet-wird)
6. [Aufbau des Projekts](#aufbau-des-projekts)
7. [Tests und Abnahme](#tests-und-abnahme)
8. [Design](#design)
9. [Daten und Lizenzen](#daten-und-lizenzen)

## So benutzt du die App

Der kürzeste Weg: auf der Startseite **Jetzt testen** klicken. Die App lädt die Beispieldaten und führt durch den Planer zum Ergebnis.

Mit eigenen Sendungen geht es über den **Planer**. Er führt in zwei Schritten zum Ergebnis, erst Sendungen, dann Regeln:

| Schritt | Was du tust | Was die App macht |
|---|---|---|
| 1. Sendungen laden | Beispieldaten wählen, eine CSV- oder Excel-Datei hochladen, Zeilen aus Excel einfügen oder Sendungen einzeln eintippen | liest die Spalten wie im Blatt Input der Excel (A bis H) |
| 2. Regeln setzen | bei Bedarf Zahl oder Regler ändern, etwa „Bahn ab 500 km“ | rechnet sofort neu; „Auf Standard zurücksetzen“ stellt die Werte der Excel wieder her |
| 3. Ergebnis ansehen | Pläne vergleichen, Karte und Touren öffnen | zeigt CO₂e, Kosten, Lkw-Kilometer und Servicegrad je Plan |

Die Prüfung läuft beim Laden mit: Zeilen mit falschem Ort, Datum oder Gewicht rechnen nicht mit, stehen mit Grund über der Eingabe und lassen sich mit einem Klick entfernen. Wer keine Regel ändern will, klickt nach dem Laden auf **Weiter zu den Regeln** und dort gleich auf **Ergebnis zeigen**.

![Planer, Schritt Regeln: Regler für die Bahn, Verteilung der Distanzen und weitere Regeln](docs/images/08_rechnen.png)

## Die Seiten im Überblick

Die App hat vier Seiten. Start, Planer und So funktioniert's stehen in der Kopfzeile; das Ergebnis öffnet sich, sobald du den Planer durchlaufen hast.

### Start

Zeigt beim Scrollen, wie aus sechs Einzelfahrten eine Tour wird und die Bahn lange Strecken übernimmt. Darunter stehen eine bedienbare Vorschau des Dashboards mit den Beispieldaten und die drei Schritte zum Ergebnis. Kleine Lkw, Sprinter und Züge zeigen, wie jeder Plan liefert; Orte und Sendungen dieser Karte sind ausgedacht. Oben rechts wechselst du zwischen dunkler und heller Ansicht, der Browser merkt sich die Wahl.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/06_szenarien_hell.png">
  <img src="docs/images/06_szenarien.png" alt="Startseite: Vorschau des Dashboards mit den Beispieldaten">
</picture>

### Ergebnis

Ein Dashboard: Oben wählst du einen der drei Pläne, alle Zahlen, Diagramme und Karten folgen. Links stehen die Bereiche. Die Übersicht zeigt auf einen Blick CO₂e, Kosten, Lkw-Kilometer und Servicegrad mit der Änderung gegen den Einzelversand, die Transportwege, den Vergleich der drei Pläne, CO₂e je Monat und die Relationen mit der größten Einsparung. Ein Klick auf eine Relation hebt sie auf der Karte hervor.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/01_uebersicht_hell.png">
  <img src="docs/images/01_uebersicht.png" alt="Ergebnis: Dashboard mit Kennzahlen, Karte und Diagrammen">
</picture>

Weiter unten stehen alle Pläne als Liste. Mit zwei Reglern, „Bahn ab“ und „Bündeln bei Auslastung unter“, baust du einen eigenen Plan, der sofort mitgerechnet wird. Bis zu drei eigene Pläne lassen sich merken; die Regeln im Planer bleiben dabei unverändert.

![Vergleich: eigener Plan mit zwei Reglern neben allen Plänen](docs/images/11_vergleich.png)

Die weiteren Bereiche gehen ins Detail:

| Bereich | Was du siehst |
|---|---|
| Karte | alle Relationen auf einer Karte, umschaltbar zwischen dem Plan und dem Unterschied zum Einzelversand. Lkw-Linien folgen der Straße, wenn eine Route vorliegt; Bahn ist gestrichelt und zeigt einen möglichen Weg im deutschen Schienennetz, für jedes Ortspaar und ohne Internet. Daneben steht die Liste aller Relationen, durchsuchbar und per Klick auf die Spalte sortierbar; ein Klick auf Linie oder Eintrag öffnet das Detail über der Karte, die Liste bleibt stehen. Tastatur: `/` sucht, Pfeiltasten gehen durch die Liste, Enter öffnet, Esc schließt |
| Touren | eine Sammeltour auf der Karte mit allen Stopps, daneben Einzelfahrten gegen Tour und die vier Bedingungen, unter denen gebündelt wird |
| Sendungen | jede Sendung mit Distanz, Verkehrsträger, Tour, CO₂e und Kosten im gewählten Plan; durchsuchbar, filterbar und nach Wert sortierbar |

Oben rechts: **Regeln ändern** führt zurück in den Planer, **Sendungen exportieren** schreibt die Sendungen als Excel oder CSV im Schema des Blatts Input, damit sie in die Excel passen.

| Eine Relation im Detail | Eine Tour im Detail |
|---|---|
| [![Karte mit Relation Stuttgart nach Mainz](docs/images/02_relation.png)](docs/images/02_relation.png) | [![Eine Sammeltour mit nummerierten Stopps und Ladung je Stopp](docs/images/03_tour.png)](docs/images/03_tour.png) |

Unter Karte, **Darstellung**, **Straße gegen Luftlinie** stehen echte Lkw-Routen neben der Luftlinie und der daraus gemessene Straßenfaktor.

![Straßenrouten gegen Luftlinie mit Tabelle der Faktoren](docs/images/04_strasse.png)

### So funktioniert's

Hier steht alles zum Nachlesen: der Ablauf, jede Kennzahl mit Formel, Parametern, Quelle und Abweichung zur Excel, alle Annahmen, die 21 Prüfungen der Excel und eine Sensitivitätsanalyse.

| Eine Kennzahl erklärt | Die 21 Prüfungen der Excel |
|---|---|
| [![Kennzahl CO₂e mit Formel und Verifikation](docs/images/05_erklaerung.png)](docs/images/05_erklaerung.png) | [![Prüfungen gegen die Excel, alle bestanden](docs/images/09_pruefungen.png)](docs/images/09_pruefungen.png) |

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
#    Thema1_Transportkonzept_v13_Beispieldaten.xlsx   (Pflicht)
#    Thema1_Transportkonzept_v13.xlsx                 (Vorlage, nur für den Round-Trip-Test)

# 4. Referenzwerte aus der Excel erzeugen und die App starten
make reference
make run          # öffnet http://127.0.0.1:8080
```

Ohne `make`, etwa unter Windows in der PowerShell:

```powershell
$env:PYTHONPATH = "src"; $env:PYTHONUTF8 = "1"
uv run python scripts/make_reference.py    # Referenzwerte
uv run python -m tk.ui.app                 # App auf http://127.0.0.1:8080
uv run python scripts/make_routes.py       # Straßenrouten (braucht ORS_API_KEY)
uv run pytest -q                           # Tests
uv run playwright install chromium; uv run pytest -q -m e2e    # Browsertests
```

Hinweis für macOS: In synchronisierten Ordnern (etwa dem Schreibtisch mit iCloud) blendet macOS eine Installationsdatei aus und Python findet das Paket nicht. Deshalb setzen Makefile und Tests `PYTHONPATH=src`.

## Optionaler Schlüssel: Straßenrouten

Die App läuft ohne Schlüssel. Ein kostenloser Schlüssel schaltet die Straßenrouten frei. Er gehört nur in die Datei `.env` (von git ausgeschlossen), nie in Code, Chat oder `.env.example`.

```bash
cp .env.example .env    # .env öffnen und den Wert eintragen
make routes             # Straßenrouten einmalig abrufen (etwa 10 Minuten), danach offline
```

| Schlüssel | Woher | Wofür |
|---|---|---|
| `ORS_API_KEY` | Konto bei openrouteservice.org, im Dashboard einen Token anlegen | echte Lkw-Routen auf allen Karten |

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
| `src/tk/agent` | früherer Assistent, nicht mehr in der App eingebunden |
| `src/tk/ui` | Oberfläche (NiceGUI, MapLibre GL, ECharts): Startseite `landing_page.py` mit der Szene `landing_scene.py`, Planer `app.py`, Ergebnis `results_page.py` mit dem Dashboard `dashboard.py`, Erklärungen `info_page.py`, Design `theme.py`, Marke `brand.py`, Icons `icons.py`, Karte `map_canvas.js` (Browser), `map_canvas.py` (Schnittstelle) und `map_view.py` (Linien und Orte) |
| `scripts` | `make_reference.py` (Referenz aus der Excel), `make_routes.py` (Straßenrouten) |
| `tests` | Abnahme gegen die Excel, Eigenschaften, Assistent, Routing, Export, Kontrast, Design-Tokens, Platzhalter |
| `docs` | [Gesamtpaket](docs/Gesamtpaket.md), [Annahmen](docs/Annahmen.md), [Demo-Skript](docs/Demo_Skript.md), [Prompt-Log](docs/prompt_log.md), [Prüfprotokoll](docs/Pruefprotokoll.md), [Design-System](docs/design-system/PROVENANCE.md) |

## Tests und Abnahme

```bash
make lint test      # ruff, mypy und pytest
```

Die Abnahme ist bestanden, wenn alle Tests grün sind. Dabei weichen Kennzahlen und alle Zeilen der Sendungen, Touren und Routen höchstens 1e-9 von der Excel ab, die Sensitivität höchstens 1e-8, und die 21 Prüfungen der Excel stimmen. Tests, die die Excel-Mappe brauchen, werden ohne Mappe übersprungen (etwa in GitHub Actions). Weitere Tests prüfen, dass jeder Text mindestens 4,5 : 1 Kontrast hat und im Oberflächen-Code keine festen Farbwerte stehen.

## Design

Alle Seiten teilen einen Stil: eine Flächenfarbe für alle Karten und Landkarten, Schrift in Montserrat, fast eckige Formen, wenige Elemente. Es gibt zwei Ansichten. Dunkel ist Standard: fast schwarzer Grund, gewählter Plan und Lkw weiß, die Bahn hellblau und gestrichelt, besser als der Einzelversand mint, schlechter rosa. Hell: weißer Grund, ein leuchtendes Blau führt, Rot heißt schlechter. Der Aufbau des Ergebnisses folgt dem Main Dashboard von Horizon UI. Vorbild für die Anmutung sind quantum-systems.com und für Abstände und helle Ansicht figma.com; übernommen sind keine Bilder, Texte oder Dateien. Auf der Startseite falten sich Einzelfahrten auf einem Punktfeld von Deutschland zu Touren und Bahnstrecken; das Netz ist frei erfunden, die Bewegung lässt sich anhalten.

Die Schrift wächst von 1440 bis 1920 px mit, damit die Demo am Beamer auch hinten im Raum lesbar ist. Bilder vor und nach der Überarbeitung (links vorher, rechts nachher, bei 390, 1440 und 1920 px) liegen in [docs/images/vorher_nachher](docs/images/vorher_nachher).

Der Planer hat zwei Schritte in der Seitenleiste, Sendungen und Regeln. Oben rechts steht die nächste Aktion, Regeln lassen sich tippen oder mit dem Regler ziehen.

Bedienung ohne Maus: Der erste Tabulator-Schritt springt zum Inhalt, jede Aktion hat einen sichtbaren Fokus, Tabellenköpfe und Tourzeilen reagieren auf Enter und Leertaste. Auf dem Telefon liegt die Seitennavigation als Leiste am unteren Rand. Geprüft mit axe (WCAG 2.2 A und AA) bei 360, 768, 1280 und 1920 px.

Die Gestaltung geht zurück auf der Richtung „The quiet instrument“ aus [taste-skill](https://github.com/Leonxlnx/taste-skill) (Blatt in `.taste-skill/direction.json`) und wurde mit dessen Browser-Prüfung und mit [impeccable](https://github.com/pbakaus/impeccable) geprüft. Farben und Größen kommen nur aus Design-Tokens (`docs/design-system/tk-overrides.css` auf Basis von open-design „warm-editorial“). Das Zeichen der Marke zeigt zwei Linien, die zu einer zusammenlaufen: Sendungen werden gebündelt. Bewegung schaltet sich bei „reduzierter Bewegung“ im Betriebssystem ab.

## Daten und Lizenzen

Code: MIT-Lizenz (`LICENSE`). Excel-Mappen, Referenz-CSVs und der Routen-Cache liegen nicht im Repository.

Postleitzahl- und Ortsdaten: GeoNames, geonames.org, CC BY 4.0. Kartendaten: © OpenStreetMap contributors (ODbL). Routen: © openrouteservice.org by HeiGIT. Schienennetz: © OpenStreetMap contributors (ODbL). Grundkarte: OpenFreeMap mit OpenMapTiles-Schema; ohne Netz Umrisse aus Natural Earth (gemeinfrei). Kartenbibliothek: MapLibre GL JS (BSD-3-Clause). Schriften: Montserrat, Jost für die Wortmarke (SIL OFL 1.1). Icons: Lucide (ISC). Design-Grundlage: open-design warm-editorial (Apache 2.0), typeui (MIT). Alle Komponenten: [THIRD_PARTY.md](THIRD_PARTY.md).
