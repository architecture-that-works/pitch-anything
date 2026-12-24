---
name: ADR-004-text-density-by-purpose
description: Text density follows the purpose a presentation is checked for
---

# ADR-004: Text density follows the purpose a presentation is checked for

## Status
Accepted

## Context and Problem Statement

A keynote needs few words; comparisons, analysis and project summaries justify more. One fixed word limit is wrong for both.

Recorded as D-4 in the prototype plan.

## Considered Options

* Purposes with their own word budgets, chunk caps and reading sizes, chosen for a PowerPoint file with `pitch preflight --purpose`
* One global word limit

## Decision Outcome

Chosen option: purposes, because the preflight then fails a dense keynote and passes a dense comparison.

### Confirmation

* Purposes and their word budgets are defined once (`Purpose` and `WORD_BUDGETS` in `src/deck/structure.py`)
* `pitch preflight --purpose` reports words over the budget of the chosen purpose
* The deck check applies only a layout's own word budget (`word_budget`, from its contract)
* Neither a deck nor a slide sets a purpose
