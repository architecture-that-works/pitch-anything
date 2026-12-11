(() => {
  'use strict';
  const slides = Array.from(document.querySelectorAll('#deck > .slide'));
  const bar = document.getElementById('hud-bar');
  const counter = document.getElementById('hud-count');
  const SPACE = ' '; // Space
  let current = 0;

  function activate(i) {
    current = Math.max(0, Math.min(slides.length - 1, i));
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
    const move = moves[e.key];
    if (!move) return;
    e.preventDefault();
    activate(move());
  });

  if (slides.length) activate(0);
})();
