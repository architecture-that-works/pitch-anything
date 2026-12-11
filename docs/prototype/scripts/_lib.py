"""Shared helpers for the cinematic-deck scripts: paths, pattern registry, deck loading, rendering."""
from __future__ import annotations

import math
import json
import re
from pathlib import Path

import yaml
from jinja2 import ChainableUndefined, Environment, FileSystemLoader
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "dev"
META_RE = re.compile(r"\{#---\n(.*?)\n---#\}", re.S)
FONTS_RE = re.compile(r"fonts:\s*(https://fonts\.googleapis\.com/\S+)")

DEFAULT_META = {
    "title": "Untitled deck",
    "lang": "en",
    "theme": "atw-night",
    "profile": "exec-brief",   # exec-brief (answer first, action titles) or stage-keynote (billboard, invisible structure)
    "footer": "Yannic · Architecture that Works · Hands-on architecture you can run, not just admire on a slide.",
    "design": {"voice": "", "idea": "", "picture": ""},
}
DEFAULT_LINT = {
    "no_dashes": True,        # no em/en dashes or spaced hyphens as pauses
    "max_colons": 1,          # colons per slide in on-screen text
    "max_words": 70,          # on-screen words per slide (notes excluded)
    "require_notes": True,
}
# fields never linted for voice (code, urls, raw html)
NO_LINT_KEYS = {"code", "lines", "html", "url", "src", "cmd", "out", "pattern", "id", "bg"}


# ---------- markdown-lite ----------
def md(text) -> Markup:
    """Escape, then allow **strong**, *em*, `code` and line breaks."""
    if text is None or text == "":
        return Markup("")
    t = str(escape(str(text)))
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    t = t.replace("\n", "<br>")
    return Markup(t)


def paras(text) -> Markup:
    if not text:
        return Markup("")
    blocks = [b.strip() for b in str(text).split("\n\n") if b.strip()]
    return Markup("".join(f"<p>{md(b)}</p>" for b in blocks))


def plain(text) -> str:
    return re.sub(r"[*`]", "", str(text or "")).strip()


def polar(r, deg):
    a = math.radians(deg)
    return (round(r * math.cos(a), 2), round(r * math.sin(a), 2))


# ---------- C4 layout (geometry in a 100 × 62.5 space, i.e. a 16:10 diagram area) ----------
C4W, C4H = 100.0, 62.5
C4SIZE = {"person": (16, 12), "system": (21, 15), "external": (17, 13.5), "container": (18, 13), "store": (16, 13)}


def c4_layout(nodes: list, edges: list, view: str = "context") -> dict:
    """Place nodes (explicit x/y, a slot for context views, or a row/col grid for container views)
    and route straight edges clipped to box borders, with arrowheads and label anchors."""
    nodes = [dict(n) for n in nodes or []]
    for n in nodes:
        w, h = C4SIZE.get(n.get("kind", "container"), (19, 12))
        n.setdefault("w", w); n.setdefault("h", h + (4.5 if n.get("ring") else 0))   # room for the ring badge
        if "cx" in n and "cy" in n and not ("x" in n and "y" in n):   # a centre, e.g. from a LikeC4 layout
            n["x"] = max(0, min(C4W - n["w"], n["cx"] - n["w"] / 2))
            n["y"] = max(0, min(C4H - n["h"], n["cy"] - n["h"] / 2))
    if view == "context":
        slots = {"top": [], "left": [], "right": [], "bottom": [], "center": []}
        for n in nodes:
            if "x" in n and "y" in n:
                continue
            slot = n.get("at") or ("center" if n.get("focus") else "top" if n.get("kind") == "person" else "right")
            slots.setdefault(slot, []).append(n)
        for slot, ns in slots.items():
            k = len(ns)
            for i, n in enumerate(ns):
                f = (i + 1) / (k + 1)
                if slot == "center":
                    n["x"], n["y"] = (C4W - n["w"]) / 2, (C4H - n["h"]) / 2 + (i - (k - 1) / 2) * (n["h"] + 4)
                elif slot == "top":
                    n["x"], n["y"] = f * C4W - n["w"] / 2, 2
                elif slot == "bottom":
                    n["x"], n["y"] = f * C4W - n["w"] / 2, C4H - n["h"] - 2
                elif slot == "left":
                    n["x"], n["y"] = 0.5, f * C4H - n["h"] / 2
                else:
                    n["x"], n["y"] = C4W - n["w"] - 0.5, f * C4H - n["h"] / 2
    else:
        cols = max([n.get("col", 0) for n in nodes] + [0]) + 1
        rows = max([n.get("row", 0) for n in nodes] + [0]) + 1
        cw, rh = C4W / cols, C4H / rows
        for i, n in enumerate(nodes):
            if "x" in n and "y" in n:
                continue
            c, r = n.get("col", i % cols), n.get("row", i // cols)
            n["w"] = min(n["w"], cw - 12)  # keep a gap wide enough for an edge label
            n["h"] = max(n["h"], min(rh - 11, n["h"] * 1.35)) if cols >= 4 else n["h"]  # narrow boxes grow taller
            n["x"], n["y"] = c * cw + (cw - n["w"]) / 2, r * rh + (rh - n["h"]) / 2
    by = {n["id"]: n for n in nodes}
    out_edges = []
    for k, e in enumerate(edges or []):
        a, b = by.get(e.get("from")), by.get(e.get("to"))
        if not a or not b:
            continue
        ax, ay, bx, by_ = a["x"] + a["w"] / 2, a["y"] + a["h"] / 2, b["x"] + b["w"] / 2, b["y"] + b["h"] / 2
        dx, dy = bx - ax, by_ - ay
        def exit_t(n, sx, sy):
            hw, hh = n["w"] / 2 + 0.8, n["h"] / 2 + 0.8
            return min(hw / abs(sx) if sx else 1e9, hh / abs(sy) if sy else 1e9)
        t1, t2 = exit_t(a, dx, dy), exit_t(b, -dx, -dy)
        x1, y1, x2, y2 = ax + dx * t1, ay + dy * t1, bx - dx * t2, by_ - dy * t2
        L = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        s = 1.6
        head = f"{x2:.2f},{y2:.2f} {x2 - ux * s * 1.6 - uy * s * .7:.2f},{y2 - uy * s * 1.6 + ux * s * .7:.2f} {x2 - ux * s * 1.6 + uy * s * .7:.2f},{y2 - uy * s * 1.6 - ux * s * .7:.2f}"
        # a label never covers the boxes it joins: horizontal-ish edges get the gap as their width
        gap_w = abs(x2 - x1) / C4W * 100 * 0.9
        label_w = max(10.0, min(24.0, gap_w)) if abs(ux) > abs(uy) else 24.0
        out_edges.append({**e, "lw": round(label_w, 1), "x1": round(x1, 2), "y1": round(y1, 2), "x2": round(x2 - ux * s, 2), "y2": round(y2 - uy * s, 2), "head": head,
                          "mx": round((x1 + x2) / 2 / C4W * 100, 2), "my": round((y1 + y2) / 2 / C4H * 100, 2),
                          "sx": round((x1 + ux * 3) / C4W * 100, 2), "sy": round((y1 + uy * 3) / C4H * 100, 2), "k": k})
    out_edges.sort(key=lambda e: (e.get("step") is not None, e.get("step") or 0))
    pct = [{**n, "px": round(n["x"] / C4W * 100, 2), "py": round(n["y"] / C4H * 100, 2), "pw": round(n["w"] / C4W * 100, 2), "ph": round(n["h"] / C4H * 100, 2)} for n in nodes]
    return {"nodes": pct, "edges": out_edges, "W": C4W, "H": C4H}


def source_line(src) -> Markup:
    """A slide's source (design/slide.yaml): a string, or {text, url, date}, as one 'Source · …' line."""
    if not src:
        return Markup("")
    if isinstance(src, dict):
        text = md(str(src.get("text") or src.get("url") or ""))
        if src.get("url"):
            text = Markup('<a href="{}" target="_blank" rel="noopener">{}</a>').format(src["url"], text)
        if src.get("date"):
            text = Markup("{}, {}").format(text, src["date"])
    else:
        text = md(str(src))
    return Markup("Source · ") + text


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader([str(ROOT / "patterns"), str(ROOT / "engine")]),
        autoescape=True,
        undefined=ChainableUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(md=md, paras=paras, plain=plain, source=source_line)
    env.globals.update(polar=polar, c4_layout=c4_layout)
    return env


# ---------- registry ----------
def pattern_meta(path: Path) -> dict:
    m = META_RE.search(path.read_text())
    return yaml.safe_load(m.group(1)) if m else {}


def load_patterns() -> dict[str, dict]:
    out = {}
    for p in sorted((ROOT / "patterns").glob("*.html")):
        if p.name.startswith("_"):
            continue
        meta = pattern_meta(p)
        meta.setdefault("name", p.stem)
        meta.setdefault("places_source", "s.source" in p.read_text().split("---#}", 1)[-1])
        meta.setdefault("params", {})
        out[p.stem] = meta
    return out


# ---------- decks ----------
def load_deck(path: Path) -> dict:
    deck = yaml.safe_load(Path(path).read_text()) or {}
    meta = {**DEFAULT_META, **(deck.get("meta") or {})}
    meta["design"] = {**DEFAULT_META["design"], **(meta.get("design") or {})}
    deck["meta"] = meta
    deck["_raw_lint"] = dict(deck.get("lint") or {})
    deck["lint"] = {**DEFAULT_LINT, **(deck.get("lint") or {})}
    deck.setdefault("slides", [])
    from likec4 import expand as _likec4
    base = Path(path).resolve().parent
    deck["slides"] = [_likec4(s, base) if isinstance(s, dict) and s.get("model") else s for s in deck["slides"]]
    deck["_base"] = str(Path(path).resolve().parent)
    return deck


def slide_title(s: dict, pmeta: dict) -> str:
    for k in ("title", "text", "question", "label", "part"):
        if s.get(k):
            return plain(s[k])
    return pmeta.get("name", s.get("pattern", "slide"))


def design_system(meta: dict, base: Path):
    """The external design system a deck uses, if any: meta.design_system or $PITCH_DESIGN_SYSTEM."""
    import os
    from tokens import resolve
    ds = meta.get("design_system") or os.environ.get("PITCH_DESIGN_SYSTEM")
    return resolve(str(ds), base) if ds else None


def available_themes(meta: dict, base: Path) -> list[str]:
    from tokens import themes
    ds = design_system(meta, base)
    built_in = sorted(p.stem for p in (ROOT / "themes").glob("*.css") if not p.stem.startswith("_"))
    return sorted(set(themes(ds)) | set(built_in)) if ds else built_in


def theme_css(meta: dict, base: Path) -> tuple[str, str | None]:
    name = meta["theme"]
    ds = design_system(meta, base)
    if ds:
        from tokens import build_data, theme_tokens
        tt = theme_tokens(ds, name)
        if tt:
            css, fonts, errors, _ = build_data(*tt)
            if errors:
                raise SystemExit(f"design system {ds} theme '{name}' breaks the token contract:\n  " + "\n  ".join(errors))
            return css, fonts
    p = Path(name)
    if not p.suffix:
        p = ROOT / "themes" / f"{name}.css"
    elif not p.is_absolute():
        p = base / p
    css = p.read_text()
    m = FONTS_RE.search(css)
    return css, (m.group(1) if m else None)


# ---------- styles: the same slides in several looks, switched in the browser ----------
STYLES_FILE = ROOT / "design" / "styles.yaml"


def style_registry() -> dict:
    return yaml.safe_load(STYLES_FILE.read_text())


def theme_mode(css: str) -> str:
    m = re.search(r"color-scheme:\s*(light|dark)", css)
    return m.group(1) if m else "dark"


def deck_styles(meta: dict, base: Path) -> tuple[list[dict], dict]:
    """→ (families, start). A family is {name, label, dark, light}; either mode may be missing.
    meta.styles: a list of families, or false for one fixed look. Default: Architecture that Works
    (from the design system when it offers deep-water and chart-room) plus Neutral."""
    reg = style_registry()
    spec = meta.get("styles", "default")
    avail = set(available_themes(meta, base))

    def family(name, row):
        f = {"name": name, "label": row.get("label", name)}
        ds = row.get("design_system") or {}
        for m in ("dark", "light"):
            if ds.get(m) in avail:
                f[m] = ds[m]
            elif row.get(m):
                f[m] = row[m]
        return f
    if spec is False or spec == "off":
        fams = []
    else:
        names = reg["default"] if spec == "default" else spec
        fams = []
        for x in names:
            if isinstance(x, dict):                     # an inline family: {name, label, dark, light}
                fams.append(dict(x))
            elif x in reg["styles"]:
                fams.append(family(x, reg["styles"][x]))
            else:
                raise SystemExit(f"meta.styles: unknown style '{x}'. Known: {', '.join(reg['styles'])} (design/styles.yaml)")
    theme = meta["theme"]
    start = next(({"family": f["name"], "mode": m} for f in fams for m in ("dark", "light") if f.get(m) == theme), None)
    if start is None:                       # the deck's own theme is a look of its own
        css, _ = theme_css(meta, base)
        mode = theme_mode(css)
        fams.insert(0, {"name": theme, "label": theme.replace("-", " ").title(), mode: theme})
        start = {"family": theme, "mode": mode}
    return fams, start


def scope_css(css: str, theme: str) -> str:
    """Scope a theme's rules to :root[data-style="<theme>"] so several themes live in one page."""
    root = f':root[data-style="{theme}"]'
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        sels = [s.strip() for s in sel.split(",") if s.strip()]
        out.append(",".join(s.replace(":root", root) if ":root" in s else f"{root} {s}" for s in sels) + "{" + body.strip() + "}")
    return "\n".join(out) + "\n"


def styles_css(meta: dict, base: Path) -> tuple[str, list[str], dict]:
    """All looks of a deck as scoped CSS → (css, font urls, {families, start} for the switcher)."""
    fams, start = deck_styles(meta, base)
    css, fonts, seen = "", [], set()
    for f in fams:
        for mode in ("dark", "light"):
            th = f.get(mode)
            if not th or th in seen:
                continue
            seen.add(th)
            tcss, furl = theme_css({**meta, "theme": th}, base)
            css += f"/* style {f['name']} · {mode} · theme {th} */\n" + scope_css(tcss, th)
            if furl and furl not in fonts:
                fonts.append(furl)
    return css, fonts, {"families": fams, "start": start}


def contract_defaults_css() -> str:
    """Defaults for optional contract tokens, injected before the theme so every build has them."""
    c = yaml.safe_load((ROOT / "design" / "contract.yaml").read_text())
    decl = [f"{s['css']}:{s['default']}" for s in c["tokens"].values() if s.get("css") and "default" in s and not s.get("required")]
    return f"/* token contract v{c['version']} defaults (overridden by the theme) */\n:root{{{';'.join(decl)}}}\n"


def inline_asset(src, base: Path) -> str:
    """Images travel inside the deck: a path relative to deck.yaml becomes a data: URI (decks stay one file, offline)."""
    import base64
    import mimetypes
    s = str(src or "")
    if not s or s.startswith(("data:", "http://", "https://")):
        return s
    p = (base / s).resolve()
    if not p.exists():
        raise SystemExit(f"asset not found: {s} (relative to {base})")
    mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"


def render(deck: dict, base: Path) -> str:
    env = make_env()
    env.globals["asset"] = lambda src: inline_asset(src, base)
    pats = load_patterns()
    meta = deck["meta"]
    scss, fonts, styles = styles_css(meta, base)
    from schema import purposes as _purposes
    purposes = _purposes()
    slide_tpl = env.get_template("_slide.html")
    n = len(deck["slides"])
    parts = []
    for i, s in enumerate(deck["slides"], 1):
        name = s.get("pattern")
        if name not in pats:
            raise SystemExit(f"slide {i}: unknown pattern '{name}'. Known: {', '.join(pats)}")
        pm = pats[name]
        sid = s.get("id") or f"slide-{i}"
        purpose = s.get("purpose") or meta.get("purpose")
        inner = env.get_template(f"{name}.html").render(s=s, meta=meta, sid=sid, i=i, n=n)
        footer_on = s.get("footer", pm.get("footer", True))
        parts.append(slide_tpl.render(
            sid=sid, i=i, n=n, pattern=name, title=slide_title(s, pm),
            bg=s.get("bg") or pm.get("bg", "grid"), inner=Markup(inner),
            footer=meta.get("footer") if footer_on else None, notes=s.get("notes"),
            boxes={k: v for k, v in (s.get("boxes") or {}).items() if isinstance(v, dict)},
            profile=s.get("profile") or meta.get("profile", "exec-brief"),
            purpose=purpose, dense=bool(pm.get("dense") or (purposes.get(purpose) or {}).get("dense")),
            source=None if pm.get("places_source") else s.get("source"),
        ))
    extra = ""
    if meta.get("css"):
        css = str(meta["css"])
        extra = (base / css).read_text() if css.endswith(".css") else css
    return env.get_template("_shell.html").render(
        meta=meta, version=VERSION, fonts=fonts, count=n, styles=styles,
        style_json=Markup(json.dumps(styles).replace("</", "<\\/")),
        theme_css=Markup(contract_defaults_css() + scss), engine_css=Markup((ROOT / "engine/deck.css").read_text()
                                                  + "".join(f"\n/* ---------- pattern css: {p.stem} ---------- */\n" + p.read_text()
                                                            for p in sorted((ROOT / "patterns").glob("*.css")))),
        engine_js=Markup((ROOT / "engine/deck.js").read_text()), extra_css=Markup(extra),
        slides=Markup("\n".join(parts)),
    )


def default_out(deck_path: Path) -> Path:
    return Path(deck_path).resolve().parent / "build" / "deck.html"


# ---------- writing decks back (Deck Studio, measure) ----------
class _Dumper(yaml.SafeDumper):
    pass


def _str(d, s):
    if "\n" in s:
        return d.represent_scalar("tag:yaml.org,2002:str", s.rstrip("\n") + "\n", style="|")
    return d.represent_scalar("tag:yaml.org,2002:str", s)


BOX_KEYS = {"x", "y", "w", "h"}


def _dict(d, m):
    flow = bool(m) and (set(m) <= BOX_KEYS or (len(m) <= 6 and all(not isinstance(v, (dict, list)) or (isinstance(v, dict) and set(v) <= BOX_KEYS) for v in m.values()) and len(str(m)) < 150))
    return d.represent_mapping("tag:yaml.org,2002:map", m, flow_style=flow)


def _list(d, l):
    flow = bool(l) and all(isinstance(v, str) and "\n" not in v for v in l) and len(str(l)) < 100
    return d.represent_sequence("tag:yaml.org,2002:seq", l, flow_style=flow)


_Dumper.add_representer(str, _str)
_Dumper.add_representer(dict, _dict)
_Dumper.add_representer(list, _list)


def dump_deck(raw: dict) -> str:
    """Stable, readable YAML: block style, literal notes, boxes and short records in flow style."""
    out = []
    for key in ("meta", "lint", "slides"):
        if key in raw:
            out.append(yaml.dump({key: raw[key]}, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=110))
    for key in raw:
        if key not in ("meta", "lint", "slides"):
            out.append(yaml.dump({key: raw[key]}, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=110))
    text = "\n".join(out)
    return text.replace("\n- pattern:", "\n\n- pattern:")


def save_deck(path: Path, raw: dict):
    path = Path(path)
    lead = []
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith("#"):
                lead.append(line)
            else:
                break
    tmp = path.with_suffix(".tmp")
    tmp.write_text(("\n".join(lead) + "\n" if lead else "") + dump_deck(raw))
    tmp.replace(path)


def load_raw(path: Path) -> dict:
    return yaml.safe_load(Path(path).read_text()) or {}


def round_box(b: dict) -> dict:
    return {k: round(float(b[k]), 1) for k in ("x", "y", "w", "h") if k in b and b[k] is not None}


MEASURE_BOXES_JS = r"""
(i) => {
  const s = deck.slides[i], out = {};
  for (const el of s.querySelectorAll('[data-box]')) {
    const par = (el.offsetParent || s).getBoundingClientRect(), r = el.getBoundingClientRect();
    const canvas = !!el.closest('[data-canvas]');
    out[el.dataset.box] = {canvas, x: (r.left - par.left) / par.width * 100, y: (r.top - par.top) / par.height * 100,
      w: r.width / par.width * 100, h: r.height / par.height * 100,
      overflow: Math.max(0, el.scrollHeight - el.clientHeight, el.scrollWidth - el.clientWidth)};
  }
  return out;
}
"""
