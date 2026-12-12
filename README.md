# pitch-anything

## Purpose

Turn a YAML outline into a single-file HTML pitch deck: slide patterns, themes and presenter tools, readable on a phone.

## Run it

Install the dependencies, run every test, then start the server:

```bash
uv sync
pwsh -NoProfile -File .github/orchestrator/test.ps1
uv run python -m src.main
```

With the server running, open `http://localhost:8000` (the project page) and
`curl http://localhost:8000/healthz` (`ok`).

## How it works

| Path | Holds |
|---|---|
| `src/` | Application code: `src/main.py` (the server), `src/config.py` (typed settings from `.env`), `src/utils/` (generic `m_*.py` modules) |
| [`docs/EXTENDING.md`](docs/EXTENDING.md) | How to extend the decks — make a brand pack that gives a deck an organisation's look without it entering this repository |
| [`tests/README.md`](tests/README.md) | The map of what is tested where and how |
| [`docs/adr/`](docs/adr/ADR-000-template-architecture-decision.md) | This project's Architecture Decision Records — ADR-000 is the blank form; add ADR-001 onwards |
| [`CONTEXT.md`](CONTEXT.md) | Glossary, Module Map, architectural constraints — what the project *is* |
| [`AGENTS.md`](AGENTS.md) | Standing instructions and skill index for AI agents |
| [`.agents/skills/README.md`](.agents/skills/README.md) | What a skill is and how one is loaded |

Issues become merged pull requests through the agentic orchestrator. How to set it up, run
it and take a newer template is in [the orchestrator guide](.github/orchestrator/README.md).

## Status

Rebuilding the v0.9.1 prototype capability by capability through issues. The prototype is kept as
reference in [`docs/prototype/`](docs/prototype/README.md) until the last capability lands.
The order of the rebuild waves and the remaining backlog is in [`docs/ROADMAP.md`](docs/ROADMAP.md).
