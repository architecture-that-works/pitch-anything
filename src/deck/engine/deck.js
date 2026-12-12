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

  function activate(i) {
    current = Math.max(0, Math.min(slides.length - 1, i));
    stopClips();
    slides.forEach((s, j) => s.classList.toggle('is-active', j === current));
    bar.style.width = `${((current + 1) / slides.length) * 100}%`;
    counter.textContent = `${current + 1} / ${slides.length}`;
  }

  const moves = {
    ArrowRight: () => current + 1,
    ArrowDown: () => current + 1,
    PageDown: () => current + 1,
    [SPACE]: () => current + 1,
    ArrowLeft: () => current - 1,
    ArrowUp: () => current - 1,
    PageUp: () => current - 1,
    Home: () => 0,
    End: () => slides.length - 1,
  };

  function typing(target) {
    return target instanceof HTMLElement &&
      (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName));
  }

  addEventListener('keydown', (e) => {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || typing(e.target)) return;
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
    activate(move());
  });

  // ?style=<family>&mode=<light|dark> choose the starting look; an unknown value keeps the start.
  const params = new URLSearchParams(location.search);
  const wanted = params.get('style');
  setStyle(families.some((x) => x.name === wanted) ? wanted : family,
    MODES.includes(params.get('mode')) ? params.get('mode') : mode);
  if (slides.length) activate(0);
})();
