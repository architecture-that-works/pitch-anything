---
name: ADR-008-light-theme-accent-contrast
description: Accent on light themes meets 3:1
---

# ADR-008: Accent on light themes meets 3:1

## Status
Proposed

## Context and Problem Statement

The design system's teal-500 reaches 2.3:1 on paper, below the 3:1 the engine needs for rules and markers.

Recorded as D-8 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Use teal-700 as the accent on light themes, with paper text on it
* Keep teal-500 and accept low contrast

## Decision Outcome

Recommended option: teal-700 on light themes, recorded in the design system. **Owner to decide.**

### Confirmation

* The contrast check passes on every light style
