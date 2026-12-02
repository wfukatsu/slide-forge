*[日本語](codex-compatibility.ja.md)*

# Codex compatibility

Claude Code is slide-forge's primary host and distribution path. Codex uses
the same engine and shared skills through a thin compatibility layer.
The Python scripts, JSON schemas, templates, and validation commands are
host-independent. Only skill discovery, interactive questions, visual file
inspection, and optional work delegation differ between hosts.

## Installation in a repository clone

The repository exposes its skills through `.agents/skills/`:

```text
.agents/skills/forge/SKILL.md
.agents/skills/google-slides -> ../../skills/google-slides
...
```

Start Codex in the repository root. It should discover `AGENTS.md` and the
skills below `.agents/skills/`. The symlinks deliberately point at the shared
`skills/` directories so Claude and Codex cannot drift onto different copies.

The Claude marketplace manifest at `.claude-plugin/marketplace.json` and the
shared `commands/`/`skills/` define the primary distribution. Codex does not
need that manifest and invokes the thin `.agents/skills/forge` entry point.
Both paths follow `references/workflow-contract.md`.

### Supported entry points

| Host | Skill discovery | End-to-end invocation | Project instructions |
|---|---|---|---|
| Codex | `.agents/skills/` | `forge` skill | `AGENTS.md` |
| Claude Code plugin | `.claude-plugin/marketplace.json` | `/slide-forge:forge` | skill contents |
| Claude Code local clone | symlinks from `~/.claude/skills/` | `/forge` when installed as a command | skill contents |

## Runtime setup

Codex uses the same repository-local entry point as every other host:

```bash
.venv/bin/python scripts/list_templates.py
```

The real virtual environment may live anywhere; `.venv` may be a symlink.
References to `~/.claude/venvs/gslides` in legacy setup examples describe the
existing shared environment, not a Codex requirement.

OAuth resolution is host-independent:

1. `$GSLIDES_CONFIG_DIR` (one directory, or several joined with `:`)
2. `config/` in the repository root
3. the legacy Claude skill configuration path

Google API writes may require user approval or an OAuth browser flow depending
on the Codex sandbox. Offline `--dry-run` validation does not require network
access and must run first.

## Interactive questions

When a skill says `AskUserQuestion` or `ask_question`, use the interaction
mechanism available in the current Codex session. If no structured question
tool is available, print numbered options in chat and wait for the answer.
Outline approval remains a hard gate even though the UI differs.

## Visual QA

When a skill says to open an image with `Read`, use Codex's image-viewing
capability. Text-file reads are not a substitute. Inspect every requested page
at sufficient resolution, report defects by slide number, fix the source spec,
regenerate, and clean up the thumbnails.

## Parallel and sequential execution

`references/parallel-generation.md` describes a performance optimization, not
a correctness requirement. If Codex is allowed to delegate, it may use that
workflow. If delegation is unavailable or prohibited, create the same numbered
page fragments sequentially in the main agent, validate each fragment, then
assemble and validate the complete deck. QA page ranges can likewise be
inspected sequentially. This preserves output and validation behavior at the
cost of additional wall-clock time and main-context usage.

## Compatibility checklist

- Codex discovers the shared skills exposed under `.agents/skills/`.
- A selected generation skill is loaded completely; unrelated skills and
  references are not preloaded.
- `scripts/validate_agent_contracts.py` passes for the Claude Code, Codex, and
  Antigravity adapters, replacement safety, reference loading, and QA scope.
- `.venv/bin/python -m pip check` succeeds.
- `scripts/` compiles without syntax errors.
- A representative deck spec passes `build_deck.py --dry-run --strict`.
- `examples/estimate-sample.json` passes `build_sheet.py --dry-run`.
- Google OAuth and optional draw.io/Gemini prerequisites are checked only for
  workflows that use them.

Run the host-independent checks from the repository root:

```bash
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q scripts
.venv/bin/python scripts/validate_agent_contracts.py
.venv/bin/python scripts/build_deck.py \
  --template templates/corporate.json \
  --spec examples/charts-demo.json --dry-run --strict
.venv/bin/python scripts/build_sheet.py examples/estimate-sample.json --dry-run
```

These checks do not create a deck or spreadsheet. Live Google API verification
is intentionally separate because it may open an OAuth browser flow and write
files to Drive.

## See also

- [Deck workflow contract](workflow-contract.md)
- [Splitting Generation by Page (Parallel or Sequential)](parallel-generation.md)
