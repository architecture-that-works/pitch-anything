# CONTEXT.md

This project's own map: its constraints, glossary, bounded contexts, Module Map and Issue-Type
Index. Project-owned. The template's map of itself, and the constraints every project inherits,
are in `TEMPLATE.md` under the same headings.

---

## Architectural Constraints

This project's own constraints. The inherited ones are in `TEMPLATE.md` § Architectural
Constraints.

## Glossary

One name per concept; folder, file and identifier names follow it (ADR-013).

| Term | Definition | Disambiguation |
|------|------------|----------------|
| Deck | A `deck.yaml` of slides, built into one HTML file | — |
| Layout | The arrangement a slide names: one folder in `src/layouts/` with its field contract, markup and CSS | Written `pattern:` in a deck and "pattern" in messages; not a style |
| Contract | What a layout declares about its fields, in the header of its template | The token contract is the styles' own (`src/styles/contract.py`) |
| Example | A layout's filled-in slide and the changes that must fail the build (`example.yaml`) | All examples in one deck are the catalog; no file holds it |
| Style | A named look, light or dark: a value for every token | Called "theme" in the prototype |
| Family | A light and a dark style that belong together; `S` moves between families, `M` between light and dark | — |
| Token | A value a style sets, such as `--accent` | — |
| Brand pack | A client's families from a folder outside the repository | The only use of "brand" |
| Mark | A brand pack's logo in a named slot | Not a working mark |
| Open slide | A slide that is not final: a draft, a review or a `brief` | The page draws a working mark on it |
| Check | The strict test of a deck against its structure; it reports findings | Not the checks in `.github/checks/` |
| Journey | The stations of a talk; the tracker shows the current one | Not a test journey (`tests/journeys/`) |
| Engine | The page's own stylesheet and script (`src/html/`) | Not an orchestrator engine |
| Library | Decks and default slides to start a talk from (`src/library/`) | — |
| Prototype | `docs/prototype/README.md`: behaviour to rebuild in `src/`, never imported | Evidence, not spec |

## Bounded Contexts

| Context | Owns | Does Not Own |
|---------|------|--------------|
| `src/` | Application logic, config, utilities | Developer tooling |
| `src/deck/` | What a deck is: its structure, the layout contract, the strict check | The page, the styles' values |
| `src/layouts/` | Every layout: template, example, own test | The contract grammar, the engine |
| `src/styles/` | Every style and its checks; brand packs | Decks, layouts, the page |
| `src/html/` | The one HTML file: page skeleton, engine, rendering, media | What a deck may hold |
| `src/library/` | Decks and default slides to start from | Test fixtures |
| `src/utils/` | Generic transferable modules (`m_*.py`) | Project-specific logic |
| `docs/adr/` | This project's own Architecture Decision Records (MADR); ADR-000 is the blank form; this project's ADRs start at ADR-001 | Live documentation |

Imports go one way: `src/cli.py` joins the others; `src/html/` reads `src/deck/` and
`src/styles/`; `src/deck/` reads `src/styles/`.

## Module Map

Navigation index for agents — how to use it is the Context Protocol in `AGENTS.md`. A new top-level `src/<domain>/` adds a row here in the same PR. A row names the folder, its entry points and the rule for adding one more, not every file.

| Module | Path | Bounded Context | Entry points |
|---|---|---|---|
| cli | `src/cli.py` | `src/` | `main` — the one command line, `uv run pitch build\|check\|owners\|schema` (`[project.scripts]`); the only module joining deck, styles and html. A new verb is a subparser here |
| deck | `src/deck/` | `src/deck/` | `structure.py` (the one definition: `DeckMeta`, `SlideBase`, `TYPES`), `contract.py` and `rules.py` (what a layout may declare), `layouts.py` (`load_layouts`), `loader.py` (`read_deck`, `to_deck`), `check.py` (`check_deck`), `findings.py` (every message), `journey.py`, `open_slides.py`, `schema.py`; `build.py` keeps `python -m src.deck.build` as another name for `pitch build` |
| layouts | `src/layouts/` | `src/layouts/` | One folder per layout, found by `load_layouts`, never listed: `<name>/<name>.html` (contract header, markup, own CSS), `<name>/example.yaml` (example slide, `breaks` rows), optionally `<name>/test_<name>.py`; `_<name>.html` beside the folders is a partial. A new layout is a new folder |
| styles | `src/styles/` | `src/styles/` | `styles.yaml` (every built-in family and style; a new one is added there), `contract.py` (`TOKENS`, `CONTRAST_PAIRS`), `registry.py` (`load_styles`), `tokens.py` (`resolve_tokens`), `contrast.py` (`check_contrast`), `colour.py`, `packs.py` (`load_packs`: brand packs and their marks) |
| html | `src/html/` | `src/html/` | `render.py` (`render`, `load_assets`, `style_css`), `media.py` (`resolve_media`), `shell.html` (page skeleton), `deck.css` and `deck.js` (the engine). Another output format is a folder beside this one, `src/<format>/` |
| library | `src/library/` | `src/library/` | `deck.yaml` — the starter deck, built as it is; decks and the default slides a deck uses by name (#35) are added here |
| files | `src/files.py` | `src/` | `Reader`, `Writer`, `Files`, `FileSystem` — the filesystem behind an interface |
| config | `src/config.py` | `src/` | `Settings` (pydantic-settings) |
| main | `src/main.py` | `src/` | `HelloHandler` (HTTPServer entry point) — the template's sample server |
| utils | `src/utils/` | `src/utils/` | `m_*.py` modules — generic only |
| tests | `tests/` | (cross-cutting) | `tests/README.md` — the map of the tests a project has and how to run them; `tests/conftest.py` — shared pytest fixtures; `tests/app/` — the application in `src/` by what it does, one file per behaviour (pytest, counted by the `src/` coverage gate); a layout's own test sits in its folder; the template's own test folders are mapped in `TEMPLATE.md` |
| guide | `docs/guide.md` | `docs/` | The one user guide: write a deck, switch styles, load a brand pack, add a layout, add a style |
| ADRs (this project) | `docs/adr/` | `docs/adr/` | ADR-000 is the blank form; this project's ADRs start at ADR-001; ADR-013 records this structure |

## Issue-Type → Files Index

For each kind of work, read these files before opening anything else. If an unexpected file matters, add it to the Module Map *before* finishing the task.

| Working on... | Read first (nothing else unless surprised) |
|---|---|
| new layout | `docs/guide.md` § Add a layout, `src/layouts/statement/statement.html` and `src/layouts/statement/example.yaml` (a small one to copy), `tests/app/test_layouts.py` (reads every folder; not edited) |
| layout contract grammar (a new field kind or rule) | `src/deck/contract.py`, `src/deck/rules.py`, `src/deck/structure.py`, `tests/app/test_contract.py` |
| new style family | `docs/guide.md` § Add a style, `src/styles/styles.yaml`, `src/styles/contract.py`, `tests/app/test_styles.py` |
| brand pack | `src/styles/packs.py`, `docs/guide.md` § Load a brand pack, `tests/app/test_brand_packs.py`, `tests/app/brand_pack.py` |
| default-slide library (#35) | `src/library/deck.yaml`, `src/deck/loader.py`, `src/deck/structure.py`, `src/cli.py`, `tests/app/test_library.py` |
| build or CLI change | `src/cli.py`, `src/html/render.py`, `tests/app/test_build.py`, `pyproject.toml` (`[project.scripts]`) |
| strict check or a new finding | `src/deck/check.py`, `src/deck/findings.py`, `src/deck/structure.py`, `tests/app/test_check.py` |
| the page: keys, style switch, motion, tracker | `src/html/deck.js`, `src/html/deck.css`, `src/html/shell.html`, `tests/app/test_motion.py` |
| another output format (#17) | `docs/adr/ADR-003-output-formats.md`, `src/html/render.py` (the shape to follow), `src/cli.py`, `src/styles/packs.py` (`pptx_template`) |
| `src/utils/` change | `src/utils/m_*.py`, the tests of the behaviour in `tests/app/` |
| ADR addition (this project's application) | `docs/adr/ADR-000-template-architecture-decision.md` (the blank form) |
| new `src/<domain>/` | `CONTEXT.md` Module Map (extend first), `AGENTS.md` Rules, then proceed |
| dependency / config | `pyproject.toml`, `uv.lock`, `.devcontainer/`, `Dockerfile`, tests/repository/test_dockerfile.py |

## Out of Scope

Rejected and deferred concepts live in one ledger, [`.out-of-scope.md`](.out-of-scope.md) — search it
before proposing anything new.
