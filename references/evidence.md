*[日本語](evidence.ja.md)*

# Evidence and Storyline: Numbers With a Receipt, a Story That Holds

A deck someone will act on (a proposal, a price, a board or steering
decision, a current-state analysis) has to survive two questions: *where does
this number come from?* and *does the argument hold if I read only the
titles?* This page is how a spec answers both, and what `build_deck.py
--dry-run --strict` checks so the answer stays true while the deck changes.

Everything here is **opt-in**. A spec without `sources`, `dataPoints`,
`storyline` or `decisionAudit` builds exactly as before.

| Piece | Where |
|---|---|
| Sources, data points, `{{dp:ID}}`, automatic source notes, placeholders | `scripts/evidence.py` |
| Governing thought, sections, action titles, decision audit | `scripts/storyline_audit.py` |
| The source workbook (`-sources.xlsx`) | `scripts/build_sources.py` |
| Re-opening web sources to find each excerpt again (needs the network) | `scripts/verify_sources.py` |
| A complete example that passes `--strict` (fictional data) | `examples/evidence-demo.json` |
| A researched 13-page example: public data, cited claims, a fictional company | `examples/evidence-research-demo.json` |
| A second researched example (14 pages) quoting a white paper's Excel rows | `examples/evidence-manufacturing-demo.json` |

## 1. Order of work

The order matters more than any single check: the storyline is approved
**before** any data work, because that is the cheapest moment to change the
story.

1. **Storyline.** Write the governing thought (one sentence that answers the
   decision), the executive summary (3–5 so-what sentences, each becomes a
   section) and, under each, 1–3 action titles. Read only the titles in
   order: is there a gap in the logic? This is the outline the workflow
   contract's approval step shows.
2. **Approve** (the existing gate): page count, layout, every action title,
   and each page's picture.
3. **Data.** The user's files and pasted material first, then the web. Each
   number becomes a data point (§3) with a verbatim excerpt from the page you
   opened — never from memory or a search snippet. Prefer T1/T2 sources;
   when a T3 page reports someone else's number, open the original and cite
   that; never take a number from a T4 page. Check the definition matches
   the label (currency, period, geography, population). Use the latest
   edition; a source four or more years old needs a reason it still holds.
4. **Decision audit** (§5) before writing slide bodies: attack your own
   recommendation the way a sceptical board member would. Use a subagent for
   an unanchored read when the host allows it; otherwise a separate pass.
5. **Missing data.** If numbers still have no source, ask about each one
   (or one question for those that share a fix) as multiple choice, your
   recommendation first: a recommended value with its basis (a benchmark, a
   peer, a calculation from sourced inputs — it becomes an assumption) ·
   upload or paste the data · search wider · keep it as "?" (last). A full
   deck leaves no "?"; a ghost deck (§4) keeps them on purpose.
6. **Write the spec, then** `build_deck.py --dry-run --strict` until clean.
7. **Re-check web sources**: `verify_sources.py --spec … --write` (§7).
8. **Generate**, then **build the workbook**: `build_sources.py --spec …`
   (§6) and deliver it next to the deck (same Drive folder; `--gsheet
   --folder` for a Google Spreadsheet).

## 2. Writing rules

The checks in §8 enforce what can be read from the spec. These are the rules
behind them.

- **One message per slide, in the title.** A complete judgment, no closing
  period, at most two lines (`titleMaxEm`, default 40 full-width
  equivalents). The title gives the *implication*, not a readout of the
  chart:

  | | Title (illustrative numbers) |
  |---|---|
  | Label | Usage by customer age |
  | Readout | 12% of customers in their 60s use the app, against 41% in their 30s |
  | Implication | **Older customers use the app at under a third of the rate of younger ones, so that is where the growth is** |

- **A title number is proven on the slide**: shown in the exhibit, or
  calculated from numbers that are.
- **Count words match** ("3つの施策" has three items on the slide).
- **Never repeat what the exhibit already shows.** A sidebar or `so_what`
  interprets; a plain sum or difference of the chart repeats it. Never add
  unrelated information to fill space.
- **An estimate shows its basis** on the slide (the automatic source note
  does this, §3). The one estimate the decision rests on gets its own slide
  that builds it from three or more drivers, never one division.
- **Vary how slides close.** On a presented deck, `so_what` on at most 20% of
  content slides and never three in a row (on a read-alone deck, a Key insights
  panel beside the chart is the norm); the title alone, or a sidebar, carries the rest.
- **The deck shows the results of the decision audit, not the audit.** Fold
  each `body` finding into the slide it changes; gates go on main-deck
  slides, not the appendix.

## 3. Sources and data points

```jsonc
{
  "sources": [
    { "id": "survey", "title": "Business Technology Survey 2025", "publisher": "Fictional Statistics Office",
      "url": "https://…", "accessed": "2026-12-01", "published": "2026-06", "tier": "T1",
      "stillValid": "optional: why an old edition still holds" },
    { "id": "pos", "title": "POS data H1", "publisher": "Sales ops", "file": "research/pos.csv",
      "published": "2026-07", "tier": "T1" }
  ],
  "dataPoints": [
    // sourced: a verbatim excerpt that contains the value, and where it is
    { "id": "small", "label": "AI use, firms of 1–4", "value": 24.3, "display": "24.3%",
      "unit": "%", "sourceId": "survey", "excerpt": "… 24.3 percent …", "locator": "Table 2",
      "inExcerpt": "optional: how the source writes it, e.g. '1.2 million'" },
    // derived: arithmetic over other points; becomes a live Excel formula
    { "id": "gap", "label": "Gap", "value": 1.8, "display": "1.8×", "calc": "{large}/{small}" },
    // assumption: an input the deck estimates (graded E)
    { "id": "orders", "label": "Orders a day", "value": 40, "assumption": true,
      "basis": "from two nearby stores' phone orders", "range": [25, 60] },
    // choice: a value the deck proposes — a pilot size, a gate threshold (graded D)
    { "id": "pilot", "label": "Pilot stores", "value": 2, "suffix": " stores", "choice": true,
      "basis": "stores with residential areas nearby" },
    // estimate: a derived point that rests on assumptions
    { "id": "revenue", "value": 26640000, "display": "¥26.6M", "calc": "{orders}*{ticket}*{days}",
      "estimate": true, "assumptions": ["orders are new sales"], "basis": "orders × ticket × days" },
    // placeholder: prints "?"; the slide needs a data_needed sticker
    { "id": "share", "placeholder": true, "label": "Competitors offering delivery",
      "where": "trade association survey" }
  ]
}
```

| Field | Meaning |
|---|---|
| `tier` | T1 statistics agencies, regulators, filings, papers · T2 established research and press · T3 a page reporting someone else's number · T4 blogs, vendor market claims, aggregators (refused) |
| `display` / `suffix` | What the slide prints. Without `display`, the value with thousands separators plus `suffix` |
| `calc` | `+ - * / **` and parentheses over `{id}` references. Checked to recompute `value` within the rounding of its shown decimals (`tolerance` overrides) |
| `range` | `[low, high]` of an input; required on every input of an estimate with 3+ inputs, and drives the Sensitivity sheet |
| `verified` | Written by `verify_sources.py`: `{status, at, by}` |

**On the slides:**

- `{{dp:ID}}` in any text — title, body, figure labels, table cells — prints
  the data point. Speaker notes may use it too.
- A chart figure (`vbars`, `hbars`, `linechart`, `pie`, `pareto`,
  `waterfall`, `vbars_grouped`, `vbars_stacked`, `sheetsChart`) holds its
  numbers as numbers, so it lists the data points it plots:
  `"evidence": ["small", "large"]`.
- `{"type": "source_note", …, "source": "auto"}` is composed from the sources
  behind the slide's numbers (through calculations), plus a note per
  estimate or proposed value with its basis, and a note for any number the
  last re-check could not find, and for a number with no value yet, where it
  will come from. Explicit `notes` stay first. Give `y` for a one-line
  note at the bottom of the page: the added lines grow upward from there.
- **Footnotes** on a read-alone deck: numbered notes (`1. …`, `2. …`) above a
  single `Source:` line at the foot of the page, with the same numbers as the
  markers in the exhibit. No `※`. See [consulting-format.md](consulting-format.md).
- `{"type": "data_needed", "x": 7.1, "y": 0.85}` (below the title, not over it) is the "ILLUSTRATIVE — DATA
  NEEDED" sticker (「試算用・データ未確定」 in Japanese decks) for a slide that
  still prints "?". Remove it with the last "?".
- A statement that is not a number but still needs a source (a competitor's
  launch, "a paid option") goes in top-level `"claims"`:
  `{"id": "paid", "sourceId": "pr", "excerpt": "verbatim passage", "locator": "§2"}`.
  The slide's note cites it with `"cite": ["paid"]` next to `"source": "auto"`,
  which adds the claim's source to the line; `verify_sources.py` re-checks
  its excerpt like a number's. A source that no number or claim on any slide
  cites, and a claim no slide cites, are reported as advice: the statement is
  then on a page without its source.
- `"plainNumbers": ["3.12"]` lists numbers that are names, not data (a
  version, a model number). Years, dates, ordinals ("第3", "Step 2", "FY27")
  and small count words are recognised without it.
- Slides can carry an `"id"`; the storyline and the decision audit refer to
  slides by id (or by 1-based page number).

## 4. Storyline

```jsonc
"storyline": {
  "mode": "full",                 // "full" (default): no "?" left · "ghost": "?" values on purpose
  "governingThought": "Pilot online ordering in {{dp:pilot}}, then decide on orders a day",
  "sections": [                   // the executive summary: 3–5 items, each a section
    { "message": "A third of customers want to order online", "slides": ["s-demand"] },
    { "message": "If orders come in as expected, the pilot pays back in about a year",
      "slides": ["s-economics"] },
    { "message": "A stop line set in advance limits the loss", "slides": ["s-gates"] }
  ],
  "frame": ["s-summary"],         // cover, summary, dividers, closing (COVER/SECTION/CLOSING/AGENDA
                                  // layouts and page 1 are frame without being listed)
  "appendix": ["s-backup"],
  "titleMaxEm": 40,
  "requireDecisionAudit": true    // a proposal, pricing or board deck sets this
}
```

**A ghost deck** (`"mode": "ghost"`) is the storyline with the real exhibit
on each slide and "?" values: the takeaway each slide must prove and the data
to find. Fill in the data later and switch the mode to `full`: same spec.
The `ghost` figure (`slide-patterns.md`) still shows a deck's skeleton on one
page.

## 5. Decision audit

```jsonc
"decisionAudit": {
  "constraints": ["Capex stays within this year's budget", "Delivery fees recomputed into the margin"],
  "alternative": { "option": "Extend phone-order hours instead", "result": "…",
                   "whyRecommendationWins": "…" },
  "failureThreshold": { "input": "orders", "value": "25 a day", "effect": "payback passes two years" },
  "cases": { "base": "payback ~13.5 months", "stress": "~21.6 months at 25 a day",
             "holdsInStress": true },
  "closeTheGap": "required when holdsInStress is false: what the decision maker must approve",
  "gates": [ { "metric": "Orders a day", "threshold": "25", "when": "each quarter",
               "action": "stop delivery, keep pick-up", "slide": "s-gates" } ],
  "findings": [
    { "text": "Delivery fees were left out of the headline", "triage": "body", "slides": ["s-economics"] },
    { "text": "Rain may skew orders", "triage": "drop", "reason": "only the pilot can test it" }
  ]
}
```

1. **Constraints and known costs.** Every constraint the decision must meet
   and every cost the evidence already names; recompute the headline with
   all of them in.
2. **Strongest alternative.** Often a smaller, staged or pilot version of
   what you reject. Test it with the same numbers.
3. **Failure threshold.** The input the answer is most sensitive to (the
   Sensitivity sheet shows it) and the value at which the recommendation
   stops being right.
4. **Base and stress case**; if the stress case breaks, `closeTheGap`.
5. **2–5 gates**: metric, threshold from the analysis (not a round guess),
   when it is checked, what is done — on main-deck slides.
6. **Triage** each finding: `body` (changes or conditions the decision; name
   the slide), `backup` (a real objection that does not change the answer;
   name the appendix slide), `drop` (say why).

If the audit changes the governing thought, say what changed and why when
you report the deck.

## 6. Source workbook

```bash
.venv/bin/python scripts/build_sources.py --spec out/<deck>/deck.json --dry-run
.venv/bin/python scripts/build_sources.py --spec out/<deck>/deck.json
.venv/bin/python scripts/build_sources.py --spec out/<deck>/deck.json --gsheet --folder <Drive folder>
```

| Sheet | Holds |
|---|---|
| Index | Every page, its title, how many of its numbers are sourced / weak / estimated / proposed / missing; the grade legend |
| p3, p4, … | Each number on that page: value, unit, grade, source, tier, URL or file, verbatim excerpt, locator, accessed, last re-check, other pages. A number first shown earlier is a live reference to that cell |
| Calculations | Every calculated number as a live formula over the cells it comes from, with assumptions, basis and range; inputs no page shows |
| Sensitivity | For an estimate on 3+ inputs: the result with each ranged input at its low and its high, and its change from the base (live formulas), with a tornado chart per estimate |
| Sources | Every source and the numbers that use it |
| Data needed | Every placeholder, what it needs and where to look |

**Grades:** A sourced and re-found by the last re-check · B sourced, not
re-checked · C weak (T3, or not re-found) · D proposed by the deck · E an
estimate on stated assumptions · ? still needed. A calculation takes the
weakest grade of its inputs.

## 7. Re-checking web sources

```bash
.venv/bin/python scripts/verify_sources.py --spec out/<deck>/deck.json --write
```

Fetches each source URL once (generic User-Agent, nothing about the user),
extracts the text (HTML; PDF with PyMuPDF, else poppler's `pdftotext`;
an `.xlsx` as one line per row, cells separated by spaces) and
looks for every data point's and claim's excerpt with whitespace, commas and full-width digits normalised. Results go
to `verified`. For every `not_found`, open the page: re-quote, correct the
value, or replace the source. Without network access, open the pages with the
agent's web tool and set `verified` by hand with `"by": "agent"`. File
sources are not fetched. This is never part of `--dry-run`, which stays
offline and free.

A PDF's chart labels and numbers often come out of the text layer in pieces,
so an excerpt copied from a figure is `not_found` even when it is right.
Cite the publisher's data file for the figure instead (Japanese white papers
publish one CSV per figure) and quote its row.

## 8. What the checks enforce

`--dry-run` prints blocking findings (fail `--strict`) and advice (never
fails the build).

| Rule | Check | Level |
|---|---|---|
| Every sourced number has a verbatim excerpt that contains it, and a locator | excerpt / value / locator | blocking |
| Web sources are dated; T4 is refused | `accessed`, tier | blocking |
| T3, missing tier, a source 4+ years old | tier, `published` | advice |
| A calculation recomputes | `calc` vs `value` | blocking |
| An estimate states its assumptions and basis, and shows the basis | `assumptions`, `basis`, source note or slide text | blocking |
| An estimate on 3+ inputs has ranges | `range` on inputs | blocking |
| A chart says which numbers it plots | `evidence` | blocking |
| A slide with sourced numbers cites them | `source_note` | blocking |
| A "?" slide carries the sticker; a full deck has no "?" | `data_needed`, `storyline.mode` | blocking |
| A number in a title is a data point | `{{dp:ID}}` | blocking |
| A number elsewhere is a data point | `{{dp:ID}}` / `plainNumbers` | advice |
| A re-check could not find the excerpt | `verified` | advice + footnote |
| Governing thought; 3–5 sections; every content slide in one section, in order | `storyline` | blocking |
| Action title: present, ≤ `titleMaxEm`, no period, not a label | title | blocking |
| Count words match a list on the slide | title vs lists | blocking |
| A title number is shown or built on the slide | `{{dp:ID}}` in title | blocking |
| `so_what` ≤ 20% of content slides, never three in a row (presented decks) | figures | advice |
| Decision audit complete; gates on main-deck slides; findings triaged | `decisionAudit` | blocking |

## 9. QA a reader must do

No script can judge these. Go through them slide by slide before generation,
and again on the thumbnails:

- Cover the body: does the title alone give the slide's point?
- Take the numbers out of each title: is a judgment left (implication, not
  readout)?
- Does each region lead with its own takeaway, left to right, top to bottom?
- Does every element support the same title?
- Does the sidebar or bottom line say something the exhibit does not, and
  is it clearly about that exhibit?
- Read each bullet and number alone: is it clear what it measures and what it
  is compared with?
- Read only the titles in order: is there a gap in the logic?
- Are tree branches, framework items and levers mutually exclusive and
  collectively exhaustive?
- Read the governing thought, the sections and every title against the
  decision audit: does any claim more than the audit supports, or leave out
  a `body` finding?

When a reviewer's comment shows a rule was missing, record it in
`docs/feedback-log.md` and turn it into a check, a rule here, or an example.

## See also

- [Deck workflow contract](workflow-contract.md)
- [Deck spec schema](template-schema.md)
- [Validation gates](validation.md)
- [Slide patterns](slide-patterns.md) — `exec_summary`, `storyline`, `ghost`, `so_what`, `source_note`
- [Linking numbers to a spreadsheet](sheets-link.md) — for a planning model the deck follows

The working order, the grades and several rules here were adapted from the
open-source [hire-your-mck](https://github.com/brianlee0113/hire-your-mck)
skill (MIT) and re-implemented for Google Slides specs.
