---
name: ADR-003-output-formats
description: Formats: HTML, live from a laptop, PDF and PowerPoint; phone later
---

# ADR-003: Formats: HTML, live from a laptop, PDF and PowerPoint; phone later

## Status
Accepted

## Context and Problem Statement

Decks are presented live from a laptop, sent as files and printed. A phone reader is wanted but not now.

Recorded as D-3 in the prototype plan.

## Considered Options

* Single-file HTML as the source format, with PDF and PowerPoint exported from it; phone reader later
* Separate renderers per format

## Decision Outcome

Chosen option: one HTML deck as the source and exports derived from it, because every format then shows the same layout and text.

Amended for PowerPoint (issue #17): PowerPoint takes the other option, separate renderers per format. Slides made from the rendered HTML would be pictures, so nobody could edit them in PowerPoint, and making them needs a browser that CI does not have (ADR-012). Instead `pitch pptx` draws each slide a second time, natively, from the same `deck.yaml`, layout contracts and style tokens (`src/powerpoint/`). Every format still shows the same text, because both renderers read the one checked deck. The layout may differ slightly, because each layout has its own drawing.

### Confirmation

* The HTML works offline from one file, except for a demo clip referenced on purpose: a local clip over the embed limit (25 MB), which must sit next to the HTML, or an http(s) link, which needs a network connection. A clip up to the limit is embedded. The poster is always embedded, so the slide still reads offline, and the build prints one line naming every slide whose clip is referenced (issue #24)
* PDF comes from the rendered HTML
* PowerPoint is drawn from the deck model, not the HTML: each slide's title sits in its title placeholder, text is live text and shapes are native shapes with stable names, colours and fonts come only from the chosen style's tokens, and fonts are the style's Office fallback, never embedded. Text that does not fit its box at its smallest size is a finding, never shrunk or cut off. A layout without a PowerPoint drawing fails the export
* The phone reader is a later issue, not a constraint on today's layouts
