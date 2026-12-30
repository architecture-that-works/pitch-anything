# Testing Guide

The map of what is tested where and how, then how to run each kind of test. Referenced
from `AGENTS.md` § Conditional Context.

Tests follow behaviour: a journey per path an issue takes, a table per decision the
orchestrator makes, the application by what it does. A source file needs no test file of
its own; a test is named after the behaviour it holds.

## The map

One folder per kind of test. Each folder of the repository, and where it is tested:

| Folder of the repository | Tested in | How |
|---|---|---|
| `src/` — the application: `cli.py`, `deck/`, `layouts/`, `styles/`, `html/`, `powerpoint/`, `library/`, `ingest/`, `preflight/`, `browser/` and the sample server (`main.py`, `config.py`, `utils/`) | `tests/app/` | pytest, one file per behaviour: a deck builds into one offline HTML file (`test_build.py`), the page beside the deck on real files and the library deck's three faces inlined (`test_build_system.py`), and the one `pitch` script and the page stylesheet's contract tokens read as committed text (`test_build_unit.py`), a deck is checked strictly against its one structure definition and its JSON Schema (`test_check.py`, fixtures in `tests/app/fixtures/`), `pitch schema` on stdout with each field described (`test_check_integration.py`) and an unreadable deck on real files (`test_check_system.py`), a layout contract declares fields and rules (`test_contract.py`), and a layout folder on disk without its template is no layout and is read again when it changes (`test_contract_system.py`), every layout's example (`src/layouts/<name>/example.yaml`, a deck of one slide) builds as a page in the default style with no finding and shows its slide's text, and each built-in style builds the library's default deck as a page with the default style's slide markup (`test_examples.py`: one case per layout and one per style; its gaps are stated under § The application's tests), every layout reads colour and type from tokens only (`test_layouts_unit.py` reads the folders, tokens and word counts without a build; `test_layouts.py` holds what they share and no build), every layout's contract rules are unit rows of `RULES` over the strict deck check, each one finding naming slide, layout and field, beside each example passing the check and a slide naming no known layout (`test_layout_rules.py`), the tabs and the cycle switch without a script, one radio per item named by the slide's index (`test_switching.py`), what a layout draws on the page: the trend's line chart, the big number sized to half the slide, one row per variant of the hook, the canvas's shapes, placeholders and arrows placed by hand, the execsummary's decider, the layers map, and the finish of the agenda, cards, compare and tabs (`test_layout_rendering.py`, `test_layout_rendering_unit.py`, `test_layout_rendering_system.py`), posters and clips: the poster inlined, a clip up to the limit inlined, a larger or online one linked and named, and a picture or clip that cannot be read refused (`test_media.py`, `test_media_unit.py`), every font size of a layout, a partial and the page is a text role of the one type scale, set from the slide unit the page reads the window for once (`test_type_scale.py`), a dense slide's title set as a heading on a built page (`test_type_scale_integration.py`), status marks pair their colour with a glyph and a word, the execsummary's proof signals among them (`test_status_marks.py`), the style registry loads only styles that set every token and pass the contrast check, each built-in style setting every contract token in a unit row of its own (`test_styles.py`, `test_style_tokens.py`), the atw styles hold exactly the design system snapshot's values, every colour and backdrop opacity they set is mapped, and the snapshot is the version the mapping names (`test_design_system_tokens.py`), a brand pack held in memory builds a deck in its own styles, marks, emblem, fonts and signature line, or dresses a built-in family, beside the plain family (`test_brand_packs.py`), or fails with one line per problem naming the pack (`test_brand_packs_unit.py`, one row per failure over `load_packs`), and one written at test time outside the source tree (an invented brand) builds (`test_brand_packs_system.py`), the settings come from the committed `pitch.yaml` and the user's `pitch.local.yaml` over it, never from the environment (`test_settings.py`), the local file replacing a key of the committed one on disk (`test_settings_system.py`), which slides are open and the owner list's order (`test_open_slides_unit.py`) and the marks an open slide carries (`test_open_slides.py`), motion: the marks a built slide carries for entries in sequence, the entrances of the opening and closing slides and the typed terminal, build steps, count-up numbers and the checklist meter full as built (a table of `test_layout_rendering.py`), the timing names defined once in the page stylesheet and set by no layout or style (`test_motion_unit.py`, `test_style_tokens.py`), the built page in a real browser: the catalog loads without a script error, `#slide-<n>`, `ArrowRight` and `End` show the right slide, and no text lies outside its slide or is cut off by its box at 1600×900 with reduced motion (`test_page_in_a_browser.py`, the fit judged by the application's own `src/html/text_fit.js`, which the PowerPoint export uses too, its probe `tests/app/fixtures/page_probe.js`, test data never part of a build), and the reading for the PowerPoint export is the same in a small window with motion on as at 1600×900 with reduced motion (the same file); build steps and motion with motion on, the other keys and the phone view are not tested in CI (§ The application's tests, ADR-012), `*word*` and `**word**` emphasis in a title, a statement or a quote: the grammar's rows and the PowerPoint runs (`test_emphasis_unit.py`) and one page build (`test_emphasis.py`), the step in focus on the cycle and the pipeline (`test_focus.py`, `test_focus_unit.py`), the chart geometry, the text of a number and how end labels are spread (`test_charts.py`), stations and tracker (`test_talk_journey.py`), the tracker's tokens and the journey deck against the generated schema (`test_talk_journey_unit.py`) and a slide at an unknown station failing `pitch check` (`test_talk_journey_integration.py`), the slide library: `use:` slides resolve or are a finding, the default deck uses every entry but the open brief once and every layout but `brief` at least once (`test_library_unit.py`), `pitch library add` lifts a slide or refuses (`test_library.py`, fixtures in `tests/app/fixtures/library/`), three `use:` slides and the default deck built on real files with no working mark (`test_library_system.py`), every deck exports as an editable PowerPoint file made from its rendered page: every layout's example in one deck through one start of an installed browser, each text of its page live text inside its slide and the closed panels counted (`test_powerpoint_catalog_system.py`), through `pitch pptx` with a fake page reader the refusals that write nothing, the notices and the style order (`test_powerpoint.py`), the export's file interface on real files, never overwriting (`test_powerpoint_system.py`), the browser order per system, the default browser when none is found, and each export without a reading, with a fake start, opener and page service (`test_browser_unit.py`), the local page service over a real socket and a browser that is silent, closes before it answers or does not start (`test_page_service_system.py`), each malformed page reading refused and each kind of item read back from the general drawing (`test_page_reading_unit.py`), what the reading script reads from a page in an installed browser, in two styles (`test_page_reading_system.py`), a slide's pictures, brand marks and background read back with their alternative text (`test_powerpoint_pictures_unit.py`), and one deck with pictures, a mark and a backdrop through an installed browser (`test_page_export_system.py`), the per-layout drawings that no command calls and #183 removes, drawn in memory: the fit rule, text measurement, each style's look and each layout's drawing (`test_powerpoint_unit.py`), a PowerPoint file drafts a deck: where each slide lands and what the report names, in memory (`test_ingest_pptx_unit.py`), the refusals of `pitch import` (`test_ingest_pptx.py`) and one import on real files that checks, builds and exports back with a fake page reader (`test_ingest_pptx_system.py`), its invented .pptx files made by `pptx_factory.py` (ADR-009), a PowerPoint file is checked before it is sent: each rule and its boundaries on the file's facts in memory, the media, hidden slides, fonts and storyline (`test_pptx_preflight_unit.py`), the facts read from a .pptx and the exit code by the severity table (`test_pptx_preflight.py`), a missing file exiting 1 (`test_pptx_preflight_system.py`), each `pitch` verb outcome once end to end on real files in a temporary folder: build, one table of every verb's refusal (exit 1, nothing on stdout, why it stopped on stderr; wrong usage exits 2), check clean and with a finding, an unknown style refused by check and build for the same reason and the pack options read by check as by build, owners, schema, library list and add (on a copy of the library), pptx (with a fake page reader), the preflight exit code from the one severity table with the file's bytes unchanged, an import into a folder, and an import where the library and the settings cannot load, the default deck in both formats and settings that cannot be loaded stopping a check as they stop a build (`test_pitch_verbs.py`), version 1 of the public deck interface holds: a removed or tightened field (nested ones included), layout, style, default slide, verb, purpose, word budget or `fit` limit is a break and an addition never is, one synthetic row per rule over a pure comparison, the live interface against the frozen snapshot, and the frozen default deck passing the full check (`test_deck_interface_v1.py`, its frozen snapshot, deck and poster in `tests/app/fixtures/interface/v1/`, read by no other code), the shape of `src/` holds (`test_repo_shape.py`), the sample server answers requests (`test_main.py`, `test_log.py`) and takes its identity from the distribution holding the package (`test_main_unit.py`), every test carries exactly one kind and the run's YAML memo hands out fresh copies (`test_kind_markers.py`, the guard and the memo in `tests/app/conftest.py`). A module whose cases are of more than one kind is split by kind into `test_<behaviour>_<kind>.py` beside it (§ The application's tests). Counted by the 80% coverage gate for `src/` |
| `docs/adr/`, `AGENTS.md`, `CONTEXT.md` and the other documents | `.github/checks/` | the checks job, not a test |
| the PowerShell scripts as source: the Library/Runnable contract, the GraphQL budget, the engine boundary, the settings table | `.github/checks/` | the checks job, not a test |
| the size of the Python code: a module under `src/`, and every function's complexity, arguments and statements | `.github/checks/`; the `[tool.ruff.lint]` section of `pyproject.toml` | the checks job and the lint job, not a test |
| `.github/orchestrator/` — the scripts beside the module, and the whole repository as a project: a copy set up by `setup.ps1`, its full test command and every check, and the template-update Command (`update.ps1`) | `tests/journeys/` | Pester, on the fake GitHub |
| the orchestrator, its checks, workflows and skills | `tests/journeys/`, `tests/decisions/`, `tests/fakes/`, `tests/repository/`, `tests/evals/` | each folder's guide beside it: `tests/journeys/README.md`, `tests/repository/README.md`, `tests/evals/README.md` |

Each check, and what it guards, and each file of those last folders are mapped once, in the
Module Map of `TEMPLATE.md` (its checks, template tests and orchestrator journeys and decisions
rows).

The template owns those last folders: every project carries and runs them, and takes them
anew with the orchestrator (`.github/orchestrator/README.md` § Take a newer template).

`tests/conftest.py` holds the fixtures every pytest test shares (§ conftest.py).

## Running each kind

One command runs every test — pytest, then Pester — and is the command CI's `test` job,
the implement stage's verification and ship's local CI all run:

```bash
pwsh -NoProfile -File .github/orchestrator/test.ps1
```

It runs `uv run pytest --cov=src --cov-report=term-missing --cov-fail-under=80` first.
It ends with one line per runner: passed or failed, how long it took, and for Pester the
measured line coverage and the floor, and exits non-zero when either runner failed.

**The application** (pytest):

```bash
uv run pytest tests/app                                              # quick pass
uv run pytest tests/app --cov=src --cov-report=term-missing --cov-fail-under=80
uv run pytest -x tests/app/test_main.py                              # one file, stop on first failure
uv run pytest -m unit --collect-only -q                              # count one kind: unit, integration or system
```

The coverage floor is 80% (`--cov-fail-under=80`); the `test` job fails below it.

## The application's tests: kinds, mix, time, guards and rules

Which test a behaviour needs, at which level, and when a test is deleted is decided by
`.agents/skills/implement/REFERENCE.md` § Test Strategy; it applies here as written and is not
repeated. This section gives what that strategy is measured against in this project: the kinds,
the mix, the time budgets, the guards and the rules.

**Kinds.** Every test in `tests/app/` carries exactly one kind, set once per module with
`pytestmark = pytest.mark.<kind>`; the kinds and the guard that refuses a test with none or two
are defined once, in `tests/app/conftest.py` (`KINDS`), not in `pyproject.toml`. The first rule
that fits decides, in this order: **system** (`system`) when the test uses `tmp_path`, a socket
or a subprocess, or checks the repository's shape; **integration** (`integration`) when it
drives the command line `main(argv, files)`, over `FakeFiles` or real files; **unit** (`unit`)
otherwise, a decision on input already in memory or committed (fixtures, layout and page
source). A module whose cases are of more than one kind keeps its main kind and moves the
others, unchanged, into `test_<behaviour>_<kind>.py` beside it, which imports what both share
from the module.

**Mix.** The target is 70 % unit, 20 % integration and 10 % system cases, by case count. It is
a target, not a gate: no check enforces it. Count one kind with

```bash
uv run pytest -m <kind> --collect-only -q                            # once each: unit, integration, system
```

The three counts add up to the app total. Measured on #122: 859 unit (71.5 %), 278
integration (23.1 %) and 65 system (5.4 %) of 1,202 cases.

**Time.** Each case has the budget of its kind: 0.05 seconds for a **unit** case, 0.3 for an
**integration** case and 1 for a **system** case. Only these cases have a budget of their own:

- 3 seconds for the one case of `test_pitch_verbs.py` that starts a process of its own (settings
  that cannot be loaded stopping a check and a build, the only such case in the suite);
- 3 seconds for the case of `test_page_in_a_browser.py` that starts a headless browser once and
  walks the whole catalog, one slide per layout, in it, and 5 seconds for the one that starts it
  twice to compare two readings of the catalog;
- 3 seconds for the one case of `test_page_export_system.py`, which starts a headless browser
  once to export a deck with a poster, a WebP picture, a brand mark and a backdrop;
- 3 seconds for the first case of `test_powerpoint_catalog_system.py`, whose shared export builds
  the whole catalog, starts a headless browser once to read it, and writes and reads back the
  file; every other case that runs `pitch pptx` takes `fake_page_reader` of `building.py`;
- 3 seconds for the first case of `test_page_reading_system.py`, whose shared reading starts two
  headless browsers at the same time, one per style;
- 1.5 seconds each for four unit cases that check a whole catalog, a whole deck or the whole
  generated schema, and one that compares every layout's whole schema with version 1:
  `test_check.py::test_the_generated_schema_is_a_valid_draft_2020_12_schema`,
  `test_deck_interface_v1.py::test_the_live_interface_keeps_all_of_version_1`,
  `test_powerpoint_unit.py::test_a_drawing_uses_no_colour_or_font_of_its_own`,
  `test_powerpoint_unit.py::test_the_catalog_exports_every_title_text_and_note` and
  `test_talk_journey_unit.py::test_the_journey_deck_passes_the_generated_schema`.

The whole pytest run in CI with coverage has a budget of 20 seconds; measured on #169 it took
15.3 seconds on the CI runner, the slowest case 1.8 seconds (the catalog in a headless
browser). On #182, with every deck exported from its page, it took 19.0 seconds on the runner
that implements an issue, where `tests/app` alone took 19.2 before the change; the catalog
export took 1.3 of them. CI is the measure: a busy laptop can double the time. A case with a
budget of its own says why in its docstring. A new layout may add 0.5 seconds: 0.3 for its page
case in `test_examples.py`, and 0.2 for its slide in the catalog, which three browser cases
read, and in the library's default deck, which the four style cases and their shared reference
build. It adds no browser start.
CI reports the pytest runner's time on the full test run's per-runner summary line, and no test
asserts its time; time single cases locally with `uv run pytest --durations=0`.
Most of the run once went to parsing the same YAML and compiling the same layout templates again
in every command, so `tests/app/conftest.py` parses each YAML text and compiles each template
source once per run and hands the code under test a fresh copy; the code still calls
`yaml.load` and Jinja as it does in use.

**Guards.** Enough coverage is defined by behaviour, not by a percentage: the suite must fail
when one of these breaks. Each behaviour of each row, both halves where a row names two, was
broken once on purpose to see its guard fail (recorded in PR #137).

| Behaviour | Guard |
|---|---|
| Slides come out in deck order, in one offline file | `test_build.py`: `test_each_slide_is_a_section_with_its_number_and_title`, `test_a_two_slide_deck_builds_into_one_offline_html_file` |
| Each `pitch` verb outcome on real files: a page written, a refused build or pptx writing nothing, a check's exit code, owners, schema, library list and add, the preflight exit code, an import | `test_pitch_verbs.py`, one case per outcome |
| A wrong deck is refused, naming slide and field, and nothing is written | `test_check.py`: `test_a_malformed_deck_is_a_finding_not_a_crash`, `test_each_invalid_fixture_fails_naming_the_slide_and_field`, `test_a_deck_that_cannot_be_read_is_one_error_naming_the_file_and_the_cause`; `test_build.py`: `test_a_deck_without_meta_title_fails_and_writes_nothing` |
| `pitch check` refuses what a plain build refuses, and stops where the settings stop a build | `test_check.py`: `test_check_refuses_a_style_as_a_plain_build_does`; `test_pitch_verbs.py`: `test_check_prints_one_line_per_finding_and_exits_1`, `test_check_and_build_refuse_an_unknown_style_for_the_same_reason`, `test_check_reads_the_pack_options_as_build_does`, `test_settings_that_cannot_be_loaded_stop_a_check_as_they_stop_a_build`; `test_check_system.py`: `test_check_and_build_refuse_a_deck_whose_poster_cannot_be_read` |
| Every layout folder is a layout, builds its example as a page, passes the check and refuses its `RULES` rows | `test_layouts_unit.py`: `test_every_layout_folder_holds_an_example_of_its_own_layout`; `test_examples.py`: `test_the_example_of_a_layout_builds_and_shows_its_text`; `test_layout_rules.py`: `test_the_example_of_each_layout_passes_the_check_with_no_finding`, `test_a_slide_that_breaks_its_layout_is_one_finding_naming_slide_layout_and_field` |
| The default deck's slide markup is the same in every built-in style, and the PowerPoint file is made from it; only the style changes; each built-in style sets every contract token | `test_examples.py`: `test_a_built_in_style_builds_the_default_deck_with_the_default_markup`; `test_styles.py`: `test_a_built_in_style_sets_every_contract_token` |
| The page carries every style; a style that fails contrast is refused | `test_build.py`: `test_a_built_deck_holds_every_style_and_starts_in_meta_style`, `test_a_style_failing_contrast_on_a_gradient_fails_the_build` |
| A brand pack from outside the tree adds its style and marks | `test_brand_packs_system.py`: `test_a_deck_builds_in_the_packs_light_and_dark_style_from_outside_the_tree` |
| A draft marks open slides; `--final` refuses while one is open | `test_open_slides_unit.py`: `test_a_slide_is_open_when_a_draft_a_review_or_a_brief`; `test_open_slides.py`: `test_a_draft_build_marks_the_open_slides_and_leaves_the_final_one_clean`; `test_pitch_verbs.py`: `test_a_final_build_refuses_open_slides_one_line_each_writing_nothing` |
| The talk journey lights the right station | `test_talk_journey.py`: `test_each_station_slide_lights_its_own_station_with_earlier_passed_and_later_upcoming` |
| A clip up to the limit is inlined, a larger one linked | `test_media_unit.py`: `test_a_clip_of_exactly_the_limit_is_inlined_as_a_data_uri`, `test_a_clip_one_byte_over_the_limit_is_linked_by_its_path_with_its_notice` |
| Deck text is escaped; an unsafe link is refused | `test_build.py`: `test_slide_text_is_html_escaped`; the two link rows of `closing` in `RULES` (`test_layout_rules.py`) |
| The schema rejects what the check rejects | `test_check.py`: `test_the_generated_schema_rejects_each_invalid_fixture` |
| A layout file that changes is read again in the same process | `test_contract_system.py`: `test_a_layout_file_that_changes_is_read_again_in_the_same_process` |
| The default deck uses every library entry that is not open once, every layout but `brief` at least once, and carries no working mark | `test_library_unit.py`: `test_the_default_deck_uses_every_final_library_entry_exactly_once`, `test_the_default_deck_uses_every_layout_but_the_brief_at_least_once`; `test_library_system.py`: `test_the_default_deck_builds_with_no_working_mark` |
| A big number fits half the slide; one too long to fit is a finding | `test_layout_rendering.py` and `test_layout_rendering_unit.py`, the bignum cases; `test_check.py`: `test_a_bignum_value_fits_or_is_one_finding_naming_slide_and_field` |
| A `use:` slide takes the entry's fields with its own replacing them; an unknown `use` names the kind's entries | `test_library_unit.py`: `test_a_use_slide_takes_the_entry_s_fields_with_its_own_replacing_them`, `test_a_use_naming_no_entry_or_a_resolved_slide_that_fails_is_one_finding`; `test_library_system.py`: `test_three_use_slides_build_with_an_overridden_title_and_list` |
| A preflight rule finds what it names, at the size limit and the word budget's boundaries; the exit code follows the severity table | `test_pptx_preflight_unit.py`: `test_each_rule_is_one_finding_naming_the_slide_and_what_is_wrong`, `test_a_file_over_the_size_limit_warns_naming_both_sizes`, `test_a_shown_slide_over_its_purpose_s_word_budget_is_an_error`; `test_pptx_preflight.py`: `test_the_exit_code_follows_the_severity_of_the_findings` |
| Version 1 of the deck interface: a removed or tightened field, layout, style, default slide, verb, purpose or limit fails; an addition passes; the frozen default deck still passes the full check | `test_deck_interface_v1.py`: `test_a_removal_or_tightening_is_one_break`, `test_an_addition_or_widening_is_no_break`, `test_the_live_interface_keeps_all_of_version_1`, `test_the_frozen_default_deck_passes_the_full_check` |
| The page loads without a script error, `ArrowRight`, `End` and `#slide-<n>` show the right slide, and no catalog text lies outside its slide or is cut off at 1600×900 with reduced motion | `test_page_in_a_browser.py`: `test_the_catalog_page_loads_moves_and_fits_its_text_in_a_browser` (each half broken once on purpose: an oversized text, a script error and a dead `ArrowRight`, recorded in the PR of #166) |
| Every text the page shows of every layout's example is live text in the PowerPoint file, in a shape inside its slide | `test_powerpoint_catalog_system.py`: `test_every_text_the_page_shows_is_live_text_inside_its_slide` (broken on purpose for #182: a text the reading leaves out, a shape moved off its slide) |
| Of `tabs` and `cycle` only the open panel is in the PowerPoint file, with one line per slide counting the others | `test_powerpoint_catalog_system.py`: `test_only_the_open_panel_is_in_the_file_and_the_closed_ones_are_counted` (broken on purpose for #182: no notice, every panel shown) |
| Without `--style` an export reads the page in `meta.style`, then `start_style`, then the default | `test_powerpoint.py`: `test_without_style_the_export_follows_meta_then_the_setting_then_the_default` |
| An exported deck has its title in the title placeholder, its kicker inside the slide in the style's Office font, and its notes | `test_page_export_system.py`: `test_a_deck_is_exported_from_its_page_in_a_browser` |
| In a file made from the page, an SVG poster, a WebP picture and a brand mark are raster pictures inside their slide, a picture has the page's crop, and both have alternative text | `test_page_export_system.py`: `test_a_deck_is_exported_from_its_page_in_a_browser`; `test_powerpoint_pictures_unit.py`: `test_a_picture_is_at_its_place_with_its_crop_and_alternative_text`, `test_a_mark_is_drawn_in_the_page_s_paint_order` |
| A slide with painted backdrop layers has one background picture, stored once, and any other a native background | `test_powerpoint_pictures_unit.py`: `test_a_backdrop_is_the_slide_s_background_stored_once_and_no_shape`, `test_a_slide_without_layers_keeps_its_native_background`; `test_page_export_system.py` |
| A picture or brand mark the browser cannot decode writes nothing | `test_powerpoint.py`: `test_a_refused_export_writes_nothing_and_says_why` |
| Each kind of item in a page's reading is written natively and read back, in paint order, under unique names; a slide without a title keeps no placeholder | `test_page_reading_unit.py`, one case per kind |
| The reading holds what the page paints, as the author wrote it, and names it the same in two styles; a path with relative commands, as Firefox gives it, is the same path | `test_page_reading_system.py` |
| The page service answers only under its random path and stops after one result | `test_page_service_system.py`: `test_the_service_answers_only_its_path_and_stops_after_one_result` |
| Without an installed browser the default browser reads the page, and it is never tried after an installed one failed | `test_browser_unit.py`: `test_without_an_installed_browser_the_default_browser_reads_the_page`, `test_an_export_without_a_reading_writes_nothing_and_says_what_to_do` |
| The page reads itself the same in any window, with motion on, and then says that the tab can be closed | `test_page_in_a_browser.py`: `test_the_catalog_reads_the_same_in_a_small_window_with_motion_on` |
| An export without a browser, without an answer or with a malformed reading writes nothing | `test_browser_unit.py`: `test_an_export_without_a_reading_writes_nothing_and_says_what_to_do`; `test_powerpoint.py`: `test_a_refused_export_writes_nothing_and_says_why`; `test_page_reading_unit.py`: `test_a_malformed_reading_is_refused_naming_what_is_wrong` |
| A browser that closes before it answers is reported at once, and one that stays silent at the limit | `test_page_service_system.py`: `test_a_browser_that_closes_before_it_answers_is_named_at_once`, `test_a_browser_that_says_nothing_in_time_is_no_answer` |
| An export of a text the page does not show whole, or of a picture or clip that cannot be read, writes nothing and names each; closed panels are counted after the summary | `test_powerpoint.py`: `test_a_refused_export_writes_nothing_and_says_why`, `test_a_deck_is_written_as_one_pptx_and_its_summary_printed`; `test_page_reading_system.py`: `test_a_text_the_page_does_not_show_whole_is_read_with_its_problem`, `test_the_panels_the_page_keeps_closed_are_counted_on_their_slide` |
| A built page never holds the reading script | `test_build.py`: `test_a_built_page_does_not_contain_the_reading_script` |
| The repository keeps its shape | `test_repo_shape.py` |

**Accepted gaps.** Each layout's example is built in the default style only, and the default deck
is built in all four built-in styles. A layout the default deck leaves out, today only the brief,
can break in one other style without CI noticing.

The PowerPoint file is made from the page in CI for the catalog in the default style only. No case
exports the default deck in each built-in style, which would cost a browser start per style. The
slide markup is the same in every style, and the reading's names are compared in two of them, but a
text that no longer fits in one other style's Office fonts shows only when someone exports it. The
stroke, fill or arrow of a single layout has no guard of its own in the file either: the kinds of
item have (`test_page_reading_system.py`, `test_page_reading_unit.py`).

**Not tested in CI.** The page is walked with reduced motion at 1600×900 only
(`docs/adr/ADR-012-no-browser-in-ci.md`). Build steps and motion with motion on, the keys other
than `ArrowRight` and `End`, and the phone view are checked locally in a browser, so the list
holds no guard for them; CI checks only what a build writes for motion: the marks a built slide
carries (`test_layout_rendering.py`) and the timing names of the page stylesheet
(`test_motion_unit.py`). Without a browser the browser tests skip and say why; on a GitHub-hosted
runner (`RUNNER_ENVIRONMENT=github-hosted`), where every pull request check runs, they fail
instead.

**Rules.** The standard is `.agents/skills/implement/REFERENCE.md`: its coding principles, its
rules for a test, its fixture and table conventions and its rule that every test traces to an
acceptance criterion apply here as written and are not repeated. What several test files share
(the deck build, the file fake, the slides of a page, the invented brand packs: `pack_files`,
`dressing_files`, `write_pack`, the catalog, the installed browser and the fake page reader) is in `tests/app/building.py`.

## conftest.py — Shared Fixtures

`tests/conftest.py` defines fixtures available to every test in the suite. Add project-wide fixtures here; keep module-local fixtures in the test file itself.

**`reset_logging` (autouse=True)**
Clears logging state between every test — prevents handler accumulation when tests run in the same process. This fixture runs unconditionally; never disable it.

**`shipped_config` (autouse=True)**
Points `Settings` at the committed `pitch.yaml` alone and rebuilds `src.config.settings`, so a user's own `pitch.local.yaml` (their brand pack, their start style) never changes what a test builds. `tests/app/test_settings.py` tests the files themselves.

**`mock_settings` (on demand)**
Overrides pydantic-settings values via `monkeypatch` to prevent tests from reading `.env` from disk:

```python
def test_something(mock_settings):
    # settings.log_profile == "TEST"
    # settings.google_api_key == "test-key"
    ...
```

Use `mock_settings` in any test that exercises code paths gated on `Settings` fields. Do not load real `.env` values in tests — that breaks CI on clean runners.

## Fixture Patterns

**`monkeypatch` for env vars and module state**
`monkeypatch` is the standard way to swap config values, environment variables, and module-level singletons for a single test:

```python
def test_with_custom_env(monkeypatch):
    monkeypatch.setenv("PORT", "9000")
    monkeypatch.setattr("src.config.settings.log_profile", "DEBUG")
    ...
```

Prefer `monkeypatch` over `unittest.mock.patch` for settings overrides — the attribute is restored automatically after the test.

**Mocking at system boundaries only**
Per the `implement` skill: mock only at system boundaries — external APIs, databases, `datetime.now`, and filesystem I/O. Never mock internal collaborators. Tests that mock collaborators pass without proving behaviour.

```python
# ✅ Mock at the HTTP boundary
def test_handler_returns_200(monkeypatch):
    # patch the external call, test through the real handler
    ...


# ❌ Mock an internal collaborator
def test_handler(monkeypatch):
    monkeypatch.setattr("src.main.SomeInternalHelper", FakeHelper)
    ...
```

**`tmp_path` for filesystem tests**
Use pytest's built-in `tmp_path` fixture for tests that write or read files. Never write to the repository root or a hardcoded `/tmp` path — it races when tests run in parallel.

## Test Naming and Structure

- Test files: `test_<behaviour>.py` in `tests/app/`. Every test file name is unique across the test folders: pytest imports them by name
- Test functions: `test_<behaviour>` — describe what the test asserts, not what it calls
- Group related tests in a class only when shared setup (e.g. a `setup_method`) justifies it; otherwise use plain functions

```python
# ✅ Describes behaviour
def test_order_total_includes_tax(): ...


# ❌ Describes a call
def test_order_total(): ...
```

## Parametrize for Data-Driven Tests

Use `@pytest.mark.parametrize` when the same assertion applies across multiple inputs:

```python
@pytest.mark.parametrize(
    "profile,level",
    [
        ("DEBUG", logging.DEBUG),
        ("INFO", logging.INFO),
        ("TEST", logging.WARNING),
    ],
)
def test_log_level_from_profile(profile, level, monkeypatch):
    monkeypatch.setattr("src.config.settings.log_profile", profile)
    ...
```

Avoid copy-pasting similar test functions — parametrize instead.

## The local gate

Five commands, all clean, before any push — the last runs every check, as the checks job does:

```powershell
pwsh -NoProfile -File .github/orchestrator/test.ps1 ; uv run ruff check . ; uv run ruff format . ; uv run pyright
Get-ChildItem .github/checks -Filter 'check-*.ps1' | ForEach-Object { pwsh -NoProfile -File $_.FullName }
```

Self-review is not a gate. It approved two changes CI then rejected (#154, #192): a
reviewer reads the diff, it never executes it.
