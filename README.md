# pitch-anything

## Purpose

Turn a YAML outline into a single-file HTML pitch deck: slide layouts, styles and presenter tools, readable on a phone.

## Run it

Install the dependencies and build the starter deck:

```bash
uv sync
uv run pitch build src/library/deck.yaml -o build/starter.html
```

Open the file in a browser. The arrow keys move through the slides, `M` switches between
light and dark, and `S` moves to the next style family.

To write your own deck, check it and add a layout or a style, read
[the guide](docs/guide.md). The other commands are `pitch check`, `pitch owners` and
`pitch schema`; `uv run pitch --help` lists them.

Run every test:

```bash
pwsh -NoProfile -File .github/orchestrator/test.ps1
```

## Where things are

Two things live in this repository. **The application** is pitch-anything itself. **The
workflow engine** turns issues into merged pull requests; it comes from the agentic-sdlc
template and is not edited here.

### The application

| You are looking for | It lives in |
|---|---|
| The command line: `pitch build`, `check`, `owners`, `schema` | `src/cli.py` |
| What a deck may hold: its `meta`, the fields every slide shares | `src/deck/structure.py` |
| The strict check of a deck, and every message it prints | `src/deck/check.py`, `src/deck/findings.py` |
| A layout: its fields, markup, CSS, example slide and tests | its own folder, `src/layouts/<name>/` |
| A colour, a font, a style family (the dark-mode accent is `--accent` of the dark style) | `src/styles/styles.yaml` |
| Which tokens a style must set, and the contrast it must reach | `src/styles/contract.py` |
| Brand packs: a client's look from a folder outside this repository | `src/styles/packs.py` |
| The HTML page: its skeleton, and the engine's CSS and script (keys, style switch, motion, tracker) | `src/html/` |
| The starter deck, and later the default slides a deck can use by name | `src/library/` |
| Settings read from `.env` | `src/config.py` |
| The tests, by what the application does | `tests/app/`; a layout's own test sits in its folder |
| How to write a deck, switch styles, load a brand pack, add a layout or a style | [`docs/guide.md`](docs/guide.md) |
| Why it is built this way | [`docs/adr/`](docs/adr/ADR-013-structure-grows-by-adding-folders.md) |
| What is built next | [`docs/ROADMAP.md`](docs/ROADMAP.md) |
| The v0.9.1 prototype, kept as reference and never imported | [`docs/prototype/`](docs/prototype/README.md) |
| The sample server the template ships (`uv run python -m src.main`) | `src/main.py`, `src/utils/` |

Adding a layout adds one folder. Adding a style adds lines to one file. Neither changes a
shared file.

### The workflow engine

| You are looking for | It lives in |
|---|---|
| The map of the application for agents: glossary, Module Map, which files to read for which work | [`CONTEXT.md`](CONTEXT.md) (this project's own) |
| Standing instructions for AI agents | [`AGENTS.md`](AGENTS.md) |
| The template's map of itself | [`TEMPLATE.md`](TEMPLATE.md) |
| The stages an issue passes through, as skills | [`.agents/skills/`](.agents/skills/README.md) |
| The orchestrator, its checks and the CI workflows | [`.github/orchestrator/`](.github/orchestrator/README.md), `.github/checks/`, `.github/workflows/` |
| The engine's own tests | `tests/journeys/`, `tests/decisions/`, `tests/fakes/`, `tests/evals/`, `tests/repository/` |
| What is tested where, and how to run it | [`tests/README.md`](tests/README.md) |

How to set the orchestrator up, run it and take a newer template is in
[the orchestrator guide](.github/orchestrator/README.md).

## Status

Rebuilding the v0.9.1 prototype capability by capability through issues. The prototype is kept as
reference in [`docs/prototype/`](docs/prototype/README.md) until the last capability lands.
The order of the rebuild waves and the remaining backlog is in [`docs/ROADMAP.md`](docs/ROADMAP.md).
