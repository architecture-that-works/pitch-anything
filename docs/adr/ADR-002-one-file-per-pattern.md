---
name: ADR-002-one-file-per-pattern
description: One file per layout until the catalogue outgrows it
---

# ADR-002: One file per layout until the catalogue outgrows it

## Status
Proposed

## Context and Problem Statement

The research suggested one folder per layout with its own JSON Schema. The prototype keeps one HTML file per layout with a contract header and generates one JSON Schema for the whole deck.

Recorded as D-2 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* One file per layout, one generated schema for the deck
* One folder per layout with its own schema and examples

## Decision Outcome

Recommended option: one file per layout until there are about 35 layouts or layouts need several examples each, because the generated schema already gives editors validation. **Owner to decide.**

### Confirmation

* Adding a layout touches one file plus its tests
* Revisit at about 35 layouts
