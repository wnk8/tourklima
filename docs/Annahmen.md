# Annahmen, Quellen, Systemgrenze und Verifikation

Stand: 28.12.2026. Quelle aller Werte: Blatt Assumptions der Excel v13 (`Thema1_Transportkonzept_v13_Beispieldaten.xlsx`). Die App liest die Werte zur Laufzeit aus der Mappe; diese Tabelle ist eine Abschrift zum Nachlesen. Bei Abweichung gilt die Mappe.

Markierung der Belege:

- **unbelegt**: "Eigene Annahme" ohne Quelle (Setzung der Gruppe). Vor Abgabe begründen oder belegen.
- **abgeleitet**: aus Original_Data berechnet.
- **belegt**: Primärquelle mit Seite und Tabelle. Seiten sind PDF-Seiten, im GLEC Framework gleich den gedruckten.

Primärquellen im Ordner `05_Quellen`: GLEC Framework v3.2 (Smart Freight Centre, PDF) und UK Government GHG Conversion Factors 2026 (XLSX, "Full set", Version 1), kurz GHG 2026. Die Seiten wurden am 28.12.2026 am Dokument gelesen (Claude Code). Die Gegenprüfung durch ein Gruppenmitglied ist offen.

Die Mappe v13 führt A12, A13, B2 und B3 in den Quellenspalten noch als "Quelle fehlt" oder "Sekundärquelle", und die App zeigt diesen Text an. Für den Belegstand gilt diese Tabelle, die Zahlen sind in beiden gleich.

## 1. Steuerparameter (Assumptions A)

| ID | Parameter | Wert | Einheit | Beleg | Quelle laut Assumptions |
|---|---|---:|---|---|---|
| A01 | Bahn-Mindestdistanz | 500 | km | **unbelegt** | Keine Quelle. Beleg aus der Literatur zum Kombinierten Verkehr ist offen. |
| A02 | Lkw-Vor- und Nachlauf je Bahnverlagerung (gesamt) | 100 | km | **unbelegt** | Pauschale der Gruppe. |
| A03 | Fahrzeug für Vor- und Nachlauf | Lkw 7,5t | Auswahl | **unbelegt** | Faktor siehe B3. |
| A04 | Bahn-Traktion | elektrisch | Auswahl | **unbelegt** | Elektrisch als Standardfall im Kombinierten Verkehr der EU, Diesel als ungünstiger Fall. |
| A05 | Zusatzlaufzeit der Bahn | 1 | Tage | **unbelegt** | Keine Quelle, keine Fahrplandaten. |
| A06 | Zulässige Verspätung | 2 | Tage | **unbelegt** | Setzung zur Vorgabe "keine unvertretbare Verschlechterung des Servicegrads". |
| A07 | Bahn-Kostenaufschlag | 0 | Anteil | **unbelegt** | Kein Bahntarif. Vorsichtige Setzung; in Original_Data war die Bahn je tkm günstiger. |
| A08 | Zulässige Kostensteigerung je Maßnahme | 0,1 | Anteil | **unbelegt** | Setzung der Gruppe. |
| A09 | Schwelle schlecht ausgelasteter Touren | 0,5 | Anteil | **unbelegt** | Setzung der Gruppe. |
| A10 | Entfällt seit v13 (früher Umweg-Zuschlag je Stopp) | ohne | ohne | ohne Wirkung | Die Tourstrecke ist die Summe der Teilstrecken. |
| A11 | Lastunabhängiger Verbrauchsanteil α | 1 | Anteil | Vereinfachung | Aus GHG 2026 folgt α von 0,89 bis 0,92, siehe Abschnitt 2.3. |
| A12 | Emissionsfaktor Diesel (WTW) | 4,19 | kg CO₂e/kg Diesel | belegt | GLEC v3.2, S. 77 (europäische Quellen) und S. 88 (100 % Diesel). WTW, davon 3,22 TTW. Mit 7 % Biodiesel nennt S. 88 3,96. |
| A13 | Dichte Diesel | 0,83 | kg/l | belegt | GLEC v3.2, S. 77. S. 88 nennt 0,832. |
| A14 | Standardwert kg je Palette | 268 | kg/Palette | abgeleitet | Σ Gewicht / Σ Paletten in Original_Data = 268,1. |

## 2. Fahrzeuge und Faktoren (Assumptions B und C2)

| ID | Fahrzeug | Paletten | Nutzlast kg | Verbrauch l/km | GLEC g CO₂e/tkm | Kostensatz €/km | Referenzauslastung |
|---|---|---:|---:|---:|---:|---:|---:|
| B1.1 | Sprinter (3,5t) | 8 | 1.200 | 0,105 | 840 | 1,58 | 0,50 |
| B1.2 | Lkw 7,5t | 16 | 3.000 | 0,175 | 335 | 2,02 | 0,52 |
| B1.3 | Lkw 12t | 24 | 6.000 | 0,210 | 223 | 2,14 | 0,44 |
| B1.4 | Sattelzug 40t | 34 | 24.000 | 0,325 | 101 | 2,24 | 0,16 |

| Größe | Beleg |
|---|---|
| Kapazitäten (B1) | abgeleitet aus Original_Data (Tourdaten je Fahrzeugtyp) |
| Verbrauch (B2) | Annahme der Gruppe, plausibel: höchstens 5 % Abweichung zu GHG 2026, siehe Abschnitt 2.2 |
| GLEC-Intensitäten (B3.1 bis B3.4) | belegt: GLEC v3.2, S. 100 und 101, siehe Abschnitt 2.1 |
| Bahn elektrisch 10,8 und Diesel 30,7 g CO₂e/tkm (B3.5, B3.6) | belegt: GLEC v3.2, S. 97 und 98, siehe Abschnitt 2.1 |
| Kostensätze, Referenzauslastung (C2) | abgeleitet aus Original_Data, änderbare Standardwerte |

Hinweis zum Gesamtpaket, Abschnitt 2.4: Dort steht "Bahnfaktor (aktiv, Traktion Diesel) 10,8 g/tkm". Laut Assumptions ist 10,8 g/tkm der Wert für elektrische Traktion (A04 = elektrisch); Diesel hat 30,7 g/tkm. Die App folgt der Excel.

### 2.1 Emissionsintensitäten nach GLEC v3.2

Alle Werte in g CO₂e/tkm, Well-to-Wheel, Region Europa, ohne Temperaturführung.

| ID | Wert | Klasse in der Quelle | Auslastung, Leerfahrt | Fundstelle |
|---|---:|---|---|---|
| B3.1 Sprinter | 840 | Van unter 3,5 t | nicht genannt | S. 100, Startwert im Text. Tabelle 7 nennt für Diesel 842 (40 %, 9 %) |
| B3.2 Lkw 7,5t | 335 | Rigid truck 3,5 bis 7,5 t, Diesel | 60 %, 17 % | S. 101, Tabelle 8 |
| B3.3 Lkw 12t | 223 | Rigid truck 7,5 bis 12 t, Diesel | 60 %, 17 % | S. 101, Tabelle 8 |
| B3.4 Sattelzug 40t | 101 | Artic truck 34 bis 40 t, Diesel | 60 %, 17 % | S. 101, Tabelle 8 |
| B3.5 Bahn elektrisch | 10,8 | Average/mixed, EU-Strommix | 60 %, 33 % | S. 98, Tabelle 5, und S. 97 im Text |
| B3.6 Bahn Diesel | 30,7 | Average/mixed | 60 %, 33 % | S. 97, Tabelle 4. Der Text derselben Seite rundet auf 31 |

- **Systemgrenze:** Transport einschließlich Energiebereitstellung und typischer Leerfahrten, ohne Umschlag. Straßenwerte enthalten 5 % Zuschlag für Umwege (S. 100).
- **Unklar in der Quelle:** Für den Strommix der Bahn nennt S. 97 das Jahr 2020, Tabelle 5 auf S. 98 das Jahr 2025. Der Wert 10,8 ist an beiden Stellen gleich.
- **Zwei Sätze für dieselben Fahrzeuge:** GLEC nennt auf S. 100 Startwerte für den Fall, dass nur die grobe Klasse bekannt ist: 210 für 7,5 bis 20 t und 125 für über 20 t. Tabelle 8 auf S. 101 unterscheidet feiner: 223 für 7,5 bis 12 t und 101 für Sattelzüge von 34 bis 40 t. Das Modell kennt die Fahrzeugklasse und nutzt die feineren Werte. Die Ist-Analyse rechnet im Basisszenario S1 mit den Startwerten und in S2 mit Tabelle 8. Beide Sätze sind belegt, ihre Ergebnisse dürfen aber nicht gemischt werden.

### 2.2 Verbrauch gegen GHG 2026

Modell: $A_{12} A_{13} l_r$. Quelle: Diesel, nicht gekühlt, durchschnittlich beladen, Blätter "Delivery vehicles" (Fahrt) und "WTT- delivery vehs & freight" (Vorkette), Summe beider Werte.

| Fahrzeug | Klasse in GHG 2026 | Zeilen (Fahrt, Vorkette) | Fahrt | Vorkette | Summe kg CO₂e/km | Modell | Abweichung |
|---|---|---|---:|---:|---:|---:|---:|
| Sprinter | Van Class III (1,74 bis 3,5 t) | 30, 28 | 0,2805 | 0,0671 | 0,348 | 0,365 | +5 % |
| Lkw 7,5t | Rigid 3,5 bis 7,5 t | 38, 38 | 0,4994 | 0,1185 | 0,618 | 0,609 | −2 % |
| Lkw 12t | Rigid 7,5 bis 17 t | 40, 41 | 0,6099 | 0,1445 | 0,754 | 0,730 | −3 % |
| Sattelzug 40t | Articulated über 33 t | 48, 53 | 0,9394 | 0,2206 | 1,160 | 1,130 | −3 % |

Der Vergleich stützt die Größenordnung. Er ersetzt keinen Beleg für deutsche Fahrzeuge, weil die Quelle die britische Flotte abbildet und die Klasse bis 17 t weiter reicht als der Lkw 12t.

### 2.3 Lastanteil α

Aus den Beladungsstufen 0 % und 100 % derselben Zeilen (Fahrt plus Vorkette) folgt mit der Referenzauslastung aus C2:

$$\alpha = \frac{e_0}{e_0 + (e_{100} - e_0)\,u_{\mathrm{ref}}}$$

| Fahrzeug | $e_0$ | $e_{100}$ | $u_{\mathrm{ref}}$ | α |
|---|---:|---:|---:|---:|
| Lkw 7,5t | 0,577 | 0,676 | 0,52 | 0,92 |
| Lkw 12t | 0,696 | 0,893 | 0,44 | 0,89 |
| Sattelzug 40t | 0,806 | 1,333 | 0,16 | 0,91 |

Für den Sprinter nennt die Quelle keine Beladungsstufen. α = 1 ist also eine Vereinfachung, die etwa 10 % Lastanteil weglässt. Sie begünstigt die Bündelung leicht: Mit α = 0,9 für alle Klassen spart M2 12,7 % statt 14,4 % und M3 49,0 % statt 50,8 %.

## 3. Orts- und Distanzlogik (Assumptions I)

| ID | Parameter | Wert | Einheit | Beleg | Quelle |
|---|---|---:|---|---|---|
| I01 | Straßenfaktor auf Luftlinie | 1,22 | Faktor | **unbelegt** (eigene Auswertung) | Median Entfernung/Luftlinie über 45 Relationen in Original_Data; Definition der Entfernung im Datensatz offen |
| I02 | Streuungsgrenze für Ortsnamen ohne PLZ | 25 | km | **unbelegt** | Setzung der Gruppe nach Auswertung der GeoNames-Daten |
| I03 | Mittlerer Erdradius | 6.371,0088 | km | belegt | IUGG, WGS84 |

## 4. Abgeleitete Größen (Assumptions C1)

| ID | Formel | Wert (Beispieldaten) |
|---|---|---:|
| C01 | aktiver Bahnfaktor nach A04 | 10,8 g CO₂e/tkm |
| C02 | GLEC-Intensität des Fahrzeugs A03 | 335 g CO₂e/tkm |
| C03 | $A_{05} \le A_{06}$ | 1 |
| C04 | $\sum Fr_i / \sum K_i^{\mathrm{Modell}}$ über gültige Zeilen mit Fracht | 0,646527 |
| C05 | Anzahl gültiger Sendungen | 2.266 |

## 5. Rechenweg (Formelregister K2)

Distanz:

$$d = \begin{cases} d^{\mathrm{Eingabe}} & \text{falls angegeben}\\ d^{\mathrm{Relation}} & \text{falls vorhanden}\\ I_{01}\cdot 2R\arcsin\sqrt{\sin^2\frac{\Delta\varphi}{2}+\cos\varphi_1\cos\varphi_2\sin^2\frac{\Delta\lambda}{2}} & \text{sonst}\end{cases}$$

Fahrzeug und Auslastung:

$$p = \max\left(1, \left\lceil \frac{kg}{A_{14}} \right\rceil\right),\quad n = \max\left(1, \left\lceil\frac{p}{p_{\max}}\right\rceil, \left\lceil\frac{kg}{kg_{\max}}\right\rceil\right),\quad u = \max\left(\frac{kg}{n\,kg_r}, \frac{p}{n\,p_r}\right)$$

CO₂e Hauptrechnung (Fahrzeug-km) und Kontrollrechnung (tkm):

$$E = d\,n\cdot A_{12} A_{13} l_r \cdot\left(\alpha + (1-\alpha)\frac{kg/(n\,kg_r)}{u_{\mathrm{ref},r}}\right),\qquad E_{tkm} = \frac{kg}{1000}\,d\cdot g_r/1000$$

Bahn:

$$\mathrm{Bahn} \Leftrightarrow d > A_{01} \wedge A_{05}\le A_{06} \wedge K(1+A_{07}) \le K(1+A_{08}),\qquad E_B = \frac{\frac{kg}{1000}\min(d,A_{02})\,C_{02} + \frac{kg}{1000}(d-\min(d,A_{02}))\,C_{01}}{1000}$$

Tour (Next-Fit je Tag und Startort, Rang nach Entfernung aufsteigend). Eine neue Tour beginnt, wenn die Kapazität überschritten ist oder $d(Z_{k-1}, Z_k) \ge d(\text{Start}, Z_k)$:

$$km_T = d(\text{Start}, Z_1) + \sum_{k=2}^{n} d(Z_{k-1}, Z_k),\qquad \text{bündeln} \Leftrightarrow n_T\ge 2 \wedge u_{\min} < A_{09} \wedge E_T < \sum E_i \wedge K_T \le \sum K_i (1+A_{08})$$

Zuordnung auf Sendungen und Kennzahlen:

$$x_i = \frac{tkm_i}{\sum_{j\in T} tkm_j}X_T,\qquad \Delta = \frac{\sum \mathrm{Plan}}{\sum \mathrm{Ist}} - 1,\qquad S = 1 - \frac{N_{\mathrm{Bahn}}}{N}\ (A_{05}>0)$$

Rundung vor dem Ranking: 6 Nachkommastellen, kaufmännisch (half away from zero) über `decimal.Decimal`.

## 6. Straßenrouten (Darstellung und Variante)

Straßenrouten kommen von OpenRouteService (Profil `driving-hgv`, Lkw-Beschränkungen laut ORS) und werden lokal gespeichert. Sie sind **nicht** Rechengrundlage des Standards; die Rechnung bleibt Luftlinie mal I01 wie in der Excel.

- Ansicht "Straße gegen Luftlinie": je Relation Luftlinie, Näherung $d_L \cdot I_{01}$, Straßen-km und Faktor $d_S / d_L$; dazu der empirische Faktor $\sum d_S / \sum d_L$ als Prüfwert für I01 (Projektpunkt P5).
- Variante "Distanz aus Straßenrouten": Die Straßen-km gehen als Einträge der Relationstabelle (PLZ_Orte R:T, Input X) in die Rechnung; Quelle je Sendung "Relationstabelle". Die Referenzwerte der Excel gelten dann nicht; mit dem Export "Relationstabelle" rechnet die Excel dieselbe Variante.
- Tourrouten: Die Karte fährt die Stopps in der Reihenfolge der Excel v13. Für alle 402 gebündelten Touren der Beispieldaten ist eine Straßenroute gespeichert (Stand 28.12.2026).
- Fahrzeugvergleich: Die Tabellen "Warum dieses Fahrzeug?" rechnen alle Fahrzeugklassen mit den Formeln K2.4 bis K2.10. Gewählt ist immer die Klasse der Excel (Rangregel); die übrigen Zeilen sind Vergleichsrechnungen. Einen Pkw enthält die Flotte nicht.

## 7. Systemgrenze

| Bereich | Enthalten | Nicht enthalten |
|---|---|---|
| Emissionen | Well-to-Wheel, Hauptlauf; Bahn mit Vor- und Nachlauf pauschal A02 | Umschlag, Lager, Leerfahrten außerhalb der Faktoren, Infrastruktur |
| Distanz | Luftlinie der PLZ-Schwerpunkte mal I01 oder eingegebene km | Routing, Maut, Verkehr |
| Kosten | Frachtkosten je Sendung (Eingabe oder Modell mal C04), Bahn mit A07 | Umschlags- und Terminalkosten, Bahntarif |
| Servicegrad | Anteil der Sendungen ohne Zusatzlaufzeit | Fahrpläne, Zeitfenster |
| Szenarien | Ist (Einzelversand, Rechenmaßstab), M2 (Bündelung der Lkw-Sendungen, Bahn-Sendungen im Ist), M3 (Bahn, dann Bündelung) | Eigenständige Tourbildung ohne Bahnprüfung, Vergleich mit den gefahrenen Touren (siehe 7.1) |

### 7.1 Grenzen der Ergebnisse

Alle Werte dieses Abschnitts gelten für die Beispieldaten. Alle Werte außer der kürzesten Reihenfolge und den Angaben zum Datensatz (Mittelwert, 49 Touren, Median) rechnet `tests/core/test_limits.py` nach.

**R1: Strecke und Reihenfolge der Touren.** Bis v12 war die Tourstrecke mit dem Zuschlag A10 zu kurz angesetzt. v13 rechnet die Summe der Teilstrecken. Es bleiben drei Grenzen:

- Die Reihenfolge ist "nächstes Ziel zuerst" und nicht optimiert. Die kürzeste Reihenfolge wäre über alle 402 gebündelten Touren 1,6 % kürzer.
- Die Strecken sind Luftlinie mal I01. Auf der Straße sind die 402 gebündelten Touren laut OpenRouteService zusammen 3,5 % länger.
- Die Fahrzeit wird nicht geprüft. 54 der 402 gebündelten Touren sind länger als 700 km, die längste 1.129 km. Laut OpenRouteService brauchen 64 mehr als 9 Stunden reine Fahrzeit, davon 13 mehr als 13 Stunden, höchstens 15,6 Stunden. Diese Touren sind mit einer Person am Steuer an einem Tag nicht fahrbar.

**R2: Der Einzelversand ist nicht der tatsächliche Zustand.** Er ist ein Rechenmaßstab: jede Sendung fährt allein. Der Datensatz enthält dagegen 621 gefahrene Touren mit im Mittel 3,65 Sendungen und zusammen 435.182 km. Gegen diese Touren sieht das Ergebnis anders aus:

| Bezug | CO₂e | M2 | M3 |
|---|---:|---:|---:|
| Einzelversand | 306,9 t | −14,4 % | −50,8 % |
| 621 Touren, alle als Lkw gerechnet | 254,9 t | +3,1 % | −40,8 % |
| 621 Touren, 48 Bahn-Touren mit Bahnfaktor ohne Vor- und Nachlauf | 228,1 t | +15,2 % | −33,8 % |

Die Bündelung nach M2 allein ist also nicht besser als das, was der Datensatz schon zeigt. Der Vorteil von M3 gegen die gefahrenen Touren kommt aus der Bahn. Bei den Kosten verteilt C04 = 0,6465 die echten Frachtkosten gebündelter Touren auf Einzelfahrten. Ohne diese Korrektur lägen die Kosten von M2 gegenüber dem Kostenmodell der 621 Touren bei +27,2 %. Vorbehalt: Der Datensatz nennt gefahrene km, das Modell rechnet Luftlinie mal I01, und bei 49 Touren ist die gefahrene Strecke kürzer als die längste Einzelentfernung. Die Größenordnung trägt, die Nachkommastelle nicht.

**R3: Bahn und Lkw sind verschieden gerechnet.** Der Lkw trägt die ganze Fahrt (Fahrzeug-km), die Bahn nur den Anteil der Sendung (tkm). Vor- und Nachlauf verursachen so 7,5 t. Führe je Bahn-Sendung ein eigener Lkw 7,5t die 100 km, wären es 33,5 t und M3 käme auf −42,3 % statt −50,8 %. Das ist die pessimistische Grenze. Die mittlere Bahn-Sendung (Median) wiegt 273 kg. Bahn ist deshalb nur als Sammelgut im Kombinierten Verkehr realistisch.

## 8. Verifikationsstatus

| Prüfung | Ergebnis | Nachweis |
|---|---|---|
| Kennzahlen Ist, M2, M3 gegen Excel | höchstens 5e-14 relativ (Abnahme 1e-9) | `tests/core/test_kpis.py` |
| 2.266 Sendungen, Spalten I bis BK | keine Abweichung über 1e-12, Ganzzahlen exakt | `tests/core/test_columns.py` |
| Blatt Touren (1.715 Zeilen, 949 Touren) und Routen (45 Relationen) | keine Abweichung | `tests/core/test_tours_routes.py` |
| Sensitivität, 14 Zeilen | höchstens 6e-16 absolut (Abnahme 1e-8) | `tests/core/test_kpis.py` |
| 21 Prüfungen und Gesamtstatus | wie Excel | `tests/core/test_kpis.py` |
| Gespeicherte Werte der Excel | v13 am 28.12.2026 in Microsoft Excel neu berechnet und gespeichert | `make reference` und Tests danach erneut bestanden |
| Emissionsfaktoren A12, A13, B3 | Primärquelle gelesen (28.12.2026) | Abschnitte 1 und 2.1, Gegenprüfung durch die Gruppe offen |
| Verbrauch B2, Lastanteil A11 | gegen GHG 2026 geprüft | Abschnitte 2.2 und 2.3 |
| Grenzen R1 bis R3 | mit dem Rechenkern nachgerechnet | Abschnitt 7.1, `tests/core/test_limits.py` |
| Straßenfaktor I01 | Näherung (P5), Sensitivität 1,10 und 1,35 in Overview Abschnitt 6 | offen |
