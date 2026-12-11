---
name: ADR-010-erode-requires-policy-check
description: Erode only after an AI policy check
---

# ADR-010: Erode only after an AI policy check

## Status
Accepted (owner, 11 December 2026)

## Context and Problem Statement

Erode compares pull request diffs with a LikeC4 model and sends the diffs to an AI provider.

Recorded as D-10 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Enable Erode on application repositories after checking that sending diffs to the provider is allowed; start on a personal repository
* Enable it directly

## Decision Outcome

Chosen option: check the AI policy first and start on a personal repository. Decided now, applied when the LikeC4 work begins.

### Confirmation

* No workflow sends code to an AI provider without an accepted ADR
