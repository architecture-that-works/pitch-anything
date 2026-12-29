// The reading script: added only to the copy of the page that `pitch pptx` serves to a browser
// (src/html/reading_copy.py), after page_rasters.js, never to a page `pitch build` writes. It lays every slide out at
// 1600×900 in the style's Office fallback fonts, reads what the layout draws on it, and posts one
// JSON reading, checked by src/powerpoint/reading.py, to the page's own address. It relies on
// reduced motion, under which the page shows every slide whole at once.
(() => {
  'use strict';
  const WIDTH = 1600;
  const HEIGHT = 900;
  const FONTS = ['--font-display', '--font-body', '--font-mono'];
  // What the page draws around the layout: left out.
  const FURNITURE = '.signature, .tracker, .owner-chip, .draft-note';
  const WHITE = /[ \t\r\n\f]+/g;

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

  // How opaque an element is with everything it lies in, the slide left out.
  function opacity(el, slide) {
    let value = 1;
    for (let at = el; at !== slide; at = at.parentElement) value *= Number(getComputedStyle(at).opacity);
    return value;
  }

  // Where a picture `image` is painted in `box` with the CSS `fit` and `position`: the place of
  // the part seen, that part as the share cut off each edge, and the size of the whole.
  function painted(box, image, fit, position, frame) {
    const ratios = [box.width / image.naturalWidth, box.height / image.naturalHeight];
    const scales = {
      contain: Array(2).fill(Math.min(...ratios)), cover: Array(2).fill(Math.max(...ratios)), fill: ratios,
    }[fit];
    if (!scales) throw new Error(`a picture fitted by ${fit}`);
    const width = image.naturalWidth * scales[0];
    const height = image.naturalHeight * scales[1];
    // A percentage is of the room the picture leaves, which is negative when it is cut off.
    const [left, top] = position.split(' ').map((at, axis) => {
      const room = axis ? box.height - height : box.width - width;
      return at.endsWith('%') ? (room * parseFloat(at)) / 100 : parseFloat(at);
    });
    const cut = (past, whole) => Math.max(0, past) / whole;
    const crop = {
      left: cut(-left, width),
      top: cut(-top, height),
      right: cut(left + width - box.width, width),
      bottom: cut(top + height - box.height, height),
    };
    const x = box.left + left + crop.left * width;
    const y = box.top + top + crop.top * height;
    const seen = place(x, y, x + width * (1 - crop.left - crop.right), y + height * (1 - crop.top - crop.bottom), frame);
    return { place: seen, crop, width, height };
  }

  // The deck's own pictures, which a layout marks with the field that names them. One that
  // cannot be decoded is told, with or without a size on the page.
  async function pictures(slide, frame) {
    const found = [];
    for (const el of slide.querySelectorAll('img[data-picture]')) {
      const css = getComputedStyle(el);
      const held = await pageRasters.decode(el.src);
      const box = el.getBoundingClientRect();
      const what = { field: el.dataset.picture, opacity: opacity(el, slide) };
      if (!held) {
        const none = { left: 0, top: 0, right: 0, bottom: 0 };
        found.push({ ...what, ...place(0, 0, 0, 0, { left: 0, top: 0 }), crop: none, decoded: false, image: null });
      } else if (shown(el) && box.width && box.height) {
        const at = painted(box, held.image, css.objectFit, css.objectPosition, frame);
        const image = held.stored ? null : pageRasters.draw(held.src, held.image, at.width, at.height);
        found.push({ ...what, ...at.place, crop: at.crop, decoded: true, image });
      }
    }
    return found;
  }

  // The brand pack's marks the style shows; an image of null is one that cannot be decoded.
  async function marks(slide, frame) {
    const found = [];
    for (const el of slide.querySelectorAll('.mark')) {
      const css = getComputedStyle(el);
      const box = el.getBoundingClientRect();
      if (!shown(el) || css.backgroundImage === 'none' || !box.width || !box.height) continue;
      const src = /^url\("(.*)"\)$/.exec(css.backgroundImage)[1];
      const slot = Array.from(el.classList, (name) => /^mark-(.+)$/.exec(name)).find(Boolean)[1];
      const what = { slot, opacity: opacity(el, slide) };
      const held = await pageRasters.decode(src);
      if (held) {
        const at = painted(box, held.image, css.backgroundSize, css.backgroundPosition, frame);
        found.push({ ...what, ...at.place, image: pageRasters.draw(src, held.image, at.width, at.height) });
      } else {
        found.push({ ...what, ...place(box.left, box.top, box.right, box.bottom, frame), image: null });
      }
    }
    return found;
  }

  const LAYER = ['color', 'image', 'size', 'position', 'repeat'].map((name) => `background-${name}`);
  // Whether CSS names a colour that is not fully transparent.
  const inked = (value) => Array.from(value.matchAll(/(?:rgba?|color)\(([^()]*)\)/g))
    .some(([, parts]) => Number(parts.split(/[,/]/)[parts.includes('/') ? 1 : 3] ?? 1) > 0);

  // The slide's background with the backdrop layers the stylesheet paints over it, as one
  // image; null when it paints none.
  async function backdrop(slide) {
    const layers = ['::before', '::after'].map((name) => getComputedStyle(slide, name))
      .filter((css) => css.content !== 'none' && inked(`${css.backgroundColor} ${css.backgroundImage}`));
    if (!layers.length) return null;
    const styles = [getComputedStyle(slide), ...layers].map((css) =>
      Object.fromEntries([...LAYER, 'opacity'].map((name) => [name, css.getPropertyValue(name)])));
    return pageRasters.paint(styles, WIDTH, HEIGHT);
  }

  async function read(slide) {
    const frame = slide.getBoundingClientRect();
    return {
      background: background(slide),
      backdrop: await backdrop(slide),
      boxes: boxes(slide, frame),
      marks: await marks(slide, frame),
      pictures: await pictures(slide, frame),
      texts: texts(slide, frame),
    };
  }

  async function reading() {
    const root = document.documentElement;
    root.style.setProperty('--u', `${WIDTH / 100}px`);
    FONTS.forEach((font) => root.style.setProperty(font, `var(${font}-fallback)`));
    await document.fonts.ready;
    press('Home');
    const slides = [];
    for (const slide of document.querySelectorAll('#deck > .slide')) {
      slides.push(await read(slide)); // only the slide shown has a size, so one at a time
      press('ArrowRight');
    }
    return { width: WIDTH, height: HEIGHT, images: pageRasters.images, slides };
  }

  // A failure is posted too: it is refused at once, where silence would take the whole wait.
  addEventListener('load', () => reading()
    .catch((error) => ({ error: String(error) }))
    .then((body) => fetch(location.href, { method: 'POST', body: JSON.stringify(body) })));
})();
