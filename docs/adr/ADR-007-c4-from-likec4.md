---
name: ADR-007-c4-from-likec4
description: C4 slides are generated from LikeC4 models
---

# ADR-007: C4 slides are generated from LikeC4 models

## Status
Accepted

## Context and Problem Statement

C4 is Simon Brown's model for software architecture diagrams. Architecture slides drift when drawn by hand.

Recorded as D-7 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* LikeC4 as the architecture-as-code source; slides read its views
* Hand-drawn C4 slides
* Structurizr

## Decision Outcome

Chosen option: LikeC4, because the model stays the single source and slides follow it. Structurizr is dropped as its CLI is end of life.

### Confirmation

* A c4 slide can name a LikeC4 view and focus
* The bridge is tested on a stored model export
