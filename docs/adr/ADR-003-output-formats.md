---
name: ADR-003-output-formats
description: Formats: HTML, live from a laptop, PDF and PowerPoint; phone later
---

# ADR-003: Formats: HTML, live from a laptop, PDF and PowerPoint; phone later

## Status
Accepted. Amended for PowerPoint by #17, then by #175 (29 December 2026): PowerPoint is made from
the rendered page. Extended by #176 (29 December 2026): the default browser
is the second way in. Amended by #178 (29 December 2026): what may be a picture there. Amended by
#182 (30 December 2026): every layout is made from the page. Amended by #183 (31 December 2026):
the drawings per layout are removed, and every shape name but `Title` comes from the page.

## Context and Problem Statement

Decks are presented live from a laptop, sent as files and printed. A phone reader is wanted but not now.

Recorded as D-3 in the prototype plan.

## Considered Options

* Single-file HTML as the source format, with PDF and PowerPoint exported from it; phone reader later
* Separate renderers per format

## Decision Outcome

Chosen option: one HTML deck as the source and exports derived from it, because every format then shows the same layout and text.

Amended for PowerPoint (issue #17): PowerPoint takes the other option, separate renderers per format. Slides made from the rendered HTML would be pictures, so nobody could edit them in PowerPoint, and making them needs a browser that CI does not have (ADR-012). Instead `pitch pptx` draws each slide a second time, natively, from the same `deck.yaml`, layout contracts and style tokens (`src/powerpoint/`). Every format still shows the same text, because both renderers read the one checked deck. The layout may differ slightly, because each layout has its own drawing.

Amended again for PowerPoint (issue #175): PowerPoint is made from the rendered page, with a browser already on the machine. A second drawing per layout differs from the page in sizes, places and line breaks, and every new layout needs one. The two reasons against the page no longer hold: its texts and boxes are read as data and written as native items, so everything stays editable, and an installed browser reads it, the runner's included (ADR-012). `pitch pptx` serves the page once on 127.0.0.1, reads it at 1600×900 with the style's Office fallback fonts, checks the reading strictly and writes it with one general drawing that knows no layout (`src/powerpoint/from_page.py`).

Every deck takes this way, whatever layouts it uses (issue #182), so a new layout needs no PowerPoint code. The drawings of #17, their text measurement and their point sizes are removed (issue #183): the page is the only design of a deck. The title shape is named `Title`; every other shape name comes from the page. Without a browser an export is refused; there is no second way to draw it. The file holds what the page shows: of a layout that shows one panel at a time only the open panel, with one line on stdout per such slide counting the others.

The default browser is the second way in (issue #176), so a person without Chrome, Edge or Chromium can export too. It is opened only when none of the three is installed, never after an installed one failed. The page is the same for both: it reads itself at 1600×900 in its final state, whatever the window and without a browser flag, and then says that the tab can be closed.

Three things are pictures in a file made from the page, and nothing else is (issue #178): the deck's own pictures, a brand pack's visible marks, and the background of a slide behind which the style paints backdrop layers, as one image of its gradient and the layers. The layers are drawn in `src/html/deck.css` alone, so the browser paints them and their shapes are not written a second time; a slide without them keeps its native colour or gradient. The browser also makes a PNG of a picture a slide cannot hold as it is stored, such as an SVG or a WebP. A backdrop is a JPEG of 1920×1080, which keeps a file meant for sharing small; the PNGs keep transparency. Pictures and marks carry alternative text; a background is no shape.

### Confirmation

* The HTML works offline from one file, except for a demo clip referenced on purpose: a local clip over the embed limit (25 MB), which must sit next to the HTML, or an http(s) link, which needs a network connection. A clip up to the limit is embedded. The poster is always embedded, so the slide still reads offline, and the build prints one line naming every slide whose clip is referenced (issue #24)
* PDF comes from the rendered HTML
* PowerPoint is made from the rendered page for every deck. Each slide's title sits in its title placeholder, text is live text and shapes are native shapes, the title's named `Title` and every other named by the page, colours and fonts come only from the chosen style's tokens, and fonts are the style's Office fallback, never embedded. A text outside its slide or cut off by its box is a finding, never shrunk or cut off, and a picture or mark the browser cannot decode refuses the export. `tests/app/test_powerpoint_catalog_system.py` exports every layout's example and finds every text of its page as live text inside its slide
* The phone reader is a later issue, not a constraint on today's layouts
