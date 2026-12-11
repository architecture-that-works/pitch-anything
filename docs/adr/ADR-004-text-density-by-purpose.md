---
name: ADR-004-text-density-by-purpose
description: Text density follows the purpose of the deck and slide
---

# ADR-004: Text density follows the purpose of the deck and slide

## Status
Accepted

## Context and Problem Statement

A keynote needs few words; comparisons, analysis and project summaries justify more. One fixed word limit is wrong for both.

Recorded as D-4 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Purposes with their own word budgets, chunk caps and reading sizes, set per deck and overridable per slide
* One global word limit

## Decision Outcome

Chosen option: purposes, because the check then fails a dense keynote and passes a dense comparison.

### Confirmation

* Purposes are defined once (prototype: `docs/prototype/design/purposes.yaml`)
* The check reports words over the budget of the slide's purpose
