# CONTEXT.md

This project's own map: its constraints, glossary, bounded contexts, Module Map and Issue-Type
Index. Project-owned. The template's map of itself, and the constraints every project inherits,
are in `TEMPLATE.md` under the same headings.

---

## Architectural Constraints

This project's own constraints. The inherited ones are in `TEMPLATE.md` § Architectural
Constraints.

## Glossary

| Term | Definition | Disambiguation |
|------|------------|----------------|
| Deck | A `deck.yaml` of slides, built into one HTML file | — |
| Pattern | A slide layout with a field contract | Not a style |
| Prototype | `docs/prototype/README.md`: behaviour to rebuild in `src/`, never imported | Evidence, not spec |

## Bounded Contexts

| Context | Owns | Does Not Own |
|---------|------|--------------|
| `src/` | Application logic, config, utilities | Developer tooling |
| `src/utils/` | Generic transferable modules (`m_*.py`) | Project-specific logic |
| `docs/adr/` | This project's own Architecture Decision Records (MADR); ADR-000 is the blank form; this project's ADRs start at ADR-001 | Live documentation |

## Module Map

Navigation index for agents — how to use it is the Context Protocol in `AGENTS.md`. A new top-level `src/<domain>/` adds a row here in the same PR.

| Module | Path | Bounded Context | Entry points |
|---|---|---|---|
| main | `src/main.py` | `src/` | `HelloHandler` (HTTPServer entry point) |
| config | `src/config.py` | `src/` | `Settings` (pydantic-settings) |
| utils | `src/utils/` | `src/utils/` | `m_*.py` modules — generic only |
| tests | `tests/` | (cross-cutting) | `tests/README.md` — the map of the tests a project has and how to run them; `tests/conftest.py` — shared pytest fixtures; `tests/app/` — the sample application in `src/` by what it does (pytest, counted by the `src/` coverage gate); the template's own test folders are mapped in `TEMPLATE.md` |
| ADRs (this project) | `docs/adr/` | `docs/adr/` | ADR-000 is the blank form; this project's ADRs start at ADR-001 |
| cli | `src/cli.py` | `src/` | `main` — the one command line, `uv run pitch build\|check\|owners\|schema`; the only module joining deck, styles and html |
| deck | `src/deck/` | `src/` | `{structure,contract,rules,layouts,loader,check,findings,journey,open_slides,schema}.py`; `build.py` keeps `python -m src.deck.build` as another name for `pitch build` |
| layouts | `src/layouts/` | `src/` | one folder per layout, `<name>/<name>.html` (contract header, markup, own CSS); `_<name>.html` = partial; loaded by `src/deck/layouts.py` (`load_layouts`) |
| library | `src/library/` | `src/` | `deck.yaml` — the starter deck, built as it is; the default slides a deck uses by name (#35) are added here |
| styles | `src/styles/` | `src/` | `styles.yaml`, `{contract,registry,packs,tokens,colour,contrast}.py` (`load_styles`, `load_packs`, `resolve_tokens`, `check_{contrast,scrim}`) |
| html | `src/html/` | `src/` | `render.py` (`render`, `load_assets`, `style_css`), `media.py` (`resolve_media`), `shell.html`, `deck.css`, `deck.js` — the one HTML file a deck builds into |
| files | `src/files.py` | `src/` | `Reader`, `Writer`, `Files`, `FileSystem` — the filesystem behind an interface |

## Issue-Type → Files Index

For each kind of work, read these files before opening anything else. If an unexpected file matters, add it to the Module Map *before* finishing the task.

| Working on... | Read first (nothing else unless surprised) |
|---|---|
| `src/utils/` change | `src/utils/m_*.py`, the tests of the behaviour in `tests/app/` |
| ADR addition (this project's application) | `docs/adr/ADR-000-template-architecture-decision.md` (the blank form) |
| new `src/<domain>/` | `CONTEXT.md` Module Map (extend first), `AGENTS.md` Rules, then proceed |
| dependency / config | `pyproject.toml`, `uv.lock`, `.devcontainer/`, `Dockerfile`, tests/repository/test_dockerfile.py |

## Out of Scope

Rejected and deferred concepts live in one ledger, [`.out-of-scope.md`](.out-of-scope.md) — search it
before proposing anything new.
