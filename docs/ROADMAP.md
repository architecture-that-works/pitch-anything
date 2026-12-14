# Roadmap

What has shipped, what is taken next, and the backlog after that.

This roadmap orders waves and links issues; nothing more. GitHub issues stay the one definition
of work: their goals, requirements and acceptance criteria live in the issue, never here. A
backlog row is one line. It keeps the ID it had in the prototype plan, so an issue opened for it
can be traced back.

The application under `src/` was rebuilt from the v0.9.1 prototype. The complete prototype, with
its plan, Deck Studio, exports and LikeC4 bridge, is kept at commit `19eeed2` under
`docs/prototype/`. A wave that rebuilds one of its capabilities reads the code, examples and
tests there.

Decisions behind the waves are the ADRs in [`docs/adr/`](adr/).

## Working rule

- Issues for every wave may be open at the same time. The owner holds later waves back by hand,
  by a comment on the issue or by closing it and reopening it later, so that one wave at a time
  moves through the backlog.
- State labels are the orchestrator's output: it grants `agent:backlog` once refine finds an issue
  ready. This roadmap never asks anyone to set an `agent:*` label.
- This roadmap links each issue once it exists; a wave or row without an issue carries no link
  and no placeholder.

## Merge order

- Pull requests merge in wave order: every PR of one wave before any PR of the next.
- Within a wave, pull requests merge in the order the wave lists its issues. A known dependency
  between two issues is noted next to the issue link.

## Shipped

| Wave | What it brought | Issues |
|---|---|---|
| 1 | A `deck.yaml` builds into one self-contained HTML file; one strict structure for every slide; a word budget per layout | [#3](https://github.com/architecture-that-works/pitch-anything/issues/3), [#4](https://github.com/architecture-that-works/pitch-anything/issues/4), [#5](https://github.com/architecture-that-works/pitch-anything/issues/5) |
| 2 | Style families with light and dark, contrast checks, brand packs outside the repository | [#10](https://github.com/architecture-that-works/pitch-anything/issues/10), [#20](https://github.com/architecture-that-works/pitch-anything/issues/20), [#21](https://github.com/architecture-that-works/pitch-anything/issues/21), [#49](https://github.com/architecture-that-works/pitch-anything/issues/49) |
| 3 | The prototype's layouts, one folder each (all but c4, which comes with wave 7), with motion that is the same in every style | [#9](https://github.com/architecture-that-works/pitch-anything/issues/9), [#23](https://github.com/architecture-that-works/pitch-anything/issues/23), [#24](https://github.com/architecture-that-works/pitch-anything/issues/24), [#34](https://github.com/architecture-that-works/pitch-anything/issues/34), [#33](https://github.com/architecture-that-works/pitch-anything/issues/33) and its parts #48 to #55 |
| 4, in part | Default slides picked by name (`use:`) from the library | [#35](https://github.com/architecture-that-works/pitch-anything/issues/35) |
| 6, in part | A deck written as an editable PowerPoint file (PA-63) | [#17](https://github.com/architecture-that-works/pitch-anything/issues/17) |
| 9, in part | The journey overview and the progress tracker (PA-08) | [#25](https://github.com/architecture-that-works/pitch-anything/issues/25) |
| Not in the prototype | Working marks on draft slides and a final build without them | [#26](https://github.com/architecture-that-works/pitch-anything/issues/26) |

## Next

In the order it is taken.

1. PowerPoint in: a draft `deck.yaml` from a PowerPoint file
   ([#11](https://github.com/architecture-that-works/pitch-anything/issues/11)), then a check of a
   PowerPoint file before it is sent
   ([#27](https://github.com/architecture-that-works/pitch-anything/issues/27); it needs #11).
2. The look: the built-in styles draw a backdrop behind every slide, from style tokens.
3. Presenting basics: speaker notes and the source line written into the page, a notes panel, an
   overview of all slides, fullscreen, and an address that follows the slide. Then tap and swipe,
   a small control bar, a rule for narrow screens, and one slide per printed page.
4. The prototype folder leaves the tree.

## Rebuild waves still open

The owner opens each when it is wanted. Paths are under `docs/prototype/` at commit `19eeed2`.

### Wave 4 — Library: storylines

Goal: a proven sequence of slides, with timing and speaker moves, starts a deck as a list of
`use:` references.

- From: `library/storylines/`.

### Wave 5 — Deck Studio as the central interface

Goal: Deck Studio is the one place where a deck is edited, previewed and exported.

- ADRs: ADR-011.
- From: `studio/`, `scripts/studio.py`, `scripts/_events.py`.

### Wave 6 — Export to PDF and PNG

Goal: a deck exports to PDF and PNG from the rendered page, and the tests that need a browser
skip in CI.

- ADRs: ADR-003, ADR-012.
- From: `scripts/export.py`, `scripts/_browser.py`.

### Wave 7 — LikeC4 bridge for c4 and bricks slides

Goal: c4 and bricks slides are generated from a LikeC4 model.

- ADRs: ADR-007.
- From: `patterns/c4.html`, `patterns/c4.css`, `scripts/likec4.py`, `integrations/likec4/`.

## Backlog waves

### Wave 8 — Finish the core layouts

- PA-07: a closing with three takeaways and an action bar that names owner and date.
- PA-17: an appendix with an index of jump links; its slides are numbered A1, A2 and left out of
  the slide count.
- PA-43: a chart honesty check: bar axes start at zero, and before and after use matched scales.

### Wave 9 — Decision layouts

The layouts a decision meeting needs, then the business case.

- PA-06: situation, complication and resolution as stacked bands, with a metric per band.
- PA-09: options as a two-by-two trade-off plot.
- PA-13: current against target, as a from-to matrix and as a split bridge.
- PA-14: a decision record as a card, and a chain of them.
- PA-16: risks as a top-five register, and as likelihood by impact with the move from inherent to
  residual.
- PA-20: an agenda as a decision rail with the meeting's contract.
- PA-10: a business case waterfall whose sums are checked.
- PA-11: a payback curve with the payback month marked.
- PA-12: scenarios and a tornado chart of sensitivity.

### Wave 10 — Presenting and export

Goal: a deck is presented, exported and opened offline without loss.

- PA-30: a presenter view in a second window, with current and next slide, notes and a clock.
- PA-31: PDF export with one page per build step, or flat. Needs wave 6.
- PA-63, the rest: the PowerPoint export built on a brand pack's template.
- PA-42, PA-79: fonts embedded in the page, so a deck looks the same offline.
- PA-80: an offline test that renders with the network blocked and fails on any outside request.
- PA-35: an accessibility audit of focus rings, target sizes, landmarks and slide announcements.

### Wave 11 — LikeC4 on a real model

Goal: the LikeC4 bridge runs on a real architecture model, not a stand-in. Needs wave 7.

- PA-62: LikeC4 views on c4 slides, run on a real model export.
- PA-75: the LikeC4 slide generator, run on a real model.
- PA-69: a live LikeC4 explorer for questions, opened from a c4 slide.
- PA-70: a drift guard: CI fails when a slide view grows past eight boxes or a used view is gone.
- PA-77: bricks filtered by metadata, such as use case or data tier.
- PA-78: a policy results slide: pass, warn and fail per rule, read from the CI artifact.

### Wave 12 — The rest

- PA-15: governance and guardrails as a control stack and a trust-boundary data flow.
- PA-18: a team topologies map and a single-owner RACI.
- PA-19: Pareto bars and a fishbone.
- PA-21: before and after as a slopegraph and side by side with matched scales.
- PA-22: a process with cycle-time pills, and role swimlanes.
- PA-23: a strategy house and an OGSM cascade.
- PA-24: a quote with its survey proof.
- PA-25: a doom loop against a flywheel.
- PA-26: a personal intro with a strip of three shipped pieces of work.
- PA-36: on the canvas layout, a reading order for phones and a warning for boxes off the grid.
- PA-41: sample datasets for the example slides, marked as samples.
- PA-44: a friction log: one note after every real talk, feeding the review points and layouts.

## Later

Not scheduled in a wave.

- A word budget and a cap on list length per purpose, and content checks: a TODO left in the
  text, a deck that ends on thanks, a number without a source (ADR-004).
- The story as titles only, from one command.
- PA-32: navigation with view transitions, for morphs between neighbouring slides.
- PA-33: a vertical reader for phones, with scroll progress.
- PA-37: diagrams as code, compiled to styled SVG at build time.
- PA-38: code highlighting for terminal and code slides.
- PA-81: a colour-vision check of every style.

## Dropped

- PA-40 — ADR-002 keeps one file per layout.
- M-1, M-2, M-3 — the migration happened.
- The `raw` layout — the page escapes every text, so a slide of free HTML has no place.

## Outside this repository

- AR-1, AR-2, AR-3, AR-4, AR-5, AR-6 — the architecture model's repository.
- PA-50, PA-51, PA-52 — real decks, which stay with their owners (ADR-009).
- PA-60, PA-61, PA-82 — the design system.
