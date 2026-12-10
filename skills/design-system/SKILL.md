---
name: design-system
description: >-
  Create, check and apply a design system — a brand's colour roles, chart
  series, fonts per language and sizes, kept once as a DTCG token file — so
  every deck, chart, spreadsheet and draw.io diagram uses the same look.
  Use for: デザインシステムを作って, ブランドの色と書体を統一したい,
  配色を管理, テンプレートにデザインシステムを適用, 色のコントラストを確認,
  create a design system, unify slide design, design tokens.
  Not: designing a new Slides master (template-forge, which can take a
  design system as input); generating a deck (google-slides /
  google-slides-template); visual QA of a finished deck (slide-qa).
---

*[日本語](SKILL.ja.md)*

# Design System — one place for colours and type

Read `references/design-system.md` before changing a design system or
binding a template. It holds the token layout, the role list and the
rules below in full.

## Important

- **A design system is a file, not a template.** It lives in
  `design-systems/<name>/design.tokens.json` (DTCG 2025.10 format). A
  template names it with `"designSystem": "<name>"`; the deck engine folds
  it in when the template loads. Nothing else needs to know.
- **Brand and format are separate.** The design system is the brand:
  colours, series, fonts, sizes. A *format* (`formats/consulting.json`,
  `formats/presentation.json`) is the kind of deck: tracker and rule,
  density, mono waterfall, sequential series. A template names one of each.
  Any brand can use the consulting format.
- **Never write into a master.** For a corporate master (copy-mode
  template), the master is the truth: extract the design system from it
  (`create --from-template`). Binding then changes only what the engine
  draws — figures, drawn text, chrome — never the master's theme or title
  fonts. For a create-mode template (blank, consulting) the design system
  is the truth and sets the theme colours and fonts too.
- **Binding an existing template changes how its decks look.** Before
  binding, run `render_snapshot.py` for that template (see Phase 4) and show
  the user what changes. A bound template with no visible change is the
  goal for a migration; a deliberate change needs a thumbnail check.
- **A validation warning is information, not a failure.** Errors (unreadable
  text, a missing role) must be fixed. Warnings (an accent below 3:1, series
  that are close under colour-vision deficiency) are reported to the user
  with what they mean.

## Quick reference

| Task | Command |
|---|---|
| List design systems | `.venv/bin/python scripts/design_system.py list` |
| Create from a registered master | `… create <name> --from-template templates/<id>.json` |
| Create from a template-forge brand spec | `… create <name> --from-brand <spec.json>` |
| Import a DTCG file (Figma, Tokens Studio, …) | `… create <name> --import <file.tokens.json>` |
| Check contrast, fonts, series | `… validate <name>` |
| Bind to a template | `… bind --template templates/<id>.json --ds <name> [--format consulting]` |
| Compare a template with its design system | `… drift --template templates/<id>.json` |
| Specimen deck spec (swatches, series, type) | `… specimen <name> --lang ja --out out/ds/<name>-specimen.json` |
| draw.io styles for a diagram | `… drawio <name> [--lang en]` |
| Export resolved DTCG (for Figma etc.) | `… export <name> --out out/ds/<name>.tokens.json` |
| Did an existing look change? | `.venv/bin/python scripts/render_snapshot.py --spec <spec> --template <tpl> --out out/snap.json` |

`…` is `.venv/bin/python scripts/design_system.py`. Run from the repository
root.

## Workflow

### Phase 1: Choose the starting point

Ask the user (`AskUserQuestion`) where the brand comes from:

1. **A registered master** (Scalar, corporate, …) → `create --from-template`.
2. **Brand values the user gives** (colours, fonts) → write a brand spec as
   for template-forge and run `create --from-brand`, or edit an existing
   design system's copy.
3. **A token file from a design tool** → `create --import`.
4. **An existing design system** → copy its folder and edit.

Names are lowercase slugs. Never put a customer's name or unpublished
brand values in a design system meant for this public repository; keep
those under `out/` or in a private fork.

### Phase 2: Fill the roles

Open the token file and check every role in
`references/design-system.md` §Roles. At minimum: `primary`, `text`,
`muted`, `page`. Add `highlight` (the one accent), `label` (tracker), and
the two series — `categorical` (series to tell apart) and `sequential`
(one hue, dark to pale) — when the brand defines them. Fonts:
`font.heading`, `font.body` per language (`ja`, `en`, `default`) and
`font.mono`. Record every face that is confirmed in the Slides font menu in
`$extensions["dev.slide-forge"].slidesFontMenu`.

### Phase 3: Validate

Run `validate`. Fix errors. Report warnings with their meaning: an accent
under 3:1 must not carry text on white; neighbouring series under ΔE 10
need direct labels or a different order.

### Phase 4: Bind and confirm

1. Before binding a template that is already used, record a snapshot:
   `render_snapshot.py --spec examples/charts-demo.json --template <tpl> --out out/ds/before.json`.
2. `bind --template … --ds … [--format …]`.
3. Snapshot again and compare. No difference: done. A difference: generate
   the specimen deck and one real deck, and run the `slide-qa` skill on both
   before reporting.
4. If the template is in `render_snapshot.CASES`, run
   `render_snapshot.py --update` only after the user has seen and accepted
   the change.

### Phase 5: Use it elsewhere

- **New master:** put `"designSystem": "<name>"` in the template-forge
  spec; brand colours and fonts are filled from it.
- **Spreadsheet model:** put `"designSystem": "<name>"` (and `"lang"`) at
  the top of the model spec; chart series and font follow it.
- **draw.io diagram:** run `drawio <name>` and use the style strings for
  nodes, groups and edges.

## Done when

- `validate` shows no errors, and warnings were reported.
- Every bound template passes `drift`.
- `python -m unittest tests.test_render_snapshot tests.test_design_system` passes.
- If the look changed: the specimen and one real deck went through `slide-qa`.
