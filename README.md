# pitch-anything

## Purpose

Turn a YAML outline into a single-file HTML pitch deck: slide layouts, styles and presenter tools, readable on a phone.

## Run it

Install the dependencies and build the default deck, which shows every default slide of the
library once:

```bash
uv sync
uv run pitch build src/library/deck.yaml -o build/default.html
```

Open the file in a browser. The arrow keys move through the slides, `M` switches between
light and dark, and `S` moves to the next style family.

The other commands, each run as `uv run pitch <command>`:

- `pitch check <deck.yaml> [--brand-pack PATH]... [--packs-only]` refuses exactly what `pitch build` (without `--final`) refuses, with the same pack options, and writes nothing; it prints one line per finding.
- `pitch owners <deck.yaml>` lists the slides that are not final yet, per owner.
- `pitch schema -o deck.schema.json` writes the JSON Schema of a deck, for an editor that checks YAML.
- `pitch library` lists the default slides a deck can name with `use: <kind>/<variant>`: kind, variant, layout and title.

To write your own deck, see a layout, or add a layout or a style, read
[the guide](docs/guide.md).

Run every test:

```bash
pwsh -NoProfile -File .github/orchestrator/test.ps1
```

## Where things are

Two things live in this repository. **The application** is pitch-anything itself. **The
workflow** turns issues into merged pull requests; it comes from the agentic-sdlc template and
is not edited here.

### The application

| You are looking for | It lives in |
|---|---|
| The command line: `pitch build`, `check`, `owners`, `schema` | `src/cli.py`. `python -m src.deck.build` is an older name for `pitch build` and still works |
| What a deck may hold: its `meta`, the fields every slide shares | `src/deck/structure.py`. `pitch schema` writes it as JSON Schema |
| The strict check of a deck, and every message it prints | `src/deck/check.py`, `src/deck/findings.py` |
| A layout: its fields, markup and CSS in one template, its example deck, its tests | its own folder, `src/layouts/<name>/` |
| What a layout looks like | build its example: `uv run pitch build src/layouts/cards/example.yaml -o build/cards.html` |
| A colour, a font, a style family (the dark-mode accent is `--accent` of the family's dark style) | `src/styles/styles.yaml` |
| Which tokens a style must set, and which colour pairs must contrast | `src/styles/contract.py`; the contrast check itself is `src/styles/contrast.py` |
| Brand packs: a client's look from a folder outside this repository | `src/styles/packs.py`; which packs a build loads is `--brand-pack` or `brand_packs` in `pitch.local.yaml` |
| The HTML page: its skeleton, stylesheet and script (keys, style switch, motion, tracker) | `src/html/shell.html`, `src/html/deck.css`, `src/html/deck.js` |
| Turning a checked deck into that page; inlining posters and clips | `src/html/render.py`, `src/html/media.py` |
| The default slides a deck uses by name (`<kind>/<variant>.yaml`) and the default deck that shows each once | `src/library/`; the code that loads and resolves them is `src/deck/library.py`, `src/deck/uses.py` |
| Your own decks | anywhere, inside or outside the repository. A build writes `build/deck.html` beside the deck unless `-o` names a file; git ignores every `build/` folder |
| Settings: the shipped `pitch.yaml`, your own `pitch.local.yaml` (git-ignored) over it, and environment variables and secrets in `.env` | `src/config.py` |
| The tests, by what the application does, and the decks they use | `tests/app/`, `tests/app/fixtures/`; a layout's own test sits in its folder |
| How to write a deck, switch styles, load a brand pack, add a layout or a style | [`docs/guide.md`](docs/guide.md) |
| What makes a slide and a story work, and how to review a deck | [`docs/design-principles.md`](docs/design-principles.md), [`docs/storytelling.md`](docs/storytelling.md), [`docs/review.md`](docs/review.md) |
| Why it is built this way | the decision records in `docs/adr/`; this structure is [ADR-013](docs/adr/ADR-013-structure-grows-by-adding-folders.md) |
| What is built next | [`docs/ROADMAP.md`](docs/ROADMAP.md) |

Adding a layout adds one folder. Adding a style adds lines to one file. Neither changes a
shared file.

### The workflow (from the agentic-sdlc template)

| You are looking for | It lives in |
|---|---|
| The map of the application for agents: glossary, Module Map, which files to read for which work | [`CONTEXT.md`](CONTEXT.md) (this project's own) |
| Standing instructions for AI agents | [`AGENTS.md`](AGENTS.md) |
| The template's map of itself | [`TEMPLATE.md`](TEMPLATE.md) |
| The stages an issue passes through, as skills | [`.agents/skills/`](.agents/skills/README.md) |
| The orchestrator, its checks and the CI workflows | [`.github/orchestrator/`](.github/orchestrator/README.md), `.github/checks/`, `.github/workflows/` |
| The workflow's own tests | `tests/journeys/`, `tests/decisions/`, `tests/fakes/`, `tests/evals/`, `tests/repository/` |
| The sample server the template ships and its tests still need (`uv run python -m src.main`) | `src/main.py`, `src/utils/`, `Dockerfile` |
| What is tested where, and how to run it | [`tests/README.md`](tests/README.md) |

How to set the orchestrator up, run it and take a newer template is in
[the orchestrator guide](.github/orchestrator/README.md).

## Status

The application rebuilds the v0.9.1 prototype capability by capability through issues. What has
shipped, what comes next and what is left for later is in [`docs/ROADMAP.md`](docs/ROADMAP.md).
The prototype itself is no longer in the tree: its last complete copy is in this repository's
history at commit `19eeed2`.
