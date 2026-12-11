# Engine API · for new patterns and raw slides

The engine is `engine/deck.css` + `engine/deck.js`, inlined by the build. Patterns are Jinja templates that only emit markup using these hooks.

## Slide shell (made by the build)
```html
<section class="slide" id="slide-3" data-pattern="statement" data-title="…" data-bg="beam">
  <div class="bg"></div>          <!-- background layer, Ken Burns drift when active -->
  <div class="frame">…pattern…</div>
  <footer class="slide-foot">…</footer>
  <aside class="notes">…</aside>
</section>
```
The active slide gets `.is-active`. Each slide is a size container named `slide`; use `@container slide (max-width:760px)` for narrow layouts.

## Tokens
- Size: `--u` (1% of a fitted 16:9 canvas), `--t-mega --t-h1 --t-h2 --t-lead --t-body --t-small`, `--gap`, `--pad-x --pad-t --pad-b`.
- Theme: `--bg --bg-deep --bg-raise --term-bg --ink --muted --faint --accent --accent-text --accent-soft --accent-ink --line --line-strong --grid-line --glow --vignette --grain --font-display --font-body --font-mono --radius`.

## Classes and attributes
| Hook | Effect |
|---|---|
| `.r` + `data-i="n"` | reveal on entry, staggered by n × 120ms. Add `.blur .wipe .fade .zoom .left` for the flavour |
| `.f` | fragment. Hidden until stepped; auto builds on swipe; `.on` when shown |
| `data-type` (+ `data-speed`, `data-caret="keep"`) | typewriter, layout stable via a hidden ghost copy |
| `data-seq` | appears in sequence after the typewriters on that slide |
| `data-count="333"` (+ `data-prefix data-suffix data-decimals data-delay`) | count up on entry |
| `data-meter` with `.meter-fill` and `[data-meter-count]` | fills with the share of fragments shown |
| `data-pipeline` with `.stage` buttons, `.stage-detail`, `.pipe-token` | autoplaying, tappable flow |
| `data-cycle` with `.node[data-detail]` and `.cycle-detail` | autoplaying, tappable loop |
| `data-tabs` with `role=tab` / `role=tabpanel` | tabs with arrow keys |
| `data-interactive` | taps inside do not advance the deck |
| `data-box="name"` | a movable region. Slide `boxes.name` positions it; Deck Studio and measure.py use it. Put it only on top-level regions, never nested |
| `data-canvas` | the freeform canvas container; elements inside are boxed relative to it |
| `data-autoplay="false"`, `data-interval` | on pipeline and cycle roots |

Shared classes: `.head .kicker .lead .body .byline .note .caption .list .visual .display .t-mega .t-h1 .t-h2`.

## JavaScript
```js
deck.go(i, {instant: true, nav: 'key' | 'scroll'})   // 0-based
deck.next(); deck.prev(); deck.revealAll();
deck.index; deck.count; deck.slides
deck.studio(i)        // studio mode: everything at its final state, no motion, placeholders visible
deck.printMode(true)  // print mode: all slides stacked one per page (also runs on beforeprint)
```
`nav: 'key'` arrives with fragments hidden (speaker steps), `'scroll'` auto builds them.

## Writing a new pattern
1. Copy the closest pattern to `patterns/<name>.html`.
2. Fill the YAML header: `name, summary, when, bg, params` (with `type`, `required`, `min`, `max`, `enum`, `keys`, `required_keys`, `default`) and a realistic `example`. Add `footer: false` or `one_at_a_time` if needed.
3. Emit markup with the hooks above; put new CSS in a `pattern: <name>` block in `engine/deck.css` plus its narrow rules.
4. `python scripts/catalog.py && python scripts/check.py examples/catalog/deck.yaml` must pass with 0 errors, then render and look at both sheets.
5. Add a line to `CHANGELOG.md` under Unreleased.
