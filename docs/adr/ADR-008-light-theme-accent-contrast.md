---
name: ADR-008-light-theme-accent-contrast
description: Accent on light themes meets 3:1
---

# ADR-008: Accent on light themes meets 3:1

## Status
Accepted (owner, 11 December 2026)

## Context and Problem Statement

The design system's teal-500 reaches 2.3:1 on paper, below the 3:1 the engine needs for rules and markers.

Recorded as D-8 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Use teal-700 as the accent on light themes, with paper text on it
* Keep teal-500 and accept low contrast

## Decision Outcome

Chosen option: teal-700 as the accent on light themes, recorded in the design system.

### Confirmation

* The contrast check passes on every light style
