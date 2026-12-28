// The page probe: test data read only by tests/app/test_page_in_a_browser.py, never part of a
// build. Put ahead of the page's own script, it records that script's errors; when the page has
// loaded it walks the deck with the page's own keys, checks which slide each key shows and how
// each displayed text fits, and writes one JSON result into a pre element, id page-probe.
(() => {
  'use strict';
  const errors = [];
  addEventListener('error', (e) => errors.push(e.message || String(e.error)));
  addEventListener('unhandledrejection', (e) => errors.push(`unhandled rejection: ${e.reason}`));

  const EDGE = 1; // a pixel of rounding is no finding
  const SHOWN_TEXT = 60;

  const press = (key) =>
    document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));

  // The slide a presenter sees: the one whose computed display is not none (1-based).
  function shown(slides) {
    const displayed = slides.flatMap((s, i) => (getComputedStyle(s).display === 'none' ? [] : [i + 1]));
    return displayed.length === 1 ? displayed[0] : null;
  }

  const ownText = (el) => Array.from(el.childNodes)
    .filter((n) => n.nodeType === Node.TEXT_NODE)
    .map((n) => n.textContent)
    .join('')
    .replace(/\s+/g, ' ')
    .trim();

  // Hidden for screen readers only: clipped by an inset, or a box of a pixel under hidden overflow.
  function visuallyHidden(el, slide) {
    for (let a = el; a && a !== slide; a = a.parentElement) {
      const css = getComputedStyle(a);
      if (/inset/.test(css.clipPath) || /rect\(/.test(css.clip)) return true;
      const box = a.getBoundingClientRect();
      if (css.overflow !== 'visible' && box.width <= EDGE && box.height <= EDGE) return true;
    }
    return false;
  }

  const clips = (css) => /hidden|clip/.test(css.overflow) || css.textOverflow === 'ellipsis';
  const beyond = (inner, outer) => inner.left < outer.left - EDGE || inner.top < outer.top - EDGE ||
    inner.right > outer.right + EDGE || inner.bottom > outer.bottom + EDGE;

  function cutOff(el, slide, box) {
    if (clips(getComputedStyle(el)) &&
      (el.scrollWidth > el.clientWidth + EDGE || el.scrollHeight > el.clientHeight + EDGE)) return true;
    for (let a = el.parentElement; a && a !== slide; a = a.parentElement) {
      if (clips(getComputedStyle(a)) && beyond(box, a.getBoundingClientRect())) return true;
    }
    return false;
  }

  function fit(slide, number, findings) {
    const frame = slide.getBoundingClientRect();
    slide.querySelectorAll('*').forEach((el) => {
      const text = ownText(el);
      if (!text || !el.getClientRects().length) return;
      if (getComputedStyle(el).visibility === 'hidden' || visuallyHidden(el, slide)) return;
      const box = el.getBoundingClientRect();
      const problem = beyond(box, frame) ? 'outside its slide'
        : cutOff(el, slide, box) ? 'cut off by its box' : null;
      if (problem) {
        findings.push({ slide: number, layout: slide.dataset.pattern, text: text.slice(0, SHOWN_TEXT), problem });
      }
    });
  }

  addEventListener('load', () => {
    const slides = Array.from(document.querySelectorAll('#deck > .slide'));
    const moves = [];
    const findings = [];
    const opened = Number((/^#slide-(\d+)$/.exec(location.hash) || [])[1]);
    moves.push({ step: location.hash, expected: opened, shown: shown(slides) });
    press('Home');
    for (let i = 1; i <= slides.length; i += 1) {
      fit(slides[i - 1], i, findings);
      if (i === slides.length) break;
      press('ArrowRight');
      moves.push({ step: 'ArrowRight', expected: i + 1, shown: shown(slides) });
    }
    press('Home');
    press('End');
    moves.push({ step: 'End', expected: slides.length, shown: shown(slides) });
    const out = document.createElement('pre');
    out.id = 'page-probe';
    out.textContent = JSON.stringify({ errors, moves, findings });
    document.body.append(out);
  });
})();
