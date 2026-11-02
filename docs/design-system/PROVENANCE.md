# Herkunft des Design-Systems

Die Oberfläche von TK. TourKlima folgt zwei übernommenen Quellen. Beide Pakete liegen unverändert im Repository; projektbedingte Abweichungen stehen ausschließlich in `tk-overrides.css` und in `.claude/skills/design-system-tourklima/SKILL.md`.

| Quelle | Commit | Lizenz | Übernommen nach |
|---|---|---|---|
| [nexu-io/open-design](https://github.com/nexu-io/open-design), `design-systems/warm-editorial` | `5a0c47777975ddb91d09c1c16b423a3ef74bf572` | Apache 2.0 (`LICENSE-open-design.txt`) | `docs/design-system/` |
| [bergside/typeui](https://github.com/bergside/typeui), `skills/fundamentals` | `efc5f21dff38692e4eaffc304fed465d7cb531e8` | MIT (`LICENSE.md` im Skill-Ordner) | `.claude/skills/typeui-fundamentals/` |
| [bergside/typeui](https://github.com/bergside/typeui), `prompts/marketing/{hero,feature,cta,footer,faq}` | `efc5f21dff38692e4eaffc304fed465d7cb531e8` | MIT (`typeui-prompts/LICENSE-typeui.md`) | `docs/design-system/typeui-prompts/` |

## Dateien aus open-design (unverändert)

`manifest.json`, `DESIGN.md`, `USAGE.md`, `tokens.css`, `design-tokens.json`, `components.html`, `components.manifest.json`, `preview/colors.html`, `preview/typography.html`, `preview/spacing.html`.

Das Repository open-design enthält keine NOTICE-Datei; der Lizenztext liegt bei.

## Rangfolge

1. `tokens.css` ist laut open-design die kanonische Token-Quelle. Sie weicht von der Prosa in `DESIGN.md` ab (Akzent `#9b5b32` statt `#C0512F`, Schriften Georgia und Inter statt GT Sectra und Söhne); es gilt `tokens.css`.
2. `tk-overrides.css` ergänzt Datenfarben und hebt Kontraste auf WCAG 4,5 : 1 an. Begründung je Wert in der Datei.
3. `src/tk/ui/theme.py` liest beide Dateien und erzeugt daraus die CSS-Variablen der App; im Code stehen keine Farbwerte.

## Verwendung der typeui-Teile

- `typeui-fundamentals`: Prüfliste in jeder UI-Änderung (Zustände, Touch-Ziele, Abstände, Typografie, Barrierefreiheit).
- `typeui-prompts`: Wireframes als Vorlage für Aufbau und Reihenfolge der Abschnitte auf der Startseite (hero, feature, cta, footer) und für die Erklärseite (faq).
- Der gehostete typeui-MCP-Server wird nicht verwendet.
