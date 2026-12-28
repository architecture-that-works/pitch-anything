(() => {
  'use strict';
  const slides = Array.from(document.querySelectorAll('#deck > .slide'));
  const bar = document.getElementById('hud-bar');
  const counter = document.getElementById('hud-count');
  const SPACE = ' '; // Space
  const PLAY = 'Enter'; // plays the active slide's demo clip; not a navigation key
  const MODES = ['light', 'dark'];
  const looks = JSON.parse(document.getElementById('deck-styles').textContent);
  const families = looks.families;
  let current = 0;
  let family = looks.start.family;
  let mode = looks.start.mode;

  // Switching a look sets the root's data-style only: no reload, no slide is re-rendered.
  function setStyle(name, m) {
    const f = families.find((x) => x.name === name);
    if (!f || !MODES.includes(m)) return;
    family = name;
    mode = m;
    document.documentElement.dataset.style = f[m];
  }

  function nextFamily() {
    const i = families.findIndex((x) => x.name === family);
    return families[(i + 1) % families.length].name;
  }

  const looksKeys = {
    s: () => setStyle(nextFamily(), mode),
    m: () => setStyle(family, mode === 'dark' ? 'light' : 'dark'),
  };

  // A demo frame loads its clip only when played, and drops it when its slide is left.
  function stopClips() {
    document.querySelectorAll('.demo-player').forEach((p) => p.remove());
    document.querySelectorAll('.demo-frame.is-playing')
      .forEach((f) => f.classList.remove('is-playing'));
  }

  function play(frame) {
    if (!frame || !frame.dataset.clip || frame.classList.contains('is-playing')) return;
    const youtube = frame.dataset.kind === 'youtube';
    const player = document.createElement(youtube ? 'iframe' : 'video');
    player.className = 'demo-player';
    if (youtube) {
      player.allow = 'autoplay; fullscreen';
      player.allowFullscreen = true;
      player.src = `${frame.dataset.clip}?autoplay=1`;
    } else {
      player.controls = true;
      player.autoplay = true;
      player.src = frame.dataset.clip;
    }
    frame.classList.add('is-playing');
    frame.append(player);
  }

  document.querySelectorAll('.demo-frame[data-clip]')
    .forEach((f) => f.addEventListener('click', () => play(f)));

  // Motion: the timings live in the engine sheet; the script reads them, never repeats them.
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const countMs = ((v) => parseFloat(v) * (/ms$/.test(v) ? 1 : 1000))(
    getComputedStyle(document.documentElement).getPropertyValue('--motion-count').trim());
  document.querySelectorAll('[data-enter]')
    .forEach((el) => el.style.setProperty('--enter-index', el.dataset.enter));
  document.querySelectorAll('[data-type]')
    .forEach((el) => el.style.setProperty('--type-index', el.dataset.type));
  // The built text is each number's final value; a count always ends on it.
  const finals = new Map();
  document.querySelectorAll('[data-count]').forEach((el) => finals.set(el, el.textContent));

  // Moving digits slow reading: numbers count up only on stage-keynote slides.
  function countUp(slide, still) {
    if (reduced.matches || still || !slide.querySelector('[data-profile="stage-keynote"]')) return;
    slide.querySelectorAll('[data-count]').forEach((el) => {
      const raw = el.dataset.count;
      if (!/^-?\d+(\.\d+)?$/.test(raw)) return; // an exponent or a non-finite value stays as built
      const value = Number(raw);
      const places = (raw.split('.')[1] || '').length;
      const start = performance.now();
      const tick = (now) => {
        const t = countMs > 0 ? Math.min(1, (now - start) / countMs) : 1;
        if (t >= 1) {
          el.textContent = finals.get(el);
          return;
        }
        el.textContent = `${el.dataset.prefix || ''}${(value * t).toFixed(places)}${el.dataset.suffix || ''}`;
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }

  // Build steps: a slide's data-step elements in document order. `shown` counts the steps
  // revealed on the active slide; `revealed`, those the next key revealed on this visit.
  let shown = 0;
  let revealed = 0;
  const steps = (slide) => Array.from(slide.querySelectorAll('[data-step]'));

  // A meter (data-meter) counts its slide's revealed steps: the fill's width and the count's
  // text. The built text is the full meter, so it ends full whenever the slide shows whole.
  function meter(slide, n) {
    const total = steps(slide).length;
    if (!total) return;
    const done = Math.min(n, total);
    slide.querySelectorAll('[data-meter]').forEach((m) => {
      const fill = m.querySelector('[data-meter-fill]');
      const count = m.querySelector('[data-meter-count]');
      if (fill) fill.style.width = `${(done / total) * 100}%`;
      if (count) count.textContent = `${done} of ${total}`;
    });
  }

  function setSteps(n) {
    steps(slides[current]).forEach((el, j) => el.classList.toggle('is-revealed', j < n));
    shown = n;
    meter(slides[current], n);
  }

  // Print shows every step, so every meter prints full; the live one comes back afterwards.
  addEventListener('beforeprint', () => slides.forEach((s) => meter(s, Infinity)));
  addEventListener('afterprint', () => meter(slides[current], shown));

  // `full` shows every step: entering backwards, or jumping (Home, End, #slide-<n>).
  // The opening at a #slide-<n> address is drawn with no entry motion (data-opening on the root,
  // read by the page stylesheet); the next activation clears it and motion comes back.
  let opening = false;
  function activate(i, full) {
    const still = opening;
    opening = false;
    if (!still) document.documentElement.removeAttribute('data-opening');
    current = Math.max(0, Math.min(slides.length - 1, i));
    stopClips();
    slides.forEach((s, j) => s.classList.toggle('is-active', j === current));
    setSteps(full || reduced.matches ? steps(slides[current]).length : 0);
    revealed = 0;
    bar.style.width = `${((current + 1) / slides.length) * 100}%`;
    counter.textContent = `${current + 1} / ${slides.length}`;
    countUp(slides[current], still);
  }

  function next() {
    if (shown < steps(slides[current]).length) {
      setSteps(shown + 1);
      revealed += 1;
    } else if (current < slides.length - 1) {
      activate(current + 1, false);
    }
  }

  function prev() {
    if (revealed > 0) {
      setSteps(shown - 1);
      revealed -= 1;
    } else if (current > 0) {
      activate(current - 1, true);
    }
  }

  const moves = {
    ArrowRight: next,
    ArrowDown: next,
    PageDown: next,
    [SPACE]: next,
    ArrowLeft: prev,
    ArrowUp: prev,
    PageUp: prev,
    Home: () => activate(0, true),
    End: () => activate(slides.length - 1, true),
  };

  function typing(target) {
    return target instanceof HTMLElement &&
      (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName));
  }

  // A tab or a cycle node is a radio inside a slide. Picking one gives the keyboard back to
  // the slides, and an arrow key on one moves the slides, never the checked radio.
  function slideRadio(target) {
    return target instanceof HTMLInputElement && target.type === 'radio' && !!target.closest('.slide');
  }

  const slideArrow = (e) => slideRadio(e.target) && e.key.startsWith('Arrow') && e.key in moves;

  addEventListener('change', (e) => {
    if (slideRadio(e.target)) e.target.blur();
  });

  addEventListener('keydown', (e) => {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    if (!slideArrow(e) && typing(e.target)) return;
    const look = looksKeys[e.key.toLowerCase()];
    if (look) {
      e.preventDefault();
      look();
      return;
    }
    if (e.key === PLAY) {
      const frame = slides[current] && slides[current].querySelector('.demo-frame[data-clip]');
      if (!frame) return;
      e.preventDefault();
      play(frame);
      return;
    }
    const move = moves[e.key];
    if (!move) return;
    e.preventDefault();
    move();
  });

  // ?style=<family>&mode=<light|dark> choose the starting look; an unknown value keeps the start.
  const params = new URLSearchParams(location.search);
  const wanted = params.get('style');
  setStyle(families.some((x) => x.name === wanted) ? wanted : family,
    MODES.includes(params.get('mode')) ? params.get('mode') : mode);
  // #slide-<n> opens that slide fully built, with no entry motion; otherwise the deck opens on its first slide.
  const jump = /^#slide-(\d+)$/.exec(location.hash);
  if (slides.length) {
    if (jump) {
      opening = true;
      document.documentElement.setAttribute('data-opening', '');
      activate(Number(jump[1]) - 1, true);
    }
    else activate(0, false);
  }
})();
