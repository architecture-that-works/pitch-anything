// The one judgement of a slide's texts, for the reading script (page_reading.js) and the browser
// test's probe: `visuallyHidden(el)` says whether an element is there for screen readers only, and
// `unfitTexts(slide)` lists the other texts that lie outside the slide or are cut off by their box,
// as [{ text, problem }]. The slide must be displayed when it is judged. The script goes only into
// a copy of the page (reading_copy.py), never into a page `pitch build` writes.
(() => {
  'use strict';
  const EDGE = 1; // a pixel of rounding is no finding
  const SHOWN_TEXT = 60;

  const textNodes = (el) => Array.from(el.childNodes).filter((n) => n.nodeType === Node.TEXT_NODE);
  const ownText = (el) => textNodes(el)
    .map((n) => n.textContent)
    .join('')
    .replace(/\s+/g, ' ')
    .trim();

  // Clipped down to nothing: a box of a pixel under hidden overflow, or a clip that leaves no area.
  function clippedAway(el) {
    const css = getComputedStyle(el);
    const box = el.getBoundingClientRect();
    if (css.overflow !== 'visible' && box.width <= EDGE && box.height <= EDGE) return true;
    const inset = /^inset\((.*?)(?: round .*)?\)$/.exec(css.clipPath);
    if (inset) {
      const [top, right = top, bottom = top, left = right] = inset[1].split(' ');
      const taken = (side, length) => parseFloat(side) * (side.endsWith('%') ? length / 100 : 1);
      if (box.width - taken(left, box.width) - taken(right, box.width) < EDGE ||
        box.height - taken(top, box.height) - taken(bottom, box.height) < EDGE) return true;
    }
    const rect = /^rect\((.*)\)$/.exec(css.clip);
    if (!rect) return false;
    const [top, right, bottom, left] = rect[1].split(', ').map(parseFloat);
    return right - left <= EDGE || bottom - top <= EDGE;
  }

  // Hidden for screen readers only: the element, or one it lies in on its slide, is clipped away.
  function visuallyHidden(el) {
    for (let a = el; a && !a.matches('.slide'); a = a.parentElement) {
      if (clippedAway(a)) return true;
    }
    return false;
  }

  const clips = (css) => /hidden|clip/.test(css.overflow) || css.textOverflow === 'ellipsis';
  const beyond = (inner, outer) => inner.left < outer.left - EDGE || inner.top < outer.top - EDGE ||
    inner.right > outer.right + EDGE || inner.bottom > outer.bottom + EDGE;

  // The box of an element and of its own text, which runs out of it when a word is too long;
  // text an element clips itself is judged by `cutOff`.
  function reach(el) {
    const box = el.getBoundingClientRect();
    if (clips(getComputedStyle(el))) return box;
    const range = document.createRange();
    const boxes = textNodes(el).filter((n) => n.textContent.trim()).flatMap((n) => {
      range.selectNodeContents(n);
      return Array.from(range.getClientRects());
    }).concat(box);
    const most = (side, pick) => pick(...boxes.map((b) => b[side]));
    return {
      left: most('left', Math.min),
      top: most('top', Math.min),
      right: most('right', Math.max),
      bottom: most('bottom', Math.max),
    };
  }

  function cutOff(el, slide, box) {
    if (clips(getComputedStyle(el)) &&
      (el.scrollWidth > el.clientWidth + EDGE || el.scrollHeight > el.clientHeight + EDGE)) return true;
    for (let a = el.parentElement; a && a !== slide; a = a.parentElement) {
      if (clips(getComputedStyle(a)) && beyond(box, a.getBoundingClientRect())) return true;
    }
    return false;
  }

  window.visuallyHidden = visuallyHidden;
  window.unfitTexts = (slide) => {
    const frame = slide.getBoundingClientRect();
    return Array.from(slide.querySelectorAll('*')).flatMap((el) => {
      const text = ownText(el);
      if (!text || !el.getClientRects().length) return [];
      if (getComputedStyle(el).visibility === 'hidden' || visuallyHidden(el)) return [];
      const box = reach(el);
      const problem = beyond(box, frame) ? 'outside its slide'
        : cutOff(el, slide, box) ? 'cut off by its box' : null;
      return problem ? [{ text: text.slice(0, SHOWN_TEXT), problem }] : [];
    });
  };
})();
