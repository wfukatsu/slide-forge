*[日本語](design-system.ja.md)*

# Design systems

A design system holds a brand's colours and type in one file. Templates,
the deck engine, template-forge, spreadsheet charts and draw.io diagrams
read that file, so they all show the same look. The skill is
`skills/design-system`; the code is `scripts/design_system.py`.

## Three layers

| Layer | Holds | Lives in |
|---|---|---|
| Design system (brand) | colour roles, chart series, fonts per language, sizes | `design-systems/<name>/design.tokens.json` |
| Format (kind of deck) | tracker and rule positions, density, waterfall mode, series mode, page-number format | `formats/<name>.json` |
| Template (master and geometry) | layouts, placeholders, element positions | `templates/<id>.json` |

A template names one design system and one format:

```jsonc
"designSystem": "consulting-navy",
"format": "consulting"
```

`compile_template()` runs whenever a template is loaded
(`build_deck.load_template`, `TemplateDeck`, `DryRunDeck`, `Canvas`,
`apply_spec_defaults`). It turns the three into the keys the engine has
always read: `colors`, `style`, `chrome`, `pageNumber`, `textStyles`,
`drawText`. A template that names neither is returned unchanged, so its
decks render exactly as before. `tests/test_render_snapshot.py` checks this
by hashing the exact API requests for 13 spec/template pairs.

Keys written in the template itself win over the format, so a template can
move the rule without a new format.

## Which side is the truth

| Template | Truth | Flow |
|---|---|---|
| Copy mode (a corporate master: Scalar, corporate, aixdevops) | the master | master → `create --from-template` → design system. Binding styles only what the engine draws (figures, drawn text, chrome). The master's theme colours and title fonts are never written. |
| Create mode (blank, consulting) | the design system | design system → theme colours, title and body fonts, title colour, page-number size |

`drift` reports where a template and its design system disagree: a master
that changed after extraction, or a create-mode template edited by hand.

## File format

DTCG Design Tokens Format Module 2025.10 (W3C Community Group report,
<https://www.designtokens.org/tr/2025.10/format/>). The parts used:

- `$value`, `$type` (inherited from the group), `$description`.
- Colour values as `{"colorSpace": "srgb", "components": [r, g, b], "hex": "#RRGGBB"}`.
  The reader also accepts a plain `"#RRGGBB"` string in hand-written files.
- References: `"{color.role.primary}"` for a whole token, and
  `{"$ref": "#/color/role/primary/$value"}` (JSON Pointer) for part of one.
- Values only slide-forge uses go under `$extensions["dev.slide-forge"]`.
  DTCG dimensions allow only px and rem, so point sizes live there.

The Resolver Module (themes and modes) is not used.

## Roles

| Role | Used for | Fallback without a design system |
|---|---|---|
| `primary` | main hue: headers, bars, rules | `accent5` |
| `primaryDark` | dark band, emphasis | `primary` darkened 35% |
| `secondary` | a master's second brand colour (`accent6`) | `primary` |
| `title` | slide titles (create mode) | `text` |
| `text` | body text | `dark1` |
| `muted` | notes, sources, axis labels | `dark2` |
| `page` | slide background, white cards, cell separators | `light1` |
| `surface` | tinted panel behind content | `primary` lightened 92% |
| `surfaceAlt` | alternate background | `light2` |
| `border` | outlines | `primary` lightened 65% |
| `highlight` | the one accent on a chart | `style.highlight`, then `accent4` |
| `label` | tracker over the title | `accent1` |
| `positive` / `negative` / `info` / `warning` | status colours | `accent1` / `accent2` / `accent3` / `accent4` |
| `onDark` / `onDarkMuted` | text on a filled band, and its paler second line | `#FFFFFF` / `#E8F1FA` |
| `panel` / `rowAlt` / `mutedFill` | near-white panel, alternate table row, muted chip | `#FBFCFE` / `#F7F9FC` / `#F4F6F9` |

`color.series.categorical` (1..n) is the order for series that must be told
apart; `color.series.sequential` (1..n) is one hue from dark to pale. The
format chooses which one charts use (`style.palette: "sequential"`).

In create mode the theme slots follow from roles: `dark1`=text,
`dark2`=muted, `light1`=page, `light2`=surfaceAlt, `accent1`=positive,
`accent2`=negative, `accent3`=info, `accent4`=warning,
`accent5`=primary, `accent6`=secondary (primary when the design system has none).

## Fonts

`font.heading` and `font.body` are groups keyed by label language (`ja`,
`en`, `default`), or a single `$value`. `font.mono` is the face for code
blocks. Figure text uses `font.body` for the deck's label language. A Latin
face has no Japanese glyphs: give `font.body.ja` a Japanese face, or Slides
substitutes one. List every face checked in the Slides font menu in
`slidesFontMenu`; `validate` warns about the rest.

## Validation

`validate` reports:

- **Errors:** a missing required role (`primary`, `text`, `muted`, `page`);
  `text` or `title` below 4.5:1 on `page`.
- **Warnings:** `muted` below 4.5:1; `label`, `primary`, `highlight` below
  3:1 (fine as a fill, not for text on white); neighbouring categorical
  series closer than ΔE 10 under protan or deutan simulation (Viénot,
  Brettel & Mollon 1999; CIE76 ΔE); faces not in `slidesFontMenu`; a Latin
  body face with no Japanese one.

## What follows a design system

| Consumer | How |
|---|---|
| Deck engine (spec and code-first) | template's `designSystem` |
| template-forge master | `"designSystem"` in the design spec fills `brand.colors` and `brand.fonts`; the registered template keeps the name |
| Spreadsheet charts (`build_model.py`) | `"designSystem"` in the model spec sets series colours and chart font |
| draw.io diagrams | `design_system.py drawio <name>` prints style strings |
| Account graphs (`build_account_graph.py`) | `--design-system <name>` |
| Figma and other tools | `design_system.py export` writes resolved DTCG |

## Shipped design systems

| Name | Source | Bound to |
|---|---|---|
| `neutral` | `templates/blank-16x9.json` | `blank-16x9` (format `presentation`) |
| `consulting-navy` | the consulting format's colours | `consulting-16x9` (format `consulting`) |
| `scalar-2026`, `corporate`, `aixdevops` | extracted from each registered master; table, border, size and PPTX settings carried over from `templates/themes/*.json`, whose colours were older than the masters' | not bound |
| `scalar-fy27` | extracted from `templates/scalar-fy27.json` | `scalar-fy27` (no format). Figure text is set in M PLUS 1p, the master's face; before binding it was Noto Sans JP |
| `navy-consulting`, `tech-dark`, `warm-minimal` | the template-forge presets, which now name them | used by template-forge |

`consulting-navy` (#1F3A5F) and `navy-consulting` (#1E3A5F) are close but
separate: the first is the read-alone consulting look, the second a
template-forge preset for presented decks.

## Colours still written in code

These were left on purpose:

- Code-block syntax colours (`diagrams.py` `_CODE_STYLES`): a code theme, not
  a brand.
- White fills inside pictograms (`illustrations.py`): part of the drawing.
- A few whites that sit on a coloured shape in `diagrams.py`, `charts.py`
  (`table` default `bg`) and `patterns.py` (a card fill): they equal `page`
  on every registered template.
- Calendar greys (`calendars.py`).
- The account graph's default palette (`build_account_graph.py`): the draw.io
  pastels stay the default; `--design-system <name>` repaints it from roles.
