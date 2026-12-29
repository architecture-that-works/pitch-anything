// The reading script: added only to the copy of the page that `pitch pptx` serves to a browser
// (src/html/reading_copy.py), never to a page `pitch build` writes. It lays every slide out at
// 1600×900 in the style's Office fallback fonts, reads what the layout draws on it, and posts one
// JSON reading, checked by src/powerpoint/reading.py, to the page's own address. It needs no
// browser flag: the window may have any size, and every slide is read whole and still, with
// reduced motion or without.
(() => {
  'use strict';
  const WIDTH = 1600;
  const HEIGHT = 900;
  const FONTS = ['--font-display', '--font-body', '--font-mono'];
  // What the page draws around the layout: left out.
  const FURNITURE = '.signature, .tracker, .owner-chip, .draft-note';
  const WHITE = /[ \t\r\n\f]+/g;

  const root = document.documentElement;
  // Set before the page's own script reads it: the first slide opens without counting numbers.
  history.replaceState(null, '', '#slide-1');

  const press = (key) =>
    document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));

  // #rrggbb, or the colour as computed when it is not opaque: the check then refuses it.
  function hex(colour) {
    const m = /^rgb\((\d+), (\d+), (\d+)\)$/.exec(colour);
    return m ? `#${m.slice(1).map((v) => Number(v).toString(16).padStart(2, '0')).join('')}` : colour;
  }

  // The slide's own background: its linear gradient, which the browser writes without the
  // default angle, or else its colour.
  function background(slide) {
    const css = getComputedStyle(slide);
    if (css.backgroundImage === 'none') return { angle: 180, stops: [hex(css.backgroundColor)] };
    const m = /^linear-gradient\((?:(-?[\d.]+)deg, )?(rgb.*)\)$/.exec(css.backgroundImage);
    if (!m) throw new Error(`a background of ${css.backgroundImage}`);
    return { angle: m[1] === undefined ? 180 : Number(m[1]), stops: m[2].split(/, (?=rgb)/).map(hex) };
  }

  const shown = (el) => el.checkVisibility({ visibilityProperty: true, opacityProperty: true });

  function place(left, top, right, bottom, frame) {
    return { x: left - frame.left, y: top - frame.top, w: right - left, h: bottom - top };
  }

  // Plain filled boxes: opaque, square and without a border or a picture.
  function boxes(slide, frame) {
    return Array.from(slide.querySelectorAll('*')).flatMap((el) => {
      const css = getComputedStyle(el);
      const box = el.getBoundingClientRect();
      const fill = hex(css.backgroundColor);
      const plain = fill.startsWith('#') && css.backgroundImage === 'none' &&
        css.borderRadius === '0px' && css.borderWidth === '0px';
      if (!plain || !box.width || !box.height || el.closest(FURNITURE) || !shown(el)) return [];
      return [{ ...place(box.left, box.top, box.right, box.bottom, frame), fill }];
    });
  }

  // The element whose lines a text node flows in.
  function flowOf(node) {
    let el = node.parentElement;
    while (['inline', 'contents'].includes(getComputedStyle(el).display)) el = el.parentElement;
    return el;
  }

  // The runs of one block, white space collapsed across them as the page shows it.
  function runsOf(nodes) {
    let spaced = true;
    const runs = nodes.map((node) => {
      let text = node.textContent.replace(WHITE, ' ');
      if (spaced) text = text.replace(/^ /, '');
      if (text) spaced = text.endsWith(' ');
      const css = getComputedStyle(node.parentElement);
      return {
        text,
        font: css.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, ''),
        size: parseFloat(css.fontSize),
        bold: Number(css.fontWeight) >= 600,
        colour: hex(css.color),
        spacing: parseFloat(css.letterSpacing) || 0, // "normal" is none
        caps: css.textTransform === 'uppercase',
      };
    }).filter((run) => run.text);
    const last = runs.at(-1);
    if (last) last.text = last.text.replace(/ $/, '');
    return runs.filter((run) => run.text);
  }

  // The pixels between two lines; "normal" is the font's own, so a line is measured.
  function lineHeight(el, css) {
    if (css.lineHeight !== 'normal') return parseFloat(css.lineHeight);
    const line = document.createElement('span');
    line.style.cssText = 'position: absolute; visibility: hidden; display: block; padding: 0; border: 0';
    line.textContent = 'X';
    el.append(line);
    const { height } = line.getBoundingClientRect();
    line.remove();
    return height;
  }

  // The content box, widened to the lines its text takes, so text past its box is seen.
  function textPlace(el, nodes, css, line, frame) {
    const box = el.getBoundingClientRect();
    const px = (name) => parseFloat(css[name]);
    let left = box.left + px('borderLeftWidth') + px('paddingLeft');
    let top = box.top + px('borderTopWidth') + px('paddingTop');
    let right = box.right - px('borderRightWidth') - px('paddingRight');
    let bottom = box.bottom - px('borderBottomWidth') - px('paddingBottom');
    const range = document.createRange();
    nodes.forEach((node) => {
      range.selectNodeContents(node);
      Array.from(range.getClientRects()).filter((r) => r.width).forEach((r) => {
        // A rect is as high as its font; its line is around the same middle.
        const middle = (r.top + r.bottom) / 2;
        left = Math.min(left, r.left);
        right = Math.max(right, r.right);
        top = Math.min(top, middle - line / 2);
        bottom = Math.max(bottom, middle + line / 2);
      });
    });
    return place(left, top, right, bottom, frame);
  }

  const ALIGN = { center: 'center', right: 'right', end: 'right' };

  function texts(slide, frame) {
    const blocks = new Map();
    const walker = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.parentElement.closest(FURNITURE) || !shown(node.parentElement)) continue;
      const el = flowOf(node);
      blocks.set(el, [...(blocks.get(el) || []), node]);
    }
    return Array.from(blocks).flatMap(([el, nodes]) => {
      const runs = runsOf(nodes);
      if (!runs.length) return [];
      const css = getComputedStyle(el);
      const line = lineHeight(el, css);
      return [{
        ...textPlace(el, nodes, css, line, frame),
        align: ALIGN[css.textAlign] || 'left',
        line_height: line,
        title: el.closest('[data-slide-title]') !== null,
        runs,
      }];
    });
  }

  function read(slide) {
    const frame = slide.getBoundingClientRect();
    return { background: background(slide), boxes: boxes(slide, frame), texts: texts(slide, frame) };
  }

  async function reading() {
    root.style.setProperty('--u', `${WIDTH / 100}px`);
    FONTS.forEach((font) => root.style.setProperty(font, `var(${font}-fallback)`));
    await document.fonts.ready;
    // Backwards, because the page shows a slide entered from behind with every step revealed.
    // Nothing waits in between, so no number has started to count when its slide is read.
    press('End');
    const slides = Array.from(document.querySelectorAll('#deck > .slide')).reverse().map((slide) => {
      root.setAttribute('data-opening', ''); // no entry motion (deck.css); each key clears it
      const what = read(slide);
      press('ArrowLeft');
      return what;
    });
    return { width: WIDTH, height: HEIGHT, slides: slides.reverse() };
  }

  // Said once the command has the reading: in the default browser the tab is the person's.
  function close() {
    const line = document.createElement('p');
    line.textContent = 'You can close this tab.';
    document.body.replaceChildren(line);
  }

  // A failure is posted too: it is refused at once, where silence would take the whole wait.
  addEventListener('load', () => reading()
    .catch((error) => ({ error: String(error) }))
    .then((body) => fetch(location.href, { method: 'POST', body: JSON.stringify(body) }))
    .then((response) => response.ok && close()));
})();
