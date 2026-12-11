---
name: ADR-001-design-system-by-reference
description: Design system referenced in place, never copied
---

# ADR-001: Design system referenced in place, never copied

## Status
Accepted

## Context and Problem Statement

Decks take their colours, type and marks from the Architecture that Works design system. Today it is a set of files in Claude; later it becomes a repository in the architecture-that-works organisation. Copying its tokens into this repo would fork it.

Recorded as D-1 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Reference the design system in place: `claude:<artifact-slug>` now, `git+<url>@<tag>` later, mapped to the deck contract by one adapter file
* Copy the tokens into this repo

## Decision Outcome

Chosen option: reference in place, because one source of truth survives the move to a repository with only the reference changing.

### Confirmation

* The adapter (prototype: `docs/prototype/design/adapters/claude-design-system.yaml`) is the only file that names design system tokens
* Tests run offline from fixture tokens; only a manual build reaches the live design system
* Revisit when the design system becomes a repository: switch references to `git+<url>@<tag>`
