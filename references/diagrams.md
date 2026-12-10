*[日本語](diagrams.ja.md)*
# Drawing Diagrams (diagrams.py and the Canvas family)

Usage, drawing conventions, and self-checks for `Canvas` in `scripts/diagrams.py`
and the families mixed into it (charts / illustrations / patterns / icons /
cloud_icons / images / code_block). Colors are built from the template's
`colors`, so diagrams never stray from the theme. Coordinates are in inches; the
return value of a composite part is the bottom y of the drawn area.

```python
from diagrams import Canvas, lighten
ref = deck.add_slide("TITLE_ONLY", title="…")   # a layout with no BODY suits figures
d = Canvas(deck, ref["slideId"], template)

d.flow(0.6, 1.0, 8.8, 0.8, ["Inner Loop", "Middle Loop", "Outer Loop"])   # process flow
d.cards(0.5, 2.0, 9.0, 1.5, [("Heading", "Body"), ...])                   # cards in a row
d.cards(0.5, 2.0, 9.0, 2.0, items, icons=["lock", "gear", "bulb"])        # pictogram above each heading (prefer this)
d.hbars(0.5, 3.6, 7.4, [("Before", 1220, "1,220h"), ("With AI", 56, "56h")])  # bar chart
d.metric(8.0, 3.6, 1.4, 1.0, "22x", "less effort", color=d.P.success)     # one big number
d.box(...) / d.solid(...) / d.label(...) / d.band(...) / d.arrow(...)     # basic parts
d.label(x, y, w, h, "\n".join(items), bullets=0)  # native list; wrapped lines align under the text
```

Japanese text that would wrap is broken between phrases ("基準を｜定める",
not mid-word), with lines kept even so the last one is never a lone word.
Text is left for Slides to wrap when the box has no height for the extra
line or a single phrase is wider than the column; lists are left alone.
`Canvas.PHRASE_WRAP = False` turns it off.

There are 9 approaches (structural diagrams, tables/charts, illustration
diagrams, framework diagrams, event announcements, icons, cloud icons, images,
code blocks), and all of them are just methods on the same `Canvas`, so they can
be mixed on a single slide.
For details per family, see `references/charts.md` / `references/patterns.md` /
`references/events.md` / `references/images.md` / `references/icons.md` /
`references/cloud-icons.md` / `references/code-blocks.md`; for working examples,
see `examples/charts-demo.json` / `examples/patterns-demo.json` /
`examples/event-announcement.json` / `examples/illustration-gallery.json` /
`examples/icon-gallery.json` / `examples/cloud-architecture.json`.

## Illustration diagrams, icons, images

```python
d.icon_flow(0.5, 1.3, 9.0, [("person", "User"), ("server", "API"),
                            ("database", "Ledger")], size=0.92)
d.asset_icon_flow(0.5, 2.6, 9.0, [("job-seeker", "Candidate"), ("interview", "Interview"),
                                  ("job-offer", "Offer")])
d.pyramid(1.6, 2.4, 6.8, 2.4, ["Business KPIs", "Operational KPIs", "System KPIs"])
d.iceberg(0.5, 1.0, 9.0, 3.6, above=["Screen usability"], below=["Data model"])
d.image(0.6, 1.1, 4.2, 2.6, "assets/shot.png", fit="contain", caption="Admin screen")
d.ai_image(5.2, 1.1, 4.2, 2.6, "builds running automatically overnight")
```

There are 32 pictograms (`person` `server` `database` `cloud` `lock` `shield`
`bot` …). The metaphor diagrams are `pyramid` / `funnel` / `venn` / `iceberg` /
`balance` / `steps` / `layers` / `hub` / `matrix` / `before_after` /
`comparison` / `journey` / `timeline`.
For account graphs (`influence_graph` / `outcome_tree`), see
[account-graphs.md](account-graphs.md).

Brand icons are in `assets/scalar/pictograms/`, 62 of them (`evidence-chain`
`data-bank` `public-key` `interview` `consent` …). **Business vocabulary like
"data bank," "evidence chain," or "job offer" can't be drawn with
`illustrations`, so use this instead.** Names can be looked up by slug or by
their Japanese name. The assets are single-color, so by default they're tinted
to the template's primary color.

```bash
.venv/bin/python scripts/icons.py --list           # list all 62
.venv/bin/python scripts/icons.py --search 情報銀行  # search by Japanese name, English name or tag
```

Cloud service icons (1,757 official icons across AWS / Google Cloud / Azure) are
the `cloud_icon` family. **Never guess the name — always search and confirm it**
(filenames look like `Arch_Amazon-EC2_64.svg`, and guessing is always wrong).
**Changing color, rotating, or flipping is prohibited by each vendor's terms of
use**, so the API doesn't even expose those arguments.

```bash
.venv/bin/python scripts/cloud_icons.py --search s3            # aliases work too
.venv/bin/python scripts/cloud_icons.py --list --vendor aws --category groups
```

```python
d.cloud_zone(0.45, 1.05, 9.1, 2.5, vendor="aws", title="AWS  ap-northeast-1")
d.cloud_icon_row(1.0, 1.9, 8.0, [("aws:rds", "RDS"), ("aws:simple-storage-service", "S3")])
```

**When unsure, use `illustrations`.** AI generation is more expressive but
requires a paid `GEMINI_API_KEY` (the image model has zero free-tier quota).
Shape-based drawing works offline, always follows the template's colors, and
produces the same result no matter how many times you regenerate it.

**Never put text on a rotated shape.** When using a trapezoid rotated 180
degrees, for example, passing `text=` also flips the text upside down. Draw the
shape without `text` and overlay a `label()` instead (`shape()` warns if you
pass text with a rotation other than 0/90/270 degrees).

From a deck spec (JSON), these are used via `figures`. `--dry-run` expands the
figures to coordinates and checks them without calling the API (combine with
`--strict` to exit with an error on even a single warning).

```json
{ "layout": "TITLE_ONLY_PROPOSAL", "title": "…",
  "figures": [
    { "type": "icon_flow", "x": 0.5, "y": 1.3, "w": 9.0,
      "items": [["person", "User"], ["database", "Ledger"]] },
    { "type": "asset_icon_flow", "x": 0.5, "y": 3.1, "w": 9.0,
      "items": [["personal-info", "Personal data"], ["data-bank", "Data bank"]] }
  ] }
```

## Tables, charts, and code blocks

Tables and full-fledged charts are in `charts` (mixed into the same Canvas —
see `references/charts.md`). Tables are native Slides tables, so users can edit
them after generation. Bar and line charts are drawn with a zero baseline,
fixed series colors (a colorblind-verified order), and direct value labels as
a matter of convention.

```python
d.table(0.5, 1.2, 9.0, ["Aspect", "Today", "Proposed"], [["Build time", "6 months", "2 months"]])
d.vbars(0.5, 1.2, 6.0, 3.2, [("2023", 120), ("2024", 210), ("2025", 380)])
d.vbars_grouped(0.5, 1.2, 9.0, 3.4, ["Q1", "Q2"],
                [("Today", [40, 42]), ("Proposed", [18, 12])], unit="h")
d.linechart(0.5, 1.2, 9.0, 3.2, ["Jan", "Feb", "Mar"],
            [("p95", [320, 180, 90])], unit="ms")
d.combochart(0.5, 1.2, 9.0, 3.2, ["Jan", "Feb", "Mar"],
             ("Orders", [100, 120, 160]), ("p95", [420, 510, 740]),
             line_unit="ms")   # bars left, line right; both axes start at 0
d.pie(0.7, 1.3, 2.8, [("Migrated", 62), ("In progress", 23), ("Not started", 15)])
```

On a page carrying a lot of information, `text_margin` (inches) tightens the
inner margin of the text so more fits in the same box. Slides has no field for
that padding, so it is produced with a negative indent (`references/api-notes.md`
§14). Pass it per call, or set `d.text_margin` once for the whole canvas.

```python
d.text_margin = 0.02                       # every shape and cell on this slide
d.table(0.5, 1.2, 9.0, headers, rows, text_margin=0.02)   # this table only
```

Text that would run past its box is **fitted automatically**. The API cannot
turn on Slides' own "shrink on overflow" (`references/api-notes.md` §14b), and
Slides draws overflow outside the box, so the canvas does it: the margin is
tightened first, then the font shrinks in 0.5pt steps (to 70% of the size,
never below 8pt). Text that fits is drawn exactly as asked. Each change is
listed in `d.fit_notes` and printed by the build as `fit:`; only what still
overflows at the floor reaches `audit_text_fit()`.

```python
d.text_fit = "shrink"         # default: margin, then font
d.min_font_size = 9           # floor for shrinking on this canvas (pt)
d.box(0.5, 1.2, 2.6, 0.6, text=long_text, text_fit="grow")  # heighten the box, keeping its valign edge
d.label(0.5, 2.0, 3.0, 0.3, caption, text_fit="none")      # leave it; the audit reports it
```

In a spec, `textFit` / `minFontSize` go on a slide or in `defaults`.

The margin is tightened only on the side the text is not aligned to, so a
START label keeps its left edge in line with its neighbours (CENTER text is
tightened on both sides). A code-first deck meant for print sets
`d.min_font_size = 8`, the equivalent of a spec's `"density": "print"`.
Before/after images: [`README.md`](../README.md#text-fitting).

Code samples use `code_block` (`references/code-blocks.md`): monospace with
highlighting, square corners. Estimate the height from the effective line
height (`lines × size × ls × 1.45 / 72 + 0.14in`).

```python
d.code_block(0.5, 1.0, 6.1, 2.9, code, lang="java")  # java/graphql/json/bash
```

## Lines connecting shapes

**Never write a line connecting two shapes using raw coordinates.** `createLine`
just takes coordinates as given without validating them against any shape, so
the API won't error even if the endpoints are off. "The arrow floats away from
the shape / digs into its border" is something you can only notice by
generating the deck and looking at the thumbnail.

**Put both ends of an arrow on a box's edge.** A pictogram (`icon` /
`cloud_icon` / `asset_icon`) or a label has no edge an arrow can land on;
aim typed coordinates at an icon or its caption and the arrow ends in the
air or on the text. Put what you want to join in a `d.node()` box and join
the boxes with the helpers below.

```python
a = d.shape(1.0, 1.0, 1.6, 0.6, text="A")    # the shape() family returns an objectId
b = d.shape(4.0, 2.0, 1.6, 0.6, text="B")
db = d.node(1.0, 3.0, 1.2, 0.9, "DynamoDB", cloud_icon="aws:dynamodb",
            icon_size=0.4)                   # picture + label in a box; returns its id

d.vlink(a, db)                   # vertical: upper box's bottom edge -> lower box's top edge
d.hlink(a, b)                    # horizontal: left box's right edge -> right box's left edge
d.elbow(band, cosmos, sy=...)    # right-angled: out of one side, into the other's side
d.connect(a, b)                  # a real API connector; the line follows if a shape moves
d.connect(a, b, category="BENT") # elbow; routes cross less in a one-to-many fan-out
d.link(a, b)                     # ends where the centre-to-centre line crosses each edge
d.edge_point(a, (tx, ty), gap=0.04)          # when you only need one point on an edge
d.line(..., free=True)           # axes, ticks, leader lines — lines meant not to touch
```

| Use case | What to use |
|---|---|
| Stacked boxes A -> B (layer diagram) | `d.vlink(a, b)` |
| Boxes side by side A -> B (process) | `d.hlink(a, b)` |
| Several boxes -> one wide band (apps -> platform) | `d.vlink(box, band)` per box; it runs through the narrower box's centre, so the arrows stay parallel |
| Round a corner to an offset box | `d.elbow(a, b)` |
| Shape A -> B, should follow if moved | `d.connect(a, b)` (sites are edge midpoints only; several into one wide band converge on one point) |
| Shape A -> B, diagonal, exact to the edge | `d.link(a, b)` |
| Pictogram -> pictogram inside `icon_flow` and friends | the part's own pointer in the gap, not a connector |
| Waypoints, axes, leader lines | `d.line(..., free=True)` |

`vlink()` / `hlink()` raise when the boxes do not overlap vertically
(horizontally) — the arrow would float beside one of them. Use `elbow()` or
`link()` then.

`connect()`'s connection sites are determined automatically from the relative
position (0=top, 1=left, 2=bottom, 3=right).

`audit_connectors()` judges in two tiers:

- **Lines that claim an edge** (`link` / `vlink` / `hlink` / `elbow`, or a
  hand-drawn line with `_anchored=True`): each end must sit within
  `CONN_ANCHOR_TOL` (0.08in) of a shape's edge. Text boxes are not edges, so
  an arrow stopping on an icon's caption is caught here. A line anchored at
  one end only takes a pair, e.g. `_anchored=(True, False)`
- **Any other line**: endpoints more than 0.22in away from any shape, and
  endpoints embedded more than 0.06in inside a shape. Large containers like
  zones and text boxes are excluded (an arrow passing through a container is
  normal)

**Always call this before generating.** `_anchored=True` lines used to be
skipped, so the drift of hand-typed arrow coordinates passed the audit.

## Self-checks (4 audits, always call before generating)

All of these catch defects detectable from coordinates alone, which otherwise go
unnoticed until you look at the thumbnail.

```python
for msg in (d.audit_bounds() + d.audit_connectors()
            + d.audit_overlaps() + d.audit_text_fit()):
    print(msg)
```

| Check | Catches |
|---|---|
| `audit_bounds()` | Shapes or line endpoints that fall outside the slide |
| `audit_connectors()` | Arrows whose endpoints don't touch any shape, or are buried inside one |
| `audit_overlaps()` | Text hidden by a later shape, colliding labels, **lines running across text**, and **text a table runs into**. A table is measured as Slides draws it: no row is shorter than its text line plus cell padding (about 0.34in at 8pt) and every wrapped line adds one, so a long table under-reserved in the layout is caught here |
| `audit_text_fit()` | Text that overflows and is clipped by its box, and wrapped text leaving a single character on the last line |

`audit_bounds()` matters for composite parts. Components like `pyramid` or
`funnel`, which compute their own coordinates from a given frame, can have the
frame be correct while the contents poke outside it — something only caught by
checking per-shape.

`audit_overlaps()` uses the Slides draw order (later elements are on top). This
catches the classic mistake of a banner or zone overlapping the block placed
right before it. Nesting (placing contents inside a zone) is normal, so it's
not reported.

**It also checks overlap between lines and text.** Whether arrows, connectors,
or grid lines run across a character is judged by the crossing length between
the line segment and "the box the character actually occupies" (reported once
it exceeds `LINE_CROSS_MIN` = 0.06in). An arrowhead grazing the edge of a
character is normal and isn't flagged.

Draw order matters here too. **Drawing a line first and then covering it with a
filled shape** (as `hub()` does — it draws lines from the center to each node's
center, then places the node boxes afterward) means the line is hidden under the
fill and isn't reported. The judgment is based on whether an opaque shape drawn
after the line covers that text.

Suppression only happens when the fill shape **fully covers** the text's
bounding box. Partial coverage is still reported — the design favors catching
too much over missing something, and lets a human make the final call.

## Color and layout conventions

`d.P` is the template-derived palette (`primary` / `success` / `danger` / `info`
/ `muted` / `surface` / `border` / `text`, plus `primaryDark` / `warning` /
`surfaceAlt` / `white`). `readable_on()` automatically picks a legible text
color for a given background.

**Words the canvas prints for itself come from the label resource, not from the
code.** `source_note`'s `Source:`, a calendar's weekday heads, `so_what`'s
label — `Canvas._label(key, override=None)` returns the caller's value when
given one, and otherwise looks the key up in
`slide-templates/i18n/<lang>.json`. The language is `canvas.lang`, taken from
`deck.lang` (which the spec's `lang` sets) and defaulting to `ja`. A new
primitive that needs a fixed word should add a key to both language files
rather than hard-code one — §4 of
[template-schema.md](template-schema.md) covers the resource and the
`{"$t": …}` marker that reads it from a template.

**Decide vertical position from the previous block's return value.** `cards` /
`flow` / `hbars` / `metric` return the bottom y of the drawn area, so place the
next block starting from that value. Hardcoding a value like `2.7` causes the
next block to get swallowed as content grows.

```python
b = d.cards(0.5, 0.9, 9.0, 1.0, items)     # b is the bottom y
b = d.hbars(0.5, b + 0.2, 9.0, rows)       # start from the previous block's bottom
d.label(0.5, b + 0.2, 9.0, 0.3, "Summary")
```

Finally, confirm the bottom edge fits within the body area (for `scalar-2026`'s
`TITLE_ONLY`, that's y = 5.02).

**Text inside a box should be written with line breaks anticipating wrapping.**
A card heading that wraps to 2 lines will crowd into the body text. Rule of
thumb: "width[in] × 72 ÷ font size" characters (1 for full-width, 0.5 for
half-width). `audit_text_fit()` catches overflow using this same calculation.

**Don't allocate a box's contents by a fixed ratio of its height.** Assignments
like "0.7in for the heading" or "52% for the value" cause content to get
crushed and text to be clipped when the box is small. A custom component should
shrink its own contents to fit the given area (`metric` derives its font size
from the box height).

**A rectangle stacked with a straight accent bar shouldn't have rounded
corners.** For a card with a bar (a thin `RECTANGLE`) laid along its top or
left edge, the body must also be a `RECTANGLE`. A rounded edge and a straight
bar's end don't align cleanly and look mismatched (`cards()` is square-cornered
for exactly this reason). A standalone chip or band without a bar can stay
rounded.

**A large box shouldn't have rounded corners.** Slides derives the corner
radius from the shape — one sixth of the shorter side, not a fixed length — so
the bigger the box, the rounder it gets, and a panel ends up looking blobby.
`Canvas.shape()` drops a `ROUND_RECTANGLE`-family shape whose shorter side runs
past `MAX_ROUND_SIDE` (0.60in) to a plain `RECTANGLE`, which keeps every drawn
radius at or under 0.10in. Chips and thin bands have a small shorter side, so
they stay rounded. Call sites don't need to change their `kind`.

## Adding content that doesn't fit the layout

When placeholders alone aren't enough, use `build_deck.py` as a library and add
shapes to the returned `slideId`:

```python
import sys; sys.path.insert(0, "scripts")
from importlib.machinery import SourceFileLoader
bd = SourceFileLoader("bd", "scripts/build_deck.py").load_module()

template = bd.load_template("templates/<id>.json")
deck = bd.TemplateDeck.create(template, title="…", folder=None)
ref = deck.add_slide("CONTENT", title="…")
deck.requests.append({"createShape": {..., "elementProperties": {"pageObjectId": ref["slideId"], ...}}})
deck.add_page_numbers()
print(deck.commit())
```

Keep coordinates between the equivalent of `contentTop` (the `body` y) in
`layouts.<KEY>.elements` of `template.json` and the footer position. Use the
`colors` keys so the colors stay within the template's palette.
