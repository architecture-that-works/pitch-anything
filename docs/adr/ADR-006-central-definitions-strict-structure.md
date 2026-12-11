---
name: ADR-006-central-definitions-strict-structure
description: Central definitions and a strictly enforced deck structure
---

# ADR-006: Central definitions and a strictly enforced deck structure

## Status
Accepted

## Context and Problem Statement

Adding a theme, style, layout or slide field must be easy and visible, and a change to the YAML structure must hold on every slide of every deck.

Recorded as D-6 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* One central definition of deck, slide and layout fields, strict checks (unknown fields are errors) and a generated JSON Schema
* Fields defined per layout only, lenient checks

## Decision Outcome

Chosen option: central definitions with strict checks, because a renamed or removed field is then caught everywhere at once.

### Confirmation

* The common slide fields (prototype: `docs/prototype/design/slide.yaml`) include purpose, takeaway, source, status, owner, updated, tags and notes
* Every deck in the tests passes the strict check
* Extending is documented in one guide
