// The reading script: added only to the copy of the page that `pitch pptx` serves to a browser
// (src/html/reading_copy.py), after page_rasters.js, never to a page `pitch build` writes. It lays
// every slide out at 1600×900 in the style's Office fallback fonts, reads what the layout draws on
// it, and posts one JSON reading, checked by src/powerpoint/reading.py, to the page's own address.
// It needs no browser flag: the window may have any size, and every slide is read whole and still,
// with reduced motion or without.
(() => {
  'use strict';
  const WIDTH = 1600;
  const HEIGHT = 900;
  const FONTS = ['--font-display', '--font-body', '--font-mono'];
  // What the page draws around the layout: left out.
  const FURNITURE = '.signature, .tracker, .owner-chip, .draft-note';
  // Classes the page's script sets while it runs: no part of an element's name.
  const STATE = /^is-/;
  const DRAWN = 'path, line, polyline, polygon, rect, circle, ellipse';

  const root = document.documentElement;
  // Set before the page's own script reads it: the first slide opens without counting numbers.
  history.replaceState(null, '', '#slide-1');

  const press = (key) =>
    document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));

  // A computed colour as #rrggbb and its opacity; any other colour as computed: the check then
  // refuses it.
  function paintOf(colour, opacity = 1) {
    const m = /^rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)$/.exec(colour);
    if (!m) return { colour, opacity };
    const hex = m.slice(1, 4).map((v) => Number(v).toString(16).padStart(2, '0')).join('');
    return { colour: `#${hex}`, opacity: opacity * Number(m[4] ?? 1) };
  }

  // The slide's own background: its linear gradient, which the browser writes without the
  // default angle, or else its colour.
  function background(slide) {
    const css = getComputedStyle(slide);
    const opaque = (colour) => {
      const paint = paintOf(colour);
      return paint.opacity === 1 ? paint.colour : colour;
    };
    if (css.backgroundImage === 'none') return { angle: 180, stops: [opaque(css.backgroundColor)] };
    const m = /^linear-gradient\((?:(-?[\d.]+)deg, )?(rgb.*)\)$/.exec(css.backgroundImage);
    if (!m) throw new Error(`a background of ${css.backgroundImage}`);
    return { angle: m[1] === undefined ? 180 : Number(m[1]), stops: m[2].split(/, (?=rgb)/).map(opaque) };
  }

  const upTo = (el) => {
    const chain = [];
    for (let a = el; a && !a.matches('.slide'); a = a.parentElement) chain.push(a);
    return chain;
  };

  // Clipped down to nothing, as text for screen readers only is: a box of a pixel under hidden
  // overflow, or a clip that leaves no area.
  function clippedAway(el) {
    const css = getComputedStyle(el);
    const box = el.getBoundingClientRect();
    if (css.overflow !== 'visible' && box.width <= 1 && box.height <= 1) return true;
    if (/^inset\((5\d|[6-9]\d|100)(\.\d+)?%/.test(css.clipPath)) return true;
    const clip = /^rect\((.*)\)$/.exec(css.clip);
    if (!clip) return false;
    const [top, right, bottom, left] = clip[1].split(', ').map(parseFloat);
    return right - left <= 1 || bottom - top <= 1;
  }

  // Whether the page paints an element, whatever it tells a screen reader (aria-hidden).
  function painted(el) {
    const [box] = upTo(el).filter((a) => getComputedStyle(a).display !== 'contents');
    return box !== undefined &&
      box.checkVisibility({ visibilityProperty: true, opacityProperty: true }) &&
      !upTo(box).some(clippedAway);
  }

  // The opacity of an element with that of everything it lies in.
  const opacityOf = (el) =>
    upTo(el).reduce((product, a) => product * Number(getComputedStyle(a).opacity), 1);

  // The degrees an element is turned clockwise, 0 to 360, with everything it lies in.
  function angleOf(el) {
    const whole = upTo(el).reduce((matrix, a) => {
      const css = getComputedStyle(a);
      const own = new DOMMatrix();
      if (css.rotate !== 'none') own.rotateSelf(parseFloat(css.rotate));
      if (css.transform !== 'none') own.multiplySelf(new DOMMatrix(css.transform));
      return own.multiply(matrix);
    }, new DOMMatrix());
    const degrees = (Math.atan2(whole.b, whole.a) * 180) / Math.PI;
    return (Math.round(degrees * 100) / 100 + 360) % 360;
  }

  // The slot of a brand pack's mark; undefined for any other element.
  const slotOf = (el) => (el.matches('.mark')
    ? Array.from(el.classList, (c) => /^mark-(.+)$/.exec(c)?.[1]).find(Boolean) : undefined);

  // Names. An element's own, from its data-name, picture field, mark slot, class or tag,
  // and those of what it may show beside its text: all are given out for every element, shown or not, in document order, so
  // they are the same in every style.
  function namesOf(slide) {
    const taken = new Set(['Title']);
    const unused = (base) => {
      let name = base;
      for (let n = 2; taken.has(name); n += 1) name = `${base} ${n}`;
      taken.add(name);
      return name;
    };
    const wordsOf = (el) => {
      const given = el.dataset.name || el.dataset.picture?.replace('.', ' ') || slotOf(el) ||
        Array.from(el.classList).find((c) => !STATE.test(c));
      const text = (given || '').replace(/[-_\s]+/g, ' ').trim() || el.localName;
      return text[0].toUpperCase() + text.slice(1);
    };
    const parts = (own) => ({ own, box: unused(`${own} box`), outline: unused(`${own} outline`) });
    const names = new Map(Array.from(slide.querySelectorAll('*'), (el) => [el, unused(wordsOf(el))]));
    names.forEach((own, el) => {
      const generated = ['before', 'after', 'marker'].map((which) => [which, parts(unused(`${own} ${which}`))]);
      names.set(el, { ...parts(own), ...Object.fromEntries(generated) });
    });
    return { of: (el) => names.get(el), set: (el, name) => names.set(el, name), unused };
  }

  // Generated content. What ::before, ::after and list markers paint has no node to measure, so
  // each becomes a real element in its place, with the same computed style.
  function contentText(content, el, counters) {
    const part = /"((?:[^"\\]|\\.)*)"|counters?\(([^)]*)\)|attr\(([^)]*)\)/g;
    return Array.from(content.matchAll(part), ([, text, counter, attribute]) => {
      if (text !== undefined) return text.replace(/\\(.)/g, '$1');
      if (attribute !== undefined) return el.getAttribute(attribute) || '';
      const [name, ...rest] = counter.split(', ');
      const value = String(counters[name] || 0);
      return rest.includes('decimal-leading-zero') ? value.padStart(2, '0') : value;
    }).join('');
  }

  function count(css, counters) {
    const each = (list, act) => list.split(' ').forEach((name, i, all) => {
      if (i % 2 === 0 && name !== 'none') act(name, Number(all[i + 1]));
    });
    each(css.counterReset, (name, n) => { counters[name] = n; });
    each(css.counterIncrement, (name, n) => { counters[name] = (counters[name] || 0) + n; });
    each(css.counterSet, (name, n) => { counters[name] = n; });
  }

  function markerOf(el) {
    const type = getComputedStyle(el).listStyleType;
    if (getComputedStyle(el).display !== 'list-item' || type === 'none') return [];
    const n = Array.from(el.parentElement.children).indexOf(el) + (el.parentElement.start || 1);
    const { color } = getComputedStyle(el, '::marker');
    // Out of the flow it stands where the entry's first line starts; moved left by its width.
    const style = `position: absolute; translate: -100%; padding-right: 0.5em; color: ${color}`;
    return [{ el, which: 'marker', text: type === 'decimal' ? `${n}.` : '•', style }];
  }

  function makeReal(slide, names) {
    const counters = {};
    const generatedBy = (el, which) => {
      const css = getComputedStyle(el, `::${which}`);
      if (['none', 'normal'].includes(css.content) || css.display === 'none') return [];
      count(css, counters);
      const style = Array.from(css).filter((p) => p !== 'content')
        .map((p) => `${p}: ${css.getPropertyValue(p)}`).join('; ');
      return [{ el, which, text: contentText(css.content, el, counters), style }];
    };
    const inside = (el) => Array.from(el.children).flatMap((child) => {
      const css = getComputedStyle(child);
      if (css.display === 'none' || child.matches(FURNITURE)) return [];
      count(css, counters);
      return [...markerOf(child), ...generatedBy(child, 'before'), ...inside(child), ...generatedBy(child, 'after')];
    });
    // All are read before the first is added: a new element may change what a selector matches.
    inside(slide).forEach(({ el, which, text, style }) => {
      const real = document.createElement('span');
      real.style.cssText = style;
      real.textContent = text;
      names.set(real, names.of(el)[which]);
      el.dataset.madeReal = `${el.dataset.madeReal || ''} ${which}`;
      if (which === 'after') el.append(real);
      else el.prepend(real);
    });
  }

  // Shapes.
  const SIDES = ['top', 'right', 'bottom', 'left'];

  // The place of a box of w×h around the middle of a rectangle on the screen.
  function placeAround(rect, w, h, rotation, frame) {
    const x = (rect.left + rect.right) / 2 - frame.left - w / 2;
    const y = (rect.top + rect.bottom) / 2 - frame.top - h / 2;
    return { x, y, w, h, rotation };
  }

  // An element's box before it is turned: the screen has only the rectangle around it.
  function boxPlace(el, css, frame) {
    const rect = el.getBoundingClientRect();
    const angle = angleOf(el);
    if (angle % 180 === 0) return placeAround(rect, rect.width, rect.height, angle, frame);
    if (angle % 90 === 0) return placeAround(rect, rect.height, rect.width, angle, frame);
    return placeAround(rect, parseFloat(css.width), parseFloat(css.height), angle, frame);
  }

  // The stops of a linear gradient, those without a position spread between their neighbours.
  function stopsOf(parts, length, opacity) {
    const stops = parts.flatMap((part) => {
      const [, colour, positions] = /^(rgba?\([^)]*\)) ?(.*)$/.exec(part) || [];
      if (!colour) return [];
      const at = positions ? positions.split(' ') : [null];
      return at.map((p) => ({
        ...paintOf(colour, opacity),
        at: p && parseFloat(p) / (p.endsWith('%') ? 100 : length),
      }));
    });
    const last = stops.length - 1;
    stops[0].at ??= 0;
    stops[last].at ??= 1;
    stops.forEach((stop, i) => {
      if (stop.at === null) {
        const next = stops.findIndex((other, j) => j > i && other.at !== null);
        stop.at = stops[i - 1].at + (stops[next].at - stops[i - 1].at) / (next - i + 1);
      }
      stop.at = Math.max(i ? stops[i - 1].at : 0, Math.min(1, stop.at));
    });
    return stops;
  }

  const TOWARDS = { 'to top': 0, 'to right': 90, 'to bottom': 180, 'to left': 270 };

  // One linear gradient, or else the background colour; a picture and other gradients are not
  // read.
  function fillOf(css, place, opacity) {
    const image = /^linear-gradient\(((?:(?!gradient|url).)*)\)$/.exec(css.backgroundImage);
    let fill = { angle: 180, stops: [{ ...paintOf(css.backgroundColor, opacity), at: 0 }] };
    if (image) {
      const parts = image[1].split(/, (?![^(]*\))/);
      const angle = TOWARDS[parts[0]] ?? (parts[0].endsWith('deg') ? parseFloat(parts[0]) : 180);
      const turn = (angle * Math.PI) / 180;
      const length = Math.abs(place.w * Math.sin(turn)) + Math.abs(place.h * Math.cos(turn));
      fill = { angle, stops: stopsOf(parts, length, opacity) };
    }
    const [first] = fill.stops;
    if (fill.stops.every((s) => s.colour === first.colour && s.opacity === first.opacity)) {
      fill.stops = [{ ...first, at: 0 }];
    }
    return fill.stops.some((stop) => stop.opacity > 0) ? fill : null;
  }

  function lineOf(width, style, colour, opacity) {
    const paint = paintOf(colour, opacity);
    if (!width || ['none', 'hidden'].includes(style) || !paint.opacity) return null;
    return { width, style, ...paint };
  }

  function shapesOf(el, name, names, frame) {
    const css = getComputedStyle(el);
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height || !painted(el)) return [];
    const opacity = opacityOf(el);
    const place = boxPlace(el, css, frame);
    const border = Object.fromEntries(SIDES.map((side) => {
      const of = (what) => css.getPropertyValue(`border-${side}-${what}`);
      return [side, lineOf(parseFloat(of('width')), of('style'), of('color'), opacity)];
    }));
    const [corner] = css.borderTopLeftRadius.split(' ');
    const half = Math.min(place.w, place.h) / 2;
    const share = corner.endsWith('%') ? parseFloat(corner) / 50 : parseFloat(corner) / half;
    const oval = corner.endsWith('%') && share >= 1;
    const radius = oval ? 0 : Math.min(1, share) * half;
    const shape = { kind: 'shape', name, place, fill: fillOf(css, place, opacity), border, radius, oval };
    const shapes = shape.fill || Object.values(border).some(Boolean) ? [shape] : [];
    const outline = lineOf(parseFloat(css.outlineWidth), css.outlineStyle, css.outlineColor, opacity);
    if (outline) {
      const out = outline.width + parseFloat(css.outlineOffset);
      const { x, y, w, h, rotation } = place;
      shapes.push({
        ...shape,
        name: names.of(el).outline,
        place: { x: x - out, y: y - out, w: w + 2 * out, h: h + 2 * out, rotation },
        fill: null,
        border: Object.fromEntries(SIDES.map((side) => [side, outline])),
        radius: radius && radius + out,
      });
    }
    return shapes;
  }

  // Pictures. The deck's own, which a layout marks with the field that names them, and the brand
  // pack's marks: each element with its picture decoded, or null when the browser cannot.
  async function decodedIn(deck) {
    const held = new Map();
    for (const el of deck.querySelectorAll('img[data-picture], .mark')) {
      const src = el.matches('img') ? el.src
        : /^url\("(.*)"\)$/.exec(getComputedStyle(el).backgroundImage)?.[1];
      if (src) held.set(el, await pageRasters.decode(src));
    }
    return held;
  }

  // Where a picture `image` is painted in `box` with the CSS `fit` and `position`: the place of
  // the part seen, that part as the share cut off each edge, and the size of the whole.
  function fitted(box, image, fit, position) {
    const ratios = [box.w / image.naturalWidth, box.h / image.naturalHeight];
    const scales = {
      contain: Array(2).fill(Math.min(...ratios)), cover: Array(2).fill(Math.max(...ratios)), fill: ratios,
    }[fit];
    if (!scales) throw new Error(`a picture fitted by ${fit}`);
    const width = image.naturalWidth * scales[0];
    const height = image.naturalHeight * scales[1];
    // A percentage is of the room the picture leaves, which is negative when it is cut off.
    const [left, top] = position.split(' ').map((at, axis) => {
      const room = axis ? box.h - height : box.w - width;
      return at.endsWith('%') ? (room * parseFloat(at)) / 100 : parseFloat(at);
    });
    const cut = (past, whole) => Math.max(0, past) / whole;
    const crop = {
      left: cut(-left, width),
      top: cut(-top, height),
      right: cut(left + width - box.w, width),
      bottom: cut(top + height - box.h, height),
    };
    const place = {
      ...box,
      x: box.x + left + crop.left * width,
      y: box.y + top + crop.top * height,
      w: width * (1 - crop.left - crop.right),
      h: height * (1 - crop.top - crop.bottom),
    };
    return { place, crop, width, height };
  }

  // One that cannot be decoded has no image; a deck picture is then told with or without a size.
  function pictureOf(el, name, held, frame) {
    const css = getComputedStyle(el);
    const box = boxPlace(el, css, frame);
    const what = { name, place: box, opacity: opacityOf(el), image: null };
    const { picture: field } = el.dataset;
    if (field && !held) {
      const none = { left: 0, top: 0, right: 0, bottom: 0 };
      return [{ kind: 'picture', ...what, field, crop: none, decoded: false }];
    }
    if (!box.w || !box.h || !painted(el)) return [];
    if (!held) return [{ kind: 'mark', ...what, slot: slotOf(el) }];
    const { place, crop, width, height } = field
      ? fitted(box, held.image, css.objectFit, css.objectPosition)
      : fitted(box, held.image, css.backgroundSize, css.backgroundPosition);
    const drawn = () => pageRasters.draw(held.src, held.image, width, height);
    if (!field) return [{ kind: 'mark', ...what, place, slot: slotOf(el), image: drawn() }];
    const image = held.stored ? null : drawn();
    return [{ kind: 'picture', ...what, place, field, crop, decoded: true, image }];
  }

  // Lines and curves. An arc as cubic curves, each of a quarter turn at most, from the centre
  // form of the SVG specification (Implementation Notes, B.2.4).
  function arc([x1, y1], [rx, ry, tilt, large, sweep, x2, y2]) {
    if (!rx || !ry) return [[x1, y1, x2, y2, x2, y2]];
    if (x1 === x2 && y1 === y2) return [];
    const phi = (tilt * Math.PI) / 180;
    const [cos, sin] = [Math.cos(phi), Math.sin(phi)];
    const [dx, dy] = [(x1 - x2) / 2, (y1 - y2) / 2];
    const [px, py] = [cos * dx + sin * dy, cos * dy - sin * dx];
    const grow = Math.max(1, Math.hypot(px / rx, py / ry)); // radii too small to reach
    const [a, b] = [Math.abs(rx) * grow, Math.abs(ry) * grow];
    const reach = (px / a) ** 2 + (py / b) ** 2;
    const root = Math.sqrt(Math.max(0, 1 / reach - 1)) * (large === sweep ? -1 : 1);
    const [cx, cy] = [(root * a * py) / b, (-root * b * px) / a];
    const from = Math.atan2((py - cy) / b, (px - cx) / a);
    let turn = Math.atan2((-py - cy) / b, (-px - cx) / a) - from;
    if (sweep && turn < 0) turn += 2 * Math.PI;
    if (!sweep && turn > 0) turn -= 2 * Math.PI;
    const pieces = Math.ceil(Math.abs(turn) / (Math.PI / 2) - 1e-6);
    const step = turn / pieces;
    const pull = (4 / 3) * Math.tan(step / 4);
    const put = (u, v) => [
      cos * (a * u + cx) - sin * (b * v + cy) + (x1 + x2) / 2,
      sin * (a * u + cx) + cos * (b * v + cy) + (y1 + y2) / 2,
    ];
    return Array.from({ length: pieces }, (_, i) => {
      const [s, e] = [from + i * step, from + (i + 1) * step];
      return [
        ...put(Math.cos(s) - pull * Math.sin(s), Math.sin(s) + pull * Math.cos(s)),
        ...put(Math.cos(e) + pull * Math.sin(e), Math.sin(e) - pull * Math.cos(e)),
        ...put(Math.cos(e), Math.sin(e)),
      ];
    });
  }

  // Path data as move, line, cubic and close. Chrome computes it absolute; Firefox keeps the
  // author's relative commands, in lower case, whose values count from the current point.
  function stepsOf(d) {
    const steps = [];
    let [x, y, startX, startY, before] = [0, 0, 0, 0, ''];
    let [pullX, pullY] = [0, 0]; // the control point a smooth curve mirrors
    const add = (command, ...v) => {
      const points = [];
      for (let i = 0; i < v.length; i += 2) points.push({ x: v[i], y: v[i + 1] });
      steps.push({ command, points });
      if (v.length) [x, y] = v.slice(-2);
    };
    const quadratic = (qx, qy, toX, toY) => {
      add('cubic', x + (2 / 3) * (qx - x), y + (2 / 3) * (qy - y),
        toX + (2 / 3) * (qx - toX), toY + (2 / 3) * (qy - toY), toX, toY);
      [pullX, pullY] = [qx, qy];
    };
    const mirrored = (after) => (after.includes(before) ? [2 * x - pullX, 2 * y - pullY] : [x, y]);
    const cubic = (v) => {
      add('cubic', ...v);
      [pullX, pullY] = v.slice(2, 4);
    };
    const act = {
      M: (v) => { add('move', ...v); [startX, startY] = v; },
      L: (v) => add('line', ...v),
      H: ([toX]) => add('line', toX, y),
      V: ([toY]) => add('line', x, toY),
      C: cubic,
      S: (v) => cubic([...mirrored(['C', 'S']), ...v]),
      Q: (v) => quadratic(...v),
      T: (v) => quadratic(...mirrored(['Q', 'T']), ...v),
      A: (v) => arc([x, y], v).forEach((piece) => add('cubic', ...piece)),
      Z: () => { add('close'); [x, y] = [startX, startY]; },
    };
    const origin = {
      H: () => x,
      V: () => y,
      A: (i) => [0, 0, 0, 0, 0, x, y][i], // radii, tilt and flags are no places
    };
    const pairs = (i) => (i % 2 ? y : x);
    for (const [, letter, rest] of d.matchAll(/([MLHVCSQTAZ])([^MLHVCSQTAZ]*)/gi)) {
      const command = letter.toUpperCase();
      const from = letter === command ? () => 0 : origin[command] || pairs;
      act[command]((rest.match(/[-+.\de]+/g) || []).map((n, i) => Number(n) + from(i)));
      before = command;
    }
    return steps;
  }

  function dataOf(el) {
    const v = (name) => el[name].baseVal.value;
    const around = (cx, cy, rx, ry) =>
      `M ${cx - rx} ${cy} A ${rx} ${ry} 0 0 1 ${cx + rx} ${cy} A ${rx} ${ry} 0 0 1 ${cx - rx} ${cy} Z`;
    const joined = () => `M ${Array.from(el.points, (p) => `${p.x} ${p.y}`).join(' L ')}`;
    const rect = () => {
      const [x, y, w, h] = ['x', 'y', 'width', 'height'].map(v);
      const rx = Math.min(v('rx') || v('ry'), w / 2);
      const ry = Math.min(v('ry') || v('rx'), h / 2);
      const corner = (toX, toY) => `A ${rx} ${ry} 0 0 1 ${toX} ${toY}`;
      if (!rx || !ry) return `M ${x} ${y} H ${x + w} V ${y + h} H ${x} Z`;
      return `M ${x + rx} ${y} H ${x + w - rx} ${corner(x + w, y + ry)} V ${y + h - ry} ` +
        `${corner(x + w - rx, y + h)} H ${x + rx} ${corner(x, y + h - ry)} V ${y + ry} ${corner(x + rx, y)} Z`;
    };
    const data = {
      path: () => (/"(.*)"/.exec(getComputedStyle(el).d) || ['', ''])[1],
      line: () => `M ${v('x1')} ${v('y1')} L ${v('x2')} ${v('y2')}`,
      polyline: joined,
      polygon: () => `${joined()} Z`,
      rect,
      circle: () => around(v('cx'), v('cy'), v('r'), v('r')),
      ellipse: () => around(v('cx'), v('cy'), v('rx'), v('ry')),
    };
    return data[el.localName]();
  }

  function pathOf(el, names, frame) {
    const css = getComputedStyle(el);
    const matrix = el.getScreenCTM();
    const steps = matrix && painted(el) ? stepsOf(dataOf(el)) : [];
    const points = steps.flatMap((step) => step.points);
    if (points.length < 2) return [];
    points.forEach((point) => {
      const { x, y } = new DOMPoint(point.x, point.y).matrixTransform(matrix);
      Object.assign(point, { x: x - frame.left, y: y - frame.top });
    });
    const opacity = opacityOf(el);
    const scale = css.vectorEffect === 'non-scaling-stroke' ? 1
      : Math.sqrt(Math.abs(matrix.a * matrix.d - matrix.b * matrix.c));
    const width = parseFloat(css.strokeWidth);
    const dash = parseFloat(css.strokeDasharray); // "none" is no number
    // A dash up to twice as long as the line is wide reads as a dot.
    const style = !dash ? 'solid' : dash > 2 * width ? 'dashed' : 'dotted';
    const stroke = css.stroke.startsWith('rgb')
      ? lineOf(width * scale, style, css.stroke, opacity * Number(css.strokeOpacity)) : null;
    const paint = paintOf(css.fill, opacity * Number(css.fillOpacity));
    const filled = css.fill.startsWith('rgb') && paint.opacity && el.localName !== 'line';
    if (!stroke && !filled) return [];
    const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)];
    const [x, y] = [Math.min(...xs), Math.min(...ys)];
    return [{
      kind: 'path',
      name: names.of(el).own,
      place: { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y, rotation: 0 },
      steps,
      fill: filled ? { angle: 180, stops: [{ ...paint, at: 0 }] } : null,
      stroke,
    }];
  }

  // Texts.
  const isInline = (css) => ['inline', 'contents'].includes(css.display);

  // The lines of text that flow in an element itself, a new flow after each box between them.
  // One is `beside` something when it does not start and end with the element's content box.
  function flowsIn(el) {
    const flows = [];
    let open = null;
    let beside = /flex|grid/.test(getComputedStyle(el).display);
    const visit = (node) => {
      if (node.nodeType === Node.TEXT_NODE || node.localName === 'br') {
        if (!open) flows.push(open = []);
        open.push(node);
      } else if (node.nodeType === Node.ELEMENT_NODE) {
        const css = getComputedStyle(node);
        if (css.display === 'none' || ['absolute', 'fixed'].includes(css.position)) return;
        if (isInline(css) && !node.matches('svg, img, video, iframe, input')) {
          node.childNodes.forEach(visit);
          return;
        }
        beside ||= css.display.startsWith('inline') || css.float !== 'none';
        open = null;
      }
    };
    el.childNodes.forEach(visit);
    return flows.filter((nodes) => nodes.some((n) => n.textContent.trim()))
      .map((nodes) => ({ nodes, beside }));
  }

  // A text node's text with its white space as the page shows it: collapsed, or kept with the
  // breaks the author wrote. `spaced` when the text before it ends in a space.
  function shownText(node, spaced) {
    if (node.localName === 'br') return '\n';
    const { whiteSpace } = getComputedStyle(node.parentElement);
    if (['pre', 'pre-wrap', 'break-spaces'].includes(whiteSpace)) return node.textContent;
    const text = whiteSpace === 'pre-line'
      ? node.textContent.replace(/[ \t]*\n[ \t]*/g, '\n').replace(/[ \t]+/g, ' ')
      : node.textContent.replace(/[ \t\r\n\f]+/g, ' ');
    return spaced ? text.replace(/^ /, '') : text;
  }

  // The room that margins add between two nodes of one flow: the end margin of each inline
  // element closed between them and the start margin of each one opened.
  function gapBetween(from, to) {
    const range = document.createRange();
    range.setStartAfter(from);
    range.setEndBefore(to);
    const around = range.commonAncestorContainer;
    const startsAfter = (el) => from.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING;
    const startsBefore = (el) => to.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_PRECEDING;
    return Array.from(around.querySelectorAll('*')).reduce((gap, el) => {
      const opened = startsAfter(el) && startsBefore(el);
      const closed = (el.contains(from) || startsAfter(el)) && startsBefore(el) && !el.contains(to);
      if (!opened && !closed) return gap;
      const css = getComputedStyle(el);
      // Inside something hidden or out of the flow an element takes no room; "contents" has no box.
      const chain = upTo(el);
      const flows = chain.slice(0, chain.indexOf(around)).every((a) => isInline(getComputedStyle(a)));
      if (!flows || css.display === 'contents') return gap;
      return gap + (opened ? parseFloat(css.marginInlineStart) || 0 : 0) +
        (closed ? parseFloat(css.marginInlineEnd) || 0 : 0);
    }, 0);
  }

  function runsOf(nodes) {
    let spaced = true;
    const shown = nodes.filter((node) => painted(node.parentElement)).map((node) => {
      const text = shownText(node, spaced);
      if (text) spaced = /[ \n]$/.test(text);
      const el = node.parentElement;
      const css = getComputedStyle(el);
      const run = {
        text,
        font: css.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, ''),
        size: parseFloat(css.fontSize),
        bold: Number(css.fontWeight) >= 600,
        italic: css.fontStyle !== 'normal',
        ...paintOf(css.color, opacityOf(el)),
        spacing: parseFloat(css.letterSpacing) || 0, // "normal" is none
        caps: css.textTransform === 'uppercase',
        link: el.closest('a[href]')?.getAttribute('href') ?? null,
      };
      return { node, run };
    }).filter(({ run }) => run.text);
    const last = shown.at(-1)?.run;
    if (last) last.text = last.text.replace(/[ \n]$/, ''); // it takes no room at the end
    const kept = shown.filter(({ run }) => run.text).map(({ node, run }, i, all) => {
      const next = all[i + 1];
      const apart = !next || run.text.endsWith('\n') || next.run.text.startsWith('\n');
      return { ...run, gap: apart ? 0 : gapBetween(node, next.node) };
    });
    return kept.some((run) => run.opacity && run.text.trim()) ? kept : [];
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

  // The box of a flow before it is turned. It is as wide as the element's content box, or as its
  // lines when it lies beside something; and as high as its lines.
  function textPlace(el, { nodes, beside }, line, frame) {
    const css = getComputedStyle(el);
    const px = (name) => parseFloat(css[name]);
    // Vertical writing turns the line a quarter clockwise.
    const angle = (angleOf(el) + (css.writingMode.startsWith('vertical') ? 90 : 0)) % 360;
    const box = el.getBoundingClientRect();
    if (angle % 90) { // the screen has no rectangle of a line turned freely
      const w = px('width') - px('paddingLeft') - px('paddingRight');
      return placeAround(box, w, px('height') - px('paddingTop') - px('paddingBottom'), angle, frame);
    }
    const upright = angle % 180 === 0;
    let [start, end, top, bottom] = [Infinity, -Infinity, Infinity, -Infinity];
    if (angle === 0 && !beside) {
      start = box.left + px('borderLeftWidth') + px('paddingLeft');
      end = box.right - px('borderRightWidth') - px('paddingRight');
    }
    const range = document.createRange();
    nodes.filter((node) => painted(node.parentElement)).forEach((node) => {
      range.selectNodeContents(node);
      Array.from(range.getClientRects()).filter((r) => r.width && r.height).forEach((r) => {
        start = Math.min(start, upright ? r.left : r.top);
        end = Math.max(end, upright ? r.right : r.bottom);
        // A rect is as high as its font; its line is around the same middle.
        const middle = upright ? (r.top + r.bottom) / 2 : (r.left + r.right) / 2;
        top = Math.min(top, middle - line / 2);
        bottom = Math.max(bottom, middle + line / 2);
      });
    });
    if (top > bottom) return null;
    if (angle !== 0 || beside) {
      start -= 0.5; // so rounding never makes the box narrower than its line
      end += 0.5;
    }
    const rect = upright ? { left: start, right: end, top, bottom }
      : { left: top, right: bottom, top: start, bottom: end };
    return placeAround(rect, end - start, bottom - top, angle, frame);
  }

  const ALIGN = { center: 'center', right: 'right', end: 'right' };

  function textOf(el, flow, name, frame) {
    const runs = runsOf(flow.nodes);
    if (!runs.length) return [];
    const parents = [el, ...flow.nodes.map((node) => node.parentElement)];
    const line = Math.max(...Array.from(new Set(parents), (a) => lineHeight(a, getComputedStyle(a))));
    const place = textPlace(el, flow, line, frame);
    if (!place) return [];
    const align = ALIGN[getComputedStyle(el).textAlign] || 'left';
    return [{ kind: 'text', name, place, align, line_height: line, title: name === 'Title', runs }];
  }

  // Paint order. How an element is painted apart from the flow around it (CSS 2.1, Appendix E):
  // its rank, and whether what is inside it is ranked within it; null when it is not.
  function layerOf(el) {
    const css = getComputedStyle(el);
    const positioned = css.position !== 'static';
    const ranked = (positioned || /flex|grid/.test(getComputedStyle(el.parentElement).display)) &&
      css.zIndex !== 'auto';
    const context = ranked || ['fixed', 'sticky'].includes(css.position) || Number(css.opacity) < 1 ||
      [css.transform, css.translate, css.rotate, css.scale, css.filter, css.clipPath, css.maskImage]
        .some((value) => value !== 'none') ||
      css.isolation === 'isolate' || css.mixBlendMode !== 'normal';
    return positioned || context ? { z: ranked ? Number(css.zIndex) : 0, context } : null;
  }

  function itemsOf(slide, held, frame) {
    const names = namesOf(slide);
    makeReal(slide, names);
    let titled = false;
    const nameOf = (el, n) => {
      if (!titled && el.closest('[data-slide-title]')) {
        titled = true;
        return 'Title';
      }
      return n ? names.unused(`${names.of(el).own} part ${n + 1}`) : names.of(el).own;
    };

    // What an element and all inside it paint, back to front. Layers inside go to `around`, those
    // of the stacking context it lies in, unless it is one itself.
    function paint(root, context, around) {
      const layers = context ? [] : around;
      const [own, boxes, content] = [[], [], []];
      const visit = (el) => {
        if (getComputedStyle(el).display === 'none' || el.matches(FURNITURE)) return;
        const flows = isInline(getComputedStyle(el)) || el.matches('svg') ? [] : flowsIn(el);
        const { own: name, box } = names.of(el);
        const behind = el === root ? own : boxes;
        behind.push(...shapesOf(el, flows.length || held.has(el) ? box : name, names, frame));
        // A mark is its element's background, a deck picture its content.
        if (held.has(el)) (el.matches('img') ? content : behind).push(...pictureOf(el, name, held.get(el), frame));
        flows.forEach((flow, n) => content.push(...textOf(el, flow, nameOf(el, n), frame)));
        if (el.matches('svg')) {
          el.querySelectorAll(DRAWN).forEach((drawn) => content.push(...pathOf(drawn, names, frame)));
        } else {
          inside(el);
        }
      };
      const inside = (el) => Array.from(el.children).forEach((child) => {
        const layer = layerOf(child);
        if (!layer) {
          visit(child);
          return;
        }
        const entry = { z: layer.z, items: [] };
        layers.push(entry); // before what is inside it, which may join the same layers
        entry.items = paint(child, layer.context, layers);
      });
      if (root === slide) inside(slide); // its own background is read apart
      else visit(root);
      if (!context) return [...own, ...boxes, ...content];
      layers.sort((a, b) => a.z - b.z);
      const of = (which) => layers.filter(which).flatMap((layer) => layer.items);
      return [...own, ...of((l) => l.z < 0), ...boxes, ...content, ...of((l) => l.z >= 0)];
    }
    return paint(slide, true, []);
  }

  const LAYER = ['color', 'image', 'size', 'position', 'repeat'].map((name) => `background-${name}`);
  // Whether CSS names a colour that is not fully transparent.
  const inked = (value) => Array.from(value.matchAll(/(?:rgba?|color)\(([^()]*)\)/g))
    .some(([, parts]) => Number(parts.split(/[,/]/)[parts.includes('/') ? 1 : 3] ?? 1) > 0);

  // The styles of the slide's background and of the backdrop layers the stylesheet paints over it,
  // to be painted as one image; null when it paints none.
  function backdrop(slide) {
    const layers = ['::before', '::after'].map((name) => getComputedStyle(slide, name))
      .filter((css) => css.content !== 'none' && inked(`${css.backgroundColor} ${css.backgroundImage}`));
    if (!layers.length) return null;
    return [getComputedStyle(slide), ...layers].map((css) =>
      Object.fromEntries([...LAYER, 'opacity'].map((name) => [name, css.getPropertyValue(name)])));
  }

  function read(slide, held) {
    const frame = slide.getBoundingClientRect();
    return { background: background(slide), backdrop: backdrop(slide), items: itemsOf(slide, held, frame) };
  }

  async function reading() {
    root.style.setProperty('--u', `${WIDTH / 100}px`);
    FONTS.forEach((font) => root.style.setProperty(font, `var(${font}-fallback)`));
    const real = document.createElement('style');
    real.textContent = ['before', 'after']
      .map((which) => `[data-made-real~="${which}"]::${which} { content: none !important; }`).join(' ');
    document.head.append(real);
    await document.fonts.ready;
    const deck = document.getElementById('deck');
    const held = await decodedIn(deck);
    // Backwards, because the page shows a slide entered from behind with every step revealed.
    // Nothing waits in between, so no number has started to count when its slide is read: pictures
    // are decoded before and backdrops painted after.
    press('End');
    const slides = Array.from(deck.querySelectorAll(':scope > .slide')).reverse().map((slide) => {
      root.setAttribute('data-opening', ''); // no entry motion (deck.css); each key clears it
      const what = read(slide, held);
      press('ArrowLeft');
      return what;
    }).reverse();
    for (const slide of slides) {
      slide.backdrop &&= await pageRasters.paint(slide.backdrop, WIDTH, HEIGHT);
    }
    return { width: WIDTH, height: HEIGHT, images: pageRasters.images, slides };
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
