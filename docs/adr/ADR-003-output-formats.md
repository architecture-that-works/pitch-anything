---
name: ADR-003-output-formats
description: Formats: HTML, live from a laptop, PDF and PowerPoint; phone later
---

# ADR-003: Formats: HTML, live from a laptop, PDF and PowerPoint; phone later

## Status
Accepted

## Context and Problem Statement

Decks are presented live from a laptop, sent as files and printed. A phone reader is wanted but not now.

Recorded as D-3 in the prototype plan (`docs/prototype/docs/IMPLEMENTATION-PLAN.md`).

## Considered Options

* Single-file HTML as the source format, with PDF and PowerPoint exported from it; phone reader later
* Separate renderers per format

## Decision Outcome

Chosen option: one HTML deck as the source and exports derived from it, because every format then shows the same layout and text.

### Confirmation

* The HTML works offline from one file, except for a demo clip referenced on purpose: a local clip over the embed limit (25 MB), which must sit next to the HTML, or an http(s) link, which needs a network connection. A clip up to the limit is embedded. The poster is always embedded, so the slide still reads offline, and the build prints one line naming every slide whose clip is referenced (issue #24)
* PDF and PowerPoint come from the rendered HTML
* The phone reader is a later issue, not a constraint on today's layouts
