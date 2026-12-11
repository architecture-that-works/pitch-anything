# Research intake · from the deep research report to working patterns

The deep research brief (kept in the coaching project as `research/deck-library-deep-research-prompt.md`) asks for seven outputs. Each one lands in a known place here. Work top down: principles first, because they change the rubric and the checks every later pattern is measured against.

| Report section | Lands in | How |
|---|---|---|
| Full report and sources | `research/report.md`, `references/sources.md` | Save as is. Split the annotated bibliography into sources.md, keeping primary or peer-reviewed apart from popular books. |
| 1 · Ten principles with evidence | `references/design-principles.md`, `references/review-rubric.md`, `scripts/check.py` | Rewrite the principles with evidence strength. Add each as a rubric item. Where a principle is mechanical (words on screen, action titles, one accent, build order), add or tune a lint rule. |
| 2 · Framework comparison | `references/storytelling.md` (new) | Adopt, adapt or avoid per framework. The reviewer agent reads it. |
| 3 · Concept catalogue | `library/concepts.yaml`, `patterns/`, `library/snippets/` | Per concept: fill `job`, `arc` and a `research` block (principles, evidence, anti-patterns). Map each layout variant to an existing pattern (a snippet) or a new one (`new_pattern.py`). Build missing and partial concepts in backlog order. One snippet per variant. |
| 4 · Cinematic HTML | `CHANGELOG.md` Unreleased, `docs/adr/`, `engine/` | Each adopt or build decision becomes an ADR, then a slice of engine work. |
| 5 · Design system integration | `design/contract.yaml` | Merge the recommended token set into the contract (bump `version`, log it). Hand the delta to the design system repo as an issue; never copy tokens here. |
| 6 · Library architecture and backlog | `library/`, `scripts/library.py` | Adjust snippet metadata to the recommended schema. The ranked backlog becomes the build order for step 3. |
| 7 · Bibliography | `references/sources.md` | Link every evidence claim in principles and concepts to a source line. |

## Status (v0.9.0, 2026-12-06)
Two reports integrated. Report 1 (`research/report.md`, cited §n) drives the library and the checks. Report 2 (LikeC4 building blocks and evidence-calibrated pitching, cited R2 §n) is kept out of this repository because its examples are employer-specific (Yannic keeps the original); its recommendations are rows PA-02, PA-69 to PA-81 and AR-1 to AR-6 in `docs/IMPLEMENTATION-PLAN.md`, and its claims are graded in `references/storytelling.md`.

## Definition of done per concept
- `library/concepts.yaml` entry has `job`, `arc`, `research.evidence` and `status: covered`
- At least one pattern does the job and appears in the catalog with a realistic example
- One snippet per recommended variant, harvested from a deck that passes `check.py`
- The catalog passes at desktop, laptop and phone with 0 errors, and both contact sheets have been looked at
- The rubric covers the concept's anti-patterns
- A line in `CHANGELOG.md`

## Running it with agents
For concepts that need a new pattern, give each one to a subagent with `agents/pattern-builder.md`, filled with the concept's section of the report. Subagents work on separate files (`patterns/<name>.html` and `.css`, `library/snippets/<concept>/`), so they can run in parallel. The main agent then runs `catalog.py`, `check.py` and `render.py`, reviews the sheets, and merges.
