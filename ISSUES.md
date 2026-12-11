# ISSUES.md

Local improvement backlog. Add improvements as Agile User Story blocks below the ISSUES sentinel.

Run `pwsh -NoProfile -File .github/orchestrator/sync.ps1` to push pending blocks to GitHub Issues and the project board.
Run `pwsh -NoProfile -File .github/orchestrator/sync.ps1 -DryRun` to preview without making changes.

---

## Block Format

Every block must follow this structure exactly so `pwsh -NoProfile -File .github/orchestrator/sync.ps1` can parse it:

```
ISSUE: [Action-oriented Issue Title]
LABELS: / ESTIMATE: / PRIORITY: (optional header lines)
<body — the issue template's headings>
END_ISSUE
```

The body is the issue template's: copy the headings of [`.github/ISSUE_TEMPLATE/issue.md`](.github/ISSUE_TEMPLATE/issue.md) (everything below its front matter) and fill them in. The template is the one place the headings are written. Sync refuses the whole run, dry run included, when a block's body lacks one of them, and names the block and the heading.

Header fields — all optional, must appear before the body, in any order:

- `LABELS:` — comma-separated subset of the allowed label set. Agents must not create new labels. Allowed values:
  - *(no label)* — the **default, and almost always right**: labels are set by the orchestrator, not when writing issues
  - `human:approval` — only to force a merge hold on a change that does not touch governance files (those are held automatically)
  - `human:decision` — set by refine, never by hand: the issue waits on questions listed in it
  - `agent:refining` `agent:backlog` `agent:implementing` `agent:reviewing` `agent:shipped` `agent:failed` `agent:paused` — orchestrator state machine; set by the orchestrator, never by humans or agents writing issues
- `ESTIMATE:` — Fibonacci story point integer (see scale below). Synced to the **Estimate** field on the GitHub Project board. **Do not use the project board's Size field** (XS/S/M/L/XL) — it is not populated by any script and conflicts with Estimate as the single sizing signal.
- `PRIORITY:` — one of `P1 | P2 | P3 | P4` (`P1` is the highest) (see definitions below). Synced to the **Priority** field on the GitHub Project board.

After `pwsh -NoProfile -File .github/orchestrator/sync.ps1`, each processed block is removed from this file and lives as a GitHub Issue on the project board.

---

## Estimate

Estimates use the Fibonacci series: **1 · 2 · 3 · 5 · 8 · 13 · 21**. Points measure complexity, risk, and effort relative to the 1-point anchor — not calendar hours.

**Anchor — what is a 1?**

A 1-point issue is a single-file additive edit where correctness is verifiable by one command without running the test suite.

- *Update `Status: Proposed → Accepted` in one ADR file. Verified by `grep 'Status: Accepted' docs/adr/ADR-001-your-decision.md`.*
- *Add a single `.gitignore` pattern as a standalone issue. Verified by `git check-ignore -v <pattern>`.*

A true 1 is rare as a standalone issue — in practice issues bundle and land at 2 minimum because AC always includes `uv run pytest`.

**Scale:**

| Points | Definition | Typical examples |
|--------|-----------|-----------------|
| 1 | Single-file additive edit; correctness verified by one command, no test run | Update one ADR status; add a single `.gitignore` pattern |
| 2 | Mechanical multi-file change; verifiable by CLI commands; no design decisions | Add a CI workflow file; add devcontainer config; update dependency pins |
| 3 | New document or single function with a clear spec; no architectural decision required | Add a `SECURITY.md`; write a multi-stage `Dockerfile`; add a coverage gate to CI |
| 5 | New cross-cutting behaviour touching multiple modules; tests required; path is clear | Add a new config field propagated through config, tests, and docs; port a script to a new runtime |
| 8 | Significant feature spanning multiple subsystems or requiring an explicit design decision | A new orchestrator stage spanning several modules; template restructure affecting generation output |
| 13 | Major system creation or replacement; end-to-end behaviour must be verified | Replace a polling-based scheduler with an event-driven one; introduce a new orchestration layer |
| 21 | Spans every bounded context; compounding unknowns. **Decompose before implementation.** | A PRD tackled as a single issue rather than decomposed child issues |

**Rules of thumb:**
- If unsure between two values, pick the higher.
- Estimates include the full cost: implementation, tests, review, and any documentation AC requires.
- If a dependency is unresolved, do not estimate — flag for refinement first.
- `ESTIMATE: 13` or above is an epic: the plan stage decomposes it into child issues rather than implementing it directly.

---

## Priority

Priority expresses urgency and impact. Independent of size — a 1-point issue can be P2 if it blocks correct behaviour.

| Label | Name | Definition |
|-------|------|------------|
| P4 | Nice to have | Non-breaking improvement: clean-up, refactor, DX, or non-functional enhancement. No user-facing impact if deferred. |
| P3 | Normal — new work | New functionality. Application works without it, but planned and expected. |
| P2 | Priority — broken | Application not working correctly. Pick up in current or next sprint. Requires documented broken behaviour and reproduction path. |
| P1 | Application down | Completely unavailable or critically degraded. Immediate implementation. Extremely rare. |

Default new issues to **P3** (new work) or **P4** (improvement). Escalation to P2 or above requires the issue description to document the broken behaviour and a reproduction path or observable symptom.

---

<!-- ISSUES -->

ISSUE: Build a deck.yaml with a cover slide into one self-contained HTML file
ESTIMATE: 5
PRIORITY: P3
**Goal**: I can write a short YAML outline and open the result as one HTML file that presents in a browser without a network.
**Description**: First slice of rebuilding the prototype (`docs/prototype/README.md`). The prototype loads a deck and renders it through Jinja templates in `docs/prototype/scripts/build.py` and `docs/prototype/scripts/_lib.py` (`load_deck`, `render`, `make_env`), with the page shell in `docs/prototype/engine/_shell.html` and `docs/prototype/engine/_slide.html`, navigation in `docs/prototype/engine/deck.js` and the cover layout in `docs/prototype/patterns/cover.html`. Keep the behaviour, question the structure: `_lib.py` is 470 lines and mixes loading, rendering, layout maths and saving. Formats follow ADR-003. This creates the `src/deck/` domain.
**Requirements**:
1. A command builds `deck.yaml` into one HTML file with styles, scripts and the slide inlined, so it opens offline.
2. The deck holds `meta.title` and a list of slides; this slice supports the `cover` layout with its title, kicker, subtitle and byline.
3. The page moves between slides with the arrow keys, Page Up/Down, space, Home and End, and shows progress.
4. Loading and rendering are separate modules under `src/deck/`, each under 300 lines, I/O behind an interface.
5. Add the Module Map row for `src/deck/`.
**Acceptance Criteria**:
- [ ] Building a two-slide fixture deck writes one HTML file that references no outside URL.
- [ ] The HTML shows each slide's title text, and a missing `meta.title` fails the build with a clear message.
- [ ] Navigation keys are present in the page script (unit test on the rendered output).
- [ ] `pwsh -NoProfile -File .github/orchestrator/test.ps1` and every `ci.yml` job pass.
END_ISSUE

ISSUE: Enforce one deck structure on every slide
ESTIMATE: 5
PRIORITY: P3
**Goal**: When I rename or add a slide field once, every deck is checked against it and editors can validate my YAML while I type.
**Description**: ADR-006. The prototype defines the common fields once in `docs/prototype/design/slide.yaml` (purpose, takeaway, source, status, owner, updated, tags, notes and more), reads each layout's own fields from its contract header (`docs/prototype/patterns/cover.html`), checks them strictly in `docs/prototype/scripts/schema.py` (`check_fields`, `type_ok`) and generates `docs/prototype/schema/deck.schema.json`. The static checks in `docs/prototype/scripts/check.py` (364 lines) mix structure, budgets, contrast and browser checks. Keep strictness, question the shape: whether YAML definitions or typed Python models should be the one definition is a choice to raise in refine. Builds on the cover-slide issue.
**Requirements**:
1. One definition of deck meta fields and common slide fields, with types, allowed values and a short use text.
2. Each layout declares its own fields once; a slide is checked against common plus layout fields.
3. An unknown field, a missing required field or a wrong type is an error naming the slide, the field and the expected type.
4. A command writes a JSON Schema for decks from the same definition.
**Acceptance Criteria**:
- [ ] A fixture slide with an unknown field fails the check with the slide number and field name.
- [ ] A fixture with a wrong type or a value outside the allowed list fails; a valid fixture passes.
- [ ] The generated JSON Schema validates the valid fixture and rejects the invalid ones.
- [ ] `pwsh -NoProfile -File .github/orchestrator/test.ps1` and every `ci.yml` job pass.
END_ISSUE

ISSUE: Check slide text against the word budget of its purpose
ESTIMATE: 3
PRIORITY: P3
**Goal**: A keynote slide with too many words is flagged, while a comparison or analysis slide may carry more text.
**Description**: ADR-004. The prototype defines purposes once in `docs/prototype/design/purposes.yaml` (hook, keynote, story, briefing, decision, comparison, analysis, project-summary, reference), each with a word budget, a chunk cap and a dense flag. `meta.purpose` sets the deck default and `purpose:` on a slide overrides it; visible words are counted in `docs/prototype/scripts/check.py` (`visible_words`, `walk_text`). Speaker notes never count. Builds on the deck-structure issue.
**Requirements**:
1. Purposes are defined once, with word budget, chunk cap and dense flag.
2. Each slide's purpose is its own `purpose:`, else the deck's, else a documented default.
3. The check counts the words a reader sees, leaving out notes and other hidden fields, and reports slides over budget.
4. An unknown purpose is a structure error.
**Acceptance Criteria**:
- [ ] A keynote fixture slide over 12 visible words is reported with its count and budget; the same text with purpose `analysis` passes.
- [ ] Words in `notes` do not count.
- [ ] `pwsh -NoProfile -File .github/orchestrator/test.ps1` and every `ci.yml` job pass.
END_ISSUE
