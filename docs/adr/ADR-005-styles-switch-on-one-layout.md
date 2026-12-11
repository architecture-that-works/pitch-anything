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

### Confirmation

* Every style passes the contrast checks
* Layouts use contract tokens only, never raw colours
