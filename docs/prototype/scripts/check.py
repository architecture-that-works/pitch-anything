#!/usr/bin/env python3
"""Check a deck before anyone sees it.

Static  · schema (pattern exists, required params, types, list sizes, enums), voice lint
          (dashes, colons, words per slide), notes, ids, pacing (cover first, closing last,
          no pattern three times in a row).
Runtime · builds the deck, opens it headless at desktop, laptop and phone sizes, steps through
          every slide with all fragments shown and reports script errors, overflow, clipped or
          overlapping text, tiny text and content under the controls.

usage: check.py deck.yaml [--static-only] [--json report.json]
exit code 1 when any error is found; warnings never fail the build.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import NO_LINT_KEYS, default_out, load_deck, load_patterns, plain, render  # noqa: E402

PROFILES = ("exec-brief", "stage-keynote")
NO_ACTION_TITLE = {"cover", "closing", "quote", "raw", "canvas", "profile", "question", "statement", "bignum", "terminal"}
TITLE_PARAM = {"decision": "ask", "chapter": "title"}
NEEDS_SOURCE = {"stats", "bignum", "trend", "scorecard"}
WEAK_CLOSE = re.compile(r"^(thank you|thanks|questions\??|q\s*&\s*a|any questions)\b|thank you[.!]*$")
DASH_RE = re.compile(r"[—–]|\s-\s|\s--\s")
TYPES = {"str": str, "int": int, "bool": bool, "list": list, "map": dict, "number": (int, float)}


def F(level, slide, code, msg, vp=None):
    return {"level": level, "slide": slide, "code": code, "msg": msg, **({"viewport": vp} if vp else {})}


def walk_text(obj, key=None):
    """Yield (key, text) for every on-screen string in a slide."""
    if isinstance(obj, str):
        if key not in NO_LINT_KEYS:
            yield key, obj
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_text(v, key)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in NO_LINT_KEYS or k == "notes":
                continue
            yield from walk_text(v, k)


def count(obj):
    return sum(len(plain(t).split()) for _, t in walk_text(obj))


def visible_words(s, pm):
    """Words on screen at once. Interactive patterns show one item's detail at a time."""
    one = pm.get("one_at_a_time")
    if not one or not isinstance(s.get(one["list"]), list):
        return count(s)
    rest = {k: v for k, v in s.items() if k != one["list"]}
    items = [i for i in s[one["list"]] if isinstance(i, dict)]
    always = sum(count({k: v for k, v in i.items() if k not in one["keys"]}) for i in items)
    detail = max([count({k: v for k, v in i.items() if k in one["keys"]}) for i in items] or [0])
    return count(rest) + always + detail


def static_checks(deck):
    pats = load_patterns()
    lint = deck["lint"]
    out, ids, seq = [], set(), []
    slides = deck["slides"]
    if not slides:
        return [F("error", 0, "empty", "deck has no slides")]
    import schema
    sp = schema.spec()
    strict = sp.get("strict", True)
    common = sp["slide"]
    lvl = "error" if strict else "warn"
    is_snippet = "library/snippets" in str(deck.get("_base", "")).replace("\\", "/")
    meta_fields = {**sp["meta"], **(sp["snippet"] if is_snippet else {})}
    for level, code, msg in schema.check_fields(deck["meta"], meta_fields, "meta", strict):
        out.append(F(level, 0, code, msg))
    for level, code, msg in schema.check_fields(deck.get("_raw_lint") or {}, sp["lint"], "lint", strict):
        out.append(F(level, 0, code, msg))
    purposes = schema.purposes()
    drafts = []
    for i, s in enumerate(slides, 1):
        name = s.get("pattern")
        if name not in pats:
            out.append(F("error", i, "unknown-pattern", f"pattern '{name}' does not exist"))
            continue
        seq.append(name)
        params = pats[name].get("params", {})
        # fields every slide shares (design/slide.yaml), unless the layout defines the field itself
        for level, code, msg in schema.check_fields(s, {k: f for k, f in common.items() if k not in params}, f"{name}", None):
            out.append(F(level, i, code, msg))
        if s.get("status") == "draft":
            drafts.append(i)
        for k, spec in params.items():
            spec = spec or {}
            v = s.get(k)
            if spec.get("required") and (v is None or v == "" or v == []):
                out.append(F("error", i, "missing-param", f"{name}: '{k}' is required"))
                continue
            if v is None:
                continue
            if not schema.type_ok(v, spec.get("type", "str")):
                out.append(F("error", i, "bad-type", f"{name}: '{k}' should be {spec.get('type')}"))
                continue
            if "enum" in spec and v not in spec["enum"]:
                out.append(F("error", i, "bad-enum", f"{name}: '{k}' must be one of {spec['enum']}"))
            cap = max(spec.get("chunk") or 0, (purposes.get(s.get("purpose") or deck["meta"].get("purpose") or "") or {}).get("chunk", 0)) if spec.get("chunk") else 0
            if isinstance(v, list) and cap and len(v) > cap:
                out.append(F("warn", i, "chunk-cap", f"{name}: {len(v)} {k} on one slide; working memory holds about {cap} (Cowan). Group them, split the slide, or set a purpose that reads rather than presents"))
            if isinstance(v, list):
                if "min" in spec and len(v) < spec["min"]:
                    out.append(F("error", i, "too-few", f"{name}: '{k}' needs at least {spec['min']} entries"))
                if "max" in spec and len(v) > spec["max"]:
                    out.append(F("error", i, "too-many", f"{name}: '{k}' allows at most {spec['max']} entries (split the slide)"))
                for j, item in enumerate(v, 1):
                    if isinstance(item, dict):
                        for rk in spec.get("required_keys", []):
                            if item.get(rk) in (None, ""):
                                out.append(F("error", i, "missing-key", f"{name}: {k}[{j}] needs '{rk}'"))
                        allowed = set(spec.get("keys", []))
                        for extra in sorted(set(item) - allowed) if allowed else []:
                            out.append(F(lvl, i, "unknown-key", f"{name}: {k}[{j}] has unknown key '{extra}' (allowed: {', '.join(spec['keys'])})"))
            if isinstance(v, dict) and spec.get("keys"):
                for extra in sorted(set(v) - set(spec["keys"])):
                    out.append(F(lvl, i, "unknown-key", f"{name}: '{k}' has unknown key '{extra}' (allowed: {', '.join(spec['keys'])})"))
            if isinstance(v, dict) and spec.get("kind") and v.get("kind") not in spec["kind"]:
                out.append(F("error", i, "bad-kind", f"{name}: '{k}.kind' must be one of {spec['kind']}"))
        for k in s:
            if k not in params and k not in common:
                out.append(F(lvl, i, "unknown-param", f"{name}: '{k}' is not a field of this layout or a common slide field (design/slide.yaml)"))
        for bname, bx in (s.get("boxes") or {}).items():
            if not isinstance(bx, dict) or not {"x", "y", "w"} <= set(bx):
                out.append(F("error", i, "bad-box", f"boxes.{bname} needs x, y and w (h optional), in percent"))
            elif any(not isinstance(v, (int, float)) or v < -5 or v > 105 for v in bx.values()):
                out.append(F("error", i, "bad-box", f"boxes.{bname} values must be numbers in percent of the slide"))
        for k, e in enumerate(s.get("elements") or [], 1):
            if isinstance(e, dict) and e.get("type") == "placeholder" and not (e.get("text") or e.get("bullets") or e.get("src")):
                out.append(F("warn", i, "empty-placeholder", f"placeholder '{e.get('id') or f'el-{k}'}' is empty and will not show"))
        sid = s.get("id") or f"slide-{i}"
        if sid in ids:
            out.append(F("error", i, "duplicate-id", f"id '{sid}' is used twice"))
        ids.add(sid)
        # voice and density
        texts = list(walk_text(s))
        words = visible_words(s, pats[name])
        colons = 0
        for k, t in texts:
            if "TODO" in t:
                out.append(F("error", i, "placeholder", f"'{k}' still has a TODO"))
            if lint["no_dashes"] and DASH_RE.search(t):
                out.append(F("error", i, "voice-dash", f"'{k}' uses a dash as a pause: {t[:60]!r}"))
            colons += len(re.findall(r":(?!//)", plain(t)))
        if lint["no_dashes"] and s.get("notes") and DASH_RE.search(str(s["notes"])):
            out.append(F("warn", i, "voice-dash-notes", "speaker notes use a dash as a pause"))
        if colons > lint["max_colons"]:
            out.append(F("warn", i, "voice-colons", f"{colons} colons on screen (max {lint['max_colons']})"))
        # text budget: the slide's purpose, else the deck's purpose, else the profile (design/purposes.yaml)
        profile = s.get("profile") or deck["meta"].get("profile", "exec-brief")
        purpose = s.get("purpose") or deck["meta"].get("purpose")
        pur = purposes.get(purpose) if purpose else None
        if pur:
            budget, why = max(pur["max_words"], pats[name].get("max_words", 0)), f"purpose {purpose}"
        elif profile == "stage-keynote" and name not in ("terminal", "raw"):
            budget, why = 12, "stage-keynote"
        else:
            budget, why = pats[name].get("max_words", lint["max_words"]), "default"
        if words > budget:
            code = "stage-words" if why == "stage-keynote" else "dense"
            hint = "stage slides carry 12 or fewer (TEDx), the rest goes in notes; or set a purpose that justifies more" if code == "stage-words" else "split it, move text to notes, or set a purpose that justifies more"
            out.append(F("warn", i, code, f"{words} words on screen (budget {budget}, {why}); {hint}"))
        if profile not in PROFILES:
            out.append(F("error", i, "bad-profile", f"profile must be one of {', '.join(PROFILES)}"))
        tkey = TITLE_PARAM.get(name, "title")
        title = plain(s.get(tkey) or "")
        if profile == "exec-brief" and name not in NO_ACTION_TITLE and title:
            nw = len(title.split())
            if nw > 15:
                out.append(F("warn", i, "action-title-long", f"title has {nw} words; an action title states the takeaway in 15 or fewer"))
            elif nw < 4:
                out.append(F("warn", i, "label-title", f"'{title}' is a label; in exec-brief the title is the full-sentence takeaway"))
        if profile == "stage-keynote":
            if name == "agenda":
                out.append(F("warn", i, "agenda-on-stage", "stage talks keep their structure invisible; drop the agenda"))
        if profile == "exec-brief" and name in NEEDS_SOURCE and not s.get("source"):
            out.append(F("warn", i, "missing-source", "numeric exhibit without a source line; add source"))
        if lint["require_notes"] and not s.get("notes"):
            out.append(F("warn", i, "no-notes", "no speaker notes"))
    if drafts:
        out.append(F("warn", 0, "draft", f"{len(drafts)} slides still marked draft: {', '.join(map(str, drafts))}"))
    for k, v in (deck["meta"].get("design") or {}).items():
        if "TODO" in str(v):
            out.append(F("error", 0, "placeholder", f"meta.design.{k} still has a TODO"))
    # brand-neutral patterns (ADR 2)
    from lint_patterns import lint as lint_patterns
    for f, n, why, line in lint_patterns(set(seq)):
        out.append(F("error", 0, "pattern-brand-leak", f"{f}:{n} {why}: {line}"))
    # contrast of every look the deck can switch to (WCAG 2.2: text 4.5:1, marks 3:1)
    try:
        from contrast import check_css
        from _lib import contract_defaults_css, deck_styles, theme_css
        base = Path(deck.get("_base", "."))
        fams, _ = deck_styles(deck["meta"], base)
        looks = sorted({f[m] for f in fams for m in ("dark", "light") if f.get(m)} | {deck["meta"]["theme"]})
        for th in looks:
            css, _ = theme_css({**deck["meta"], "theme": th}, base)
            for r in check_css(contract_defaults_css() + css):
                if not r["ok"]:
                    out.append(F("error", 0, "contrast", f"style {th}: {r['fg']} on {r['bg']} is {r['ratio']}:1, needs {r['need']}:1 ({r['what']}); fix it in the theme or design system"))
    except SystemExit as ex:
        out.append(F("error", 0, "style", str(ex)))
    # design system
    try:
        from _lib import design_system
        from tokens import build_data, theme_tokens
        ds = design_system(deck["meta"], Path(deck.get("_base", ".")))
        if ds:
            tt = theme_tokens(ds, deck["meta"]["theme"])
            if tt is None:
                out.append(F("warn", 0, "theme-fallback", f"design system has no '{deck['meta']['theme']}' tokens; using the built-in theme"))
            else:
                _, _, errs, warns = build_data(*tt)
                out += [F("error", 0, "token-contract", e) for e in errs] + [F("warn", 0, "token-contract", w) for w in warns]
    except Exception as e:  # noqa: BLE001
        out.append(F("error", 0, "design-system", str(e)))
    last = slides[-1] if slides else {}
    end_text = plain(" ".join(str(last.get(k) or "") for k in ("title", "text", "question"))).lower()
    if WEAK_CLOSE.search(end_text):
        out.append(F("error", len(slides), "weak-close", "the deck ends on thanks or questions; end on the decision or the shift (peak-end rule)"))
    # pacing
    if seq and seq[0] != "cover":
        out.append(F("warn", 1, "pacing-open", "deck does not open with a cover"))
    if seq and seq[-1] != "closing":
        out.append(F("warn", len(slides), "pacing-close", "deck does not end with a closing slide"))
    for j in range(2, len(seq)):
        if seq[j] == seq[j - 1] == seq[j - 2]:
            out.append(F("warn", j + 1, "pacing-repeat", f"'{seq[j]}' three times in a row; vary the rhythm"))
    for name in ("cover", "closing"):
        if seq.count(name) > 1:
            out.append(F("warn", 0, "pacing-dupe", f"'{name}' appears {seq.count(name)} times"))
    return out


MEASURE_JS = r"""
(i) => {
  const s = deck.slides[i], fr = s.querySelector('.frame'), R = s.getBoundingClientRect();
  const hud = document.querySelector('.hud').getBoundingClientRect();
  const footEl = s.querySelector('.slide-foot'), foot = footEl && getComputedStyle(footEl).display !== 'none' ? footEl.getBoundingClientRect() : null;
  const out = [];
  const desc = e => {
    const t = (e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40);
    return e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/).join('.') : '') + (t ? ` "${t}"` : '');
  };
  const vis = e => { const cs = getComputedStyle(e), r = e.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && +cs.opacity > 0.05 && !(r.width <= 2 && r.height <= 2) && !e.closest('.sr'); };
  if (fr.scrollHeight > fr.clientHeight + 2) out.push({code: 'frame-overflow', px: fr.scrollHeight - fr.clientHeight, el: 'frame'});
  for (const bx of s.querySelectorAll('[data-box]')) {
    const cs = getComputedStyle(bx);
    if (cs.position === 'absolute' && cs.height !== 'auto' && bx.scrollHeight > bx.clientHeight + 4 && !bx.matches('.el-shape,.bignum .num')) out.push({code: 'box-overflow', px: bx.scrollHeight - bx.clientHeight, el: 'box ' + bx.dataset.box});
    const r = bx.getBoundingClientRect();
    if (r.width && (r.right > R.right + 1 || r.bottom > R.bottom + 1 || r.left < R.left - 1 || r.top < R.top - 1)) out.push({code: 'box-offslide', px: Math.round(Math.max(r.right - R.right, r.bottom - R.bottom, R.left - r.left, R.top - r.top)), el: 'box ' + bx.dataset.box});
  }
  const els = [...fr.querySelectorAll('*')].filter(e => !e.closest('.tw-ghost,svg,[hidden]') && vis(e));
  const texts = els.filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  for (const e of els) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const over = Math.max(r.right - R.right, R.left - r.left);
    if (over > 1) out.push({code: 'x-overflow', px: Math.round(over), el: desc(e)});
  }
  for (const e of texts) {
    const cs = getComputedStyle(e), fs = parseFloat(cs.fontSize);
    if (fs < 12.5) out.push({code: 'tiny-text', px: fs, el: desc(e)});
    if (e.scrollWidth > e.clientWidth + 2 && cs.overflowX !== 'visible' && cs.display !== 'inline') out.push({code: 'clipped-text', px: e.scrollWidth - e.clientWidth, el: desc(e)});
    const r = e.getBoundingClientRect();
    if (foot && r.bottom > foot.top + 1 && r.top < foot.bottom && r.left < foot.right && r.right > foot.left) out.push({code: 'over-footer', px: Math.round(r.bottom - foot.top), el: desc(e)});
    if (fr.scrollHeight <= fr.clientHeight + 2 && r.bottom > hud.top + 2 && r.right > hud.left + 2 && r.top < hud.bottom) out.push({code: 'under-hud', px: 0, el: desc(e)});
  }
  const boxes = texts.map(e => ({e, r: e.getBoundingClientRect()})).filter(b => b.r.width && b.r.height);
  for (let a = 0; a < boxes.length; a++) for (let b = a + 1; b < boxes.length; b++) {
    const A = boxes[a], B = boxes[b];
    if (A.e.contains(B.e) || B.e.contains(A.e)) continue;
    const w = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
    const h = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
    if (w > 2 && h > 2) {
      const ratio = (w * h) / Math.min(A.r.width * A.r.height, B.r.width * B.r.height);
      if (ratio > 0.12) out.push({code: 'overlap', px: Math.round(ratio * 100), el: desc(A.e) + ' × ' + desc(B.e)});
    }
  }
  return out;
}
"""
LEVELS = {"frame-overflow": {"phone": "warn"}, "under-hud": {"*": "warn"}, "tiny-text": {"*": "warn"},
          "box-overflow": {"phone": "warn"}, "box-offslide": {"phone": "warn"}}


def runtime_checks(html, n, viewports=("desktop", "laptop", "phone"), b=None):
    from _browser import browser
    if b is None:
        with browser() as b:
            return runtime_checks(html, n, viewports, b)
    from _browser import open_deck, show
    out = []
    if True:
        for vp in viewports:
            ctx, page, errors = open_deck(b, html, vp)
            count = page.evaluate("deck.count")
            if count != n:
                out.append(F("error", 0, "slide-count", f"engine sees {count} slides, deck.yaml has {n}", vp))
            for i in range(count):
                show(page, i, settle=120)
                for m in page.evaluate(MEASURE_JS, i):
                    lv = LEVELS.get(m["code"], {})
                    level = lv.get(vp, lv.get("*", "error"))
                    out.append(F(level, i + 1, m["code"], f"{m['el']} ({m['px']})", vp))
            for e in errors:
                out.append(F("error", 0, "script", e, vp))
            ctx.close()
    # collapse duplicates
    seen, uniq = set(), []
    for f in out:
        key = (f["level"], f["slide"], f["code"], f["msg"], f.get("viewport"))
        if key not in seen:
            seen.add(key)
            uniq.append(f)
    return uniq


def summarize(findings):
    errs = [f for f in findings if f["level"] == "error"]
    warns = [f for f in findings if f["level"] == "warn"]
    for f in sorted(findings, key=lambda f: (f["level"] != "error", f["slide"])):
        vp = f" [{f['viewport']}]" if f.get("viewport") else ""
        print(f"{f['level'].upper():5} slide {f['slide']:>2}{vp} {f['code']}: {f['msg']}")
    print(f"\n{len(errs)} errors · {len(warns)} warnings")
    return errs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", type=Path)
    ap.add_argument("--static-only", action="store_true")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--viewports", default="desktop,laptop,phone")
    a = ap.parse_args()
    deck = load_deck(a.deck)
    findings = static_checks(deck)
    if not a.static_only and not any(f["code"] == "unknown-pattern" for f in findings):
        out = default_out(a.deck)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(deck, a.deck.resolve().parent))
        findings += runtime_checks(str(out), len(deck["slides"]), a.viewports.split(","))
    errs = summarize(findings)
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(findings, indent=2, ensure_ascii=False))
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
