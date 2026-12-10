*[日本語](slide-pattern-catalog.ja.md)*
# Slide Pattern Catalog (53 real examples)

An image catalog built by actually rendering `examples/slide-pattern-index.json` and exporting it one slide at a time.
It's meant for **choosing a page by looking at what can be built**; the layout rules themselves live in
[slide-patterns.md](slide-patterns.md), and the details of figure components live in
[patterns.md](patterns.md) / [charts.md](charts.md) / [diagrams.md](diagrams.md).

Each pattern's **figures** line is the exact `type` name you write into `figures` in the deck spec (JSON).

> The images are committed to the repository. When you add or change a pattern,
> rebuild with the commands below and commit the images along with it.

```bash
# Build this catalog (same steps when you add a pattern)
.venv/bin/python scripts/build_deck.py \
    --template templates/scalar-2026.json --spec examples/slide-pattern-index.json
.venv/bin/python scripts/fetch_thumbnails.py <generated URL> --out out/patterns --size MEDIUM
.venv/bin/python scripts/build_pattern_catalog.py --thumbs out/patterns
```

| Category | Count | What this chapter helps you choose |
|---|---|---|
| [1. 6 Skeletons](#1-6-skeletons) | 6 | How to lay out a page |
| [2. Structural pages](#2-structural-pages) | 4 | The deck's framework |
| [3. Quantitative pages (trend, composition, change)](#3-quantitative-pages-trend-composition-change) | 7 | Making a case with numbers |
| [4. Comparison / evaluation pages](#4-comparison--evaluation-pages) | 6 | Putting options side by side for a decision |
| [5. Structure / logic pages](#5-structure--logic-pages) | 8 | Turning relationships into a diagram |
| [6. Planning / organization pages](#6-planning--organization-pages) | 5 | Showing time and people |
| [7. Calendar pages](#7-calendar-pages) | 9 | Showing dates |
| [8. Qualitative / technical pages](#8-qualitative--technical-pages) | 5 | Making a case without numbers |
| [9. Closing / appendix pages](#9-closing--appendix-pages) | 3 | Decisions and what follows |

> Only "System Architecture" draws official cloud vendor icons, so it requires
> running `.venv/bin/python scripts/fetch_cloud_icons.py` beforehand.
> The icons aren't included in the repository because redistribution isn't permitted
> (see [assets/cloud-icons/README.md](../assets/cloud-icons/README.md)).

## 1. 6 Skeletons

The **layout** itself for a page. Before deciding which figure to use, decide which of these 6 skeletons to build with.
The default is Skeleton A (one full-width figure); add the kicker of Skeleton B on at most 20% of presented pages; on a read-alone deck, a Key insights panel beside the chart is the norm instead ([consulting-format.md](consulting-format.md)). Coordinates you can use as-is are in "Skeleton standard coordinates" in [slide-patterns.md](slide-patterns.md).

### Skeleton A | Full-width single figure

![Skeleton A | Full-width single figure](images/slide-patterns/skeleton-a-full-width.png)

The default. No kicker; one figure uses the full width and proves the title. Tables and large trees that become unreadable when shrunk go here too.

**figures**: `governing_message` / `lead_in` / `hbars` / `source_note`

### Skeleton B | Figure left + kicker right

![Skeleton B | Figure left + kicker right](images/slide-patterns/skeleton-b-figure-left-kicker-right.png)

Places the figure in the left 2/3 and the kicker in the right 1/3. Use it only for an implication the figure alone would let the reader miss. On a presented deck, at most 20% of pages; on a read-alone deck, the Key insights panel beside the chart is the norm instead.

**figures**: `governing_message` / `lead_in` / `vbars` / `so_what` / `source_note`

### Skeleton C | Two figures side by side

![Skeleton C | Two figures side by side](images/slide-patterns/skeleton-c-two-figures.png)

Places two figures side by side that support the same claim. If you have two claims, split them across two slides instead.

**figures**: `governing_message` / `lead_in` / `linechart` / `pie` / `source_note`

### Skeleton D | Two rows, top and bottom

![Skeleton D | Two rows, top and bottom](images/slide-patterns/skeleton-d-two-rows.png)

Puts the overall flow in the top row and its breakdown or supplementary detail in the bottom row. Suits wide figures such as processes or timelines.

**figures**: `governing_message` / `lead_in` / `flow` / `table` / `source_note`

### Skeleton E | Full-width figure + kicker band below

![Skeleton E | Full-width figure + kicker band below](images/slide-patterns/skeleton-e-full-width-kicker-band.png)

For figures that need full width, such as four-quadrant charts or positioning maps. The kicker sits as a band underneath.

**figures**: `governing_message` / `lead_in` / `matrix` / `so_what` / `source_note`

### Skeleton F | Text only

![Skeleton F | Text only](images/slide-patterns/skeleton-f-text-only.png)

The last resort. Only for definitions, premises and conditions that need exact wording; structure them with a table, and never use two in a row.

**figures**: `governing_message` / `lead_in` / `table` / `source_note`

## 2. Structural pages

Pages that build the deck's overall framework. `storyline` and `ghost` are both deliverables and design tools used to verify the argument before finalizing the deck.

### Executive summary

![Executive summary](images/slide-patterns/exec-summary.png)

The default summary of a read-alone deck is a `list` of bold conclusions, each with 1–3 sub-bullets (`"bold": true`, slide `"summary": true`; up to 1,800 characters in print). Put it on the opening page so the whole argument reads from that one page. SCR (Situation → Complication → Resolution, `exec_summary`) is an optional frame, used when asked for it. Keep it to at most 5 points.

Example heading: "Make the decision from this one slide"

**figures**: `exec_summary`

### Agenda

![Agenda](images/slide-patterns/agenda.png)

Shows the chapters and page counts up front so readers can grasp the overall scope. One pictogram card per chapter.

Example heading: "Show chapters and page counts up front to lower the reader's load"

**figures**: `cards` / `source_note`

### Storyline

![Storyline](images/slide-patterns/storyline.png)

Used as chapter dividers so readers can track where they are. During design, also used to verify the argument.

Example heading: "Show whether the argument holds up from the titles alone"

**figures**: `lead_in` / `storyline`

### Ghost deck

![Ghost deck](images/slide-patterns/ghost-deck.png)

Not a deliverable — a design tool. A checklist to catch "not yet obtained" items before they slip into the final deck.

Example heading: "Confirm the outline and data sources before finalizing"

**figures**: `lead_in` / `ghost`

## 3. Quantitative pages (trend, composition, change)

Pages that make a case with numbers. **All of them require a source line** (`source_note` raises `ValueError` on an empty source). Charts reject truncated baselines. Dual axes exist only as `combochart` (bars left, line right, both from 0), for two related quantities with different units.

### Trend

![Trend](images/slide-patterns/trend.png)

The basic form for showing change over time. `linechart` has a single axis. For two related quantities with different units, use `combochart`. Attach values only at the endpoint.

Example heading: "Operating margin has fallen for three straight years, below the median"

**figures**: `lead_in` / `linechart` / `so_what` / `source_note`

### Waterfall breakdown

![Waterfall breakdown](images/slide-patterns/waterfall.png)

Breaks down the difference between a starting and ending value into contributing factors. The component halts with an error if the total doesn't match the sum.

Example heading: "Bridge across the gap to show where the difference came from"

**figures**: `lead_in` / `waterfall` / `source_note`

### Composition (pie)

![Composition (pie)](images/slide-patterns/composition-pie.png)

Shows a share of the whole. Up to 6 series. Drawn clockwise in the order passed.

Example heading: "80% of the reduction potential lies in the reception and reconciliation steps"

**figures**: `lead_in` / `pie` / `so_what` / `source_note`

### Stacked trend

![Stacked trend](images/slide-patterns/stacked-trend.png)

Shows the trend of a total and its breakdown at the same time. If comparing the breakdown components against each other is the main point, use grouped vertical bars instead.

Example heading: "The total volume is shrinking while staffing costs edge up slightly"

**figures**: `lead_in` / `vbars_stacked` / `source_note`

### Series comparison

![Series comparison](images/slide-patterns/grouped-comparison.png)

Compares 2–3 series within the same category. If you have more than 4 series, switch to a table.

Example heading: "The proposed composition cuts effort by more than half in every quarter"

**figures**: `lead_in` / `vbars_grouped` / `source_note`

### KPI

![KPI](images/slide-patterns/kpi.png)

One or two headline metrics shown large, with breakdowns as horizontal bars. Cramming in too many numbers means none of them stick.

Example heading: "Narrow down the numbers to take away, and add the breakdown alongside"

**figures**: `lead_in` / `metric` / `hbars` / `source_note`

### Numbered exhibit

![Numbered exhibit](images/slide-patterns/exhibit-numbered.png)

Adding a frame and a number lets you point to it with "see Exhibit 3." Keep it in sync with the exhibit list in the appendix.

Example heading: "A page referenced from the body text and the appendix"

**figures**: `lead_in` / `exhibit_frame` / `vbars` / `so_what` / `source_note`

## 4. Comparison / evaluation pages

Pages that put options side by side for a decision. For 2 options use a side-by-side layout; for 3 or more use `comparison`; for roughly 3 options × roughly 4 criteria use a rating matrix; when precision matters, use a table.

### Two-option comparison

![Two-option comparison](images/slide-patterns/two-option-compare.png)

Puts the current state and the proposal side by side. This is enough for 2 options — no rating matrix needed.

**figures**: `before_after` / `so_what` / `source_note`

### Multi-option comparison

![Multi-option comparison](images/slide-patterns/multi-option-comparison.png)

Only add arrows for "transitions." Adding arrows to a parallel comparison implies a left-to-right progression that doesn't actually exist.

Example heading: "Lay out 3+ options side by side and point to a single recommendation"

**figures**: `lead_in` / `comparison` / `so_what` / `source_note`

### Multiple options × criteria

![Multiple options × criteria](images/slide-patterns/rating-matrix.png)

Roughly 3 options × roughly 4 criteria is the practical limit. 4-dot ratings work best. For 2 options, a side-by-side layout is enough.

Example heading: "Dot ratings stay legible even in black-and-white printing"

**figures**: `lead_in` / `rating_matrix` / `so_what` / `source_note`

### Positioning map

![Positioning map](images/slide-patterns/positioning-map.png)

Shows relative position along two axes. If you want to show "classification" into four quadrants, use `matrix` instead.

Example heading: "Show position relative to competitors on two axes"

**figures**: `posmap` / `so_what`

### Balance

![Balance](images/slide-patterns/balance.png)

Shows the trade-off between two options as weights. Not a quantitative comparison — a figure that shows which way the judgment tips.

**figures**: `balance` / `source_note`

### Spec comparison table

![Spec comparison table](images/slide-patterns/spec-table.png)

Lines up numbers and conditions precisely. Keep content as a table when turning it into a figure would lose precision.

**figures**: `table` / `source_note`

## 5. Structure / logic pages

Pages that turn relationships into a diagram. The claim is about **structure**, not numbers.

### Logic tree

![Logic tree](images/slide-patterns/logic-tree.png)

Breaks a question down with no gaps and no overlaps. A depth greater than 4 is an error. Whether it's truly MECE is the author's responsibility.

**figures**: `mece_tree` / `source_note`

### Hierarchy and narrowing

![Hierarchy and narrowing](images/slide-patterns/pyramid-funnel.png)

Places a metric hierarchy (pyramid) alongside a decreasing count (funnel).

Example heading: "Metric hierarchy and decreasing counts"

**figures**: `pyramid` / `funnel` / `source_note`

### Layers

![Layers](images/slide-patterns/layers.png)

Shows a system's responsibilities as layers. The order of the layers itself is the claim.

**figures**: `layers` / `source_note`

### Process

![Process](images/slide-patterns/process-flow.png)

Shows a process's flow and stages. Use `flow` / `steps` / `icon_flow` depending on the level of granularity.

**figures**: `flow` / `steps` / `icon_flow` / `source_note`

### Parallel items

![Parallel items](images/slide-patterns/icon-cards.png)

Lay out 3–6 parallel items as `cards` with `icons` instead of an item/description table. Keep each description to one line.

Example heading: "3 本柱をアイコン付きカードで見せる"

**figures**: `lead_in` / `cards` / `source_note`

### Hub and spokes

![Hub and spokes](images/slide-patterns/hub-radial.png)

A structure where one foundation supports multiple lines of business. Keep the number of spokes to around 6 or fewer.

**figures**: `hub` / `source_note`

### Four quadrants

![Four quadrants](images/slide-patterns/quadrant-matrix.png)

Positions initiatives on two axes to establish priority. For position relative to competitors, use `posmap` instead.

Example heading: "Position initiatives by impact and cost"

**figures**: `matrix` / `source_note`

### Overlap and depth

![Overlap and depth](images/slide-patterns/venn-iceberg.png)

Combines the overlap of conditions (Venn diagram) with factors that aren't visible on the surface (iceberg).

Example heading: "Overlapping conditions and hidden factors"

**figures**: `venn` / `iceberg` / `source_note`

## 6. Planning / organization pages

Pages that show time and people — when, who, and what scope.

### Schedule

![Schedule](images/slide-patterns/gantt-schedule.png)

Lays out a process along a timeline. Well suited to explaining a "no downtime" plan such as a phased migration.

Example heading: "Two-phase migration without stopping operations"

**figures**: `gantt` / `source_note`

### Roadmap

![Roadmap](images/slide-patterns/roadmap.png)

Shows a phased path forward. `journey` shows the ups and downs of an experience; `timeline` shows a sequence of points in time.

Example heading: "A phased path and a chronological sequence"

**figures**: `journey` / `timeline`

### Org chart

![Org chart](images/slide-patterns/org-chart.png)

Makes owners and roles explicit. Breaking down a question is `mece_tree`'s job; this one handles the organization.

**figures**: `orgchart` / `source_note`

### Market sizing

![Market sizing](images/slide-patterns/market-sizing.png)

Shows the target scope as nested circles (TAM / SAM / SOM). Pass them from the outside in.

**figures**: `nested_circles` / `source_note`

### Lean canvas

![Lean canvas](images/slide-patterns/lean-canvas.png)

Fits the overall picture of a business onto one slide. Don't use it while you still can't fill in every field.

**figures**: `lean_canvas`

## 7. Calendar pages

Pages drawn from dates rather than coordinates: pass dates and events, and national holidays come from the bundled `assets/holidays/jp.csv`. For a month-level plan use `gantt`. Component details are in [calendars.md](calendars.md).

### Month calendar

![Month calendar](images/slide-patterns/month-calendar.png)

Places a month's events in the day cells. Events spanning several days are drawn as bars, and a day that can't hold them all collapses to "+N".

Example heading: "Verification and the go/no-go meeting cluster in week 3"

**figures**: `month_calendar` / `source_note`

### Day-by-day gantt

![Day-by-day gantt](images/slide-patterns/daily-gantt.png)

Lays tasks out in one column per day with weekends and holidays shaded. Past 60 days it switches to one column per week.

Example heading: "Verification finishes before the go/no-go meeting, holidays included"

**figures**: `day_gantt` / `source_note`

### Daily task list

![Daily task list](images/slide-patterns/daily-agenda.png)

Lists each day's tasks from top to bottom. Tasks on the same day share a merged date cell, and a run of days off collapses to one row.

Example heading: "Clear the two tasks before the holidays, ahead of the go/no-go meeting"

**figures**: `day_agenda` / `source_note`

### Weekly timetable

![Weekly timetable](images/slide-patterns/weekly-timetable.png)

Divides a week into weekday columns and time rows. Up to two overlapping events sit side by side.

Example heading: "Thursday's on-site practice turns lectures into practice"

**figures**: `week_timetable` / `source_note`

### Sprint calendar

![Sprint calendar](images/slide-patterns/sprint-calendar.png)

Lays out consecutive sprints with their working days, and places planning, review and release days automatically.

Example heading: "Cut scope for the sprint with only 9 working days"

**figures**: `sprint_calendar` / `source_note`

### Year at a glance

![Year at a glance](images/slide-patterns/year-at-a-glance.png)

Shows the fiscal year's 12 months as mini calendars, marking busy periods, days off and key dates. Meant for handouts.

Example heading: "The busy season falls in April and January–March"

**figures**: `year_calendar` / `source_note`

### Deadline countdown

![Deadline countdown](images/slide-patterns/deadline-countdown.png)

Shows the calendar days and working days left to a deadline, with the days to each checkpoint along the way.

Example heading: "17 working days left — bring verification forward"

**figures**: `deadline_countdown` / `source_note`

### Daily heatmap

![Daily heatmap](images/slide-patterns/activity-heatmap.png)

Shades daily volume on a week × weekday grid, with monthly totals and the weekday and month trends beside it.

Example heading: "Inquiries peak on Mondays and in March"

**figures**: `calendar_heatmap` / `source_note`

### Shift roster

![Shift roster](images/slide-patterns/shift-roster.png)

Lists who covers which day with one-character codes, and marks days short of the required headcount in red.

Example heading: "Cover the 4 days with fewer than 3 people on duty"

**figures**: `shift_roster` / `source_note`

## 8. Qualitative / technical pages

Pages that make their case without numbers — quotes, case studies, architecture diagrams, code, and the like.

### Testimonial

![Testimonial](images/slide-patterns/testimonial.png)

Shows pain points that don't show up in the numbers, through a quote. Works well placed right after a quantitative page.

**figures**: `testimonial` / `source_note`

### Case cards

![Case cards](images/slide-patterns/case-cards.png)

Lays out initiatives as cards so readers can grasp the overall picture. Put individual details in the appendix.

Example heading: "Lay out initiatives as cards to convey the overall picture"

**figures**: `asset_icon_cards` / `source_note`

### System architecture

![System architecture](images/slide-patterns/cloud-architecture.png)

Shows the layout using official cloud icons. **Requires fetching vendor icons** (see above).

**figures**: `cloud_zone` / `cloud_icon_row` / `so_what` / `source_note`

### Code sample

![Code sample](images/slide-patterns/code-sample.png)

Trim it down to an amount that's readable on screen. Move long code to the appendix and keep only the key points in the body.

Example heading: "Show the specifics of the implementation"

**figures**: `lead_in` / `code_block` / `cards` / `source_note`

### Pictogram grid

![Pictogram grid](images/slide-patterns/pictogram-grid.png)

Organizes business vocabulary with icons. Can be placed at the opening in place of a glossary.

**figures**: `asset_icon_grid` / `source_note`

## 9. Closing / appendix pages

Pages that handle decisions and what comes after. The principle is to keep the main body thin and the appendix thick.

### Decisions

![Decisions](images/slide-patterns/decisions.png)

Puts what needs a Yes/No answer onto one slide. Defines the exit point of the meeting right here.

**figures**: `table` / `source_note`

### Next steps

![Next steps](images/slide-patterns/next-steps.png)

Who does what by when. Don't write a line that lacks a subject and a deadline.

**figures**: `flow` / `table` / `source_note`

### Appendix

![Appendix](images/slide-patterns/appendix-index.png)

An exhibit index showing where each is referenced from in the body. Keep it in sync with the numbering in `exhibit_frame`.

**figures**: `table` / `source_note`

---

The images are the rendered output of `examples/slide-pattern-index.json` (the `scalar-2026` template, MEDIUM thumbnails).
When adding a pattern, add one page to that spec first, then rebuild with the commands above.
