# Prototype v0.9.1 — reference only

This folder is the pitch-anything prototype as it stood before the repository adopted the
agentic flow. It is **evidence of behaviour, not the specification and not code to reuse**.
Each capability is rebuilt under `src/` through an issue, and this folder is deleted by the
issue that rebuilds the last one.

## Rules for agents

1. Read only the prototype files your issue names. Never search this folder to orient yourself.
2. Keep the behaviour the issue asks for; question the structure. Where the prototype looks
   wrong, fragile or overgrown, raise it as an open question in refine instead of porting it.
3. Never import from, copy wholesale or edit files here. Write new code in `src/` that passes
   every gate.
4. Decisions behind the prototype are ADR-001 to ADR-010 in `docs/adr/`.

## What it is known to lack

- Three modules exceed the 300-line limit: `scripts/_lib.py`, `scripts/studio.py`, `scripts/check.py`.
- 629 ruff findings under the template's rules, no type checking, and checks that run as
  scripts (`scripts/verify.py`) rather than pytest tests.
- Dependencies in `requirements.txt` instead of uv.

That is why this folder is excluded from ruff and pyright in `pyproject.toml`.

## Map

| Prototype folder | What it holds | Proposed home |
|---|---|---|
| `scripts/build.py`, `scripts/_lib.py` | Loading a deck and rendering it to one HTML file | `src/cli.py`, `src/deck/`, `src/html/` |
| `engine/` | Shell and slide templates, `deck.js` navigation, `deck.css` | `src/html/` |
| `patterns/` | 33 layouts, each with a field contract in its header | `src/layouts/` |
| `design/` | Central definitions: slide fields, purposes, styles, the design contract and adapters | `src/deck/`, `src/styles/` |
| `themes/` | The CSS of each style | `src/styles/` |
| `scripts/schema.py`, `scripts/check.py`, `scripts/contrast.py` | Strict structure checks, word budgets, contrast | `src/deck/`, `src/styles/` |
| `library/`, `scripts/library.py`, `scripts/new_deck.py` | Reusable concepts, snippets and storylines | `src/library/` |
| `studio/`, `scripts/studio.py`, `scripts/_events.py` | Deck Studio, the live editor | `src/studio/` |
| `scripts/export.py`, `scripts/_browser.py` | PDF, PNG and PowerPoint export | `src/deck/` |
| `scripts/likec4.py`, `integrations/likec4/` | The LikeC4 bridge for c4 slides | `src/integrations/` |
| `examples/`, `tests/` | The catalog and talk decks, end-to-end tests, LikeC4 fixtures | `tests/app/` |
| `references/`, `docs/`, `SKILL.md`, `agents/` | Writing and design guidance, the plan, the old authoring skill | `docs/` |

`README-v0.9.1.md` is the prototype's own README. Links in it to `research/report.md` and
`references/sources.md` are dead on purpose: both stay outside this public repository (ADR-009).
