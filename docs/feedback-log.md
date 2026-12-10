*[日本語](feedback-log.ja.md)*

# Feedback log

Every review comment that showed a rule was missing goes here, with where it
went: a rule in a reference, a check in a script, a test, an example. The
point is to see whether the same comment comes back in a later round. If it
does, the first fix was in the wrong place (usually prose where a check was
needed).

## How to add a round

1. One table per round: date, the deck or the change it came from (no
   customer names; this repository is public).
2. One row per comment. Keep the comment in the reviewer's words, shortened.
3. Fill every column that applies, and write `—` where nothing changed. A
   row with only "Rule" filled is a rule nobody checks; say why it cannot be
   checked (`judgment`) so the QA list in `references/evidence.md` §9 picks
   it up.
4. "Verified by" names the test or the dry-run that now fails without the
   fix.

| Column | What goes in it |
|---|---|
| Comment | What the reviewer said, and the page |
| Rule | The rule it became, and the reference that holds it |
| Check | The script and finding that enforces it, with its level (blocking / advice), or `judgment` |
| Example | The example spec that shows it done right |
| Verified by | The test that fails without it |

## Round 0 · 2026-12-10 · Rules adopted from hire-your-mck

Not review comments on a slide-forge deck: the rules of the open-source
[hire-your-mck](https://github.com/brianlee0113/hire-your-mck) skill (MIT)
that slide-forge lacked, re-implemented for Google Slides specs.

| # | Comment | Rule | Check | Example | Verified by |
|---|---|---|---|---|---|
| H1 | A number on a slide cannot be traced to where it came from | Every number is a data point with a verbatim excerpt and locator (`evidence.md` §3) | `evidence.py`: excerpt / value-in-excerpt / locator (blocking); title number without `{{dp:ID}}` (blocking); other bare numbers (advice) | `evidence-demo.json` | `test_evidence.AuditTest` |
| H2 | A reviewer cannot check sources without opening the deck | One workbook: a sheet per page, live formulas, sources (`evidence.md` §6) | `build_sources.py` | `evidence-demo.json` | `test_evidence.WorkbookTest` |
| H3 | A calculated number does not recompute | `calc` over data points, checked against the shown rounding | `evidence.py` calc (blocking) | `share_online`, `payback` | `test_a_calc_that_does_not_recompute_fails` |
| H4 | An estimate is shown without its basis, or with no idea what moves it | Estimates state assumptions and basis, show the basis; 3+ inputs carry ranges; Sensitivity sheet | `evidence.py` (blocking); `build_sources.py` Sensitivity | `revenue`, `payback` | `test_an_estimate_on_three_inputs_needs_ranges` |
| H5 | A number from a blog or vendor claim | Source tiers; T4 refused, T3 advised; stale editions need a reason | `evidence.py` tier / accessed / published | — | `test_sources_are_tiered_and_dated` |
| H6 | The quote no longer appears on the page | Re-open web sources before delivery | `verify_sources.py`; not found → advice + footnote + grade C | — | `test_evidence.VerifyTest` |
| H7 | A guessed number dressed as fact | Unknown → "?" with a sticker; ask as multiple choice; a full deck leaves none | `evidence.py` placeholder / `data_needed` / mode (blocking) | — | `test_placeholders_need_a_sticker_and_block_a_full_deck` |
| H8 | Titles alone do not tell the argument | Governing thought, 3–5 sections, every content slide under one, in order (`evidence.md` §4) | `storyline_audit.py` (blocking) | `evidence-demo.json` | `test_evidence.StorylineTest` |
| H9 | The title is a label or a readout of the chart | Action title: judgment, ≤ 40 em, no period; implication not readout | `storyline_audit.py` length / period / label endings (blocking); readout = `judgment` | — | `test_titles_are_judgments` |
| H10 | "Three levers" over a slide with four | Count words match a list on the slide | `storyline_audit.py` (blocking) | `s-gates` | `test_a_count_word_matches_a_list` |
| H11 | The title's number is nowhere on the slide | A title number is shown or built on the slide | `storyline_audit.py` (blocking) | `s-demand` | `test_a_title_number_is_shown_or_built_on_the_slide` |
| H12 | Every slide ends with the same "so what" box | `so_what` ≤ 20% of content slides, never three in a row | `storyline_audit.py` (advice) | — | `test_so_what_is_rationed` |
| H13 | The recommendation was never attacked | Decision audit: constraints, strongest alternative, failure threshold, base/stress, 2–5 gates on main slides, triaged findings (`evidence.md` §5) | `storyline_audit.py` (blocking) | `evidence-demo.json` | `test_evidence.DecisionAuditTest` |
| H14 | The story is changed after the data work is done | Storyline approved before data work; ghost deck as the first draft | workflow order — `judgment` | — | `evidence-deck-receipts-and-audit` contract eval |

## Round 1 · 2026-12-10 · Rebuilding the reference example on public data

Found while rebuilding hire-your-mck's hero example the same way (research,
13 pages, real Japanese public data, a fictional company), by thumbnail QA
and by review of the draft.

| # | Comment | Rule | Check | Example | Verified by |
|---|---|---|---|---|---|
| R1 | A side list drew a bullet on every wrapped line | Phrase wrapping never inserts breaks into a native list | `pages.bullet_list` (`phrase_wrap=False`) | `s-shortage` | `test_bullet_list.test_a_long_japanese_item_is_not_split_into_two_items` |
| R2 | "出典: —" under a page of proposed values | A note with only bases prints no empty source line | `evidence.substitute`, `pages.source_note` | `s-gates` | `test_evidence.BuildDeckTest.test_a_page_of_proposals_only_gets_notes_without_a_source_line` |
| R3 | A competitor table stated facts whose releases were declared but not cited | Non-numeric statements are `claims` with an excerpt, cited from the note | `evidence.py`: unknown cite (blocking); declared-but-uncited source and uncited claim (advice); `verify_sources.py` re-checks claims | `s-competitors` | `test_evidence.ClaimTest` |
| R4 | A well-sourced page failed the word limit because of its citations | The source note is not counted as prose | `visual_density.page_width` | `s-competitors` | `test_evidence.DensityTest` |
| R5 | Every PDF source was "unreadable", and figure numbers were "not found" | `pdftotext` fallback; cite a figure's data file (CSV), not the PDF's text layer | `verify_sources.py` | `wp26csv` | `test_evidence.VerifyTest` |
