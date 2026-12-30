// The one judgement of whether a slide's texts fit, for the reading script (page_reading.js) and
// the browser test's probe: `unfitTexts(slide)` lists the texts that lie outside the slide or are
// cut off by their box, as [{ text, problem }]. The slide must be displayed when it is judged. It
// goes only into a copy of the page (reading_copy.py), never into a page `pitch build` writes.
window.unfitTexts = (() => {
  'use strict';
  const EDGE = 1; // a pixel of rounding is no finding
  const SHOWN_TEXT = 60;

  const textNodes = (el) => Array.from(el.childNodes).filter((n) => n.nodeType === Node.TEXT_NODE);
  const ownText = (el) => textNodes(el)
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

  return (slide) => {
    const frame = slide.getBoundingClientRect();
    return Array.from(slide.querySelectorAll('*')).flatMap((el) => {
      const text = ownText(el);
      if (!text || !el.getClientRects().length) return [];
      if (getComputedStyle(el).visibility === 'hidden' || visuallyHidden(el, slide)) return [];
      const box = reach(el);
      const problem = beyond(box, frame) ? 'outside its slide'
        : cutOff(el, slide, box) ? 'cut off by its box' : null;
      return problem ? [{ text: text.slice(0, SHOWN_TEXT), problem }] : [];
    });
  };
})();
