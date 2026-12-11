# pitch-anything · implementation plan

The single place for every recommendation and next step. Sources: the first deep research report (`research/report.md`, cited as §n), the second report on LikeC4 solution bricks and evidence-calibrated pitching (cited as R2 §n; kept out of this repository because it holds employer-specific examples, Yannic keeps the original), review findings, and our own backlog. Each item has an ID that becomes a GitHub issue after the move (`repo-intake` can turn a row into an issue). Update the status here in the same commit as the work.

**Status** ✅ done · 🔧 in progress · ⏳ ready (fully specified, can start) · 🧭 needs a decision first · 💤 later
**Owner** Y = Yannic decides or writes · C = Claude builds · both = C builds, Y reviews

Last updated: v0.9.1, 2026-12-11. Snapshot: 33 patterns, 31 snippets, 29 concepts in the registry, 1 storyline, tier 1 at 10 of 10 covered, 5 themes in 3 styles. `python scripts/verify.py` runs every check.

## Decisions

Taken by Yannic on 2026-12-06:

| ID | Decision | What it means here |
|---|---|---|
| D-1 | The design system is a Claude design system for now (files in claude.ai) and moves to a GitHub repository in the `architecture-that-works` organisation later | Decks reference it in place: `claude:<artifact-slug>` now, `git+<url>@<tag>` later, never a copy. The adapter `design/adapters/claude-design-system.yaml` maps its tokens to the contract. ✅ v0.8.0 |
| D-3 | Formats: HTML, live presentation from a laptop, PDF and PowerPoint now; phone later, not a priority | PDF and PowerPoint export ✅ v0.8.0; the phone reader (PA-33) moves to later |
| D-4 | Text density follows the purpose of the presentation: comparisons, analysis and project summaries justify more text | `design/purposes.yaml` sets word budgets, chunk caps and reading sizes per purpose ✅ v0.8.0. The drift talk can now be re-checked with purposes (PA-50) |
| D-5 | One deck, several styles: switch light and dark, and Architecture that Works or a neutral style, with one control | All styles compiled into one HTML, switched live ✅ v0.8.0 |
| D-6 | Centralise what makes sense; adding a theme, style, layout or field is easy and transparent; a YAML structure change is enforced on every slide | `design/` holds every definition, `docs/EXTENDING.md` the recipes, strict field checks plus JSON Schema ✅ v0.8.0 |
| D-7 | C4 means Simon Brown's C4 model; LikeC4 is the architecture-as-code source of truth that slides are generated from | c4 slides read LikeC4 views (PA-62 onwards); Structurizr is dropped (its CLI is end of life) |

Still open:

| ID | Decision | Options and recommendation | Blocks |
|---|---|---|---|
| D-2 | One folder per pattern with JSON Schema (§6.1) | The JSON Schema now exists for the whole deck (generated). **Recommend:** keep one file per pattern until patterns exceed about 35 or need several examples each. | PA-40 |
| D-9 | What pitch-anything may contain | R2 uses employer-specific examples (company figures, internal zones, ADR links). **Recommend:** pitch-anything stays generic and safe to publish; employer models, decks and figures live in employer repositories and are referenced by path. Examples here use invented systems. | M-1 |
| D-10 | Erode on application repositories | Erode compares pull request diffs with the LikeC4 model using an AI provider (R2 §1.3). **Recommend:** check that sending code diffs to that provider is allowed by company AI policy before enabling it; start on a personal repository. | AR-4 |
| D-8 | Light theme accent | The design system's teal-500 fill reaches 2.3:1 on paper, below the 3:1 the engine needs for rules and markers. The adapter uses teal-700 on Chart Room, with paper text on it. **Recommend:** record that rule in the design system (PA-61). | PA-61 |

## Tier 1 · the core 80 percent (§6.2 ranks 1 to 10)

| ID | Item | Source | Acceptance | Owner | Status |
|---|---|---|---|---|---|
| PA-01 | **C4 architecture** pattern: context view (system in the centre, people and external systems around, verb-labelled arrows) and container view (trust boundary, tech tags, protocols), numbered request flow on click | §3.11 | 4 to 8 boxes, every arrow labelled with a verb, legend, passes checks at 3 viewports, phone reads as a list of boxes and flows | C | ✅ v0.7.0 |
| PA-02 | **C4 zoom morph**: the system box morphs into the container boundary on the next slide (View Transitions) | §3.11, §4.1, R2 §2.3 | Neighbouring c4 slides morph boxes that share an id, and a box into the boundary with its id; off under reduced motion and where View Transitions are missing; `morph: false` opts out | C | ✅ v0.9.0 |
| PA-03 | **KPI scorecard**: 3 to 4 cards with plain-language name, big number, delta against target (shape plus label), sparkline, and a strip explaining the one off-track metric | §3.15 C | Tabular numbers, baseline or target always shown, source line, colour never the only signal | C | ✅ v0.7.0 |
| PA-04 | **Annotated trend chart**: focal line, grey context lines, direct end labels, event marker with a callout, source line | §3.15 B | Direct end labels plus a legend for 2 or more series (identity never by colour alone), more than 4 series fails the chunk cap towards small multiples, y axis honest and covering all data | C | ✅ v0.7.0 |
| PA-05 | **Hook variants**: full-bleed visual with scrim, split thesis plus tension metric, live artifact | §3.1 | One pattern with `variant:`; image as data URI or file; ≤ 10 words on stage | C | ✅ v0.7.0 |
| PA-06 | SCR **stacked bands** variant with an inline metric per band | §3.4 B | `variant: bands` on scr | C | ⏳ |
| PA-07 | Closing **three takeaways plus action bar** (exec-brief) | §3.21 A | ≤ 35 words, owner and date in the bar, link or QR | C | ⏳ |
| PA-08 | Section break **progress tracker** variant and chapter numerals | §3.20 B | Tracker derives steps from the deck's chapters automatically | C | ⏳ |
| PA-09 | Options **2×2 trade-off** variant | §3.7 B | Quadrant plot, sweet spot, synthesis panel with what the winner sacrifices | C | ⏳ |

## Tier 2 · decision rigour (§6.2 ranks 11 to 19)

| ID | Item | Source | Acceptance | Owner | Status |
|---|---|---|---|---|---|
| PA-10 | **Business case waterfall** (baseline, costs, savings, net; direct labels; assumptions card) | §3.16 A | Sums reconcile (check computes them), currency and horizon stated, hard versus soft savings separated | C | ⏳ |
| PA-11 | **Payback curve** with annotated payback month and hero metrics | §3.16 B | Cumulative cash flow crosses zero at a computed month | C | ⏳ |
| PA-12 | **Scenarios and tornado** sensitivity | §3.16 C | Downside, base, upside table; tornado sorted by NPV swing | C | ⏳ |
| PA-13 | **Current versus target** from-to matrix and split bridge | §3.6 | Parallel rows, ≤ 8 words a cell, delta badge | C | ⏳ |
| PA-14 | **ADR card** and ADR chain | §3.24 | Status pill, rejected alternatives, + and − consequences, fitness function, review date, link | C | ⏳ |
| PA-15 | **Governance and guardrails**: control stack and trust boundary data flow | §3.25 | Automated control versus human gate per layer; what crosses the boundary and what never leaves | C | ⏳ |
| PA-16 | **Risks**: top 5 register and likelihood × impact with inherent → residual arrows | §3.17 | Named owner per risk, severity with shape and label, ≤ 5 on screen | C | ⏳ |
| PA-17 | **Appendix**: index grid with jump links; appendix slides excluded from the slide count | §3.22 | `appendix: true` slides numbered A1, A2; progress bar ignores them; back-to-index pill | C | ⏳ |
| PA-18 | **Team topologies** map and single-owner RACI | §3.18 | 4 team types, 3 interaction modes with time boxes; one A per row | C | ⏳ |
| PA-19 | **Pareto** ordered bars and **fishbone** | §3.5 B C | ≤ 7 bars with "Other", cumulative share annotated, no dual axis | C | ⏳ |
| PA-20 | **Agenda decision rail** with meeting contract | §3.3 A | Decision needed, timebox, pre-read status | C | ⏳ |

## Tier 3 · stage and strategy (§6.2 ranks 20 to 25)

| ID | Item | Source | Status |
|---|---|---|---|
| PA-21 | Before and after **slopegraph** and side-by-side with matched scales | §3.14 | ⏳ |
| PA-22 | Process **cycle-time pills** and role **swimlanes** | §3.12 | ⏳ |
| PA-23 | **Strategy house** and OGSM cascade with "what we will not do" | §3.9 | ⏳ |
| PA-24 | Quote plus **survey proof** (base rate) | §3.19 B | ⏳ |
| PA-25 | Flywheel **doom loop versus flywheel** | §3.13 B | ⏳ |
| PA-26 | Personal intro **proof strip** (three shipped artifacts) | §3.2 A | ⏳ |

## Engine and platform

| ID | Item | Source | Acceptance | Status |
|---|---|---|---|---|
| PA-30 | **Presenter view** in a second window via BroadcastChannel: current and next slide or step, notes with click markers, elapsed and countdown clock | §4.3 | Works offline from the file, no server; keys mirrored both ways | ⏳ |
| PA-31 | **PDF export modes**: `--with-clicks` (one page per step) and `--flat`; `?export=pdf` hook; static fallback for live components | §4.3 | Both modes from `export.py`; studio offers both | ⏳ |
| PA-63 | **Editable PowerPoint**: native text boxes and shapes per layout on the design system's `atw-deck-template.potx` masters and theme colours, pictures only for charts and diagrams | D-3 | Titles, bullets and notes editable in PowerPoint and Google Slides; theme colours, never typed hex | ⏳ |
| PA-64 | **Picture PowerPoint export** with speaker notes, slide titles in the outline and alt text from the takeaway | D-3 | `export.py --pptx`, Studio export menu | ✅ v0.8.0 |
| PA-65 | **Styles**: all looks compiled into one HTML, HUD switch, keys M and S, `?style=&mode=`, remembered per browser; export in any style | D-5 | Same layout and text in every style; contrast checked for every style a deck can switch to | ✅ v0.8.0 |
| PA-66 | **Neutral style**: brand-free light and dark themes (no grid, grain or glow) | D-5 | Catalog passes in neutral at 0 errors | ✅ v0.8.0 |
| PA-67 | **Purposes** with word budgets, chunk caps, density and reading sizes | D-4 | `meta.purpose` and `purpose:` per slide | ✅ v0.8.0 |
| PA-68 | **Central structure**: `design/slide.yaml` (common fields: purpose, takeaway, source with url and date, status, owner, updated, tags), strict checks, generated JSON Schema, `verify.py`, `docs/EXTENDING.md`, `design/styles.yaml` | D-6 | Unknown fields are errors on every deck, snippet and the catalog; CI runs `verify.py` | ✅ v0.8.0 |
| PA-32 | **View Transitions navigation** (same document) for morphs and the section pill | §4.1 | Behind a capability check; reduced motion gives a cut or 150 ms fade | 💤 |
| PA-33 | **Vertical phone reader** with scroll progress | §4.3 | Later, per D-3 | 💤 |
| PA-34 | **Contrast check** on theme tokens: text ≥ 4.5:1, large text and chart strokes ≥ 3:1 | §4.3 | `tokens.py validate` and `check.py` report failing pairs | ✅ v0.7.0 |
| PA-35 | Accessibility audit: focus rings never hidden, 24 px targets, landmarks, slide announcements | §4.3 | Automated in check where possible | ⏳ |
| PA-36 | Canvas `mobile_order` and a 12 × 8 grid alignment warning | §6.1 | Phone order follows `mobile_order`; off-grid boxes warn | ⏳ |
| PA-37 | **Diagrams as code** (Mermaid or D2) compiled to themed inline SVG at build time | §4.4 | Diagram colours and fonts come from tokens; for architecture, LikeC4 (PA-62) comes first | 💤 |
| PA-62 | **LikeC4 views on c4 slides**: `model: {likec4, view, focus, kinds, link}`; elements, nesting and relationships become nodes, boundary and edges drawn with deck tokens; LikeC4 layout kept; deep link as the source | D-7 | Built and tested on a hand-written stand-in export. **Done when** it runs on a real `likec4 export json` of Yannic's model (the shape may need adjusting) | 🔧 v0.8.0 |
| PA-69 | LikeC4 **live explorer** for Q&A: the `likec4 gen webcomponent` bundle inlined, opened with the E key on a c4 slide showing its view (`<likec4-view>`), excluded from print and PDF | D-7, R2 §2.1 B | Off unless `meta.likec4_explorer` points at the bundle; deck still opens offline; static slide stays the PDF | C | ⏳ needs a bundle from Yannic's model |
| PA-71 | **Adoption rings on c4 boxes**: adopt, trial, assess, hold as border style, glyph and word (never colour alone); dotted arrows for flows that are not allowed | R2 §2.2 | From LikeC4 tags or `metadata.radarRing`; legend explains | ✅ v0.9.0 |
| PA-72 | **bricks** layout: building-block catalogue with ring, technology, use cases, limits; generated from LikeC4 elements with a brick id, filterable by ids, tag, rings | R2 §2.3 contract 1 | `model: {likec4, ids, tag, rings}` | ✅ v0.9.0 |
| PA-73 | **objections** layout: two or three fair challenges, the answer and its evidence on click, the trade-off chosen on purpose | R2 §3.1, §4.1 slide 10 | Support, then refute | ✅ v0.9.0 |
| PA-74 | **Storylines**: proven slide sequences with timing and speaker moves in `library/storylines/`; `new_deck.py --storyline`; first one STRONG in 20 minutes, recalibrated | R2 §3.2, §4.1 | Every TODO is a check error; filled skeleton renders at 0 errors | ✅ v0.9.0 |
| PA-75 | **LikeC4 slide generator** (`integrations/likec4/pitch-slides.generator.ts`): `likec4 gen pitch-slides` writes slide views in the shape `likec4.py` reads, so pitch-anything no longer depends on the `export json` format | R2 §2.2 | Property names of layouted views are read defensively; **done when** run on a real model (with PA-62) | C | 🔧 v0.9.0 |
| PA-76 | **Dynamic views** become numbered steps, one arrow per click | R2 §1.2 | Stand-in tested | ✅ v0.9.0 |
| PA-77 | **Brick filters by metadata** (use case, data tier), e.g. `where: {useCases: rag}` | R2 §2.3 contract 1 | Same semantics as LikeC4 `where` on arrays | C | ⏳ |
| PA-78 | **Policy results slide**: Conftest (`-o json`) results as a pass, warn and fail matrix with the rule and the fix link | R2 §2.3 contract 3 | Reads the CI artifact at build time; never colour alone | C | ⏳ after AR-3 |
| PA-79 | **Fonts embedded** (WOFF2 as base64) so decks and PDFs look the same offline | R2 §2.3 item 2 | Fonts come from the design system, never copied into patterns; licence allows embedding | both | ⏳ needs font files from the design system |
| PA-80 | **Offline test**: render with the network blocked and fail on any outside request or console error | R2 §4.2 item 4 | Part of `verify.py` | C | ⏳ |
| PA-81 | **Colour vision check**: render every style with deuteranopia and protanopia simulation and run the contrast pairs on the result | R2 §4.2 item 3 | Part of `verify.py` | C | 💤 |
| PA-70 | LikeC4 **drift guard**: CI fails when a slide view grows past 8 boxes or a view a deck uses disappears | D-7 | `likec4.py views` in CI against the model repo | ⏳ after PA-62 |
| PA-38 | Code highlighting (Shiki) for terminal and split code | §4.4 | Themed from tokens; no runtime dependency in the built deck | 💤 |
| PA-39 | **Library search** by concept, audience, tag and profile | §6.1 | `library.py search --audience finance --profile exec-brief` | ✅ v0.7.0 |
| PA-40 | Per-pattern folders with JSON Schema | §6.1 | See D-2 | 🧭 |
| PA-41 | `datasets/` with realistic sample numbers for gallery examples | §6.1 | Examples pull from datasets; marked as samples | ⏳ |
| PA-42 | Fonts inlined as subset WOFF2 for fully offline decks | §4.3 | No network request when opening a built deck | ⏳ |
| PA-43 | Chart honesty lint: bar axes start at zero, matched scales in before and after, lie factor | §2.4, §3.14 | Errors in check for chart patterns | ⏳ |
| PA-44 | Friction log: one note after every real talk or board, feeding the rubric and patterns | §6.1 | `library/friction.md` plus a step in SKILL.md | ⏳ |

## Architecture repository (outside pitch-anything, owner Y)

What R2 recommends for the LikeC4 model itself. pitch-anything only reads the result; these live in the architecture repository.

| ID | Item | Source | Status |
|---|---|---|---|
| AR-1 | Building-block metamodel in LikeC4: capability versus implementation kinds, radar tags (adopt, trial, assess, hold), lifecycle and data-tier metadata, links to templates and ADRs | R2 §1.1, §1.2 | ⏳ |
| AR-2 | Views made for slides, named `slide_*`, 4 to 8 boxes, built with include, exclude and style rules on the shared model | R2 §2.3 | ⏳ |
| AR-3 | CI on the model: `likec4 validate`, policy checks with Conftest (rules start as warnings, become denials), `opa test` for the policies | R2 §1.3 | ⏳ |
| AR-4 | Erode on application repositories to flag dependencies the model does not declare | R2 §1.3 | 🧭 D-10 |
| AR-5 | LeanIX sync through the LikeC4 bridge, dry run first | R2 §1.3 | 💤 |
| AR-6 | LikeC4 MCP server so coding agents can ask which combinations are approved | R2 §1.3 | 💤 |

## Content (owner Y)

| ID | Item | Status |
|---|---|---|
| PA-50 | Drift talk: set purposes per slide (D-4), then trim what is still over budget | ⏳ |
| PA-51 | First real exec-brief deck built from the library, then harvested back | ⏳ |
| PA-52 | Building-block pitch from the STRONG-20 storyline, on the real model (in an employer repository, D-9); check every figure in the evidence table of `references/storytelling.md` first | ⏳ after AR-2 |

## Migration and design system

| ID | Item | Owner | Status |
|---|---|---|---|
| M-1 | Push the bundle to `architecture-that-works/pitch-anything` (docs/MIGRATION.md) | Y | ⏳ |
| M-2 | First CI run green on GitHub | both | ⏳ after M-1 |
| M-3 | Turn this plan into GitHub issues (one per ID), keep this file as the index | both | ⏳ after M-1 |
| PA-60 | Point decks at the real design system by tag once it is a repository; hand contract v2 to it as an issue | both | ⏳ after the design system repo exists |
| PA-82 | Add the Needle (`agent-that-works` mark) to the design system beside the helm: its three cuts (large, small, circle), the size rule, Chart Room version and asset files; then point `agent_mark()` and `helm()` at the design system's drawing (rules in `references/brand-atw.md`) | both | ⏳ |
| PA-61 | Raise with the design system: accent as a mark on paper needs 3:1 (teal-700 on Chart Room), and the contract's chart, status and motion roles (D-8) | Y | 🧭 D-8 |

## Done

| ID | Item | Version |
|---|---|---|
| | Engine, 8 core patterns, build, check, render | 0.1.0 |
| | 11 more patterns, catalog, review loop with a fresh reviewer agent | 0.2.0 |
| | Deck Studio, boxes, canvas with shapes and placeholders, measure and pin, PDF export | 0.3.0 |
| | Event-driven studio, GitHub webhook subscription | 0.4.0 |
| | Repository, external design system contract v1, library and snippets, intake kit, 5 story patterns | 0.5.0 |
| | Research integrated: principles v2, profiles, motion audit, evidence-based checks, registry v2, contract v2, execsummary, options | 0.6.0 |
| PA-01, 03, 04, 05, 34, 39 | C4 architecture, KPI scorecard, trend chart, hook variants, contrast check, library search | 0.7.0 |
| PA-64 to 68, D-1 | Styles with live switch, neutral style, purposes, central strict structure and JSON Schema, PowerPoint export, Claude design system adapter, LikeC4 bridge (stand-in tested) | 0.8.0 |
| PA-02, 71 to 74, 76 | C4 zoom morph, adoption rings, bricks and objections layouts, storylines with STRONG-20, dynamic views as steps, evidence grading | 0.9.0 |
