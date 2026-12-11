# Changelog

All notable changes to cinematic-deck. Format follows Keep a Changelog, versions follow SemVer.
Start small, then expand: every version ships only what was built, rendered and checked.

## [Unreleased]
Next up: PA-62 and PA-75 on a real LikeC4 model, PA-69 live explorer, PA-79 embedded fonts, PA-80 offline test, PA-63 editable PowerPoint, then PA-10 (business case waterfall).

## [0.9.1] · 2026-12-11

### Added
- **Family names** in `references/brand-atw.md`: everything builds forward on "<thing> that Works" (Architecture that Works, Project that Works, `agent-that-works`).
- **The Needle**, the mark of `agent-that-works`, the GitHub App the agents act through: its rules (teal point up and to the right at the king spoke's 45°, inside the ring, centred), proportions, three cuts by size, colours, the light page trade-off and the real-pixel check, in `references/brand-atw.md`.
- **`agent_mark(size, cut)`** in `patterns/_macros.html`: the Needle drawn from theme tokens for slides where the agent acts.
- Plan item PA-82: bring the Needle into the design system beside the helm.

## [0.9.0] · 2026-12-06

The second research report (LikeC4 building blocks and an evidence-calibrated Pitch Anything) is in the plan as R2, with its recommendations split between pitch-anything and the architecture repository (AR-1 to AR-6). `verify.py` passes: catalog 0 errors with 33 layouts, the LikeC4 test deck 0 errors, the storyline skeleton clean apart from its TODOs.

### Added
- **C4 zoom morph** (PA-02). Neighbouring c4 slides morph the boxes they share, and a context box into the boundary of the next slide, with the View Transitions API. Off under reduced motion and in browsers without it; `morph: false` opts out. Tested in Chromium in both directions.
- **Adoption rings** on c4 boxes: adopt, trial, assess and hold as border style, glyph and word, never colour alone; dotted arrows for flows that are not allowed.
- **`bricks` layout**: a catalogue of approved building blocks with ring, technology, use cases and limits, generated from LikeC4 elements that carry a brick id, or listed by hand.
- **`objections` layout**: two or three fair challenges, the answer and its evidence on click (support, then refute), and the trade-off chosen on purpose.
- **Storylines** (`library/storylines/`, `new_deck.py --storyline`). The first is STRONG in 20 minutes, recalibrated: 12 slides with timing and the speaker's move for each, Klaff's cadence without the parts that do not survive the evidence.
- **LikeC4 slide generator** (`integrations/likec4/pitch-slides.generator.ts`) for `likec4 gen pitch-slides`, so the bridge reads a shape we control. Dynamic views become numbered steps.
- **Evidence grading** in `references/storytelling.md`: which claims from the report are established and which to verify before they reach a slide.

### Changed
- Every layout's `source` accepts `{text, url, date}`; layout field types share the central type check.
- `verify.py` also scaffolds and checks every storyline.

## [0.8.0] · 2026-12-06

One deck, several looks and formats, and one place that defines them. Decisions D-1, D-3 to D-7 from Yannic are recorded in the plan. `python scripts/verify.py` passes (catalog 0 errors in both the Architecture that Works and the Neutral style), and the end-to-end tests pass.

### Added
- **Styles** (`design/styles.yaml`). Every deck carries all its looks in one HTML: Architecture that Works and Neutral, each in dark and light. Readers switch live with the HUD buttons, the keys M (light or dark) and S (style), or `?style=neutral&mode=light`; the choice is remembered per browser. Same layout and text in every style.
- **Neutral style**: `neutral-light` and `neutral-dark`, brand-free (white or charcoal, one restrained blue, no grid, grain or glow).
- **Purposes** (`design/purposes.yaml`): hook, keynote, story, briefing, decision, comparison, analysis, project-summary and reference, each with a word budget, a chunk cap and a density. Reading purposes render complete and step the type down one notch. Set `meta.purpose` or `purpose:` per slide.
- **Central structure** (`design/slide.yaml`). The fields every slide can carry: `purpose`, `takeaway`, `source` (a string or `{text, url, date}`, rendered on every layout), `status`, `owner`, `updated`, `tags`, plus the existing ones. Checks are strict: an unknown field is an error on every slide. `scripts/schema.py` generates `schema/deck.schema.json` so editors validate while you type; new decks point at it.
- **PowerPoint export**: `export.py --pptx` (and in Deck Studio) gives one 16:9 slide per deck slide with speaker notes, titles in the outline and alt text. `--style` and `--mode` export in any look.
- **Claude design system adapter** (`scripts/ds_claude.py`, `design/adapters/claude-design-system.yaml`). Reads the Architecture that Works design system's own `tokens.json` in place (`meta.design_system: claude:<slug>`, a folder, or later a git tag). Themes `deep-water`, `chart-room` and `night-watch` pass the contract and contrast.
- **LikeC4 bridge** (`scripts/likec4.py`). A c4 slide can take its boxes, boundary and arrows from a LikeC4 view (`model: {likec4, view}`), keep LikeC4's layout, and link the live docs as its source. Sample model with slide views in `examples/likec4/model.c4`. Tested on a hand-written stand-in export until a real one is run (PA-62).
- **`scripts/verify.py`**: every check in one command, also what CI runs. **`docs/EXTENDING.md`**: how to add a theme, a style, a layout, a field or a purpose.

### Changed
- Contrast is checked for every style a deck can switch to, not only the one it opens in.
- C4 container views: narrow boxes grow taller, tech tags drop the repeated kind, the source sits in the legend line.
- `ghost.py` reads `takeaway` when a slide has one.

### Removed
- The generated light copy of the catalog; the style switch replaces it.

## [0.7.0] · 2026-12-06

Tier 1 complete. All 10 tier 1 concepts are covered, the catalog has 31 patterns at 0 errors, all 31 library snippets pass, all three themes pass contrast, and the end-to-end tests pass (studio 14 of 14, events 11 of 11).

### Added
- **Implementation plan** (`docs/IMPLEMENTATION-PLAN.md`). Every recommendation from the research, the reviewer and the earlier changelog ideas in one table: source section, acceptance criteria, owner and status. Four open decisions (D-1 to D-4) and the migration steps are listed for Yannic.
- **`c4` pattern.** Context and container views with verb-labelled arrows, a trust boundary, tech tags, a legend and the request flow numbered one click at a time. The layout is computed at build time (`c4_layout`): edges are clipped to box borders and labels are sized to the gap they sit in. Phones get a list of boxes and flows.
- **`trend` pattern.** An annotated line chart drawn at real pixel size: grey context lines, a focal series, direct end labels, a target line and an event marker that appear on click, a crosshair tooltip, a legend for two or more series and a hidden data table for screen readers.
- **`scorecard` pattern.** Three or four KPIs with a plain-language name, the number, a delta against target shown as shape plus label, a sparkline and a strip that explains the one off-track metric.
- **`hook` pattern** with three variants: `full-bleed` (picture with scrim), `split` (thesis plus tension metric) and `artifact` (a live terminal).
- **Chart engine** in `deck.js`: nice ticks that always cover the data, number formatting, ResizeObserver redraws.
- **Contrast check** (`scripts/contrast.py`). 13 token pairs against WCAG (text 4.5:1, marks 3:1), wired into `tokens.py validate` and `check.py`.
- **`library.py search`** by text, concept, audience, profile and tier. Five new snippets (C4 context, annotated trend, scorecard, split hook, live artifact hook).
- **`asset()`** inlines a local image as a data URI, so decks stay one file.

### Changed
- Light themes darkened where they failed contrast: chartroom accent `#119E8E`, faint `#627084`, warning `#C38700`; studio accent `#C84C28`, faint `#6F7582`, warning `#B37A00`. The stand-in design system tokens follow.
- Visually hidden text (`.sr`) moved into the engine and is skipped by the layout checks.

### Fixed
- C4 labels sat on top of boxes because `.f` owns `transform`; labels now use the `translate` property. Container boxes narrow so every edge label has room.
- Trend lines ran off the plot when the top tick fell below the data maximum.

## [0.6.0] · 2026-12-06

Research integrated. The deep research report (`research/report.md`) now drives the rules, the motion, the tokens and the backlog. The catalog has 27 patterns at 0 errors, all 26 library snippets pass the checks, and the end-to-end tests pass (studio 14 of 14, events 11 of 11).

### Added
- **Principles v2** (`references/design-principles.md`). Ten principles, each with its evidence strength and the check that enforces it. Behavioural priming, ego depletion, the triune "croc brain" and frame stacking are quarantined. `references/storytelling.md` records an adopt, adapt or avoid verdict per framework. `references/sources.md` holds the bibliography. The review rubric is rewritten around the evidence (17 items, including manipulation as a blocker).
- **Two profiles**, set with `meta.profile` or per slide with `profile:`. **exec-brief** (answer first, action titles, sourced exhibits) and **stage-keynote** (billboard type, broadcast-safe margins, invisible structure). Every slide is stamped with its profile.
- **New checks.** `action-title-long` and `label-title` (exec-brief titles are full-sentence takeaways of 15 words or fewer), `stage-words` (12 or fewer on stage), `agenda-on-stage`, `chunk-cap` (about four chunks, Cowan), `missing-source` on numeric exhibits, `weak-close` (an error for ending on thanks or questions), `pattern-brand-leak`. Word budgets can be set per pattern.
- **`scripts/ghost.py`** prints only the titles, for Minto's horizontal logic test.
- **Concept registry v2.** 27 concepts ranked and tiered by the research backlog, each with its job, evidence, recommended variants and open gaps. Coverage now reports by rank: tier 1 is 7 of 10 covered.
- **Patterns** (27). `execsummary` (the whole argument on slide 2; renders complete on entry) and `options` (a criteria matrix with drawn full, half and empty marks plus a label, never colour alone; the recommended column lifts on the presenter's click; the trade-off is required, so a straw-man matrix cannot pass).
- **Token contract v2.** Status colours, focus ring, colour-blind-safe chart palettes (grey context, Okabe-Ito focal, sequential, diverging centred on light grey, never red against green) and motion tokens. All of them are optional, and their defaults are injected into every build. `scripts/lint_patterns.py` fails raw colours and named fonts in patterns.
- **Source lines** (`source:` on stats, bignum, execsummary, options) get their own band above the signature.
- **`library.py validate`** checks every snippet in CI.

### Changed (the motion audit)
- Reveal on entry is now 280 ms, with stagger capped at 40 ms per item and 250 ms in total (was 1 s with 120 ms per item). Dense exec-brief slides render complete.
- **Retired.** Typewriter on content (it stays only for terminal input), autoplay on pipeline and flywheel, the spinning helm and ring, the flowing rail, and grain jitter (the grain is now still). The Ken Burns drift runs only on stage-keynote slides.
- **Click paced.** Pipeline and flywheel advance one stage per click, with completed stages kept visible and the next ones dimmed. A question's answer line waits for a click. The scr pattern shows the situation on entry and dims it when the action lands.
- Count-ups only on stage-keynote hero numbers, at most 400 ms. exec-brief shows the final number at once.
- The drift talk is now `stage-keynote`. It passes with 0 errors, but has 11 warnings that say it is still written like an internal deck (see the review notes in the reply).

### Fixed
- An unquoted comma in the canvas example; screen-reader-only text was counted as clipped by the checks; the "fair" score glyph was missing from the slide font (marks are now drawn in CSS).

### Not verified
- The report dates some browser milestones after mid 2026 (CSS scroll-driven animations Baseline in October 2026) and quotes vendor pricing. Neither was independently verified here. Nothing in the engine depends on them yet.

## [0.5.0] · 2026-12-06

Research ready. The toolkit is now the `pitch-anything` repository (local git, ready to push). It consumes the design system from outside, has a concept registry and slide library that mirror the deep research brief, and an intake path from report to patterns. The catalog has 25 patterns at 0 errors, and the drift talk is at 0 errors, 0 warnings.

### Added
- **Repository**. Renamed to pitch-anything, under git with one commit per slice and version tags. `.github/workflows/ci.yml` runs token validation, the catalog and example checks, library coverage and both end-to-end tests, and keeps screenshots as artifacts. CI has not run yet; it will on the first push.
- **Design system as an external source** (ADR 2). `design/contract.yaml` (contract v1) lists the tokens decks need as W3C DTCG paths mapped to CSS custom properties: surfaces, text, accent, lines, atmosphere, type, radius, terminal, and reserved chart and motion tokens. `scripts/tokens.py` validates and converts a theme's token file, resolving aliases and DTCG colour objects. Decks set `meta.design_system` to a path or `git+<url>@<tag>` (shallow cloned once into a cache) or use `PITCH_DESIGN_SYSTEM`. `check.py` reports contract breaks per token. The studio's style picker lists the design system's themes. `examples/design-system` stands in for the real repo.
- **Concept registry** `library/concepts.yaml`. 24 concepts from the research brief, each with its arc, patterns and coverage status.
- **Slide library** `library/snippets/<concept>/<variant>.yaml` with metadata (audience, minutes, data needs, evidence, source). `scripts/library.py` can `list`, `show`, `add` (pull into a deck), `harvest` (save a slide from any deck) and report `coverage`. 24 snippets are seeded. The studio's New slide menu offers the library first.
- **Patterns** (25). `scr` (situation, trigger, action), `roadmap` (now, next, later by workstream with milestones), `decision` (the ask, who and by when, options with the recommendation, if yes and if no), `issuetree` (root question, MECE branches, cause lit) and `profile` (personal intro with three real numbers that count up).
- **Pattern CSS lives next to its template** (`patterns/<name>.css`, bundled by the build). `scripts/new_pattern.py` scaffolds template, CSS and example and links the pattern to its concept.
- **Research intake**. `research/INTAKE.md` maps each section of the report to files and sets a definition of done per concept. `agents/pattern-builder.md` lets concepts be built in parallel by subagents.
- **ADRs** `docs/adr/`. YAML is the source of truth, the design system stays external, and the studio is event driven.
- **Check** `over-footer`: text running into the footer signature is now an error (it slipped past on an early scr layout).

### Changed
- The shared heading block is sized from the slide scale instead of 62 characters of the base font, so titles no longer wrap early on wide slides.
- The skill is now named `pitch-anything`. Step 3 prefers proven snippets, and the skill explains how to use the external design system and how to harvest good slides.

### Still missing (waiting for the research)
Budget and business case, risks and mitigations, strategy on a page, backup and appendix. Trend and scorecard metrics, options matrix and current versus target state are only partly covered. Chart patterns will follow the research's visualisation guidance.

## [0.4.0] · 2026-11-26

Event-driven. Nothing polls: the browser subscribes to one event stream, files are watched with OS events, and the studio subscribes to the GitHub repository's events instead of asking the API. Verified by `tests/events_e2e.py` (11 of 11) against a stand-in GitHub remote with signed deliveries in GitHub's format. `tests/studio_e2e.py` still passes 13 of 13.

### Added
- **Event stream** `/api/events` (server-sent events). It carries `state` (new HTML is ready, with the reason: studio, disk, github, engine), `render` (thumbnails and VM measurements are ready) and `activity` (GitHub and system notes). The browser makes zero API requests while idle (was one every 2 seconds) and catches up once after a reconnect.
- **OS file events** through watchdog. They cover deck.yaml and the engine, patterns and themes, so editing a pattern re-renders the open deck live. Without watchdog the studio falls back to a local stat loop. An edit made in another editor now shows up in about 0.5 seconds (was up to 2 seconds plus a full re-render).
- **GitHub subscription**. `studio.py deck.yaml --github` runs `gh webhook forward` for push, pull_request, pull_request_review, pull_request_review_comment and issue_comment. That is an outbound connection, so nothing is exposed. Deliveries to `/api/github` are verified with HMAC-SHA256 (a bad signature gets 401) and answered at once, with rendering afterwards.
  - A push that changes the deck on your branch is pulled (fast forward only) and re-rendered, with a toast naming who pushed.
  - If you have unsaved studio work at that moment, it is flagged in the feed, never pulled over your work.
  - Review and issue comments that mention "slide N" get a Go to slide button. Pull requests show up with a link.
- **Activity panel** in the studio with the live feed, Commit and push, and Pull.

### Fixed
- The file watcher ignored read-only notifications (opened, closed without writing). Rendering reads the templates, so reads were setting off rebuild loops.
- An event field named `kind` clashed with the bus's own argument, which crashed webhook handling.
- The studio now waits for the engine API in the iframe rather than the `#deck` element, which the browser also exposes as `window.deck`.
- The deck HTML is written atomically, so a loading iframe never sees half a file.
- A pull no longer causes a second rebuild when the watcher sees the same change.
- Checkboxes with an "on" default (`mark`) show as checked.

### Notes
- GitHub describes webhook forwarding as meant for development and testing, which fits a local editor. For a team-wide setup, point a real repository webhook at a hosted studio with the same secret and endpoint.
- Install once: `gh extension install cli/gh-webhook`.

## [0.3.0] · 2026-11-26

Deck Studio. A PowerPoint-like editor where every action is written back to deck.yaml, with slides re-rendered headless in the VM for feedback. Verified by a 13-step end-to-end test driven with a real mouse (`tests/studio_e2e.py`, 13 of 13 passing).

### Added
- **Deck Studio** (`scripts/studio.py` and `studio/`). A local web server plus an editor with a thumbnail rail, a stage, an inspector and a toolbar.
  - Click a region to select it. Drag to move, use the eight handles to resize. Snapping covers the grid, the slide centre and the edges and centres of other boxes, with live guides (Alt turns it off). Arrow keys nudge (Shift for bigger steps), Delete removes, Ctrl+Z and Ctrl+Shift+Z undo and redo.
  - The inspector is generated from each pattern's parameter contract. Lists and maps are edited as YAML, element fields as typed controls, and selected boxes as x, y, w and h in percent.
  - New slide offers every pattern (seeded with its example) and eight canvas layouts. Insert adds text boxes, shapes, placeholders and the mark.
  - The style picker switches the theme. Check runs the layout checks at desktop and phone size and badges the thumbnails. Export makes a PDF in the current style or any other, without touching deck.yaml. Preview plays the motion. Present opens the deck.
  - VM feedback. After every edit the changed slides are rebuilt and rendered headless. That render becomes the thumbnail and the measured box shown in the inspector ("Rendered in the VM · x y w h · overflows N px").
  - Edits made to deck.yaml in any editor appear in the studio within two seconds.
- **Boxes**. Every pattern names its movable regions (`data-box`). A slide's `boxes: {text: {x, y, w, h}}` places them in percent of the slide on screens wider than 760px. Phones keep the automatic layout.
- **Canvas pattern** (20 patterns). A freeform slide with text (8 styles), shapes (rect, round, ellipse, diamond, arrow, line, with fill, stroke, dash, label and rotate), placeholders (title, subtitle, body, picture, quote, chart, shown dashed with a prompt in the studio and hidden when empty in the deck), images and the mark. Every element can reveal on entry or step as a fragment. On phones it reflows into one readable column, or set `phone: scale`.
- **Canvas layouts** (`patterns/canvas.layouts.yaml`). blank, title, title-content, two-content, comparison, picture-caption, section and diagram, like PowerPoint slide layouts.
- **`measure.py`** renders slides headless and prints every region's box. `--pin` writes them into deck.yaml, which freezes the automatic layout for fine tuning.
- **`export.py`** writes a PDF (one 16:9 page per slide, every build step shown, `--theme` for another style, `--png` for images). The engine also has a print mode, so Ctrl+P from the browser prints the same way.
- **Checks** for boxes: `bad-box` (static), `box-overflow` and `box-offslide` (rendered), and `empty-placeholder`.

### Notes
- The studio rewrites deck.yaml in a stable format (block style, literal notes, boxes on one line). Leading comment lines are kept, other comments are not. Every save is in the undo history.
- The PDF is delivered as a toast link rather than a pop-up, so pop-up blockers cannot stop it.

## [0.2.0] · 2026-11-26

Full library and the review loop. Catalog and drift talk both at 0 errors at desktop, laptop and phone.

### Added
- **Patterns** (11 more, 19 total). agenda, bignum, cards, chapter, compare, cycle (tappable flywheel on a turning ring), pipeline (tappable flow with a travelling token), quote, tabs, terminal (types commands, prints output), timeline.
- **Themes** `atw-chartroom` (light, print and bright rooms) and `studio` (neutral, outside the brand), plus `_template.css`.
- **Scripts**. `catalog.py` builds the catalog deck from the pattern headers and regenerates `references/patterns.md`; `review.py` prepares a review round (build, check, screenshots, motion strip of the busiest slide, REVIEW.md with rubric and output contract); `new_deck.py` scaffolds a three act deck where every TODO is a check error.
- **Agent loop**. `SKILL.md` runs brief, storyline, pattern mapping, build and check until clean, then review rounds with a fresh reviewer agent (`agents/reviewer.md`) until `ship` or three rounds, then publish.
- **References**. design principles (story, rhythm, motion grammar), authoring guide, engine API with how to add a pattern, brand guide, review rubric.
- **Checks**. Placeholder TODOs are errors. Density counts interactive patterns as one detail at a time (`one_at_a_time` in the pattern header).
- **Example** drift talk taken through the full loop: three review rounds with a fresh reviewer agent each time (fix 74, fix 84, ship 90). Log in `examples/drift-talk/REVIEW-LOG.md`. Now 10 slides using quote, pipeline, bignum and compare.
- **Rubric** item 10 sharpened from review findings (nothing the speaker must hold back may appear on a timer).

### Fixed
- `[hidden]` now always wins over component display rules (hidden tab panels and stage details took up space; check reported 483px overflow).
- Flywheel centre label no longer covers the nodes (check reported overlap).
- Pattern examples with commas inside YAML flow maps are quoted (check reported unknown keys).
- Big number label column no longer wraps word by word; pipeline stage names larger; terminal text larger.

## [0.1.0] · 2026-11-26

First working slice. One deck built end to end and passing all checks.

### Added
- **Engine** (`engine/deck.css`, `engine/deck.js`). Native scroll-snap stage that swipes on phones, keys and tap zones on desktop, fragments with an auto build when you swipe in, hash deep links (`#slide-3`), progress bar, controls, overview (O), speaker notes (N), fullscreen (F), idle-hiding controls, film grain, vignette and a slow Ken Burns drift on backgrounds.
- **Motion grammar**. `.r` reveals on entry with a stagger (`data-i`) in five flavours (rise, blur, wipe, fade, zoom, left), `.f` fragments step by step, typewriter (`data-type`) with a layout-stable ghost, sequenced appears (`data-seq`), count-ups (`data-count`), live meters (`data-meter`). Everything falls back to final states under reduced motion.
- **Sizing**. Each slide is a size container with a fitted 16:9 unit (`--u`) and px floors, so the same deck reads at 1600×900, in a 720px pane and on a 390px phone.
- **Patterns** (8). cover, question, statement, split, stats, checklist, closing, raw. Each declares its parameters, defaults and an example in a YAML header.
- **Theme** `atw-night` (Architecture that Works · navy, teal, warm off-white, Space Grotesk, Inter, JetBrains Mono).
- **Scripts**. `build.py` (YAML to one self-contained HTML), `check.py` (schema, voice lint, pacing, plus headless runtime checks for script errors, overflow, clipped, tiny, overlapping or hidden-under-controls text at three viewports), `render.py` (per-slide PNGs, contact sheets, motion filmstrip).
- **Example** `examples/drift-talk` · the drift story as a ten slide talk.

### Fixed during the slice
- Split titles drop to h2 when there are more than two bullets (check caught a 30px overflow at desktop).
- Contact sheet labels truncate to the thumbnail width.
