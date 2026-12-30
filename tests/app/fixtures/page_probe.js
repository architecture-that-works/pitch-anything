// The page probe: test data read only by tests/app/test_page_in_a_browser.py, never part of a
// build. Put ahead of the page's own script and after the shared fit script
// (src/html/text_fit.js), it records the page script's errors; when the page has loaded it walks
// the deck with the page's own keys, checks which slide each key shows, collects each slide's
// unfit texts, and writes one JSON result into a pre element, id page-probe.
(() => {
  'use strict';
  const errors = [];
  addEventListener('error', (e) => errors.push(e.message || String(e.error)));
  addEventListener('unhandledrejection', (e) => errors.push(`unhandled rejection: ${e.reason}`));

  const press = (key) =>
    document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));

  // The slide a presenter sees: the one whose computed display is not none (1-based).
  function shown(slides) {
    const displayed = slides.flatMap((s, i) => (getComputedStyle(s).display === 'none' ? [] : [i + 1]));
    return displayed.length === 1 ? displayed[0] : null;
  }

  addEventListener('load', () => {
    const slides = Array.from(document.querySelectorAll('#deck > .slide'));
    const moves = [];
    const findings = [];
    const opened = Number((/^#slide-(\d+)$/.exec(location.hash) || [])[1]);
    moves.push({ step: location.hash, expected: opened, shown: shown(slides) });
    press('Home');
    for (let i = 1; i <= slides.length; i += 1) {
      const { pattern: layout } = slides[i - 1].dataset;
      findings.push(...unfitTexts(slides[i - 1]).map((unfit) => ({ slide: i, layout, ...unfit })));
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
