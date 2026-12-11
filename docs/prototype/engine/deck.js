/* ==========================================================================
   Cinematic deck engine · deck.js
   Navigation (native scroll snap + keys + taps), fragments, presenter tools
   (overview, notes, fullscreen), hash deep links and live components.
   Public API for scripts and checks:
     window.deck = { go(i,{instant,nav}), next(), prev(), revealAll(),
                     index, count, slides, setStyle(family, mode), style }
   ========================================================================== */
{
const deck = document.getElementById('deck');
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const slides = deck ? $$(':scope > .slide', deck) : [];
const N = slides.length;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const bar = $('#hud-bar'), counter = $('#hud-count'), notesPanel = $('#notes-panel'), overview = $('#overview'), ovGrid = $('#ov-grid');
let cur = -1, nav = 'scroll', gen = 0, buildGen = 0;

/* stagger index for reveals */
slides.forEach(s => $$('.r', s).forEach((el, i) => el.style.setProperty('--i', el.dataset.i ?? i)));

/* ---------- fragments ---------- */
const frags = s => $$('.f', s);
const shown = s => +(s.dataset.k || 0);
function setFrag(s, k) {
  const fs = frags(s);
  k = Math.max(0, Math.min(k, fs.length));
  fs.forEach((f, j) => f.classList.toggle('on', j < k));
  s.dataset.k = k;
  $$('[data-pipeline],[data-cycle]', s).forEach(c => c._step && c._step(k));   // steppers follow the presenter's clicks
  $$('[data-meter]', s).forEach(m => {
    const fill = $('.meter-fill', m), c = $('[data-meter-count]', m);
    if (fill) fill.style.width = (fs.length ? k / fs.length * 100 : 0) + '%';
    if (c) c.textContent = k + ' of ' + fs.length;
  });
}
function autoBuild(s) {
  const fs = frags(s), g = ++buildGen;
  if (reduce) return setFrag(s, fs.length);
  fs.forEach((_, j) => setTimeout(() => { if (g === buildGen) setFrag(s, Math.max(shown(s), j + 1)); }, 650 + j * 340));
}

/* ---------- activation ---------- */
function activate(i) {
  if (i < 0 || i === cur) return;
  const back = i < cur;
  cur = i; gen++; buildGen++;
  const s = slides[i];
  slides.forEach((x, j) => x.classList.toggle('is-active', j === i));
  s.dataset.stepped = '';
  if (back) setFrag(s, frags(s).length);
  else if (nav === 'key') setFrag(s, 0);
  else { setFrag(s, 0); autoBuild(s); }
  if (document.documentElement.classList.contains('studio')) setFrag(s, frags(s).length);
  nav = 'scroll';
  if (bar) bar.style.width = ((i + 1) / N * 100) + '%';
  if (counter) counter.textContent = (i + 1) + ' / ' + N;
  try { history.replaceState(null, '', '#' + s.id); } catch (e) {}
  if (notesPanel && !notesPanel.hidden) showNotes();
  $$('.ov-item').forEach((b, j) => b.setAttribute('aria-current', String(j === i)));
  enter(s, gen);
}
/* zoom morph: neighbouring c4 slides that share box ids morph instead of sliding (View Transitions) */
const vtName = id => 'c4n-' + String(id).replace(/[^\w-]/g, '_');
function morphIds(a, b) {
  if (reduce || !document.startViewTransition || a < 0 || Math.abs(a - b) !== 1) return null;
  const later = slides[Math.max(a, b)].querySelector('.c4[data-morph]');
  const fa = slides[a].querySelector('.c4'), fb = slides[b].querySelector('.c4');
  if (!later || !fa || !fb) return null;
  const ids = new Set([...fa.querySelectorAll('[data-node]')].map(n => n.dataset.node));
  const shared = [...fb.querySelectorAll('[data-node]')].map(n => n.dataset.node).filter(id => ids.has(id));
  return shared.length ? shared : null;
}
function vtSet(s, ids, on) {
  for (const id of ids) {
    const n = s.querySelector(`.c4 [data-node="${CSS.escape(id)}"]`);
    if (n) n.style.viewTransitionName = on ? vtName(id) : '';
  }
}
function morph(i, ids) {
  const A = slides[cur], B = slides[i];
  vtSet(A, ids, true);
  B.classList.add('vt');                       // the boxes must be visible in the new snapshot
  const t = document.startViewTransition(() => {
    vtSet(A, ids, false); vtSet(B, ids, true);
    deck.scrollTo({ left: B.offsetLeft, behavior: 'instant' }); activate(i);
  });
  t.finished.finally(() => { vtSet(B, ids, false); B.classList.remove('vt'); });
}
function go(i, o = {}) {
  i = Math.max(0, Math.min(N - 1, i));
  if (i === cur) { nav = 'scroll'; return; }
  nav = o.nav || 'key';
  const ids = !o.instant && morphIds(cur, i);
  if (ids) { morph(i, ids); return; }
  const left = slides[i].offsetLeft;
  if (o.instant || reduce) { deck.scrollTo({ left, behavior: 'instant' }); activate(i); }
  else deck.scrollTo({ left, behavior: 'smooth' });
}
function next() {
  const s = slides[cur], k = shown(s);
  if (k < frags(s).length) { buildGen++; s.dataset.stepped = '1'; setFrag(s, k + 1); }
  else go(cur + 1);
}
function prev() {
  const s = slides[cur], k = shown(s);
  if (s.dataset.stepped && k > 0) setFrag(s, k - 1);
  else go(cur - 1);
}

if (deck && N) {
  const io = new IntersectionObserver(es => {
    for (const e of es) if (e.isIntersecting) activate(slides.indexOf(e.target));
  }, { root: deck, threshold: 0.6 });
  slides.forEach(s => io.observe(s));
  const start = Math.max(0, slides.findIndex(s => '#' + s.id === location.hash));
  requestAnimationFrame(() => { nav = 'scroll'; deck.scrollTo({ left: slides[start].offsetLeft, behavior: 'instant' }); activate(start); });
  addEventListener('hashchange', () => {
    const j = slides.findIndex(s => '#' + s.id === location.hash);
    if (j >= 0) go(j, { instant: true, nav: 'scroll' });
  });
  let rt;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => cur >= 0 && deck.scrollTo({ left: slides[cur].offsetLeft, behavior: 'instant' }), 120); });
}

/* ---------- input ---------- */
const acts = {
  next, prev,
  first: () => go(0), last: () => go(N - 1),
  overview: v => toggleOverview(v), notes: v => toggleNotes(v), fullscreen
};
addEventListener('keydown', e => {
  if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
  const t = e.target;
  if (t.closest && t.closest('input,textarea,select,[contenteditable=true]')) return;
  const k = e.key;
  if (k === 'Escape') { toggleOverview(false); toggleNotes(false); return; }
  if (overview && !overview.hidden) return;
  if (k === ' ' && t.closest && t.closest('button,a')) return;
  const map = { ArrowRight: next, ArrowDown: next, PageDown: next, ' ': next, ArrowLeft: prev, ArrowUp: prev, PageUp: prev,
    Home: acts.first, End: acts.last, o: () => toggleOverview(), n: () => toggleNotes(), f: fullscreen, m: () => acts.mode(), s: () => acts.style() };
  const fn = map[k] || map[k.toLowerCase()];
  if (fn) { e.preventDefault(); fn(); }
});
deck && deck.addEventListener('click', e => {
  if (e.target.closest('a,button,input,select,textarea,label,summary,[data-interactive]')) return;
  if (String(getSelection())) return;
  (e.clientX < innerWidth * 0.3 ? prev : next)();
});
$$('[data-act]').forEach(b => b.addEventListener('click', () => acts[b.dataset.act] && acts[b.dataset.act]()));

/* ---------- presenter tools ---------- */
if (ovGrid) {
  ovGrid.innerHTML = slides.map(() => '<button type="button" class="ov-item"><span class="ov-n"></span><span class="ov-t"></span><span class="ov-p"></span></button>').join('');
  $$('.ov-item', ovGrid).forEach((b, j) => {
    $('.ov-n', b).textContent = j + 1;
    $('.ov-t', b).textContent = slides[j].dataset.title || '';
    $('.ov-p', b).textContent = slides[j].dataset.pattern || '';
    b.addEventListener('click', () => { toggleOverview(false); go(j, { instant: true, nav: 'scroll' }); });
  });
}
function toggleOverview(v) {
  if (!overview) return;
  overview.hidden = v === undefined ? !overview.hidden : !v;
  if (!overview.hidden) { const b = $$('.ov-item')[cur]; b && b.focus(); }
}
function showNotes() {
  const n = $('.notes', slides[cur]);
  notesPanel.innerHTML = '<p class="np-h"></p>' + (n ? n.innerHTML : '<p>No notes for this slide.</p>');
  $('.np-h', notesPanel).textContent = 'Notes · slide ' + (cur + 1);
}
function toggleNotes(v) {
  if (!notesPanel) return;
  notesPanel.hidden = v === undefined ? !notesPanel.hidden : !v;
  if (!notesPanel.hidden) showNotes();
}
function fullscreen() {
  try {
    if (document.fullscreenElement) document.exitFullscreen();
    else { const p = document.documentElement.requestFullscreen(); p && p.catch(() => {}); }
  } catch (e) {}
}
let idleT;
const wake = () => { document.body.classList.remove('idle'); clearTimeout(idleT); idleT = setTimeout(() => document.body.classList.add('idle'), 2600); };
addEventListener('pointermove', wake); wake();

/* ---------- live components ---------- */
function enter(s, g) {
  $$('[data-count]', s).forEach(el => countUp(el, g));
  typeSeq(s, g);
  $$('[data-pipeline],[data-cycle]', s).forEach(c => c._play && c._play(g));
}
function countUp(el, g) {
  const to = parseFloat(el.dataset.count), dec = +(el.dataset.decimals || 0);
  if (isNaN(to)) return;
  const fmt = v => (el.dataset.prefix || '') + v.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }) + (el.dataset.suffix || '');
  // evidence: moving digits slow reading; count up only on stage hero numbers, at most 400 ms
  const s = el.closest('.slide');
  if (reduce || !s || s.dataset.profile !== 'stage-keynote') { el.textContent = fmt(to); return; }
  const t0 = performance.now() + 120, dur = 400;
  el.textContent = fmt(0);
  const step = now => {
    if (g !== gen) { el.textContent = fmt(to); return; }
    const p = Math.min(1, Math.max(0, (now - t0) / dur));
    el.textContent = fmt(to * (1 - Math.pow(1 - p, 4)));
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
$$('[data-type]').forEach(el => {
  el._full = el.innerHTML; el._text = el.textContent.replace(/\s+/g, ' ').trim();
  const gh = document.createElement('span'), lv = document.createElement('span');
  gh.className = 'tw-ghost'; gh.innerHTML = el._full; lv.className = 'tw-live'; lv.setAttribute('aria-hidden', 'true');
  el.textContent = ''; el.append(gh, lv); el.classList.add('tw');
});
function typeSeq(s, g) {
  let t = 500;
  $$('[data-type],[data-seq]', s).forEach(el => {
    if (el.hasAttribute('data-type')) {
      const lv = $('.tw-live', el), txt = el._text, sp = +(el.dataset.speed || 40);
      el.classList.remove('done'); lv.textContent = '';
      if (reduce) { lv.innerHTML = el._full; el.classList.add('done'); return; }
      const at = t; t += txt.length * sp + 380;
      setTimeout(() => {
        if (g !== gen) return;
        let n = 0;
        const tick = () => {
          if (g !== gen) return;
          n++; lv.textContent = txt.slice(0, n);
          if (n < txt.length) setTimeout(tick, sp * (0.55 + Math.random() * 0.9));
          else { lv.innerHTML = el._full; el.classList.add('done'); }
        };
        tick();
      }, at);
    } else {
      el.classList.remove('shown');
      if (reduce) { el.classList.add('shown'); return; }
      const at = t; t += 260;
      setTimeout(() => { if (g === gen) el.classList.add('shown'); }, at);
    }
  });
}
function stepper(root, items, sel) {
  // presenter-paced: each click (fragment step) selects the next item; tapping an item jumps to it
  items.forEach((b, j) => b.addEventListener('click', () => sel(j)));
  root._step = k => sel(Math.min(k, items.length - 1));
  root._play = () => {};
  sel(0);
}
$$('[data-pipeline]').forEach(p => {
  const btns = $$('.stage', p), det = $$('.stage-detail', p), tok = $('.pipe-token', p);
  stepper(p, btns, j => {
    btns.forEach((b, k) => { b.setAttribute('aria-pressed', String(k === j)); b.classList.toggle('past', k < j); });
    det.forEach((d, k) => { d.hidden = k !== j; });
    if (tok) tok.style.left = (btns.length > 1 ? j / (btns.length - 1) * 100 : 0) + '%';
  });
});
$$('[data-cycle]').forEach(c => {
  const nodes = $$('.node', c), det = $('.cycle-detail', c);
  stepper(c, nodes, j => {
    nodes.forEach((b, k) => { b.setAttribute('aria-pressed', String(k === j)); b.classList.toggle('past', k < j); });
    if (det) det.textContent = nodes[j].dataset.detail || '';
  });
});
$$('[data-tabs]').forEach(t => {
  const tabs = $$('[role=tab]', t), panels = $$('[role=tabpanel]', t);
  const sel = j => {
    tabs.forEach((b, k) => { b.setAttribute('aria-selected', String(k === j)); b.tabIndex = k === j ? 0 : -1; });
    panels.forEach((p, k) => { p.hidden = k !== j; });
  };
  tabs.forEach((b, j) => {
    b.addEventListener('click', () => sel(j));
    b.addEventListener('keydown', e => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault(); e.stopPropagation();
      const k = (j + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length;
      sel(k); tabs[k].focus();
    });
  });
  sel(0);
});

/* ---------- charts (drawn at real pixel size; text in text tokens, marks in chart tokens) ----------
   trend: focal line in --chart-1, context lines in --chart-context-1, 2px lines, end dots with a surface ring,
   direct end labels (leader lines when they would collide), hairline grid, one y axis, crosshair tooltip.
   Annotations (target, event) are presenter steps (.f) so they arrive when the speaker says them. */
const NS = 'http://www.w3.org/2000/svg';
const esc = v => String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
function niceTicks(lo, hi, n = 4) {
  const span = hi - lo || 1, raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= n) || 10 * mag;
  const t0 = Math.floor(lo / step) * step, out = [];
  for (let v = t0; out.length < 2 || out[out.length - 1] < hi - step * 1e-9; v += step) out.push(+v.toFixed(10));   // always cover the data
  return out;
}
function fmtNum(v, c) {
  const d = c.decimals || 0;
  return (c.prefix || '') + Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }) + (c.suffix || '');
}
function drawTrend(root) {
  const c = JSON.parse($('script[type="application/json"]', root).textContent), plot = $('.trend-plot', root), tip = $('.tr-tip', root);
  const W = plot.clientWidth, H = plot.clientHeight;
  if (!W || !H) return;
  const fs = parseFloat(getComputedStyle(plot).fontSize) || 14;
  const all = c.series.flatMap(s => s.values).concat(c.target ? [c.target.value] : []);
  let lo = Math.min(...all), hi = Math.max(...all);
  if (c.zero !== false) lo = Math.min(0, lo);
  const ticks = niceTicks(lo, hi);
  lo = ticks[0]; hi = ticks[ticks.length - 1];
  const narrow = W < 520;   // phones: end labels carry the value only; the legend names the series
  const labelW = Math.max(...c.series.map(s => ((narrow ? 0 : s.name.length) + 8) * fs * 0.5));
  const m = { l: fs * 3.4, r: Math.min(W * 0.32, labelW + 18), t: fs * 0.8, b: fs * 2.2 };
  const n = c.x.length, X = i => m.l + (n > 1 ? i / (n - 1) : 0.5) * (W - m.l - m.r), Y = v => m.t + (1 - (v - lo) / (hi - lo || 1)) * (H - m.t - m.b);
  let svg = `<svg class="tr-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(c.aria || 'Trend chart')}">`;
  for (const tv of ticks) svg += `<line class="tr-grid" x1="${m.l}" x2="${W - m.r}" y1="${Y(tv)}" y2="${Y(tv)}"/><text class="tr-tick" x="${m.l - 8}" y="${Y(tv)}" text-anchor="end" dominant-baseline="middle">${esc(fmtNum(tv, c))}</text>`;
  const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((W - m.l - m.r) / (fs * 6)))));
  c.x.forEach((xl, i) => { if (i % every === 0 || i === n - 1) svg += `<text class="tr-tick" x="${X(i)}" y="${H - m.b + fs * 1.4}" text-anchor="middle">${esc(xl)}</text>`; });
  const focal = c.series.filter(s => s.focal), ordered = c.series.filter(s => !s.focal).concat(focal);
  const color = s => s.focal ? `var(--chart-${(focal.indexOf(s) % 6) + 1})` : 'var(--chart-context-1)';
  for (const s of ordered) svg += `<polyline class="tr-line${s.focal ? ' focal' : ''}" style="stroke:${color(s)}" points="${s.values.map((v, i) => X(i) + ',' + Y(v)).join(' ')}"/>`;
  // end labels, pushed apart with leader lines when they collide
  const ends = ordered.map(s => ({ s, y: Y(s.values[s.values.length - 1]) })).sort((a, b) => a.y - b.y);
  const gap = fs * 1.25;
  ends.forEach((e, k) => { e.ly = k && e.y - ends[k - 1].ly < gap ? ends[k - 1].ly + gap : e.y; });
  for (const e of ends) {
    const xe = X(n - 1), lv = e.s.values[e.s.values.length - 1];
    svg += `<circle class="tr-dot" cx="${xe}" cy="${e.y}" r="4.5" style="fill:${color(e.s)}"/>`;
    if (Math.abs(e.ly - e.y) > 1) svg += `<line class="tr-leader" x1="${xe + 6}" y1="${e.y}" x2="${xe + 14}" y2="${e.ly}"/>`;
    svg += `<text class="tr-end${e.s.focal ? ' focal' : ''}" x="${xe + 16}" y="${e.ly}" dominant-baseline="middle"><tspan class="v">${esc(fmtNum(lv, c))}</tspan>${narrow ? '' : ' ' + esc(e.s.name)}</text>`;
  }
  if (c.target) svg += `<g class="f"><line class="tr-target" x1="${m.l}" x2="${W - m.r}" y1="${Y(c.target.value)}" y2="${Y(c.target.value)}"/><text class="tr-ann" x="${m.l + 6}" y="${Y(c.target.value) + fs * 1.2}">${esc(c.target.label || 'Target')} ${esc(fmtNum(c.target.value, c))}</text></g>`;
  if (c.event) { const i = c.x.indexOf(c.event.at); if (i >= 0) svg += `<g class="f"><line class="tr-event" x1="${X(i)}" x2="${X(i)}" y1="${m.t}" y2="${H - m.b}"/><text class="tr-ann" x="${X(i) + 6}" y="${m.t + fs}">${esc(c.event.label)}</text></g>`; }
  svg += `<line class="tr-cross" y1="${m.t}" y2="${H - m.b}" x1="-10" x2="-10"/><rect class="tr-hit" x="${m.l}" y="0" width="${W - m.l - m.r}" height="${H}" fill="transparent"/></svg>`;
  plot.innerHTML = svg;
  const s = root.closest('.slide');
  if (s) setFrag(s, shown(s));
  const hit = $('.tr-hit', plot), cross = $('.tr-cross', plot);
  const move = ev => {
    const r = plot.getBoundingClientRect(), px = ev.clientX - r.left;
    const i = Math.max(0, Math.min(n - 1, Math.round((px - m.l) / ((W - m.l - m.r) / Math.max(1, n - 1)))));
    cross.setAttribute('x1', X(i)); cross.setAttribute('x2', X(i));
    tip.hidden = false; tip.textContent = '';
    const h = document.createElement('b'); h.textContent = c.x[i]; tip.append(h);
    for (const se of ordered.slice().reverse()) {
      const row = document.createElement('span'), key = document.createElement('i'), v = document.createElement('strong');
      key.style.background = color(se); v.textContent = fmtNum(se.values[i], c);
      row.append(key, v, document.createTextNode(' ' + se.name)); tip.append(row);
    }
    tip.style.left = Math.min(X(i) + 12, W - tip.offsetWidth - 4) + 'px'; tip.style.top = m.t + 'px';
  };
  hit.addEventListener('pointermove', move);
  hit.addEventListener('pointerleave', () => { tip.hidden = true; cross.setAttribute('x1', -10); cross.setAttribute('x2', -10); });
}
function drawSpark(el) {
  const v = JSON.parse(el.dataset.spark || '[]'), W = el.clientWidth, H = el.clientHeight;
  if (!W || !H || v.length < 2) return;
  const lo = Math.min(...v), hi = Math.max(...v), p = 5, X = i => p + i / (v.length - 1) * (W - 2 * p), Y = x => p + (1 - (x - lo) / (hi - lo || 1)) * (H - 2 * p);
  el.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true"><polyline class="sp-line" points="${v.map((x, i) => X(i) + ',' + Y(x)).join(' ')}"/><circle class="sp-dot" cx="${X(v.length - 1)}" cy="${Y(v[v.length - 1])}" r="4"/></svg>`;
}
const charts = $$('[data-trend]'), sparks = $$('[data-spark]');
const drawCharts = () => { charts.forEach(drawTrend); sparks.forEach(drawSpark); };
const chartRO = new ResizeObserver(drawCharts);
charts.forEach(c => chartRO.observe($('.trend-plot', c)));
sparks.forEach(sp => chartRO.observe(sp));
drawCharts();

/* ---------- styles: one deck, several looks (light or dark, brand or neutral) ---------- */
const STY = (() => { try { return JSON.parse($('#deck-styles').textContent); } catch (e) { return null; } })();
let style = STY && STY.start ? { ...STY.start } : null;
const fam = n => STY.families.find(f => f.name === n);
function setStyle(family, mode, save = true) {
  if (!STY) return false;
  const f = fam(family) || fam(style.family);
  if (!f) return false;
  const m = f[mode] ? mode : (f[style.mode] ? style.mode : (f.dark ? 'dark' : 'light'));
  style = { family: f.name, mode: m };
  document.documentElement.dataset.style = f[m];
  if (save) { try { localStorage.setItem('pitch-style', JSON.stringify(style)); } catch (e) { /* storage blocked */ } }
  const mb = $('[data-act=mode]'), sb = $('[data-act=style]');
  if (mb) { mb.hidden = !(f.dark && f.light); mb.setAttribute('aria-label', `Switch to ${m === 'dark' ? 'light' : 'dark'} (M)`); }
  if (sb) { sb.hidden = STY.families.length < 2; sb.setAttribute('aria-label', `Style: ${f.label} (S)`); }
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(drawCharts);
  return f[m];
}
acts.mode = () => style && setStyle(style.family, style.mode === 'dark' ? 'light' : 'dark');
acts.style = () => { if (!style) return; const i = STY.families.findIndex(f => f.name === style.family); setStyle(STY.families[(i + 1) % STY.families.length].name, style.mode); };
if (STY) {
  const q = new URLSearchParams(location.search);
  let want = null;
  try { want = JSON.parse(localStorage.getItem('pitch-style') || 'null'); } catch (e) { /* storage blocked */ }
  if (q.get('style') || q.get('mode')) want = { family: q.get('style') || style.family, mode: q.get('mode') || style.mode };
  setStyle(want && fam(want.family) ? want.family : style.family, want ? want.mode : style.mode, false);
}

/* ---------- studio and print ---------- */
function revealEverything() { slides.forEach(s => { setFrag(s, frags(s).length); $$('[data-seq]', s).forEach(e => e.classList.add('shown')); }); }
function printMode(on = true) { document.documentElement.classList.toggle('print', on); if (on) revealEverything(); }
addEventListener('beforeprint', () => printMode(true));
addEventListener('afterprint', () => printMode(false));

window.deck = {
  printMode, studio(i) { document.documentElement.classList.add('studio'); revealEverything(); if (i != null) go(i, { instant: true, nav: 'scroll' }); },
  go, next, prev, slides, count: N,
  setStyle, get style() { return style && { ...style, theme: document.documentElement.dataset.style }; },
  get index() { return cur; },
  revealAll() { const s = slides[cur]; if (s) { buildGen++; setFrag(s, frags(s).length); } }
};
document.documentElement.classList.add('deck-ready');
}
