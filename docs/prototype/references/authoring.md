# Authoring · deck.yaml

A deck is one YAML file. The build turns it into one self-contained HTML file.

```yaml
meta:
  title: Drift right under my nose        # tab title and overview
  theme: atw-night                         # atw-night | atw-chartroom | studio | path/to/theme.css
  lang: en
  footer: "Yannic · Architecture that Works · Hands-on architecture you can run, not just admire on a slide."
  css: extra.css                           # optional, a file or an inline string, for one-off tweaks
  design:                                  # written into the page header; forces you to decide
    voice: warm, concrete, a little self-ironic
    idea: a night watch on deck, the helm steady while the course drifts
    picture: the helm mark, live meters and builds as the evidence
lint:                                      # all optional, these are the defaults
  no_dashes: true
  max_colons: 1
  max_words: 70
  require_notes: true

slides:
  - pattern: statement                     # one of references/patterns.md
    text: The agents write the code. My job shifted to *understanding* it.
    sub: And understanding turns out to be the harder part.
    notes: |
      What to say. Blank line for a new paragraph.
    # every slide also takes: id, bg (grid | glow | beam | deep | plain), footer: false
```

## Placing things by hand
- **Any slide** can position its named regions with `boxes`, in percent of the slide. Region names per pattern are the `data-box` values (cover: text, mark · split: text, visual · bignum: num, text · and so on; `measure.py` lists them). Height is optional, and without it text can still grow. Boxes apply above 760px wide, so phones keep the automatic layout.
  ```yaml
  boxes: {text: {x: 32.5, y: 54, w: 48}, mark: {x: 70, y: 20, w: 22, h: 39}}
  ```
- **The canvas pattern** is a freeform slide. Each element has a `type` (text, shape, placeholder, image, mark) and a `box`. Start from a layout preset in `patterns/canvas.layouts.yaml`.
  ```yaml
  - pattern: canvas
    title: How a deck ships
    elements:
      - {type: text, style: h2, text: How a deck ships, box: {x: 7, y: 9, w: 60, h: 10}}
      - {type: shape, shape: round, fill: soft, stroke: accent, label: Build, box: {x: 7, y: 40, w: 22, h: 20}}
      - {type: shape, shape: arrow, stroke: accent, box: {x: 30.5, y: 47, w: 9, h: 6}, reveal: step}
      - {type: placeholder, role: body, id: caption, box: {x: 7, y: 72, w: 86, h: 10}}
  ```
  Text styles: mega, h1, h2, lead, body, small, kicker, mono. Shapes: rect, round, ellipse, diamond, arrow, line. Fills: raise, soft, accent, deep, ink, none. Strokes: line, accent, ink, none. `reveal: step` makes an element a fragment, `reveal: none` keeps it still. Empty placeholders show only in the studio.

## Deck Studio
```bash
python scripts/studio.py talks/my-talk/deck.yaml      # open http://127.0.0.1:8765
```
Select, drag, resize (with snapping and guides), nudge with the arrows, edit in the inspector, add slides, shapes and placeholders, switch style, check, export a PDF. Every change is written to deck.yaml and the slide is re-rendered headless, and that render is the thumbnail and the measured box you see.

Nothing polls. The browser listens to one event stream. deck.yaml, patterns, themes and engine are watched with OS file events, so edits made elsewhere show up in about half a second.

**With GitHub.** When the deck lives in a clone of a GitHub repository:
```bash
gh extension install cli/gh-webhook                    # once
python scripts/studio.py talks/my-talk/deck.yaml --github
```
The studio subscribes to the repository's push, pull request, review and comment events through `gh webhook forward`, an outbound connection with signed deliveries. A teammate's push to your branch that changes the deck is pulled and re-rendered. If you have unsaved studio work, it is flagged instead of pulled. Comments that mention "slide N" link straight to that slide. Commit and push from the Activity panel.

## Inline text
- `*word*` becomes the accent emphasis, `**word**` strong, `` `code` `` code, a newline a line break.
- Everything is escaped. Raw HTML only in `raw.html` or a split `visual: {kind: html}`.

## YAML gotchas
- In flow maps `{a: x, b: y}` a comma ends the value. Quote any value with a comma: `{detail: "First this, then that"}`. The check flags the broken keys as unknown.
- Quote values that start with a special character or look like numbers you want as text: `when: "0.2"`.

## Commands
```bash
python scripts/new_deck.py talks/my-talk --title "My talk" --minutes 15   # scaffold, every TODO is a check error
python scripts/build.py   talks/my-talk/deck.yaml                          # → talks/my-talk/build/deck.html
python scripts/check.py   talks/my-talk/deck.yaml                          # static + headless runtime checks
python scripts/render.py  talks/my-talk/build/deck.html --motion 5         # PNGs, contact sheets, motion strip
python scripts/review.py  talks/my-talk/deck.yaml                          # all of the above as a review packet
python scripts/catalog.py [--theme atw-chartroom]                          # rebuild catalog and patterns.md
python scripts/measure.py talks/my-talk/deck.yaml --slide 4 [--pin]        # rendered boxes, optionally written back
python scripts/export.py  talks/my-talk/deck.yaml [--theme atw-chartroom]  # → build/deck.pdf
python scripts/studio.py  talks/my-talk/deck.yaml [--port 8765]            # Deck Studio
```
Requirements: Python 3.10+, `jinja2`, `pyyaml`, `pillow`, `playwright` (and either `python -m playwright install chromium` or a system Chrome).

## Presenting
Arrow keys, space or page keys step through fragments then slides; Home and End jump. **O** overview, **N** speaker notes, **F** fullscreen, **Esc** closes panels. Tap the left third to go back, anywhere else to go forward. On phones, swipe. Every slide has a deep link, `#slide-4` or its `id`.
