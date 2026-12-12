# Lean plan: a structure that grows by adding folders

Working document of the branch `lean/structure`. It goes into the pull request description and is
deleted from the branch in the last commit.

## 1. What this change is

A structural change only. No deck builds differently: every deck that builds today builds to
byte-identical HTML afterwards, and `python -m src.deck.build` keeps working on decks that use
`pattern:`.

The intent that leads (from the task):

1. Write a talk as `deck.yaml`: slides that name a layout, or use a default slide from the library.
2. Build it into one self-contained HTML file with every built-in style inside.
3. Optionally a brand pack from outside the repo, and later an export to PowerPoint.

Success means the owner can say where every app concept lives without searching, and adding a
layout, a style or a default slide touches one obvious place and no shared file.

## 2. How the repo is assessed

Read-only, measured before believed:

- `git ls-files` for the counts; `wc -l` per project-owned file.
- Every file under `src/` read in full; an import graph from `grep` (who uses what).
- `git show --stat` of the last 12 feature commits, to see which files every feature edits.
- A word count of the domain words over `src/`, `tests/app/` and the docs (the vocabulary table).
- The template-owned copy of agentic-sdlc in this repo (`TEMPLATE.md`, `.github/orchestrator/`,
  `.github/checks/`, `tests/journeys/`, `tests/decisions/`, `tests/fakes/`) for the conventions.
- The template-owned tests that read project files, before touching those files.
- `gh pr list` and `gh issue list` for work in flight.

### What the measurements say

| Starting observation (task) | Measured 2026-12-12 | Verdict |
|---|---|---|
| 402 tracked files | 402 | confirmed |
| 157 under `docs/prototype/` | 157 | confirmed |
| about 150 template-owned | 131 (the paths in `$TemplateOwnedPaths` of `.github/orchestrator/update.ps1`) | a little lower |
| 49 files in `src/`, about 3,000 Python lines | 49 files: 3,026 Python lines in 29 files (26 modules, 3 empty `__init__.py`) and 996 lines in 20 templates, CSS, JS and YAML files | confirmed |
| 27 files in `tests/app/` | 27 (13 test files, 1 helper, 13 fixtures) | confirmed |
| `src/main.py` is a hello server the Dockerfile runs | yes, and two template-owned tests need it: `tests/repository/test_dockerfile.py` pins `CMD ["python", "-m", "src.main"]`, and `tests/journeys/Commands.Tests.ps1` imports `HelloHandler` from the project copy | **it cannot be deleted here** |
| `src/utils/m_log.py` is imported by neither deck nor brand | true; it is imported by `src/main.py`, `tests/app/test_log.py` and `tests/conftest.py` | stays with the sample server |
| `src/deck/` has 15 modules, two entry points, two `marks.py` | 15 modules; `build.py` and `commands.py`; `deck/marks.py` (working marks) and `brand/marks.py` (logos). Also two `contract.py` (layout contract, token contract) | confirmed, plus one more name clash |
| `src/brand/` has 8 modules | 8 | confirmed |
| 16 templates in `src/deck/patterns/` | 15 layouts and 1 partial (`_heading.html`) | confirmed |
| A new layout also edits `catalog.yaml`, both deck test files, `deck.css` and often `render.py` | The four layout commits (#23, #24, #25, #26) each edited `CONTEXT.md`, `tests/app/fixtures/catalog.yaml`, `tests/app/test_deck_build.py` and `tests/app/test_deck_layouts.py`. `deck.css`, `shell.html` and `render.py` were edited only when the layout brought page furniture (tracker, working marks, demo player) | the four shared files are the real hot spot; the engine files are not edited by a plain layout |
| The code says "pattern", the owner says "layout" | `src/`: "pattern" 83 times, "layout" 81 times. Identifiers say pattern, docstrings say layout | confirmed: two names for one concept |
| "theme" | 0 times in `src/`; 8 in docs, all prototype references | "style" is already the one name; "theme" is the prototype's word |

Why each layout PR touched the four shared files:

- `tests/app/fixtures/catalog.yaml`: one slide per layout, written by hand.
- `tests/app/test_deck_layouts.py`: `len(KNOWN) == 15`, the layout's failure rows, `HIDDEN_KEYS`.
- `tests/app/test_deck_build.py`: the literal list `known patterns: agenda, brief, cards, …`.
- `CONTEXT.md`: the `deck` row lists every module by name.

The layout template itself is already self-contained (ADR-002): its contract header, its markup
and its CSS are one file, and the build assembles the stylesheet from the layouts a deck uses.

Work in flight: no open pull request. Open issues: #35 and #33 (`human:decision`, waiting on
purpose), #17 and #27 (`human:decision`), #11 (`agent:shipped`, stale). No file is in flight.

## 3. Table 1 — Inventory

Project-owned files only. Verdicts: **keep**, **move** (to Y), **merge** (into X), **delete**,
**later** (left for a later change, with the reason).

### `src/`

| Path | Lines | Purpose | Used by | Verdict |
|---|---:|---|---|---|
| `src/main.py` | 85 | Template's sample HTTP server (name and version page, `/healthz`) | Dockerfile `CMD`, `tests/app/test_main.py`, template tests | keep: two template-owned tests need it (decision for the owner) |
| `src/config.py` | 24 | Settings from `.env`: sample-server port and log settings, `brand_packs` | build, `main.py`, `m_log.py` | keep |
| `src/utils/__init__.py` | 0 | package marker | — | keep with `m_log.py` |
| `src/utils/m_log.py` | 297 | Template's logging module | `src/main.py`, `test_log.py`, `tests/conftest.py` | keep: the sample server uses it |
| `src/deck/__init__.py` | 0 | package marker | — | keep |
| `src/deck/build.py` | 114 | `python -m src.deck.build`: the build command | 8 test files, the conference build | merge into `src/cli.py`; the file stays as a 10-line alias |
| `src/deck/commands.py` | 80 | `python -m src.deck.commands check\|owners\|schema` | 3 test files | merge into `src/cli.py`; delete |
| `src/deck/structure.py` | 270 | The one definition of a deck: field types, meta, common slide fields, journey, typed deck | 12 modules | keep |
| `src/deck/contract.py` | 280 | A layout's contract header → the model its slides are checked against; loads the layout files | build, commands, render, 5 test files | keep the contract; move the loading (75 lines) to `src/deck/layouts.py` so the grammar has room to grow under the 300-line limit |
| `src/deck/rules.py` | 277 | The cross-field rules a contract may declare | contract, validate | keep |
| `src/deck/validate.py` | 178 | The strict deck check | build, commands, 1 test file | move to `src/deck/check.py` ("check" is the word everywhere else: 31 against 2) |
| `src/deck/words.py` | 40 | Visible-word count for the word budget | validate, 2 test files | merge into `check.py` (one caller, under 60 lines) |
| `src/deck/findings.py` | 62 | `Finding` and the one table of messages | validate, journey | keep (two callers) |
| `src/deck/journey.py` | 59 | Deck-wide check of station names | validate | keep: merging it and `findings.py` into the check gives 339 lines |
| `src/deck/schema.py` | 53 | The deck's JSON Schema | commands, 2 test files | keep: it is the answer to "where does the deck schema come from", and #35 extends it |
| `src/deck/loader.py` | 63 | Read `deck.yaml` safely, typed deck, starting style | build, commands, 4 test files | keep |
| `src/deck/files.py` | 56 | The filesystem behind an interface | 6 modules, 11 test files | move to `src/files.py`: the HTML output and the CLI use it too |
| `src/deck/marks.py` | 73 | The definition of an open slide; the owner list | build, commands, render | move to `src/deck/open_slides.py`: "marks" also means a brand pack's logos |
| `src/deck/media.py` | 93 | Posters and clips inlined or linked for one HTML file | build, render, 1 test file | move to `src/html/media.py`: it is HTML-specific |
| `src/deck/render.py` | 93 | Renders the deck into one HTML document | build | move to `src/html/render.py` |
| `src/deck/engine/shell.html` | 34 | The page skeleton, tracker, working marks | render | move to `src/html/` |
| `src/deck/engine/deck.css` | 164 | The page's own stylesheet and the motion timings | render, 4 test files | move to `src/html/` |
| `src/deck/engine/deck.js` | 184 | The page script: keys, steps, style switch, demo player | render | move to `src/html/` |
| `src/deck/patterns/_heading.html` | 10 | Partial: kicker, title and body above a layout | 9 layouts | move to `src/layouts/_heading.html` |
| `src/deck/patterns/<name>.html` × 15 | 15–142 (539 in all) | One layout each: contract, markup, CSS | contract loader | move to `src/layouts/<name>/<name>.html`, unchanged |
| `src/brand/__init__.py` | 0 | package marker | — | move with the folder |
| `src/brand/styles.yaml` | 65 | The built-in styles: two families, four styles | registry | move to `src/styles/styles.yaml` |
| `src/brand/contract.py` | 178 | The token contract, contrast pairs, style types | 9 modules, 7 test files | move to `src/styles/contract.py` |
| `src/brand/registry.py` | 199 | Loads and checks a style registry | packs, build, 4 test files | move to `src/styles/registry.py` |
| `src/brand/tokens.py` | 89 | The one resolution of optional tokens | contrast, page, 2 test files | move to `src/styles/tokens.py` |
| `src/brand/colour.py` | 38 | WCAG luminance, contrast ratio, compositing | contrast, page, tokens | move to `src/styles/colour.py` (three callers) |
| `src/brand/contrast.py` | 116 | The contrast check | registry, 2 test files | move to `src/styles/contrast.py` |
| `src/brand/packs.py` | 98 | Loads brand packs from outside the repo | build | move to `src/styles/packs.py` |
| `src/brand/marks.py` | 59 | A pack's marks as data URIs | packs, 1 test file | merge into `packs.py` (one caller, under 60 lines); ends the second `marks.py` |
| `src/brand/page.py` | 52 | The styles' CSS blocks and switch data for the page | render, 1 test file | merge into `src/html/render.py` (one caller, under 60 lines, HTML-specific) |

### `tests/` (project-owned part)

| Path | Lines | Purpose | Verdict |
|---|---:|---|---|
| `tests/README.md` | 151 | Map of the tests and how to run them | keep; update the `src/` row |
| `tests/conftest.py` | 24 | Fixtures for the sample server's logging | keep |
| `tests/app/test_main.py`, `test_log.py` | 108, 67 | The sample server and its logging | keep with the sample server |
| `tests/app/brand_pack.py` | 71 | Writes an invented brand pack at test time | keep |
| `tests/app/test_deck_build.py` | 446 | The build path; styles in the page | move to `test_build.py`; the literal layout and style lists become read from the folders |
| `tests/app/test_deck_structure.py` | 696 | The strict check and schema (175 lines); the contract grammar and rules (520 lines) | split by behaviour: `test_check.py`, `test_contract.py` |
| `tests/app/test_deck_layouts.py` | 386 | Every layout renders its fields; failure rows per layout; tokens only | move to `test_layouts.py`: one runner over the layout folders; each layout's rows move into its `tests.yaml` |
| `tests/app/test_deck_layers.py` | 170 | The layers layout | move beside the layout: `src/layouts/layers/test_layers.py` |
| `tests/app/test_deck_demo.py` | 259 | The demo layout and its media | move beside the layout: `src/layouts/demo/test_demo.py` |
| `tests/app/test_journey.py` | 376 | The talk's journey: stations, tracker, overview | move to `test_talk_journey.py` (it spans meta, the page and the layout; the name leaves `test_journey.py` to the layout's folder) |
| `tests/app/test_deck_marks.py` | 199 | Working marks, `--final`, `owners` | move to `test_open_slides.py`, after `src/deck/open_slides.py` |
| `tests/app/test_deck_motion.py` | 270 | Motion | move to `test_motion.py` |
| `tests/app/test_brand_packs.py` | 274 | Brand packs | keep |
| `tests/app/test_brand_styles.py` | 212 | The style registry and contrast | move to `test_styles.py` |
| `tests/app/test_brand_tokens.py` | 320 | Optional tokens and their defaults | move to `test_style_tokens.py` |
| `tests/app/fixtures/catalog.yaml` | 137 | One slide per layout, by hand | delete: each slide becomes its layout's `example.yaml`, a deck of one slide; the catalog is assembled |
| `tests/app/fixtures/poster.svg` | 1 | The demo example's poster | move to `src/layouts/demo/poster.svg` |
| `tests/app/fixtures/deck_structure/*.yaml` × 7 | 23–31 | Valid and invalid decks for the check | move to `tests/app/fixtures/check/` |
| `tests/app/fixtures/deck_marks/team.yaml` | 16 | A deck in the making | move to `tests/app/fixtures/open_slides/` |
| `tests/app/fixtures/journey/*.yaml` × 2 | 36 | Journey decks | keep |
| `tests/app/fixtures/styles/gradient.yaml` | 49 | A registry setting every optional token | keep |

### Root and `docs/`

| Path | Lines | Purpose | Verdict |
|---|---:|---|---|
| `README.md` | 39 | Front door | keep; rewrite around the product and add "Where things are" |
| `CONTEXT.md` | 58 | The project's map for agents | keep; new glossary, Module Map and Issue-Type rows |
| `pyproject.toml` | 57 | Packaging and tool settings | keep; add `[project.scripts] pitch`, the layout test path |
| `Dockerfile`, `.dockerignore` | 36, 16 | The sample server's image | keep: `tests/repository/test_dockerfile.py` pins it |
| `.env.example`, `.gitignore`, `.pre-commit-config.yaml`, `.python-version`, `uv.lock`, `LICENSE` | — | Project plumbing | keep; `.gitignore` gains `build/` |
| `ISSUES.md`, `.out-of-scope.md`, `CONTRIBUTING.md`, `SECURITY.md` | 100, 12, 40, 406 | Workflow documents written once by the template | keep |
| `docs/EXTENDING.md` | 140 | How to make and use a brand pack | merge into `docs/guide.md`, the one user guide |
| `docs/ROADMAP.md` | 146 | The order of the rebuild waves | keep |
| `docs/adr/ADR-000` … `ADR-012` | 28–58 | Decision records | keep; add ADR-013 for this structure |
| `docs/prototype/` (157 files) | — | The v0.9.1 prototype, reference only | keep in this PR (decision for the owner) |

### Shared files a new layout touches

| | Today | After |
|---|---|---|
| The layout | `src/deck/patterns/<name>.html` | `src/layouts/<name>/<name>.html` |
| Its example slide | a block in `tests/app/fixtures/catalog.yaml` (shared) | `src/layouts/<name>/example.yaml` |
| Its failure rows | rows in `tests/app/test_deck_layouts.py` (shared) | `breaks:` in `src/layouts/<name>/tests.yaml` |
| The count and the name list | `len(KNOWN) == 15` and the literal list in `tests/app/test_deck_build.py` (shared) | read from the folders |
| The map | the `deck` row of `CONTEXT.md` (shared) | the row names the folder and the rule, not the members |
| **Shared files edited** | **4** | **0** |

## 4. Table 2 — Vocabulary

One name per concept. The folder and file names follow from the "Name" column.

| Concept | Name | Goes by today | Where it appears | Decision |
|---|---|---|---|---|
| A talk written as YAML | **deck** | deck | `deck.yaml`, `src/deck/`, 198 times in `src/` | keep |
| One screen of a deck | **slide** | slide | `slides:`, `SlideBase`, `.slide` | keep |
| The arrangement a slide names | **layout** | pattern (identifiers, folder, YAML key, `data-pattern`), layout (docstrings, ADRs, messages) | `src/deck/patterns/`, `Pattern`, `load_patterns`, `PATTERNS_DIR` | "layout" in every folder, file and identifier. The YAML key `pattern:`, the HTML attribute `data-pattern` and the printed messages stay as they are: they are behaviour (decision for the owner) |
| What a layout declares about its fields | **contract** | contract, layout contract | the `<!-- contract` header, `src/deck/contract.py` | keep for layouts |
| A rule tying two fields | **rule** | rule | `src/deck/rules.py` | keep |
| A named look, light or dark | **style** | style; "theme" in the prototype and in `pyproject.toml`'s description | `styles.yaml`, `meta.style`, `data-style` | "style"; `src/brand/` becomes `src/styles/` |
| A pair of styles, light and dark | **family** | family | `families:` in `styles.yaml` | keep |
| Light or dark | **mode** | mode (code, URL parameter), variant (two messages) | `MODES`, `?mode=` | "mode"; the messages stay |
| A value a style sets | **token** | token, contract token | `TOKENS`, `--bg` | keep; the "token contract" stays in `src/styles/contract.py` |
| The check of text against its surface | **contrast** | contrast | `src/brand/contrast.py` | keep |
| A client's styles from outside the repo | **brand pack** | brand pack, pack | `--brand-pack`, `pack.yaml` | keep; loaded by `src/styles/packs.py` |
| A brand pack's logo in a named slot | **mark** | mark | `marks:` in `pack.yaml`, `--mark-primary` | keep; its code joins `packs.py` |
| A slide that is not final | **open slide** | open slide, working mark, mark | `src/deck/marks.py`, `--final`, `owners` | "open slide" names the module (`open_slides.py`); "working mark" is what the page draws on one |
| The stations of a talk | **journey**, **station**, **tracker** | the same | `meta.journey`, `station:`, the `journey` layout | keep |
| The strict test of a deck | **check** | check (commands, docs), validate (one module) | `commands check`, `validate.py` | "check"; `validate.py` becomes `check.py` |
| One thing a check reports | **finding** | finding | `src/deck/findings.py` | keep |
| The deck's JSON Schema | **schema** | schema | `commands schema`, `schema.py` | keep |
| Turning a deck into a file | **build** | build | `build.py` | the verb `pitch build` |
| The HTML page and its own CSS and script | **html** (the output folder), **page** (the file, its skeleton, stylesheet and script) | engine, shell, page, render | `src/deck/engine/`, `render.py`, `brand/page.py` | one folder, `src/html/`; "page" in code, tests and docs. "Engine" is retired (review): the README used it for the workflow as well |
| Pictures and clips of a slide | **media** | media | `src/deck/media.py` | keep; it is HTML-specific, so `src/html/media.py` |
| Default slides to start a talk from | **library** | library (roadmap, #35) | not built | reserved: `src/library/` |
| A layout's example slide | **example** | catalog slide, fixture | `tests/app/fixtures/catalog.yaml` | `example.yaml` beside the layout: a deck of one slide that builds as it is (review); the rows its tests run are `tests.yaml` |
| One page showing every layout | **catalog** | catalog | the fixture | assembled from the examples, no file |
| Shared markup layouts include | **partial** | partial | `_heading.html` | keep |
| Another file format | **export** | export | ADR-003, #17 | later: `src/pptx/`, beside `src/html/` |
| The v0.9.1 code | **prototype** | prototype | `docs/prototype/` | keep |

## 5. Table 3 — Convention fit

| # | agentic-sdlc convention (verified in) | pitch-anything equivalent | Verdict |
|---|---|---|---|
| 1 | The domain's words are the folder and file names (`stages/Refine.ps1`, `.agents/skills/refine/`) | `src/deck/`, `src/layouts/`, `src/styles/`, `src/html/`, `src/library/`; `check.py`, `open_slides.py` | **borrow as is** |
| 2 | Few folder kinds, each with one job (`stages/`, `lib/`, `engines/`, commands beside) | Four kinds: the definition (`deck/`), drop-in members (`layouts/`, `library/`), one registry (`styles/`), a format adapter (`html/`, later `pptx/`) | **adapt**: no `lib/` folder for two shared files (`files.py`, `config.py` sit beside `cli.py`) |
| 2a | `stages/`: the steps of the flow | Hypothesis: load, check, render, export are stages | **reject**: the steps are four calls inside one command. The owner asks "where is the cover layout" or "where is the dark accent", not "where is step two". Each step's code belongs to a concept: checking to the deck definition, rendering to the HTML output |
| 2b | `engines/`: one adapter per provider, the only place that knows it | `src/html/` is the only place that knows the HTML page; `src/styles/packs.py` the only place that knows a brand pack folder | **adapt**: a folder per output format, one module for packs. No `formats/` parent for one member |
| 2c | Commands beside the module, one verb each | `pitch build`, `pitch check`, `pitch owners`, `pitch schema` in `src/cli.py` | **adapt**: verbs of one command, not one file per verb; four verbs fit one file of about 190 lines |
| 3 | Extend by adding a file; nothing lists the members (`check-<thing>.ps1`, CI runs the folder) | A layout is a folder in `src/layouts/`, found by the loader and by the tests | **borrow as is** for layouts. Styles stay one `styles.yaml`: two families do not need a folder |
| 4 | One definition (`lib/Config.ps1`, `Settings.ps1` the only reader of `.env`) | `src/deck/structure.py`, `src/styles/contract.py`, `src/styles/styles.yaml`, `src/config.py` | **borrow as is**: already true (ADR-006); the second `marks.py` and the catalog's copy of the layout list are removed |
| 5 | One public entry point (`Invoke-Orchestration`, the manifest, `check-orchestrator-api.ps1`) | One command, `pitch`, in `src/cli.py` | **adapt**: one entry point, yes. **Reject** the manifest and the API check: the public surface of a 3,000-line package is its command line |
| 6 | Tests follow behaviour (`tests/journeys/`, `tests/decisions/`, `tests/fakes/`) | Test files named after what the user does (`test_build.py`, `test_check.py`, `test_open_slides.py`); decision rows as tables (`breaks:` per layout, `parametrize` tables) | **adapt**: no `journeys/` and `decisions/` folders under `tests/app/`. "Journey" is a domain word here (a talk's stations), the template already owns `tests/journeys/` and `tests/decisions/`, and ten files do not need two folders |
| 6a | One fake per outside system (`tests/fakes/GitHub.ps1`) | The filesystem is the one outside system; three test files each carry a `FakeFiles` | **later**: merging them changes test support code for no structural gain in this PR |
| 7 | Guardrails are small checks (`check-source-size`, `check-module-map`, `check-context-budget`, `check-references`) | All four already run here. Added: one test that every `src/` folder has a Module Map row and every layout folder is complete | **borrow as is**, plus one light project test |
| 8 | Docs by reader (README, one guide, CONTEXT/TEMPLATE, `.out-of-scope.md`, ADRs) | `README.md` with "Where things are"; one user guide `docs/guide.md`; `CONTEXT.md`; ADR-013 | **borrow as is** |
| — | Learned the hard way: Module Map rows that list every file and function | The `deck` row today lists 15 modules | **do not copy**: a row names the folder, its entry points and the rule for adding one more |
| — | Learned the hard way: manifest, Library/Runnable split, engine indirection | — | **do not copy** |

Hypotheses from the task, tested:

| Hypothesis | Result |
|---|---|
| Layouts are to pitch-anything what checks are to agentic-sdlc | **Holds.** A folder of drop-in members, found, never listed |
| The build steps correspond to stages | **Does not hold** (row 2a) |
| Output formats and brand packs correspond to engines | **Holds in part**: a format is a folder at the edge; a brand pack is one module |
| `styles.yaml` and the deck schema correspond to `Config.ps1` | **Holds**: one definition each, already |
| Journeys are the user paths | **Holds as file names**, not as a folder (row 6) |
| Decision tables cover deck validity, contrast verdicts and style resolution | **Holds**: they exist as `parametrize` tables; the per-layout rows become data beside the layout |

## 6. Design

### Target tree (project-owned part)

```text
src/
├── cli.py                  the one entry point: pitch build | check | owners | schema   (conv. 5)
├── config.py               settings from .env                                          (conv. 4)
├── files.py                the filesystem behind an interface
├── deck/                   WHAT A DECK IS: read it, check it                           (conv. 1)
│   ├── structure.py        the one definition: field types, meta, common slide fields  (conv. 4)
│   ├── contract.py         a layout's contract header → the model its slides must fit
│   ├── rules.py            the rules a contract may declare between fields
│   ├── layouts.py          finds and loads the layout folders
│   ├── loader.py           deck.yaml → data → typed deck; the starting style
│   ├── check.py            the strict check, the word budget
│   ├── findings.py         a finding, and the one table of messages
│   ├── journey.py          the deck-wide check of station names
│   ├── open_slides.py      what an open slide is; the owner list
│   ├── schema.py           the deck's JSON Schema
│   └── build.py            alias: python -m src.deck.build = pitch build
├── layouts/                ONE FOLDER PER LAYOUT, found, never listed                  (conv. 3)
│   ├── _heading.html       a partial layouts include
│   └── <name>/
│       ├── <name>.html     contract, markup, CSS and motion marks (ADR-002)
│       ├── example.yaml    a deck of one slide that shows the layout
│       ├── tests.yaml      what the layout tests check on it: not_shown, breaks rows
│       └── test_<name>.py  only when the layout has behaviour of its own (demo, layers)
├── styles/                 THE STYLES                                                  (conv. 4)
│   ├── styles.yaml         the built-in families and styles — the one place for a colour
│   ├── contract.py         the token contract, the contrast pairs, the style types
│   ├── tokens.py           the default of every optional token
│   ├── colour.py           luminance, contrast ratio, compositing
│   ├── contrast.py         the contrast check
│   ├── registry.py         loads and checks a registry
│   └── packs.py            brand packs from outside the repo, and their marks
├── html/                   THE HTML OUTPUT (later: pptx/ beside it)                     (conv. 2b)
│   ├── shell.html          the page skeleton
│   ├── deck.css            the page's stylesheet and motion timings
│   ├── deck.js             the page's script
│   ├── render.py           one HTML document from a deck, its layouts and the styles
│   └── media.py            posters and clips, inlined or linked
├── library/                WHAT A TALK STARTS FROM (#35 adds the default slides)
│   └── deck.yaml           the starter deck
├── main.py                 the template's sample server (kept: template tests need it)
└── utils/m_log.py          its logging
tests/app/                  the application by what it does                             (conv. 6)
├── test_build.py           write a deck → one offline HTML file
├── test_check.py           check a deck; the JSON Schema
├── test_contract.py        what a layout contract may declare; the rules
├── test_layouts.py         every layout folder: complete, renders, breaks as declared
├── test_styles.py          the registry and the contrast check
├── test_style_tokens.py    optional tokens and their defaults
├── test_brand_packs.py     a brand pack from outside the repo
├── test_open_slides.py     open slides, --final, owners
├── test_motion.py          motion
├── test_talk_journey.py    stations, tracker, overview (the name leaves test_journey.py to the layout)
├── test_library.py         every deck in the library builds
├── test_repo_shape.py      the guardrail: Module Map rows, complete layout folders
├── test_main.py, test_log.py   the sample server
├── brand_pack.py           writes an invented brand pack
└── fixtures/               decks and a registry the tests read
docs/
├── guide.md                the one user guide
├── ROADMAP.md
└── adr/
```

### Decisions, each with its strongest alternative

| # | Decision | Strongest alternative | Why not |
|---|---|---|---|
| D1 | Concept folders at the top of `src/`: `deck/`, `layouts/`, `styles/`, `html/`, `library/` | Keep one package `src/deck/` and tidy inside it | `deck/` became the catch-all that way. The owner's questions are about concepts; each now has a folder with that name |
| D2 | A layout is a folder holding its one file plus its example | Keep one flat file per layout and keep the catalog fixture | The flat file is what makes the catalog and the test files shared. ADR-002's one file per layout stays: the folder adds what ADR-002 called "plus its tests" |
| D3 | `example.yaml` is a deck of one slide, `tests.yaml` holds its `breaks:` rows; one runner tests every folder | One `test_<name>.py` per layout | Thirty-six near-identical Python files is the sprawl this change is meant to stop. Rows are a decision table (conv. 6). A layout with behaviour of its own still gets a Python test beside it |
| D4 | Rich layout tests sit beside the layout (`src/layouts/<name>/test_<name>.py`) | `tests/app/layouts/test_<name>.py` | Two places per layout. The cost is one line in `pyproject.toml` (`testpaths`) and a coverage omit so test code does not count as covered source |
| D5 | `src/brand/` becomes `src/styles/` | Keep `src/brand/` | The folder holds `styles.yaml` and the style registry; "brand" appears only in "brand pack". One name per concept |
| D6 | Module names inside `styles/` do not change | Rename `contract.py` to `tokens.py` and `tokens.py` to `defaults.py`, which ends the second `contract.py` | A file that keeps its name but changes its meaning misleads anyone who knew the old tree. The two contracts are told apart by their folder and by the glossary |
| D7 | `src/html/` for the page, flat | `src/formats/html/` as a kind folder, like `engines/` | One member today. PowerPoint lands as a sibling `src/pptx/`; the Module Map names the rule |
| D8 | One `src/cli.py` with four verbs; `python -m src.deck.build` kept as an alias; `python -m src.deck.commands` removed | Keep both modules as aliases | Two entry points is what the owner flagged. Only the build alias has a caller (the conference build) |
| D9 | Build steps are not folders | `src/steps/{load,check,render}.py` | Table 3 row 2a |
| D10 | No `__all__` manifest and no API check | `__init__.py` with `__all__` per package, and a test that outside code imports only those names | An index nobody enforces rots; enforcing it is the machinery the task says not to copy. The Module Map names two or three entry points per package |
| D11 | `journey.py`, `findings.py` and `schema.py` stay small modules | Merge all into `check.py` | 339 lines, over the limit. And "where is the schema" must have a one-word answer |
| D12 | The tests under `tests/app/` are named after behaviour, flat | `tests/app/journeys/` and `tests/app/decisions/` | Table 3 row 6 |
| D13 | The pinned lists in shared tests ("exactly these 15 layouts", "exactly these 4 styles", "only timeline and compare have steps") are read from the folders or loosened to "at least" | Keep them pinned | A pinned list is a shared file every new layout or style must edit. What they guard stays guarded: each named layout and style is still asserted, and which of the first layouts move is pinned exactly (review) |
| D14 | `src/library/` exists now and holds one starter deck | Create nothing until #35 | The task asks for a place that is ready. A folder needs a file; a starter deck gives the guide and the build test a real subject, and #35 grows it |
| D15 | ADR-013 records this structure | Leave it in the pull request only | The ADRs record decisions; a pull request body is not in the repo |

### Decisions left to the owner (conservative option taken)

1. **`pattern:` → `layout:` in the deck YAML.** Taken: only `pattern:` is accepted, as today.
2. **`docs/prototype/`.** Taken: kept.
3. **The sample server** (`src/main.py`, `src/utils/m_log.py`, the Dockerfile). Taken: kept, because
   two template-owned tests need it.
4. **`python -m src.deck.commands`.** Taken: removed in favour of `pitch check|owners|schema` —
   the one non-conservative choice, because the task asks for one entry point. Say so if a
   caller exists that this audit did not find.

## 7. Steps

Each step is one commit `refactor(structure): …`. After each: `uv run pytest -m "not eval"`,
`ruff check`, `ruff format --check`, `pyright`, every `.github/checks/check-*.ps1`, and the HTML
comparison of section 8. A step that breaks any of them is fixed or reverted before the next.

| # | Step | Moves |
|---|---|---|
| 0 | Commit this plan | — |
| 1 | `src/brand/` → `src/styles/`; merge `marks.py` into `packs.py` | imports, test file names |
| 2 | `src/html/`: shell, CSS, script, `render.py`, `media.py`; merge `brand/page.py`; `src/files.py` | — |
| 3 | `src/layouts/<name>/<name>.html`; loading in `src/deck/layouts.py`; "layout" in identifiers | `Reader.list_folders` |
| 4 | `check.py` (with the word count), `open_slides.py` | — |
| 5 | `src/cli.py`, the `pitch` script, the build alias | tests call the one entry point |
| 6 | `example.yaml` per layout with its `breaks:` rows; `test_layouts.py` runs every folder; layers and demo tests beside their layouts; delete the catalog fixture | `pyproject.toml` test paths |
| 7 | Rename and split the remaining test files by behaviour; unpin the lists | — |
| 8 | `src/library/deck.yaml`; the guardrail test | — |
| 9 | `CONTEXT.md`, `README.md`, `docs/guide.md`, `tests/README.md`, ADR-013 | — |
| 10 | Review fixes; delete this plan | — |

## 8. Proof that no behaviour changed

Recorded before the first change, on `origin/main` at `6fcaf45`:

1. **A frozen copy of every deck**, outside the repository, so that moving a fixture cannot change
   the input: the catalog fixture, every deck and registry under `tests/app/fixtures/`, the three
   prototype example decks, one deck per layout cut from the catalog, the catalog in each of the
   four styles, in reverse order, and with a station, a status and an owner on every slide, a
   demo deck with a local, a YouTube and an online clip, and a deck built with a brand pack.
2. **A snapshot of every build**: for each deck the exit code, stdout, stderr and the HTML of
   `python -m src.deck.build`, the same with `--final`, `commands check`, `commands owners`, and
   `commands schema`. 103 runs, 31 HTML files.
3. After every step the same script runs and `diff -r` must show nothing. The entry point of the
   snapshot is `python -m src.deck.build`, so the alias is proven on every step.
4. The suite: 464 tests pass before (398 under `tests/app/`). No test that guards behaviour is
   deleted; the count per behaviour is compared at the end.
5. At the end the snapshot runs once more in separate processes, and the catalog assembled from
   the layout folders is built in the old slide order and compared byte for byte with the old
   catalog fixture's HTML.

Known, intended differences in text that is not HTML (recorded in the pull request):

- `--help` names the command `pitch build` instead of `python -m src.deck.build`.
- Two field descriptions in the JSON Schema name a moved path
  (`src/brand/styles.yaml`, `patterns/<name>.html`): 16 lines of `pitch schema`, because the
  `pattern` description repeats per layout.
- `python -m src.deck.commands` is gone; `pitch check|owners|schema` replace it.
- A usage error of the alias names `pitch build`.

## 9. Review phase

Before the pull request opens, and looping back into the steps for anything found:

1. **Extension drills** on a scratch branch that is then discarded: a dummy layout, a dummy style
   family, a dummy deck in the library. Count the files each one touches; the target is one folder
   or one file, and no shared file.
2. **Fresh-eyes navigation**: a subagent that knows nothing of this work reads only `README.md` and
   `CONTEXT.md` and answers where the deck schema lives, where the dark-mode accent changes, where
   a new layout goes and where the build command is. Then it gets #35's body and says which files
   it would read first, from the Issue-Type Index alone. A wrong answer or a search is a defect.
3. **Critical review**: the `review` skill on the whole diff, and a second subagent briefed to
   argue against the structure: what sprawls first, which name confuses, which merge went too far.
   Every finding is addressed or its rejection recorded.
4. **Proof**: section 8, the full run `pwsh -NoProfile -File .github/orchestrator/test.ps1`, every
   check, the before and after counts.

## 10. Stop conditions

Stop and report instead of continuing when:

- a step cannot be made byte-identical without changing what a deck builds to;
- a template-owned file would have to change for the suite or a check to pass;
- a `feature/` pull request opens, or an issue reaches `agent:implementing`, on files this
  change moves;
- `origin/main` moves under the branch in a way a plain rebase does not settle;
- the full test run fails for a reason this change did not cause and cannot fix in project-owned
  files;
- the conference build (`python -m src.deck.build` on a `pattern:` deck) cannot be kept working.

## 11. What the build and the review changed in this plan

- `test_journey.py` became `test_talk_journey.py`: pytest imports test files by name, and the
  `journey` layout may get a `test_journey.py` of its own.
- `.gitignore` gained `build/`: the README's first command writes there.
- Review, code: `pitch check|owners|schema` read the settings after the two command lines
  merged; only a build does again. The motion test that pinned which layouts step was loosened
  too far; it is exact again for the first layouts.
- Review, structure: an example that could not be built was a test wrapper, not an example; it
  is a deck now, and its test rows are `tests.yaml`. "Engine" meant two things; it is "page".
  `test_structure.py` (the repository's shape) read like the test of `structure.py`; it is
  `test_repo_shape.py`. The open-slide test and fixtures carry the module's name. Two `Reader`
  protocols; the styles' one is `TextReader`.
- Full test run: two glossary terms added here ("Check", "Library") carried the names of rows in
  `TEMPLATE.md`; the template-update command lists such a row as a template row to remove, and
  two template journeys failed. They are "Deck check" and "Slide library" now, and
  `test_repo_shape.py` guards it.
- Review, recorded and not done: tests beside layouts stay (the task's design rule), with their
  costs written into ADR-013; `journey.py` keeps its name; `docs/prototype/`, the sample server
  and the `pattern:` key are the owner's decisions.
