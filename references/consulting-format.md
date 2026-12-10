*[日本語](consulting-format.ja.md)*

# Consulting format (read-alone analysis decks)

The look of a strategy-consulting deck that is read rather than presented:
an action title over one exhibit, the unit written once, one hue with one
accent, numbered notes and a source on every page. Use it for analysis
decks, briefs, board pre-reads and handouts built **from scratch**. A deck
on a corporate master keeps that master's look; take the rules on titles,
exhibits and notes from here, not the colours.

The rules come from 71 pages of four publicly released consulting decks
(2010–2025), and from a test in which the same seven briefs were built with
and without this repository's skills. The run without skills came closer to
the originals, because the skills' rules of the time (traffic-light colours,
a 12pt floor, a 320-character cap, a three-box executive summary) pulled
away from the format. This page replaces those rules for this kind of deck.

## Start

```bash
.venv/bin/python scripts/build_deck.py --spec deck.json \
  --template templates/consulting-16x9.json --dry-run --strict
```

For Scalar's colours, use `templates/consulting-scalar-16x9.json` instead: the
same format bound to `design-systems/scalar-consulting` (Scalar FY27 roles, a
navy title, a Scalar-blue tracker, an orange highlight, M PLUS 1p). M PLUS 1p
sets digits and spaces wider than Noto Sans JP, so a title that fits on one
template can wrap on the other; `--strict` measures the title in its own face.

On the Scalar Technical master (`templates/scalar-technical.json`, the default
for a new deck), use `templates/consulting-scalar-technical.json`. It keeps the
master's logo, copyright line and page number, and puts the format on the two
consulting layouts the recipe adds to that master: tracker at y 0.06, a
two-line title from 0.26 to 1.06, the rule at 1.10, the exhibit from 1.20 to
4.70, and the source line at 4.80, clear of the footer at 5.21. Figures in a
spec written for `consulting-16x9` sit about 0.16in lower than this; move them
up (`examples/consulting-format-demo.scalar-technical.json` is the demo moved).
Every dry-run on a template with a master logo or footer also reports a shape
that runs into them, which the text checks cannot see.

`examples/consulting-format-demo.json` shows the seven page types below on
invented data. Build it before changing a part, and compare the thumbnails.

The template sets, without anything in the spec:

| What | How |
|---|---|
| Density | `"density": "print"` unless the spec says otherwise |
| Palette | `style.palette: "sequential"`: series run along one hue (`style.scale`, navy → pale blue); `style.highlight` (amber) marks the one item the page is about |
| Waterfall | `style.waterfall: "mono"`: totals dark, deltas mid-blue, references pale; no green/red |
| Fonts | `style.fonts`: Arial for English, Noto Sans JP for Japanese (picked by the label language) |
| Page furniture | `chrome`: the rule under the title on every content page, and where `tracker` / `sticker` go |
| Page number | `"n / N"` bottom right |

The label language ("Source", "Actual", "Forecast") follows the words of
the spec: a deck written in English gets English labels. Set `"lang"` only
to override; dry-run prints what it detected.

## Page grammar

Every content page has the same parts in the same places (10 × 5.625in):

| Part | Where | Spec |
|---|---|---|
| Tracker | top left, 9pt bold caps | slide key `"tracker": "Demand baseline"` |
| Sticker | top right, boxed caps | slide key `"sticker": "Illustrative"` (or "Pre-policy view", "Scenario view", "2030, societal") |
| Action title | y 0.36–1.18, 19pt, ≤ 2 lines | `title` |
| Rule | y 1.24 | automatic; `"rule": false` drops it, `"chrome": false` drops all furniture |
| Exhibit area | y 1.36–4.85 | `figures` |
| Notes and source | y 4.96, 7.5pt | `source_note` with `"rule": false` |

- **Action title.** One sentence with the conclusion and its number: "Demand
  reaches ~302 TWh by 2035 before policy, 26% above today". Not a topic
  ("Demand outlook"). Two lines at most, and a second line that is a real
  phrase: `--strict` fails a title that leaves one or two characters alone
  on its last line.
- **Tracker.** The section, in two to four words. It lets a reader who opens
  page 14 know where they are; it replaces section divider pages in a short
  deck.
- **Sticker.** Says how to read the page — an estimate, a scenario, a cut of
  the data — without a sentence. Only when it changes the reading.
- **Notes and source.** Numbered notes (`"1. …"`, `"2. …"`) above a
  `Source:` line. The marker in the exhibit is a plain superscript-style
  digit, not `※`. Every page with a number has a source.

## Page types

Pick the type from the content, then the parts.

| Content | Page type | Parts |
|---|---|---|
| How a total moves from A to B | Bridge + method | `chart_header` + `waterfall` (left, ~5.8in) · `text` heading + `list` (right, ~2.9in) |
| A result and what it means | Exhibit + key insights | `chart_header` + chart (left) · `box` fill `surface` + `text` "Key insights" + `list` of 2–4 points (right) |
| Items × criteria, judged by level | Heatmap | `heatmap` full width, `column_groups` / `row_groups`, `legend`, optional `extra` column (the size of each row) |
| A ranked list of many items with a split | Table + stacked bars | `table_bars` (14 rows fit at `row_h` 0.2), groups, totals at bar end |
| Counts across stages or categories | Bubble matrix | `bubble_matrix` (area ∝ value), `highlight` the stage that matters |
| A series over time, actual then forecast | Line + divider | `linechart` with `forecast_from`, `ref_lines`, `end_values: "name"` |
| The whole argument on one page | Executive summary | `list` of bold conclusions (`"bold": true`) each with 1–3 sub-bullets; slide `"summary": true` |

### Executive summary

Bold conclusion lines, each with its supporting sub-bullets, at 9–10pt:
the page reads as the deck in miniature. It runs to 1,800 characters on a
`print` deck (`"summary": true` or `textOnly` raises the page limit from
320). It is **not** three boxes of situation, complication and resolution;
use `exec_summary` only when the user asks for that frame.

```json
{"type": "list", "x": 0.5, "y": 1.38, "w": 9.0, "size": 9.5,
 "items": [{"text": "Demand grows 26% by 2035 before policy", "bold": true,
            "items": ["Electrified heat drives two thirds of the growth"]}]}
```

### Key insights panel

On a read-alone deck the panel beside the chart is the norm, not the
exception: the reader has no presenter. Two to four points, each a finding
the chart supports (a share, a comparison, a turning point), never a
restatement of the title. The 20% guideline for `so_what` applies to
presented decks only.

## Exhibit rules

- **Unit once.** `chart_header` carries "metric / unit"; value labels are
  bare numbers. Do not pass `unit` to the chart as well.
- **One hue, one accent.** Series run dark to pale along the scale. The
  accent (`highlight` on `waterfall`, a `badge`, `bubble_matrix`
  `highlight`) marks one thing per page. No green-for-good and
  red-for-bad: the title says what is good.
- **Deltas as call-outs.** `badge` ("−22%", "2.4x", "CAGR 3%") next to the
  bar it describes; `delta_arrow` for the gap between two levels. A real
  minus sign (−), which mono waterfalls print for you.
- **Forecasts.** Dashed from `forecast_from`, with the Actual | Forecast
  divider. A line that starts later uses `null`, not an invented value.
- **Labels at the data.** `end_values: "name"` names each line at its end
  instead of a legend; reference lines carry their own label.
- **Density.** Body 9–10pt, notes 7.5pt, tables and dense lists 7.5–8pt.
  These are paper sizes; a projected deck stays at 12pt and above.
- **Annotations.** `box`, `text` and `rule` place what no part draws (a
  bracket, a callout, a divider). They are measured by the same audits as
  every part, so a misplaced one fails `--strict`.

## Pages from slide templates

The page templates in `slide-templates/` work on this template too. Render
them with `--density consulting` (`render_slide_template.py --density
consulting`), which picks each template's consulting branch: smaller type,
higher caps, and its `example-consulting.json`. A template without that
branch falls back to its print values.

The build then converts each page, from `"slideTemplates"` in
`formats/consulting.json`:

- The template's own title (`governing_message`) moves into the title slot,
  so the tracker, the rule and the page number come as on any content page.
  Put the section in the slide's `"tracker"` key.
- Every figure moves from the template's band (y 1.0–4.8) into the exhibit
  area (y 1.36–4.86), heights scaled to fit. The source line goes to y 4.96
  without its rule.
- Cards, the lead-in and the so-what box take this format's look: a thin rule
  over each card instead of a tinted box, and the flat "Key insights" panel.

Dry-run names any page rendered at another density.

A content page on this template may carry 480 characters of prose
(`"charLimit"` in the format), against print's 320: the body is set at 9pt,
not ~11pt, so the same area reads about (11/9)² ≈ 1.5 times the words.
Summary pages keep their 1,800.

## Anti-patterns

| Don't | Do |
|---|---|
| Three boxes of situation / complication / resolution as the summary | Bold conclusions with sub-bullets |
| Green and red bars for up and down | One hue; accent the focal bar |
| "3,200 TWh" on every bar | "TWh" once in the chart header |
| A legend in a corner for two lines | Names at the line ends |
| A 14-row native table (rows will not go below ~0.28in) | `table_bars` |
| A kicker box that repeats the title | Key insights that add what the chart shows |
| `※1` notes | `1.` notes and a `Source:` line |
| Topic titles ("Market overview") | A sentence with the finding and its number |
| Shrinking text to 12pt minimum on a handout | 9–10pt body; it is read at arm's length |

## Check before generating

1. `--dry-run --strict` passes: no overflow, no collisions, no word wider
   than its box, density within limits.
2. Every page: tracker, action title with a number, one exhibit, source.
3. Every chart: header with unit, bare value labels, at most one accent.
4. Generate, fetch thumbnails, and look at each page (`slide-qa`), against
   `examples/consulting-format-demo.json` when in doubt.

## Japanese decks

The same rules hold. Titles run to about 33 full-width characters per line;
keep them to two lines. The template switches the face to Noto Sans JP when
the spec is written in Japanese. The tracker is not upper-cased in effect
(Japanese has no case); keep it to a short noun phrase.

## Template keys

For a template of your own in this format (`references/template-schema.md`):

```jsonc
"style": {
  "palette": "sequential",          // series along one hue
  "scale": ["#1F3A5F", "#2F6DA3", "#8FB3D9", "#DCE6F0"],  // dark → pale
  "highlight": "#D08C3A",           // the one accent
  "waterfall": "mono",
  "fonts": {"en": "Arial", "ja": "Noto Sans JP", "default": "Arial"},
  "density": "print"
},
"chrome": {
  "roles": ["CONTENT", "TITLE_ONLY"],
  "tracker": {"x": 0.5, "y": 0.12, "w": 7.2, "size": 9},
  "sticker": {"x": 9.5, "y": 0.12, "size": 7.5},
  "rule": {"x": 0.5, "y": 1.24, "w": 9.0, "weight": 1.0, "color": "primary"}
},
"pageNumber": {"format": "{n} / {total}"}
```

A template without `style` and `chrome` renders exactly as before.
