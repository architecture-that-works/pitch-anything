# Roadmap

The order in which the v0.9.1 prototype's capabilities return as application code under `src/`,
and the order of the prototype's remaining backlog after that.

This roadmap orders waves and links issues; nothing more. GitHub issues stay the one definition
of work: their goals, requirements and acceptance criteria live in the issue, never here. The
backlog rows below are the bare IDs of the prototype plan,
[`docs/prototype/docs/IMPLEMENTATION-PLAN.md`](prototype/docs/IMPLEMENTATION-PLAN.md); read the
row there for what it means. The prototype folders each rebuild wave covers come from the map in
[`docs/prototype/README.md`](prototype/README.md). The prototype plan ends once this roadmap
replaces it, and the prototype folder is deleted by the issue that rebuilds the last capability.

Decisions behind the waves are ADR-001 to ADR-012 in [`docs/adr/`](adr/).

## Working rule

- Issues for every wave may be open at the same time. The owner holds later waves back by hand,
  by a comment on the issue or by closing it and reopening it later, so that one wave at a time
  moves through the backlog.
- State labels are the orchestrator's output: it grants `agent:backlog` once refine finds an issue
  ready. This roadmap never asks anyone to set an `agent:*` label.
- A separate follow-up issue opens the issues for waves 2 to 12. This roadmap links each issue
  once it exists; a wave without issues carries no link and no placeholder.
- Each rebuild wave carries its own share of the prototype's `examples/` and `tests/`: the catalog
  decks, end-to-end tests and fixtures that exercise its capability move with it into the
  application tests.

## Merge order

- Pull requests merge in wave order: every PR of wave 1 before any PR of wave 2, and so on.
- Within a wave, pull requests merge in the order the wave lists its issues. A known dependency
  between two issues is noted next to the issue link.

## Rebuild waves

### Wave 1 — Deck build, deck structure, purposes

Goal: a `deck.yaml` builds into one self-contained HTML file, every slide is checked against one
structure, and slide text is checked against the word budget of its purpose.

- Prototype folders: `scripts/build.py`, `scripts/_lib.py`, `engine/`, the structure checks and
  word budgets in `scripts/schema.py` and `scripts/check.py`, and the first `patterns/` (the cover).
- Issues: [#3](https://github.com/architecture-that-works/pitch-anything/issues/3) (shipped),
  [#4](https://github.com/architecture-that-works/pitch-anything/issues/4) (shipped),
  [#5](https://github.com/architecture-that-works/pitch-anything/issues/5) (shipped).

### Wave 2 — Styles in families with light and dark, themes, contrast checks

Goal: one deck switches between style families and between light and dark, and every style it can
switch to passes the contrast checks.

- ADRs: ADR-005, ADR-008.
- Prototype folders: `design/`, `themes/`, `scripts/contrast.py`.
- Issues: [#10](https://github.com/architecture-that-works/pitch-anything/issues/10) (shipped).

### Wave 3 — Layouts by family, one file each

Goal: the prototype's layouts render again, grouped by family, one file per layout.

- ADRs: ADR-002.
- Prototype folders: the remaining `patterns/`.
- Issues: [#9](https://github.com/architecture-that-works/pitch-anything/issues/9),
  [#33](https://github.com/architecture-that-works/pitch-anything/issues/33).

### Wave 4 — Library: concepts, snippets, storylines

Goal: decks are started and filled from reusable concepts, snippets and storylines, with the
writing and design guidance beside them as authoring knowledge.

- Prototype folders: `library/`, `scripts/library.py`, `scripts/new_deck.py`, and the authoring
  guidance in `references/`, `docs/`, `SKILL.md` and `agents/`.

### Wave 5 — Deck Studio as the central interface

Goal: Deck Studio is the one place where a deck is edited, previewed and exported.

- ADRs: ADR-011.
- Prototype folders: `studio/`, `scripts/studio.py`, `scripts/_events.py`.

### Wave 6 — Export to PDF, PNG and PowerPoint; browser tests skip in CI

Goal: a deck exports to PDF, PNG and PowerPoint, and the tests that need a browser skip in CI.

- ADRs: ADR-012.
- Prototype folders: `scripts/export.py`, `scripts/_browser.py`.

### Wave 7 — LikeC4 bridge for c4 and bricks slides

Goal: c4 and bricks slides are generated from a LikeC4 model.

- ADRs: ADR-007.
- Prototype folders: `scripts/likec4.py`, `integrations/likec4/`.

## Backlog waves

Bare row IDs of the prototype plan, in the order they are taken.

### Wave 8 — Finish the core layouts

Goal: the core layouts and the first real talk are complete.

PA-07, PA-17, PA-43, PA-50

### Wave 9 — Decision layouts

Goal: the layouts a decision meeting needs, then the business case layouts.

PA-06, PA-08, PA-09, PA-13, PA-14, PA-16, PA-20, then PA-10, PA-11, PA-12

### Wave 10 — Presenting and export

Goal: a deck is presented, exported and opened offline without loss.

PA-30, PA-31, PA-63, PA-42 (merged with PA-79), PA-80, PA-35

### Wave 11 — LikeC4 on a real model

Goal: the LikeC4 bridge runs on a real architecture model, not a stand-in.

PA-62, PA-75, PA-69, PA-70, PA-77, PA-78

### Wave 12 — The rest

Goal: the remaining layouts and authoring aids of the prototype plan.

PA-15, PA-18, PA-19, PA-21, PA-22, PA-23, PA-24, PA-25, PA-26, PA-36, PA-41, PA-44

## Later

Not scheduled in a wave.

PA-32, PA-33, PA-37, PA-38, PA-81

## Dropped

- PA-40 — ADR-002 keeps one file per layout.
- M-1, M-2, M-3 — the migration happened.

## Outside this repository

- AR-1, AR-2, AR-3, AR-4, AR-5, AR-6 — the architecture model's repository.
- PA-51, PA-52 — real decks; the second lives in an employer repository (ADR-009).
- PA-60, PA-61 — the design system.
- PA-82 — the design system; covered here by
  [#12](https://github.com/architecture-that-works/pitch-anything/issues/12) until the design system has a
  repository.
