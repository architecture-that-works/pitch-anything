---
name: ADR-005-styles-switch-on-one-layout
description: Several styles on one layout, switched with one control
---

# ADR-005: Several styles on one layout, switched with one control

## Status
Accepted

## Context and Problem Statement

The same deck must show light or dark, and Architecture that Works or a neutral style, without rewriting slides.

Recorded as D-5 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* All styles compiled into one HTML and switched live by one control, a key and a URL parameter
* One build per style

## Decision Outcome

Chosen option: all styles in one file, because the presenter can switch on the spot and exports can pick any style.

Styles are grouped logically (owner, 11 December 2026): a family per brand or look, such as Architecture that Works and neutral, each with its light and dark variants. Adding a style means adding it to a family, or adding a family, without touching layouts.

### Confirmation

* Every style passes the contrast checks
* Layouts use contract tokens only, never raw colours
* Every style belongs to exactly one family, and the switch moves between families and between light and dark
