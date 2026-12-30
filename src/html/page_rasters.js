// The pixels of the reading: loaded ahead of page_reading.js in the same copy of the page
// (src/html/reading_copy.py), which measures and asks here for images. It decodes pictures and
// makes PNGs of what a slide cannot hold as it is stored, and a JPEG of a painted backdrop; it
// reads no slide.
const pageRasters = (() => {
  'use strict';
  const SCALE = 2; // pixels of a PNG per pixel shown, so thin lines stay sharp
  // A backdrop covers the slide: as a PNG at SCALE it takes megabytes.
  const BACKDROP = { size: [1920, 1080], format: ['image/jpeg', 0.9] };
  const SVG = 'http://www.w3.org/2000/svg';
  const SVG_FILE = /^data:image\/svg\+xml[;,]/;
  const LENGTH = /^\s*[\d.]+(?:px|pt|pc|mm|cm|in|Q)?\s*$/; // a size that needs no surroundings
  // The formats a slide holds, by their first bytes read as "latin1": PNG, JPEG, GIF and BMP. The
  // web's "latin1" gives PNG's first byte, 0x89, another code, so any character stands for it.
  const HELD = /^(?:[^]PNG\r\n\x1a\n|\xff\xd8\xff|GIF8|BM)/;
  const EXIF = /(?:Exif\0\0|eXIf)(?=II\*\0|MM\0\*)/;
  const SEVERAL = /MPF\0(?:II\*\0|MM\0\*)/; // a JPEG of several pictures, which python-pptx refuses
  const ORIENTATION = 0x0112;

  const images = []; // every PNG and JPEG once, as base64; the reading names one by its position
  const made = new Map(); // what an image was made from: its position

  function keep(data) {
    const at = images.indexOf(data);
    return at < 0 ? images.push(data) - 1 : at;
  }

  // An SVG with a viewBox only has a shape but no size, which some browsers do not draw, and a
  // browser tells a size in whole pixels: it is made so large that rounding keeps its shape.
  function sized(src, bytes) {
    if (!SVG_FILE.test(src)) return src;
    const parsed = new DOMParser().parseFromString(new TextDecoder().decode(bytes), 'image/svg+xml');
    if (parsed.querySelector('parsererror')) return src; // broken: the browser is to refuse it as it is
    const root = parsed.documentElement;
    const own = ['width', 'height'].every((name) => LENGTH.test(root.getAttribute(name) || ''));
    const [, , ...box] = (root.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number);
    const [width, height] = own ? [root.width.baseVal.value, root.height.baseVal.value] : box;
    if (!(width > 0 && height > 0)) return src;
    if (!root.hasAttribute('viewBox')) root.setAttribute('viewBox', `0 0 ${width} ${height}`);
    const up = 1000 / Math.min(width, height);
    root.setAttribute('width', width * up);
    root.setAttribute('height', height * up);
    return `data:image/svg+xml,${encodeURIComponent(new XMLSerializer().serializeToString(root))}`;
  }

  // Whether the EXIF data turns or mirrors the picture.
  function turned(text, bytes) {
    const exif = EXIF.exec(text);
    if (!exif) return false;
    const view = new DataView(bytes.buffer, exif.index + exif[0].length);
    const little = view.getUint8(0) === 0x49;
    try {
      const table = view.getUint32(4, little);
      for (let n = 0; n < view.getUint16(table, little); n += 1) {
        const entry = table + 2 + 12 * n;
        if (view.getUint16(entry, little) === ORIENTATION) return view.getUint16(entry + 8, little) !== 1;
      }
    } catch (error) {
      if (!(error instanceof RangeError)) throw error; // a table cut short
    }
    return false;
  }

  // The picture at `src` (a data URI), decoded, and whether a slide shows its file as the page
  // does; null when the browser cannot decode it.
  async function decode(src) {
    const response = await fetch(src);
    const bytes = new Uint8Array(await response.arrayBuffer());
    const image = new Image();
    image.src = sized(src, bytes);
    const text = new TextDecoder('latin1').decode(bytes);
    let stored = HELD.test(text) && !SEVERAL.test(text) && !turned(text, bytes);
    try {
      await image.decode();
      if (!SVG_FILE.test(src)) {
        // Stricter than an image element, which shows what there is of a file cut short.
        const bitmap = await createImageBitmap(new Blob([bytes]));
        // A picture's own resolution can change its size on the page.
        stored &&= bitmap.width === image.naturalWidth && bitmap.height === image.naturalHeight;
        bitmap.close();
      }
    } catch {
      return null;
    }
    return { src, image, stored };
  }

  // The position of `image`, whole, made `size` pixels large in the canvas's `format`.
  function encoded(key, image, size, format) {
    const name = `${size} ${key}`;
    if (!made.has(name)) {
      const canvas = document.createElement('canvas');
      [canvas.width, canvas.height] = size;
      canvas.getContext('2d').drawImage(image, 0, 0, ...size);
      made.set(name, keep(canvas.toDataURL(...format).split(',')[1]));
    }
    return made.get(name);
  }

  // The position of the PNG of `image`, whole, shown `width` by `height` pixels large.
  function draw(key, image, width, height) {
    const size = [width, height].map((side) => Math.max(1, Math.ceil(side * SCALE)));
    return encoded(key, image, size, ['image/png']);
  }

  // The position of the JPEG of `layers`: the computed CSS backgrounds, the lowest first, each
  // covering `width` by `height` pixels.
  async function paint(layers, width, height) {
    const svg = document.createElementNS(SVG, 'svg');
    const holder = document.createElementNS(SVG, 'foreignObject');
    const [across, down] = BACKDROP.size;
    Object.entries({ width: across, height: down, viewBox: `0 0 ${width} ${height}` })
      .forEach(([name, value]) => svg.setAttribute(name, value));
    [['width', width], ['height', height]].forEach(([name, value]) => holder.setAttribute(name, value));
    const frame = document.createElement('div');
    frame.style.cssText = `position: relative; width: ${width}px; height: ${height}px`;
    layers.forEach((layer) => {
      const box = document.createElement('div');
      box.style.cssText = 'position: absolute; inset: 0';
      Object.entries(layer).forEach(([name, value]) => box.style.setProperty(name, value));
      frame.append(box);
    });
    holder.append(frame);
    svg.append(holder);
    const src = `data:image/svg+xml,${encodeURIComponent(new XMLSerializer().serializeToString(svg))}`;
    const image = new Image();
    image.src = src;
    await image.decode();
    return encoded(src, image, BACKDROP.size, BACKDROP.format);
  }

  return { images, decode, draw, paint };
})();
