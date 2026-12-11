---
name: ADR-009-generic-content-only
description: pitch-anything holds generic content only
---

# ADR-009: pitch-anything holds generic content only

## Status
Accepted (owner, 11 December 2026)

## Context and Problem Statement

This repository is public. Employer models, decks and figures must not end up here.

Recorded as D-9 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Generic content only; examples use invented systems; employer material lives in employer repositories and is referenced by path
* Allow employer examples

## Decision Outcome

Chosen option: generic content only. Examples use invented systems; employer material lives in employer repositories and is referenced by path.

### Confirmation

* Review checks new examples for real company names and figures
* The prototype's research report stays out of this repository. It served to write the issues for feature development; the issues carry what the agents need
