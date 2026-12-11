#!/usr/bin/env python3
"""WCAG 2.2 contrast check for a deck theme's tokens (research §4.3).

Text pairs need 4.5:1, chart marks and large graphics 3:1 (WCAG 1.4.3, 1.4.11). Semi-transparent
colours are composited over the surface they sit on. Works on built-in themes and on themes built
from an external design system.

  contrast.py atw-night            a built-in theme
  contrast.py deck.yaml            the theme a deck uses (design system included)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# (foreground, background, minimum, what) · backgrounds are opaque surfaces
PAIRS = [
    ("--ink", "--bg", 4.5, "body and titles"),
    ("--muted", "--bg", 4.5, "secondary text"),
    ("--faint", "--bg", 4.5, "captions, sources, footers"),
    ("--accent-text", "--bg", 4.5, "accent text"),
    ("--ink", "--bg-raise", 4.5, "text on cards"),
    ("--muted", "--bg-raise", 4.5, "secondary text on cards"),
    ("--accent-ink", "--accent", 4.5, "text on a filled accent"),
    ("--accent", "--bg", 3.0, "accent marks and rules"),
    ("--chart-1", "--bg", 3.0, "focal chart series"),
    ("--chart-context-1", "--bg", 3.0, "context chart series"),
    ("--status-pos", "--bg-raise", 3.0, "status shape, positive"),
    ("--status-warn", "--bg-raise", 3.0, "status shape, warning"),
    ("--status-danger", "--bg-raise", 3.0, "status shape, danger"),
]
VAR = re.compile(r"(--[\w-]+)\s*:\s*([^;}]+)")


def parse_vars(css: str) -> dict:
    out = {}
    for block in re.findall(r":root\s*\{([^}]*)\}", css):
        for k, v in VAR.findall(block):
            out[k] = v.strip()
    return out


def resolve(vars_: dict, name: str, depth=0):
    v = vars_.get(name)
    if v is None or depth > 8:
        return None
    m = re.fullmatch(r"var\((--[\w-]+)(?:\s*,\s*(.+))?\)", v)
    if m:
        r = resolve(vars_, m.group(1), depth + 1)
        return r if r is not None else (m.group(2).strip() if m.group(2) else None)
    return v


def rgba(v: str):
    v = v.strip()
    if v.startswith("#"):
        h = v[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
    m = re.match(r"rgba?\(([^)]+)\)", v)
    if m:
        p = [x.strip() for x in m.group(1).replace("/", ",").split(",")]
        return (float(p[0]), float(p[1]), float(p[2]), float(p[3]) if len(p) > 3 else 1.0)
    return None


def over(fg, bg):
    a = fg[3]
    return tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3)) + (1.0,)


def lum(c):
    def ch(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check_css(css: str) -> list[dict]:
    vars_ = parse_vars(css)
    out = []
    for fg, bg, need, what in PAIRS:
        f, b = resolve(vars_, fg), resolve(vars_, bg)
        if not f or not b:
            continue
        cf, cb = rgba(f), rgba(b)
        if not cf or not cb:
            continue
        if cb[3] < 1:  # translucent surface: composite over the page background
            base = rgba(resolve(vars_, "--bg-deep") or "#000000") or (0, 0, 0, 1)
            cb = over(cb, base)
        r = ratio(over(cf, cb), cb)
        out.append({"fg": fg, "bg": bg, "ratio": round(r, 2), "need": need, "ok": r >= need, "what": what})
    return out


def theme_for(arg: str) -> tuple[str, str]:
    from _lib import ROOT, contract_defaults_css, load_deck, theme_css
    p = Path(arg)
    if p.suffix in (".yaml", ".yml"):
        deck = load_deck(p)
        css, _ = theme_css(deck["meta"], p.resolve().parent)
        return deck["meta"]["theme"], contract_defaults_css() + css
    return arg, contract_defaults_css() + (ROOT / "themes" / f"{arg}.css").read_text()


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    name, css = theme_for(sys.argv[1])
    res = check_css(css)
    for r in res:
        print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['ratio']:>5}:1 (need {r['need']}) {r['fg']} on {r['bg']} · {r['what']}")
    bad = [r for r in res if not r["ok"]]
    print(f"\n{name}: {len(res) - len(bad)} of {len(res)} pairs pass")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
