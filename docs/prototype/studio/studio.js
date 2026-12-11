/* Deck Studio · editor client. deck.yaml on the server is the source of truth:
   every action posts an edit, the server writes the YAML, rebuilds and re-renders headless,
   and answers with the new state (thumbnails, measured boxes, findings). */
{
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const frame = $('#frame'), stage = $('#stage'), wrap = $('#stagewrap'), overlay = $('#overlay');
const selEl = $('#sel'), hoverEl = $('#hover'), tag = $('#tag'), guides = $('#guides'), insp = $('#insp');
let navs = 0, S = null, cur = 0, sel = null, mode = 'edit', K = 1, drag = null, saving = 0, nudgeT = null;

/* ---------- server ---------- */
async function api(url, body) {
  const t0 = performance.now();
  saving++;
  try {
    const r = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
    const j = await r.json();
    if (!r.ok || j.ok === false) throw new Error(j.error || r.statusText);
    if (body) status(`Saved to deck.yaml · rendered in ${((performance.now() - t0) / 1000).toFixed(1)}s`);
    return j;
  } catch (e) { status(e.message, true); throw e; }
  finally { saving--; }
}
function toast(msg, href, slideIdx) {
  const t = $('#toast'); t.hidden = false;
  t.innerHTML = `<span></span>${slideIdx != null ? '<button data-go class="btn primary">Go to slide</button>' : ''}${href ? '<a class="btn primary" target="_blank" rel="noopener">Open</a>' : ''}<button data-x aria-label="Close">×</button>`;
  $('span', t).textContent = msg;
  if (href) $('a', t).href = href;
  const g = $('[data-go]', t); g && (g.onclick = () => { t.hidden = true; go(slideIdx); });
  $('[data-x]', t).onclick = () => t.hidden = true;
}
let stT;
function status(msg, err) { const s = $('#status'); s.textContent = msg; s.className = 'on' + (err ? ' err' : ''); clearTimeout(stT); stT = setTimeout(() => s.className = '', err ? 6000 : 2200); }
async function edit(url, body, { reload = true } = {}) {
  const n0 = navs;
  const j = await api(url, body);
  if (j.slide != null && navs === n0) cur = j.slide;   // jump to the new slide unless you moved on meanwhile
  apply(j.state, reload);
  return j;
}

/* ---------- state ---------- */
const slide = () => S.slides[cur];
const raw = () => slide().raw;
const isCanvas = () => raw().pattern === 'canvas';
function apply(state, reload = true) {
  const v0 = S && S.version;
  S = state;
  cur = Math.max(0, Math.min(cur, S.slides.length - 1));
  $('#file').textContent = S.file.split('/').slice(-2).join('/');
  $('#undo').disabled = !S.undo; $('#redo').disabled = !S.redo;
  $('#b-insert').disabled = !isCanvas();
  $('#present').href = '/deck.html#' + slide().id;
  const th = $('#theme');
  th.innerHTML = S.themes.map(t => `<option ${t === S.meta.theme ? 'selected' : ''}>${esc(t)}</option>`).join('');
  rail(); inspector();
  if (reload && S.version !== v0) loadFrame(); else drawSel();
}
function rail() {
  const r = $('#rail');
  r.innerHTML = S.slides.map((s, i) => {
    const f = S.findings.filter(x => x.slide === i + 1), e = f.filter(x => x.level === 'error').length;
    return `<div><button class="thumb" data-i="${i}" aria-current="${i === cur}"><img alt="" src="${s.thumb}"><span class="n">${i + 1}</span>${f.length ? `<span class="badge ${e ? 'err' : ''}">${f.length}</span>` : ''}<span class="t">${esc(s.pattern)} · ${esc(s.title)}</span></button>
    ${i === cur ? `<div class="slide-acts"><button data-a="up" title="Move up">↑</button><button data-a="down" title="Move down">↓</button><button data-a="dup" title="Duplicate">Copy</button><button data-a="del" title="Delete">Delete</button></div>` : ''}</div>`;
  }).join('');
  $$('.thumb', r).forEach(b => b.onclick = () => go(+b.dataset.i));
  $$('.slide-acts button', r).forEach(b => b.onclick = () => {
    const a = b.dataset.a;
    if (a === 'up' && cur > 0) edit('/api/slides/move', { slide: cur, to: cur - 1 });
    if (a === 'down' && cur < S.slides.length - 1) edit('/api/slides/move', { slide: cur, to: cur + 1 });
    if (a === 'dup') edit('/api/slides/duplicate', { slide: cur });
    if (a === 'del' && S.slides.length > 1) edit('/api/slides/delete', { slide: cur });
  });
  const c = $(`.thumb[data-i="${cur}"]`, r); c && c.scrollIntoView({ block: 'nearest' });
}
function go(i) { navs++; cur = Math.max(0, Math.min(S.slides.length - 1, i)); sel = null; apply(S, false); show(); }

/* ---------- stage ---------- */
function fit() {
  const r = wrap.getBoundingClientRect();
  K = Math.min((r.width - 40) / 1600, (r.height - 56) / 900);
  stage.style.transform = `scale(${K})`;
  stage.style.left = (r.width - 1600 * K) / 2 + 'px';
  stage.style.top = (r.height - 30 - 900 * K) / 2 + 'px';
}
addEventListener('resize', () => { fit(); drawSel(); });
function loadFrame() { frame.src = `/deck.html?v=${S.version}#${slide().id}`; }
const W = () => frame.contentWindow;
const D = () => frame.contentDocument;
frame.addEventListener('load', () => {
  const ready = () => { if (!(W().deck && W().deck.studio)) return setTimeout(ready, 30); show(); };
  ready();
});
function show() {
  const w = W();
  if (!w || !w.deck || !w.deck.studio) return;
  if (mode === 'edit') w.deck.studio(cur);
  else { D().documentElement.classList.remove('studio'); w.deck.go(cur, { instant: true, nav: 'scroll' }); }
  $('#present').href = '/deck.html#' + slide().id;
  requestAnimationFrame(drawSel);
}
const slideEl = () => D() && D().querySelectorAll('.slide')[cur];
const boxEl = name => slideEl() && slideEl().querySelector(`[data-box="${CSS.escape(name)}"]`);
const pt = e => { const r = stage.getBoundingClientRect(); return { x: (e.clientX - r.left) / K, y: (e.clientY - r.top) / K }; };
function hit(p) {
  const d = D(); if (!d) return null;
  for (const el of d.elementsFromPoint(p.x, p.y)) {
    const b = el.closest('[data-box]');
    if (b && slideEl().contains(b)) return b;
  }
  return null;
}
function place(div, el) {
  const r = el.getBoundingClientRect();
  Object.assign(div.style, { left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px' });
}
function drawSel() {
  const el = sel && boxEl(sel);
  selEl.hidden = !el;
  if (!el) return;
  place(selEl, el);
  const b = boxOf(el);
  tag.textContent = `${sel} · ${b.x.toFixed(1)} ${b.y.toFixed(1)} ${b.w.toFixed(1)} ${b.h.toFixed(1)}`;
}
function boxOf(el) {
  const P = (el.offsetParent || slideEl()).getBoundingClientRect(), r = el.getBoundingClientRect();
  return { x: (r.left - P.left) / P.width * 100, y: (r.top - P.top) / P.height * 100, w: r.width / P.width * 100, h: r.height / P.height * 100 };
}
function setLive(el, b, withH) {
  Object.assign(el.style, { position: 'absolute', left: b.x + '%', top: b.y + '%', width: b.w + '%', margin: '0', maxWidth: 'none', transform: 'none' });
  if (withH) el.style.height = b.h + '%';
}
function hasH(name) {
  if (isCanvas()) return true;
  const bx = (raw().boxes || {})[name];
  return !!(bx && bx.h != null);
}
function select(name) { sel = name; drawSel(); inspector(); }

/* ---------- drag, resize, snap ---------- */
const SNAP = 0.8;
function snapLines(el) {
  const par = el.offsetParent || slideEl(), out = { x: [0, 50, 100], y: [0, 50, 100] };
  for (const o of slideEl().querySelectorAll('[data-box]')) {
    if (o === el || (o.offsetParent || slideEl()) !== par) continue;
    const b = boxOf(o);
    out.x.push(b.x, b.x + b.w / 2, b.x + b.w); out.y.push(b.y, b.y + b.h / 2, b.y + b.h);
  }
  return out;
}
function snap(b, lines, edges, free) {
  const g = [];
  if (free) return { b, g };
  const tryAxis = (ax, size, which) => {
    let best = null;
    for (const w of which) {
      const v = w === 0 ? b[ax] : w === 1 ? b[ax] + b[size] / 2 : b[ax] + b[size];
      for (const L of lines[ax]) { const d = L - v; if (Math.abs(d) < SNAP && (!best || Math.abs(d) < Math.abs(best.d))) best = { d, L }; }
    }
    if (best) return best;
    return null;
  };
  const sx = tryAxis('x', 'w', edges.x), sy = tryAxis('y', 'h', edges.y);
  if (sx) { if (edges.mode === 'move') b.x += sx.d; else if (edges.x.includes(0)) { b.x += sx.d; b.w -= sx.d; } else b.w += sx.d; g.push({ v: sx.L }); }
  else if (edges.mode === 'move') b.x = Math.round(b.x * 2) / 2;
  if (sy) { if (edges.mode === 'move') b.y += sy.d; else if (edges.y.includes(0)) { b.y += sy.d; b.h -= sy.d; } else b.h += sy.d; g.push({ h: sy.L }); }
  else if (edges.mode === 'move') b.y = Math.round(b.y * 2) / 2;
  return { b, g };
}
function drawGuides(gs, el) {
  const P = (el.offsetParent || slideEl()).getBoundingClientRect();
  guides.innerHTML = gs.map(g => g.v != null
    ? `<i class="guide v" style="left:${P.left + g.v / 100 * P.width}px;top:${P.top}px;height:${P.height}px;bottom:auto"></i>`
    : `<i class="guide h" style="top:${P.top + g.h / 100 * P.height}px;left:${P.left}px;width:${P.width}px;right:auto"></i>`).join('');
}
overlay.addEventListener('pointerdown', e => {
  if (mode !== 'edit' || !S) return;
  const p = pt(e), h = e.target.closest('.handle');
  let el = h && sel ? boxEl(sel) : null;
  if (!el) {
    const target = e.target.closest('.sel') && sel ? boxEl(sel) : hit(p);
    if (!target) { select(null); return; }
    if (target.dataset.box !== sel) select(target.dataset.box);
    el = target;
  }
  const P = (el.offsetParent || slideEl()).getBoundingClientRect();
  drag = { el, h: h ? h.dataset.h : null, p0: p, b0: boxOf(el), P, lines: snapLines(el), moved: false, withH: hasH(el.dataset.box) || (h && /[ns]/.test(h.dataset.h)) };
  overlay.setPointerCapture(e.pointerId);
  e.preventDefault();
});
overlay.addEventListener('pointermove', e => {
  if (!S || mode !== 'edit') return;
  const p = pt(e);
  if (!drag) {
    const el = hit(p);
    hoverEl.hidden = !el || el.dataset.box === sel;
    if (el) place(hoverEl, el);
    return;
  }
  const dx = (p.x - drag.p0.x) / drag.P.width * 100, dy = (p.y - drag.p0.y) / drag.P.height * 100;
  if (!drag.moved && Math.hypot(p.x - drag.p0.x, p.y - drag.p0.y) < 3) return;
  drag.moved = true;
  const b = { ...drag.b0 }, h = drag.h || '';
  let edges;
  if (!h) { b.x += dx; b.y += dy; edges = { mode: 'move', x: [0, 1, 2], y: [0, 1, 2] }; }
  else {
    if (h.includes('w')) { b.x += dx; b.w -= dx; } if (h.includes('e')) b.w += dx;
    if (h.includes('n')) { b.y += dy; b.h -= dy; } if (h.includes('s')) b.h += dy;
    edges = { mode: 'resize', x: h.includes('w') ? [0] : h.includes('e') ? [2] : [], y: h.includes('n') ? [0] : h.includes('s') ? [2] : [] };
    b.w = Math.max(2, b.w); b.h = Math.max(2, b.h);
  }
  const s = snap(b, drag.lines, edges, e.altKey);
  drag.b = s.b;
  setLive(drag.el, s.b, drag.withH);
  drawGuides(s.g, drag.el);
  drawSel();
});
overlay.addEventListener('pointerup', async () => {
  if (!drag) return;
  const d = drag; drag = null; guides.innerHTML = '';
  if (!d.moved || !d.b) return;
  await saveBox(d.el.dataset.box, d.b, d.withH);
});
overlay.addEventListener('pointerleave', () => { hoverEl.hidden = true; });
overlay.addEventListener('dblclick', e => {
  const el = hit(pt(e)); if (!el) return;
  select(el.dataset.box);
  const f = $('#insp [data-focus]'); f && f.focus();
});
async function saveBox(name, b, withH) {
  const box = { x: b.x, y: b.y, w: b.w }; if (withH) box.h = b.h;
  await edit('/api/box', { slide: cur, name, box }, { reload: false });
}
addEventListener('keydown', e => {
  if (!S || e.target.closest('input,textarea,select')) return;
  const mod = e.metaKey || e.ctrlKey;
  if (mod && e.key.toLowerCase() === 'z') { e.preventDefault(); edit(e.shiftKey ? '/api/redo' : '/api/undo', {}); return; }
  if (mod && e.key.toLowerCase() === 'y') { e.preventDefault(); edit('/api/redo', {}); return; }
  if (e.key === 'PageDown') { go(cur + 1); return; }
  if (e.key === 'PageUp') { go(cur - 1); return; }
  if (e.key === 'Escape') { select(null); return; }
  const el = sel && boxEl(sel);
  if (!el || mode !== 'edit') return;
  if ((e.key === 'Delete' || e.key === 'Backspace') && isCanvas()) { e.preventDefault(); const n = sel; sel = null; edit('/api/element/delete', { slide: cur, name: n }); return; }
  const step = e.shiftKey ? 2 : 0.5, mv = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
  if (!mv) return;
  e.preventDefault();
  const b = boxOf(el); b.x += mv[0]; b.y += mv[1];
  const withH = hasH(sel);
  setLive(el, b, withH); drawSel();
  clearTimeout(nudgeT); nudgeT = setTimeout(() => saveBox(sel, boxOf(el), withH), 450);
});

/* ---------- inspector ---------- */
const STYLES = ['mega', 'h1', 'h2', 'lead', 'body', 'small', 'kicker', 'mono'];
const ELFIELDS = {
  text: ['text', 'bullets', 'style', 'align', 'valign', 'reveal', 'rotate'],
  placeholder: ['role', 'text', 'bullets', 'prompt', 'src', 'style', 'align', 'valign', 'reveal'],
  shape: ['shape', 'label', 'fill', 'stroke', 'dash', 'reveal', 'rotate'],
  image: ['src', 'alt', 'reveal'], mark: ['reveal', 'rotate'],
};
const ELENUM = { style: STYLES, align: ['left', 'center', 'right'], valign: ['top', 'middle', 'bottom'], reveal: ['', 'step', 'none'],
  shape: ['rect', 'round', 'ellipse', 'diamond', 'arrow', 'line'], fill: ['raise', 'soft', 'accent', 'deep', 'ink', 'none'],
  stroke: ['line', 'accent', 'ink', 'none'], role: ['title', 'subtitle', 'body', 'picture', 'quote', 'chart'] };
function field(label, key, spec, value, yamlText, focus) {
  const id = 'f-' + key.join('-');
  const t = spec.type || 'str';
  const hint = spec.required ? ' <i>required</i>' : '';
  if (t === 'bool') return `<label class="f check"><input type="checkbox" id="${id}" data-k='${JSON.stringify(key)}' data-t="bool" data-def="${spec.default ? 'true' : 'false'}" ${(value ?? spec.default) ? 'checked' : ''}><span>${esc(label)}</span></label>`;
  if (spec.enum) return `<label class="f"><span>${esc(label)}${hint}</span><select id="${id}" data-k='${JSON.stringify(key)}' data-t="enum">${['', ...spec.enum].map(o => `<option ${String(value ?? '') === String(o) ? 'selected' : ''} value="${esc(o)}">${esc(o || 'auto')}</option>`).join('')}</select></label>`;
  if (t === 'int' || t === 'number') return `<label class="f"><span>${esc(label)}${hint}</span><input type="number" step="any" id="${id}" data-k='${JSON.stringify(key)}' data-t="num" value="${esc(value)}"></label>`;
  if (t === 'list' || t === 'map') return `<label class="f"><span>${esc(label)}${hint} <i>YAML</i></span><textarea class="code" rows="${Math.min(14, Math.max(3, (yamlText || '').split('\n').length))}" id="${id}" data-k='${JSON.stringify(key)}' data-t="yaml">${esc(yamlText || '')}</textarea></label>`;
  const long = String(value ?? '').length > 40 || key.at(-1) === 'notes' || key.at(-1) === 'text';
  return `<label class="f"><span>${esc(label)}${hint}</span><textarea ${focus ? 'data-focus' : ''} rows="${key.at(-1) === 'notes' ? 5 : long ? 3 : 1}" id="${id}" data-k='${JSON.stringify(key)}' data-t="str">${esc(value ?? '')}</textarea></label>`;
}
function inspector() {
  if (!S) return;
  const s = slide(), r = s.raw, pm = S.patterns[r.pattern] || { params: {} };
  const found = S.findings.filter(f => f.slide === cur + 1);
  let h = `<section class="sec"><h3>Slide ${cur + 1} · ${esc(r.pattern)}</h3><p class="sum">${esc(pm.summary || '')}</p>`;
  const selName = sel;
  if (selName) {
    const el = boxEl(selName), m = (S.measure[cur] || {})[selName];
    const k = isCanvas() ? (r.elements || []).findIndex((e, j) => (e.id || `el-${j + 1}`) === selName) : -1;
    const e = k >= 0 ? r.elements[k] : null;
    const ov = e ? e.box : (r.boxes || {})[selName];
    const b = el ? boxOf(el) : (m || { x: 0, y: 0, w: 0, h: 0 });
    h += `<h4>${e ? 'Element' : 'Region'} · ${esc(selName)}</h4>
      <div class="box4">${['x', 'y', 'w', 'h'].map(a => `<label>${a}<input type="number" step="0.5" data-box="${a}" value="${ov && ov[a] != null ? +ov[a] : +(+b[a]).toFixed(1)}" placeholder="auto"></label>`).join('')}</div>
      <p class="vm">${m ? `Rendered in the VM · x ${m.x.toFixed(1)} y ${m.y.toFixed(1)} w ${m.w.toFixed(1)} h ${m.h.toFixed(1)}${m.overflow > 1 ? ` · overflows ${m.overflow}px` : ''}` : 'Not rendered yet'}${!e ? (ov ? ' · position set in YAML' : ' · automatic layout') : ''}</p>`;
    if (e) {
      for (const f of ELFIELDS[e.type] || []) {
        if (f === 'bullets') { h += field('bullets', ['slides', cur, 'elements', k, 'bullets'], { type: 'list' }, null, e.bullets ? e.bullets.map(x => '- ' + x).join('\n') : ''); continue; }
        if (f === 'dash') { h += field('dashed', ['slides', cur, 'elements', k, 'dash'], { type: 'bool' }, e.dash); continue; }
        if (f === 'rotate') { h += field('rotate (degrees)', ['slides', cur, 'elements', k, 'rotate'], { type: 'number' }, e.rotate); continue; }
        h += field(f, ['slides', cur, 'elements', k, f], ELENUM[f] ? { enum: ELENUM[f].filter(Boolean) } : {}, e[f], null, f === 'text' || f === 'label');
      }
      h += `<div class="row"><button data-z="-1">Send back</button><button data-z="1">Bring forward</button><button data-del>Delete element</button></div>`;
    } else if (ov) h += `<div class="row"><button data-reset>Reset to automatic layout</button></div>`;
    h += `</section><section class="sec"><h4>Slide content</h4>`;
  }
  for (const [key, spec] of Object.entries(pm.params || {})) {
    if (key === 'elements') continue;
    h += field(key, ['slides', cur, key], spec || {}, r[key], s.yaml[key], !selName && key === 'title');
  }
  if (r.pattern === 'canvas') h += field('elements', ['slides', cur, 'elements'], { type: 'list' }, null, s.yaml.elements);
  h += field('background', ['slides', cur, 'bg'], { enum: ['grid', 'glow', 'beam', 'deep', 'plain'] }, r.bg);
  h += field('notes', ['slides', cur, 'notes'], {}, r.notes);
  h += `</section><section class="sec"><h4>Findings on this slide</h4>${found.length ? found.map(f => `<div class="finding ${f.level}"><b>${esc(f.level)} · ${esc(f.code)}${f.viewport ? ' · ' + esc(f.viewport) : ''}</b>${esc(f.msg)}</div>`).join('') : '<p class="muted">None. Run Check for the layout checks at desktop and phone size.</p>'}</section>`;
  insp.innerHTML = h;
  $$('[data-k]', insp).forEach(inp => inp.addEventListener('change', () => {
    const key = JSON.parse(inp.dataset.k), t = inp.dataset.t;
    let value = t === 'bool' ? (inp.checked === !!(JSON.parse(inp.dataset.def || 'false')) ? null : inp.checked) : t === 'num' ? (inp.value === '' ? null : +inp.value) : inp.value;
    if (t === 'yaml' && key.at(-1) === 'bullets' && value && !value.trim().startsWith('-')) value = value.split('\n').filter(Boolean).map(x => '- ' + x).join('\n');
    edit('/api/set', { path: key, value, yaml: t === 'yaml' });
  }));
  $$('[data-box]', insp).forEach(inp => inp.addEventListener('change', () => {
    const el = boxEl(sel); if (!el) return;
    const b = boxOf(el); const withH = hasH(sel) || inp.dataset.box === 'h';
    $$('[data-box]', insp).forEach(i => { if (i.value !== '') b[i.dataset.box] = +i.value; });
    setLive(el, b, withH); drawSel(); saveBox(sel, b, withH);
  }));
  const rs = $('[data-reset]', insp); rs && (rs.onclick = () => edit('/api/box', { slide: cur, name: sel, box: null }));
  const dl = $('[data-del]', insp); dl && (dl.onclick = () => { const n = sel; sel = null; edit('/api/element/delete', { slide: cur, name: n }); });
  $$('[data-z]', insp).forEach(b => b.onclick = () => {
    const els = [...r.elements], k = els.findIndex((e, j) => (e.id || `el-${j + 1}`) === sel), to = k + +b.dataset.z;
    if (k < 0 || to < 0 || to >= els.length) return;
    const [e] = els.splice(k, 1); els.splice(to, 0, e);
    if (!e.id) e.id = sel;
    edit('/api/set', { path: ['slides', cur, 'elements'], value: els });
  });
}

/* ---------- menus and toolbar ---------- */
function openMenu(btn) {
  const pop = $('#' + btn.dataset.menu);
  const open = pop.hidden;
  $$('.pop').forEach(p => p.hidden = true);
  if (!open) return;
  const r = btn.getBoundingClientRect();
  pop.style.top = r.bottom + 6 + 'px';
  pop.style.left = (pop.classList.contains('right') ? Math.max(8, r.right - 280) : r.left) + 'px';
  if (btn.dataset.menu === 'm-slide') pop.innerHTML = (S.snippets && S.snippets.length ? `<h4>From your library</h4>` + S.snippets.map(s => `<button data-snip="${esc(s.id)}"><b>${esc(s.title || s.id)}</b><small>${esc(s.concept)} · ${esc(s.id.split('/')[1])}${s.minutes ? ' · ' + s.minutes + ' min' : ''}</small></button>`).join('') : '')
    + `<h4>Canvas layouts</h4>` + S.layouts.map(l => `<button data-add="canvas" data-layout="${esc(l)}"><b>Canvas · ${esc(l.replace('-', ' '))}</b><small>Placeholders you fill in and arrange</small></button>`).join('')
    + `<h4>Patterns</h4>` + Object.entries(S.patterns).filter(([k]) => k !== 'canvas' && k !== 'raw').map(([k, p]) => `<button data-add="${esc(k)}"><b>${esc(k)}</b><small>${esc(p.summary || '')}</small></button>`).join('');
  if (btn.dataset.menu === 'm-insert') pop.innerHTML = [['text', 'Text box'], ['title', 'Title text'], ['ph-title', 'Title placeholder'], ['ph-body', 'Content placeholder'], ['ph-picture', 'Picture placeholder'],
    ['rect', 'Rectangle'], ['round', 'Rounded rectangle'], ['ellipse', 'Ellipse'], ['diamond', 'Diamond'], ['arrow', 'Arrow'], ['line', 'Line'], ['mark', 'Helm mark']]
    .map(([k, l]) => `<button data-el="${k}"><b>${l}</b></button>`).join('');
  if (btn.dataset.menu === 'm-activity') { unseen = 0; activityButton(); renderActivity(pop); pop.hidden = false; return; }
  if (btn.dataset.menu === 'm-export') pop.innerHTML = `<button data-pdf=""><b>PDF · current style</b><small>${esc(S.meta.theme)} · one 16:9 page per slide, every build step shown</small></button><h4>PDF in another style</h4>`
    + S.themes.filter(t => t !== S.meta.theme).map(t => `<button data-pdf="${esc(t)}"><b>PDF · ${esc(t)}</b><small>deck.yaml stays unchanged</small></button>`).join('')
    + `<button data-pptx><b>PowerPoint · current style</b><small>one 16:9 slide per deck slide, with speaker notes</small></button>`
    + `<button data-html><b>Self-contained HTML</b><small>the deck as one file, to present or publish; switch light, dark and style with M and S</small></button>`;
  pop.hidden = false;
  $$('[data-add]', pop).forEach(b => b.onclick = () => { pop.hidden = true; sel = null; edit('/api/slides/add', { pattern: b.dataset.add, layout: b.dataset.layout, after: cur }); });
  $$('[data-snip]', pop).forEach(b => b.onclick = () => { pop.hidden = true; sel = null; edit('/api/slides/add', { snippet: b.dataset.snip, after: cur }); });
  $$('[data-el]', pop).forEach(b => b.onclick = async () => { pop.hidden = true; const j = await edit('/api/element/add', { slide: cur, kind: b.dataset.el }); sel = j.name; });
  $$('[data-pdf]', pop).forEach(b => b.onclick = async () => {
    pop.hidden = true; status('Exporting PDF in the headless browser…');
    const j = await api('/api/export', { theme: b.dataset.pdf || null });
    toast(`PDF ready · ${j.pdf.split('/').pop()}`, j.pdf);
  });
  $$('[data-pptx]', pop).forEach(b => b.onclick = async () => {
    pop.hidden = true; status('Exporting PowerPoint in the headless browser…');
    const j = await api('/api/export', { format: 'pptx' });
    toast(`PowerPoint ready · ${j.file.split('/').pop()}`, j.file);
  });
  $$('[data-html]', pop).forEach(b => b.onclick = () => { pop.hidden = true; window.open('/deck.html', '_blank'); });
}
$$('[data-menu]').forEach(b => b.addEventListener('click', e => { e.stopPropagation(); openMenu(b); }));
document.addEventListener('click', e => { if (!e.target.closest('.pop')) $$('.pop').forEach(p => p.hidden = true); });
$('#undo').onclick = () => edit('/api/undo', {});
$('#redo').onclick = () => edit('/api/redo', {});
$('#theme').onchange = e => edit('/api/set', { path: ['meta', 'theme'], value: e.target.value });
$('#pin').onclick = () => edit('/api/pin', { slide: cur });
$('#check').onclick = async () => {
  status('Checking at desktop and phone size…');
  const j = await edit('/api/check', {}, { reload: false });
  const f = j.state.findings, e = f.filter(x => x.level === 'error').length;
  status(`${e} errors · ${f.length - e} warnings`, e > 0);
};
$('#mode').onclick = () => {
  mode = mode === 'edit' ? 'preview' : 'edit';
  $('#mode').setAttribute('aria-pressed', mode === 'preview');
  document.body.classList.toggle('preview', mode === 'preview');
  $('#hint').hidden = mode === 'preview';
  if (mode === 'edit' && W().deck) cur = Math.max(0, W().deck.index);
  loadFrame();
};

/* ---------- activity (GitHub events and system notes) ---------- */
let unseen = 0;
function activityButton() {
  const b = $('#b-activity');
  b.querySelector('.count').textContent = unseen || '';
  b.querySelector('.count').hidden = !unseen;
  b.title = S && S.github ? `${S.github.repo || 'git'} · ${S.github.branch}${S.github.forwarding ? ' · subscribed to GitHub events' : ''}` : 'Activity';
}
function renderActivity(pop) {
  const g = S.github, items = [...(S.activity || [])].reverse();
  pop.innerHTML = (g ? `<h4>${esc(g.repo || 'local git')} · ${esc(g.branch)} · ${g.forwarding ? 'live GitHub events' : 'webhook endpoint ready'}</h4>
    <div class="ghrow"><input id="gh-msg" placeholder="Commit message" value="Update deck from Deck Studio"><button id="gh-push">Commit and push</button><button id="gh-pull">Pull</button></div>` : '<h4>Activity</h4>')
    + (items.length ? items.map(a => `<div class="act ${esc(a.kind)}"><b>${esc(a.kind)} · ${new Date(a.at * 1000).toLocaleTimeString()}${a.actor ? ' · ' + esc(a.actor) : ''}</b><span>${esc(a.text)}</span>
      <span class="row">${a.slide != null && a.slide < S.slides.length ? `<button data-goto="${a.slide}">Go to slide ${a.slide + 1}</button>` : ''}${a.url ? `<a class="btn" href="${esc(a.url)}" target="_blank" rel="noopener">Open on GitHub</a>` : ''}</span></div>`).join('')
      : '<p class="muted" style="margin:8px 10px">No events yet. Pushes, pull requests and review comments arrive here as they happen.</p>');
  $$('[data-goto]', pop).forEach(b => b.onclick = () => { pop.hidden = true; go(+b.dataset.goto); });
  const ps = $('#gh-push', pop); ps && (ps.onclick = () => edit('/api/github/push', { message: $('#gh-msg', pop).value }, { reload: false }).then(j => { status(j.pushed === 'nothing to commit' ? 'Nothing to commit · deck.yaml matches the last commit' : 'Pushed · ' + j.pushed); renderActivity(pop); }));
  const pl = $('#gh-pull', pop); pl && (pl.onclick = () => edit('/api/github/pull', {}));
}

/* ---------- boot, then live: one event stream, no polling ---------- */
(async () => {
  fit();
  apply(await api('/api/state'), true);
  activityButton();
  let catchUp = false;
  const es = new EventSource('/api/events');
  const refresh = async (why, thumbsOnly) => {
    if (saving || drag) { setTimeout(() => refresh(why, thumbsOnly), 250); return; }
    const st = await (await fetch('/api/state')).json();
    if (st.version !== S.version) { apply(st, true); if (why) status(why); }
    else if (thumbsOnly) apply(st, false);
  };
  es.addEventListener('hello', e => { if (catchUp) refresh('Reconnected · caught up'); catchUp = true; });
  es.addEventListener('state', e => {
    const ev = JSON.parse(e.data);
    if (ev.version <= S.version) return;           // our own edit, already applied
    const why = { disk: 'deck.yaml changed on disk · re-rendered', github: `Pulled from GitHub${ev.by ? ' · pushed by ' + ev.by : ''} · re-rendered`,
      engine: `Engine file changed${ev.by ? ' · ' + ev.by : ''} · re-rendered` }[ev.reason];
    refresh(why);
  });
  es.addEventListener('render', e => {               // thumbnails and VM measurements are ready
    const ev = JSON.parse(e.data);
    if (ev.version > (S.rendered || 0)) refresh(null, true);
  });
  es.addEventListener('activity', e => {
    const ev = JSON.parse(e.data);
    S.activity = [...(S.activity || []), ev].slice(-50);
    unseen++; activityButton();
    const pop = $('#m-activity'); if (!pop.hidden) renderActivity(pop);
    if (ev.kind === 'comment' || ev.kind === 'push' || ev.kind === 'pr') toast(`${ev.actor ? ev.actor + ' · ' : ''}${ev.text}`.slice(0, 140), ev.url || null, ev.slide);
  });
  es.onerror = () => status('Event stream interrupted · reconnecting', true);
})();
}
