---
name: ADR-011-deck-studio-central-interface
description: Deck Studio is the central interface
---

# ADR-011: Deck Studio is the central interface

## Status
Accepted (owner, 11 December 2026)

## Context and Problem Statement

The template's `src/main.py` starts an HTTP app on port 8000 with `/healthz`. The prototype had both command-line scripts and Deck Studio, a live editor in the browser.

Recorded as D-13 in the migration plan.

## Considered Options

* Deck Studio is the app `src/main.py` starts, the central interface for writing, previewing, switching styles and exporting; the command line stays for builds and checks
* Ship a command-line tool only

## Decision Outcome

Chosen option: Deck Studio as the central interface, because it is where decks are written and presented, and the template's container build then ships it.

### Confirmation

* `src/main.py` starts Deck Studio on port 8000 and keeps `/healthz`
* Every Deck Studio action also has a command-line equivalent, so CI and agents can test it without a browser
