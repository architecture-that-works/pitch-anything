---
name: ADR-014-deck-yaml-is-the-source-of-truth
description: A deck is one deck.yaml; the page and every export are build outputs
---

# ADR-014: deck.yaml is the single source of truth

## Status
Accepted (owner, 26 November 2026; carried over from the prototype's own record 1 on 13 December 2026)

## Context and Problem Statement

Decks are made by agents, by hand and, later, in Deck Studio (ADR-011). Several editors on one deck drift apart unless one representation wins.

## Considered Options

* One `deck.yaml` per deck; everything else is built from it
* Edit the built page, or keep markup and styling per deck beside the YAML

## Decision Outcome

Chosen option: one `deck.yaml` per deck, written against the layouts and their contracts (ADR-002, ADR-006). The page and every export (ADR-003) are build outputs and are never edited. A tool that changes a deck, Deck Studio included, writes the YAML.

### Confirmation

* `pitch build` reads the deck file and writes the page; nothing reads a built page back
* The strict check refuses a field its layout does not declare (ADR-006), so a deck cannot carry markup or styling of its own
* What a layout cannot express becomes a new layout (`docs/guide.md`, Add a layout), never HTML or CSS for one deck

## Pros and Cons of the Options

### One deck.yaml per deck

* Good, because a deck diffs and reviews well in git
* Good, because a deck is easy for an agent to write and to check
* Bad, because a visual edit goes through the YAML: an editor rewrites the file's formatting and keeps only its leading comment block

### Edit the built page, or keep markup per deck

* Good, because any arrangement is possible at once
* Bad, because the page and the deck drift apart and the strict check no longer says what the audience sees
* Bad, because a one-off arrangement is never shared: the next deck starts from nothing
