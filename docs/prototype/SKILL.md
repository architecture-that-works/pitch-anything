---
name: pitch-anything
description: Build cinematic, interactive HTML slide decks from a pattern library, loop build, check and an independent reviewer agent until the deck ships, and hand over Deck Studio for PowerPoint-style editing and PDF export. Use when asked for an HTML, cinematic, animated or interactive deck, talk or keynote slides.
---

# pitch-anything · cinematic decks from a personal slide library

Turns a brief into one self-contained HTML deck that moves like a film and works as a tool: swipe on phones, keys and taps on stage, fragments, typed hooks, count-ups, live pipelines and flywheels, speaker notes, overview and deep links. Decks are written as `deck.yaml` against a library of slide patterns, built by a script, checked by a script, and judged by a fresh reviewer agent in a loop until they pass.

Skill root: the folder holding this file. All paths below are relative to it.

```
engine/       deck.css, deck.js, page and slide shells     (runtime, inlined by the build)
patterns/     one Jinja template per layout, contract in its YAML header; canvas.layouts.yaml
studio/       Deck Studio editor UI (served by scripts/studio.py)
library/      concepts.yaml (what a deck has to say) and snippets/<concept>/<variant>.yaml (proven slides)
design/       contract.yaml · the tokens a design system must provide (the design system itself lives in its own repo)
research/     INTAKE.md · how the deep research report lands in code
docs/adr/     architecture decisions
themes/       tokens only: atw-night (default), atw-chartroom, studio, _template
scripts/      new_deck, build, check, render, review, catalog, measure, export, studio, library, tokens, new_pattern
references/   patterns.md (index), design-principles, authoring, engine-api, brand-atw, review-rubric
agents/       reviewer.md (prompt for the independent reviewer)
examples/     drift-talk (real talk), catalog (every pattern, also the regression fixture)
tests/        studio_e2e.py (drives Deck Studio with a real mouse and asserts the YAML),
              events_e2e.py (no polling, file events, signed GitHub webhooks against a stand-in remote)
CHANGELOG.md  what changed per version; update it when you change the skill
```

Needs Python 3.10+ with `jinja2 pyyaml pillow playwright` and a headless Chromium (Playwright's or a system Chrome). Check once with `python -c "import jinja2, yaml, PIL, playwright"`. Work on decks in the working directory, never inside the skill folder.

## The loop

Keep a task list with these steps. Read `references/design-principles.md` (the ten evidence-based principles and the motion audit) and `references/patterns.md` before step 2, and `references/brand-atw.md` for any Architecture that Works deck.

**1 · Brief.** Pin down the audience, the one message, the length in minutes, the source material and the setting (stage, call, phone, print). Take what the request and attached material already say; ask only for what is missing and decisive, in one question round. Unattended, assume a 10 minute talk for peers and say so at the top of the deck notes.

**2 · Profile and storyline.** Pick the profile in `meta.profile`: **exec-brief** for internal decisions (answer first: SCQA, executive summary on slide 2, full-sentence action titles of 15 words or fewer) or **stage-keynote** for conferences and TEDx (one through-line, no agenda, 12 words or fewer per slide). Set `meta.purpose` (and `purpose:` on slides that differ) from `design/purposes.yaml`: a comparison, analysis or project summary justifies more words than a briefing or a keynote, and the checks budget accordingly. Then write the slide titles only, one idea each, about 1.2 slides per minute, and run `python scripts/ghost.py <dir>/deck.yaml`: in exec-brief the titles alone must argue the case. Read `references/storytelling.md` for which framework governs which profile. When the user is present and the deck is longer than 8 slides, show the titles and take one round of feedback before building.

**3 · Map to patterns.** For every title, find its concept in `library/concepts.yaml`. Prefer a proven snippet: `python scripts/library.py list --concept <id>`, then `library.py add <concept>/<variant> --into <dir>/deck.yaml` and rewrite its words. Otherwise pick the pattern from `references/patterns.md` whose *when* fits, minding rhythm (dense then calm, no pattern three times in a row, cover first, closing last). Scaffold with `python scripts/new_deck.py <dir> --title "…"` (add `--storyline strong-20` for a 20 minute decision pitch to a mixed room; `--storylines` lists them) and fill `deck.yaml` (format in `references/authoring.md`). Words on screen stay short; what to say goes in `notes`. Numbers, quotes and names come only from the source material.

**4 · Build and check until clean.**
```bash
python scripts/check.py <dir>/deck.yaml      # builds, then static + headless checks at 3 viewports
```
Fix every error and re-run, at most 5 times. Errors are never waived. Treat warnings as review input. If a slide cannot pass in its pattern, change the pattern or split the slide; do not hack CSS per deck.

**5 · Review rounds with a fresh agent.**
```bash
python scripts/review.py <dir>/deck.yaml      # → <dir>/build/review/round-N/REVIEW.md + shots
```
Spawn a new subagent with the prompt in `agents/reviewer.md`, filled with the REVIEW.md and deck.yaml paths. It must be a fresh agent every round, never yourself, so the deck is judged as an audience sees it. When it returns, read `findings.json`:
- `ship` with check errors at 0 → go to step 6.
- `fix` → apply all blockers and majors and the cheap minors to deck.yaml, re-run step 4, then the next round.
- `rework` → go back to step 2 with the user.
Stop after 3 rounds even without `ship`; report the remaining findings honestly. Append one line per round to `<dir>/REVIEW-LOG.md` (round, verdict, score, what changed).

Before shipping, look at the final contact sheets yourself and render a motion strip of the slide you care most about (`render.py … --motion N`).

**6 · Ship.** Publish `<dir>/build/deck.html` as an artifact (publish from the file) with the deck title, so it has a private link to present and share. Send the file only if the user asks for HTML. Reply with one line on the deck, the final verdict and score, and how to present it (O overview, N notes, F fullscreen, swipe on phones).

**Hand-tuning and Deck Studio.** When the user wants to arrange slides by hand, use the `canvas` pattern (start from a layout in `patterns/canvas.layouts.yaml`) or set `boxes` on any slide, both in percent of the slide. To freeze an automatic layout before tweaking it, run `python scripts/measure.py <dir>/deck.yaml --slide N --pin`. That renders the slide headless here and writes the measured boxes back. For interactive editing, start `python scripts/studio.py <dir>/deck.yaml` (add `--github` when the deck is in a GitHub clone, so teammates' pushes and review comments stream in) and give the user the address. It is a local editor (drag, resize, snap, inspector, style picker, check, PDF export) that writes every change straight to deck.yaml. Re-run step 4 after any studio session, because the studio checks only on demand.

**Styles and export.** Every deck carries all its styles in one HTML (`design/styles.yaml`: Architecture that Works and Neutral, each light and dark); the reader switches with M and S or `?style=neutral&mode=light`. `python scripts/export.py <dir>/deck.yaml --pdf --pptx [--style neutral] [--mode light]` writes a 16:9 PDF with every build step shown and a PowerPoint with one picture slide per slide plus speaker notes. Use them when the user needs a file for someone without the HTML.

**Architecture diagrams.** When the user keeps a LikeC4 model, give c4 slides `model: {likec4: <workspace or export.json>, view: <slide view>}` instead of hand-listing boxes; use views made for slides (4 to 8 boxes). `python scripts/likec4.py views <workspace>` lists them. Put a context view before a view of its focus system so the slides zoom. `bricks` slides list approved building blocks from the same model; `objections` answers the two toughest challenges with evidence. Before any figure from research reaches a slide, check its row in the evidence table of `references/storytelling.md`.

**Design system.** Brand decks use the Architecture that Works design system where it lives: `meta.design_system: claude:e4aebf1d-9ec3-420c-abc4-20abc2673c44` while it is a Claude design system (read its `project/tokens.json` and `project/design-system.json` with the artifact tools into `~/.cache/pitch-anything/design-systems/claude-e4aebf1d/project/` first; the shell cannot reach claude.ai), later `git+<url>@<tag>` or a path. Never copy colours or fonts into a deck or a pattern. If the design system misses a token the contract needs, `check.py` says which; raise it with the design system, do not patch around it.

**Extending.** Themes, styles, layouts, purposes and slide fields are defined once in `design/` and `patterns/`; `docs/EXTENDING.md` has the recipe for each, and `python scripts/verify.py` proves every deck and snippet still passes. Every slide is checked strictly: an unknown field is an error.

**7 · Grow the library, not the deck.** Harvest every slide that worked well: `library.py harvest <deck.yaml> --slide N --as <concept>/<variant>`. If you reached for `raw` or wanted the same custom layout twice, add a pattern with `scripts/new_pattern.py` (`references/engine-api.md`, section *Writing a new pattern*), run `python scripts/catalog.py` and check the catalog, and log it in `CHANGELOG.md` under Unreleased. Same for rubric items the reviewer keeps raising: add them to `references/review-rubric.md`.

## Rules
- One idea per slide, one picture per slide, one accent per slide.
- Never invent quotes, testimonials, numbers or results. Credit people.
- Brand decks follow the voice rules in `references/brand-atw.md`: no dashes as pauses, few colons, the tagline verbatim.
- Themes own colour and type. A new look is a new theme file from `themes/_template.css`, not overrides in a deck.
- Keep the catalog green: any change to engine or patterns ends with `catalog.py` and a clean `check.py examples/catalog/deck.yaml`.
