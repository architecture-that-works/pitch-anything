# CONTEXT.md

This project's own map: its constraints, glossary, bounded contexts, Module Map and Issue-Type
Index. Project-owned. The template's map of itself, and the constraints every project inherits,
are in `TEMPLATE.md` under the same headings.

---

## Architectural Constraints

This project's own constraints. The inherited ones are in `TEMPLATE.md` § Architectural
Constraints.

## Glossary

One name per concept; folder, file and identifier names follow it (ADR-013). A term here takes a name the glossary of `TEMPLATE.md` does not use: the template-update command reads a shared name as a template row to remove.

| Term | Definition | Disambiguation |
|------|------------|----------------|
| Deck | A `deck.yaml` of slides, built into one HTML file | — |
| Layout | The arrangement a slide names: one folder in `src/layouts/` with its field contract, markup and CSS | Written `pattern:` in a deck and "pattern" in messages; not a style |
| Contract | What a layout declares about its fields, in the header of its template | The token contract is the styles' own (`src/styles/contract.py`) |
| Example | A layout's deck of one slide (`example.yaml`); build it to see the layout | Its tests are in `tests/app/`, not beside it. All examples in one deck are the catalog; no file holds it |
| Style | A named look, light or dark: a value for every token | Called "theme" in the prototype |
| Family | A light and a dark style that belong together; `S` moves between families, `M` between light and dark | — |
| Token | A value a style sets, such as `--accent` | — |
| Brand pack | A client's families from a folder outside the repository | The only use of "brand" |
| Mark | A brand pack's logo in a named slot | Not a working mark |
| Open slide | A slide that is not final: a draft, a review or a `brief` | The page draws a working mark on it: the owner and a draft note |
| Deck check | The strict test of a deck against its structure (`pitch check`, `src/deck/check.py`); it reports findings | Not a check in `.github/checks/` |
| Finding | One line the deck check reports: the slide, the field and what is wrong (`src/deck/findings.py`) | — |
| Journey | The stations of a talk, named in `meta.journey`; the tracker on a slide shows the current one | Not a test journey (`tests/journeys/`) |
| Page | The one HTML file a build writes; its skeleton, stylesheet and script are in `src/html/` | Older records call the stylesheet and script "the engine" |
| Slide library | What a talk starts from (`src/library/`): the starter deck today, the default slides a deck uses by name with #35 | Not test fixtures; not a library script of the workflow |
| Prototype | The v0.9.1 version this application rebuilds in `src/`; not in the tree, complete in history at commit `19eeed2` | Evidence, not spec |

## Bounded Contexts

| Context | Owns | Does Not Own |
|---------|------|--------------|
| `src/` | Application logic, config, utilities | Developer tooling |
| `src/deck/` | What a deck is: its structure, the layout contract, the strict check | The page, the styles' values |
| `src/layouts/` | Every layout: template and example | The contract grammar, the page, the tests |
| `src/styles/` | Every style and its checks; brand packs | Decks, layouts, the page |
| `src/html/` | The one HTML file: page skeleton, stylesheet, script, rendering, media | What a deck may hold |
| `src/library/` | The starter deck; the default slides with #35 | Test fixtures; the code that loads it (`src/deck/`) |
| `src/utils/` | Generic transferable modules (`m_*.py`) | Project-specific logic |
| `docs/adr/` | This project's own Architecture Decision Records (MADR); ADR-000 is the blank form; this project's ADRs start at ADR-001 | Live documentation |

Imports go one way: `src/cli.py` joins the others; `src/html/` reads `src/deck/` and
`src/styles/`; `src/deck/` reads `src/styles/`; all of them may read `src/files.py`.
`src/layouts/` and `src/library/` hold no imported code.

## Module Map

Navigation index for agents — how to use it is the Context Protocol in `AGENTS.md`. A new top-level `src/<domain>/` adds a row here in the same PR. A row names the folder, its entry points and the rule for adding one more, not every file.

| Module | Path | Bounded Context | Entry points |
|---|---|---|---|
| cli | `src/cli.py` | `src/` | `main` — the one command line, `uv run pitch build\|check\|owners\|schema\|library\|pptx\|preflight\|import` (`[project.scripts]`); `parser` builds its argument parser, whose subparsers are the top-level verbs; the only module joining deck, styles, html, powerpoint and browser (`rendered_page_reader`). A new verb is a subparser here |
| deck | `src/deck/` | `src/deck/` | `structure.py` (the one definition of a deck: `DeckMeta`, `SlideBase`, the field types `TYPES`, each purpose's word budget `WORD_BUDGETS`), `titles.py` (the title rules and `word_count`), `contract.py` and `rules.py` (what a layout may declare; `BACKDROPS`, the backdrops a contract header names), `rule_checks.py` (`check`: a slide against its contract's cross-field rules), `layouts.py` (`load_layouts`: finds the layout folders), `loader.py` (`read_deck`, `to_deck`: YAML to a typed deck), `check.py` (`check_deck`: the strict check and the word budgets), `findings.py` (every message), `numbers.py` (`shown_number`, `figure`: the one text a number field shows, read by the check, the page and the PowerPoint drawings; `end_label`, `names_fit`, `END_NAME_MAX`, `spread`: a trend line's end label, when the names fit and how the labels move apart, read by both renderers), `emphasis.py` (`emphasis`, `plain`: the one grammar of `*accent*` and `**strong**` in a title, a statement or a quote, read by the page's `emphasis` and `plain` filters and the PowerPoint drawings), `journey.py` (the check of station names), `open_slides.py` (which slides are open, and their owners), `library.py` (`load_library`: the default slides of `src/library/`; `lift_problem`, `entry_text`, `with_use_line`: a deck slide made a new entry), `library_command.py` (the `pitch library` verb: the listing and `pitch library add`), `uses.py` (`resolve_uses`: `use:` slides resolved before the strict check; `resolve_and_check`: resolved, then the strict check, as every command runs it), `schema.py` (`build_deck_schema`: the JSON Schema, `use:` slides included) |
| layouts | `src/layouts/` | `src/layouts/` | One folder per layout, found by `load_layouts`, never listed: `<name>/<name>.html` (contract header, markup, own CSS), `<name>/example.yaml` (a deck of one slide) and the files the example names; `_<name>.html` beside the folders is a partial, markup several layouts include. A new layout is a new folder |
| styles | `src/styles/` | `src/styles/` | `styles.yaml` (every built-in family and style; a new one is added there), `contract.py` (`TOKENS`, `CONTRAST_PAIRS`: what a style must set; `TEXT_ROLES`: the one type scale, in points for PowerPoint and as a share of the slide for the page; `BACKDROP_LAYERS`), `retired.py` (`RETIRED_STYLES`: each retired style name and its replacement, read by the deck check), `registry.py` (`load_styles`: reads and checks a registry; its default style starts a deck without `meta.style` or the `start_style` setting; its `plain` family travels beside brand packs), `tokens.py` (`resolve_tokens`: the defaults of optional tokens), `contrast.py` (`check_contrast`), `colour.py` (luminance and contrast arithmetic), `packs.py` (`load_registry`: the one registry every command loads, built-in or packs then the plain family; `load_packs`: brand packs, the family a pack `dresses`, their marks per slot and mode and their signature line), `faces.py` (`load_fonts`: a family's `fonts`, WOFF2 files inlined as `FontFace`s; `in_pack`; the reader protocols), `design-system/` (`tokens.json`, the unmodified design system 1.8.0 snapshot, and `mapping.yaml`, the one record naming the design system token behind each atw colour and backdrop opacity; test fixtures read only by `tests/app/test_design_system_tokens.py`, never at build time) |
| html | `src/html/` | `src/html/` | `command.py` (`pitch build`, `pitch check`), `render.py` (`render`, `load_assets`, `style_css`, `type_scale_css`: the `--t-<role>` sizes from `TEXT_ROLES`; `signatures`: the signature lines a content slide carries), `charts.py` (`chart`: the chart geometry a layout calls; `trend_chart`: a trend's, with its round value-axis ticks and end-label positions; `render` registers the `number` and `shown` filters from `src/deck/numbers.py`), `media.py` (`resolve_media`: a slide's picture — a demo poster, a split image — and clips, raising one line per unreadable picture or local clip for `pitch build` and `pitch check`), `shell.html` (page skeleton), `deck.css` and `deck.js` (the page's own stylesheet and script; `deck.css` alone draws each slide's backdrop), `page_rasters.js` (decodes pictures and makes the PNGs and backdrop JPEGs `page_reading.js` asks for), `page_reading.js` (reads each slide's texts, shapes, paths, pictures and marks in paint order for the PowerPoint export; a layout marks its picture `data-picture="<field>"`; only `reading_copy.py` adds it, to the served copy), `text_fit.js` (`visuallyHidden` and `unfitTexts`: the one judgement of a text hidden for screen readers, outside its slide or cut off by its box, called by `page_reading.js` and by the browser test's probe, never part of a build). Code a template calls is a function here. Another format is a folder beside this one, `src/<format>/` (ADR-003) |
| browser | `src/browser/` | `src/` | `capture.py` (`capture`: HTML in, what its script posts out, from the installed browser or, with none, the default one; `Machine`: what it uses of the machine, replaceable in a test), `find.py` (`BROWSERS`: the one list), `serve.py` (`PageService`: 127.0.0.1, one result), `start.py` (`open_browser`, `open_default_browser`). Knows no deck, markup or PowerPoint |
| powerpoint | `src/powerpoint/` | `src/` | `command.py` (`pitch pptx <deck.yaml>`: the registry with the `brand_packs` packs, the start style, then the page read and written), `reading.py` (`parse_reading`: the strict check of the page's reading) on `reading_items.py` (`PageReading`: its slides and item kinds), `reading_fields.py` (the posted JSON decoded, the check of one field, `PageReadError`) and `reading_paint.py` (its fills and lines), `from_page.py` (`draw_reading`: the general drawing), `pictures.py` (`slide_pictures`: each deck picture's and mark's bytes, alternative text and refusal), `export.py` (`export_page`: the refusal of unfit texts and the closed-panel notices; `picture_names`); no layout has code here. Called by no command and removed by #183: `DRAWINGS`, `draw_deck` and `export` in `export.py`, `drawings/` (one drawing per layout, by group of layouts: `words.py`, `story.py`, `items.py`, `boards.py`, `grids.py`, `charts.py`, `beside.py`, `layers.py`, and `frame.py` they share), `paint.py` (`Painter`: a text fitted to its box or a `FitFinding`; shape names from field names), `measure.py` (`measure`: text height without a browser), `look.py` (`look_of`: a style's tokens as colours and fallback fonts). The only modules calling python-pptx: `canvas.py`, `text_frame.py`, `shape_format.py` (fills, lines and freeforms; the one list of line styles and of path commands) and `picture_format.py` (`is_picture`; crop, opacity, alternative text and the background picture). Reads `src/deck/` and `src/styles/`; a new layout needs nothing here |
| library | `src/library/` | `src/library/` | `<kind>/<variant>.yaml` — one default slide each (`title`, `when`, `slide`), found by `load_library`, never listed, and the files a slide names beside it; `deck.yaml` — the default deck, every entry that is not an open slide once and every layout but `brief` at least once, so no working mark (the open brief stays in the library). A new layout adds its default slide here; the code that loads them is in `src/deck/` |
| ingest | `src/ingest/` | `src/` | `command.py` (`pitch import <file.pptx> <target-folder>`: writes `deck.yaml` and the pictures and prints the report; reads neither the settings nor the library), `importer.py` (`import_pptx`: read, place, check, then write), `powerpoint.py` (`read_pptx`: the hardened reading of a .pptx, its caps `MAX_PARTS`, `MAX_UNCOMPRESSED`; `open_pptx` and `slide_content`, which the preflight reuses), `theme.py` (`read_theme`: a theme's colours and fonts), `placing.py` (`RULES`: the pattern-choice rule and the fallback), `report.py` (`ImportReport`). Reads `src/deck/` (`check_deck`, `load_layouts`) and `src/files.py`. A further importer is a module here |
| preflight | `src/preflight/` | `src/` | `command.py` (`pitch preflight <file.pptx>`: reads only, through `Reader`), `reading.py` (`read_presentation`: the facts of a .pptx on top of `src/ingest/powerpoint.py`), `rules.py` (`Rule`, `SEVERITY` — the one severity table, `preflight`, `info`). Reads `src/deck/` (`titles.py`, `WORD_BUDGETS`) and `src/ingest/`. A new rule is a `Rule` value, a `SEVERITY` row and its check in `rules.py` |
| files | `src/files.py` | `src/` | `Reader`, `Writer`, `Files`, `FileSystem` — the filesystem behind an interface |
| config | `src/config.py`, `pitch.yaml` | `src/` | `Settings` (pydantic-settings): pitch-anything's own settings from the committed `pitch.yaml` and, over it, the git-ignored `pitch.local.yaml` (`CONFIG_FILES`); only environment variables and secrets from `.env`. A new setting is a field here and a commented key in `pitch.yaml` |
| main | `src/main.py` | `src/` | `HelloHandler` (HTTPServer entry point) — the template's sample server |
| utils | `src/utils/` | `src/utils/` | `m_*.py` modules — generic only |
| tests | `tests/` | (cross-cutting) | `tests/README.md` — the map of the tests a project has and how to run them; `tests/conftest.py` — shared pytest fixtures; `tests/app/` — the application in `src/` by what it does, one file per behaviour (pytest, counted by the `src/` coverage gate), with the decks it uses in `tests/app/fixtures/`; `tests/app/fixtures/interface/v1/` is the frozen version 1 of the deck interface (`snapshot.json`, and the default deck's copy with its poster), test data read only by `test_deck_interface_v1.py`, never by the application; `tests/app/fixtures/page_probe.js` is the page probe, test data of `test_page_in_a_browser.py`, which judges text fit with `src/html/text_fit.js`; `tests/app/test_powerpoint_catalog_system.py` exports every layout's example in a browser, once; `tests/app/fixtures/reading_kinds.html` holds one element per rule of the page's reading, test data of `test_page_reading_system.py`; `tests/app/conftest.py` — the test kinds `unit`, `integration`, `system` (`KINDS`) and the guard that refuses an app test without exactly one; every app module sets one kind with `pytestmark`, a mixed one split into `test_<behaviour>_<kind>.py` beside it; the template's own test folders are mapped in `TEMPLATE.md` |
| guide | `docs/guide.md` | `docs/` | The one user guide: write a deck, add a default slide, switch styles, load a brand pack, add a layout, add a style |
| storytelling | `docs/storytelling.md` | `docs/` | The story method: frameworks, rules for every deck, slide kinds; § From brief to deck is the one description of making a deck with Claude, from notes, pictures or a draft .pptx to a checked page and, when asked, a preflighted PowerPoint file |
| interface | `docs/interface.md` | `docs/` | The one interface page: the talk folder (`input/`, `deck.yaml`, `build/`), every verb and where it writes, the streams and exit codes, the page's keys and address, the version 1 promise |
| ADRs (this project) | `docs/adr/` | `docs/adr/` | ADR-000 is the blank form; this project's ADRs start at ADR-001; ADR-013 records this structure |

## Issue-Type → Files Index

For each kind of work, read these files before opening anything else. If an unexpected file matters, add it to the Module Map *before* finishing the task.

| Working on... | Read first (nothing else unless surprised) |
|---|---|
| new layout | `docs/guide.md` § Add a layout, `src/layouts/statement/statement.html` and `src/layouts/statement/example.yaml` (a small one to copy), `tests/app/test_examples.py` (builds every folder's example as a page; `NOT_SHOWN` holds a layout's fields shown as no text), `tests/app/test_powerpoint_catalog_system.py` (every example's page texts in one PowerPoint file; a layout has no drawing of its own), `tests/app/test_layout_rules.py` (`RULES`: a layout's contract rules as unit rows over `check_deck`, at least one per layout), `tests/app/building.py` (`example`, `changed`: the in-memory example a row changes) |
| layout contract grammar (a new field kind or rule) | `src/deck/contract.py`, `src/deck/rules.py`, `src/deck/rule_checks.py`, `src/deck/structure.py`, `tests/app/test_contract.py` |
| new style family | `docs/guide.md` § Add a style, `src/styles/styles.yaml`, `src/styles/contract.py`, `tests/app/test_styles.py` |
| brand pack | `src/styles/packs.py`, `src/styles/faces.py`, `docs/guide.md` § Load a brand pack, `tests/app/test_brand_packs_unit.py` (a failing pack's rows), `tests/app/test_brand_packs.py`, `tests/app/building.py` (`pack_files`, `dressing_files`, `write_pack`: the invented packs) |
| default-slide library (#35) | `src/library/deck.yaml`, `src/deck/library.py`, `src/deck/library_command.py`, `src/deck/uses.py`, `src/deck/schema.py`, `src/cli.py`, `tests/app/test_library_unit.py` (the `use:` rows), `tests/app/test_library.py` |
| build or CLI change | `src/cli.py`, `src/html/command.py`, `src/html/render.py`, `tests/app/test_build.py`, `tests/app/test_pitch_verbs.py` (each verb outcome once on real files), `tests/app/building.py` (the in-memory files its tests build from), `pyproject.toml` (`[project.scripts]`) |
| strict check or a new finding | `src/deck/check.py`, `src/deck/findings.py`, `src/deck/structure.py`, `tests/app/test_check.py` |
| the page: keys, style switch, motion, tracker | `src/html/deck.js`, `src/html/deck.css`, `src/html/shell.html`, `src/html/text_fit.js` (text fit), `tests/app/test_motion_unit.py`, `tests/app/test_page_in_a_browser.py` (the catalog in a headless browser: script errors, `#slide-<n>`, `ArrowRight`, `End`, text fit; ADR-012) |
| posters and clips | `src/html/media.py`, `src/html/command.py`, `src/layouts/demo/demo.html`, `tests/app/test_media.py`, `tests/app/test_media_unit.py`, `tests/app/test_check_system.py` |
| open slides, `--final`, `pitch owners` | `src/deck/open_slides.py`, `src/html/shell.html`, `src/html/command.py`, `tests/app/test_open_slides_unit.py`, `tests/app/test_open_slides.py` |
| journey: stations, tracker, overview | `src/deck/journey.py`, `src/deck/structure.py`, `src/layouts/journey/journey.html`, `tests/app/test_talk_journey.py` |
| JSON Schema of a deck | `src/deck/schema.py`, `src/deck/structure.py`, `tests/app/test_check.py` |
| PowerPoint import (#11) | `src/ingest/command.py`, `src/ingest/placing.py`, `src/ingest/powerpoint.py`, `src/ingest/importer.py`, `tests/app/test_ingest_pptx_unit.py` (where each slide lands), `tests/app/test_ingest_pptx.py` (the refusals), `tests/app/test_ingest_pptx_system.py` (one import on real files), `tests/app/pptx_factory.py` (the invented test files) |
| PowerPoint preflight check (#27) | `src/preflight/rules.py`, `src/preflight/reading.py`, `src/preflight/command.py`, `src/deck/titles.py`, `tests/app/test_pptx_preflight_unit.py` (the rules), `tests/app/test_pptx_preflight.py` |
| another output format | `docs/adr/ADR-003-output-formats.md`, `src/html/render.py`, `src/html/page_reading.js` and `src/browser/capture.py` (the page read in a browser), `src/styles/tokens.py`, `src/cli.py`, `src/styles/packs.py` (`pptx_template`) |
| the per-layout PowerPoint drawings no command calls, to be removed (#183) | `src/powerpoint/export.py`, `src/powerpoint/drawings/frame.py`, `src/powerpoint/paint.py`, `src/powerpoint/measure.py`, `src/powerpoint/look.py`, `tests/app/test_powerpoint_unit.py` |
| PowerPoint export (every deck, from its rendered page) | `src/powerpoint/command.py`, `src/powerpoint/export.py` (`export_page`), `src/html/page_reading.js`, `src/html/page_rasters.js` (the PNGs and the backdrop's JPEG), `src/html/text_fit.js`, `src/powerpoint/reading.py`, `src/powerpoint/reading_items.py`, `src/powerpoint/from_page.py`, `src/powerpoint/pictures.py`, `src/powerpoint/shape_format.py`, `src/powerpoint/picture_format.py`, `src/browser/capture.py`, `tests/app/test_page_reading_unit.py`, `tests/app/test_browser_unit.py` (which browser reads the page, and each export without a reading), `tests/app/test_page_reading_system.py` (what the script reads, on `tests/app/fixtures/reading_kinds.html`), `tests/app/test_powerpoint_pictures_unit.py`, `tests/app/test_powerpoint.py` (the command's refusals, notices and style order, on a fake page reader), `tests/app/test_page_export_system.py`, `tests/app/test_powerpoint_catalog_system.py` (every layout's texts) |
| `src/utils/` change | `src/utils/m_*.py`, the tests of the behaviour in `tests/app/` |
| ADR addition (this project's application) | `docs/adr/ADR-000-template-architecture-decision.md` (the blank form) |
| make a deck (no code change) | `docs/storytelling.md` § From brief to deck (follow it), `docs/interface.md` § Submit and § Retrieve, `docs/guide.md` § Start from a PowerPoint file, § Export to PowerPoint and § Check a PowerPoint file before it is sent, `docs/review.md` § The rubric |
| new `src/<domain>/` | `CONTEXT.md` Module Map (extend first), `AGENTS.md` Rules, then proceed |
| dependency / config | `pyproject.toml`, `uv.lock`, `.devcontainer/`, `Dockerfile`, `tests/repository/test_dockerfile.py` |

## Out of Scope

Rejected and deferred concepts live in one ledger, [`.out-of-scope.md`](.out-of-scope.md) — search it
before proposing anything new.
