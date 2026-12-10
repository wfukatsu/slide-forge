---
description: Route and run the shared slide-forge deck workflow end to end.
argument-hint: "[theme / template URL / material path / customer name, etc.]"
---

*[日本語](forge.ja.md)*

# /forge — Deck Generation Pipeline

Claude Code is the primary host for this command. Starting from `$ARGUMENTS`,
run the shared workflow in `references/workflow-contract.md`. Work from
`${CLAUDE_PLUGIN_ROOT}` for the plugin or the repository root for a local clone.

## Choose one generation skill

Pick one based on the arguments and context. Only ask once via
`AskUserQuestion` if it's unclear.

| Type of request | Skill to use |
|---|---|
| Deck introducing Scalar's company / products / features | `scalar-product-slides` |
| Scalar solution proposal starting from a customer problem | `scalar-proposal-slides` |
| Building a reusable, single-slide-unit template | `slide-template-creator` |
| Current-state analysis / problem identification from material (SWOT, PEST, Five Forces, why-why, logic tree, gap analysis, etc.) | `current-state-analysis` |
| Value-based pricing: what to charge, a price increase or cut, price structure, discounts, a competitor's price cut — with the numbers as slides | `pricing-strategy` |
| Adding or changing an analysis-framework template itself | `analysis-template-creator` |
| Calendar slides from dated tasks/events (month calendar, day-by-day gantt, daily task list, weekly timetable, sprint calendar, year at a glance, deadline countdown, daily heatmap, shift roster) | `calendar-slides` |
| B2B deal stakeholder map / discovery organization | `b2b-account-maps` |
| Slides that collect information from the customer (hearing agenda, fill-in sheet, event poll) | `hearing-slides` |
| Explaining a nexus-architect project's reports / UI mocks | `nexus-report-slides` |
| A template/master URL exists, build with a registered template (default) | `google-slides-template` |
| Build from scratch with no corporate master | `google-slides` |
| Read-alone analysis deck or handout (no master) | `google-slides` with `templates/consulting-16x9.json` and `references/consulting-format.md` |
| Create, check or apply a brand's design system (colours, fonts, chart series) | `design-system` |

Load the selected skill completely, then follow it and the shared contract.
Do not load unselected generation skills. Ask only for missing branch
decisions, including QA (default: run), relevant delivery formats, and density
(`print` for proposals/handouts, `presentation` for talks), and the reading
level when the audience may be new to the subject (`"readingLevel": "eli5"`
for an ELI5 / plain-language deck — `references/eli5.md`). Read
`config/settings.json` first (`scripts/settings.py --show`) — it may already
settle image generation and the deliverable destination; route a request to
change them to the `settings` skill.

The outline approval gate is mandatory. After approval, continue through
validation, generation, selected QA, optional deliverables, cleanup, and report
without another routine confirmation.
