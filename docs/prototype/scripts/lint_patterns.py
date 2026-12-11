#!/usr/bin/env python3
"""Keep patterns brand-neutral: a pattern may only use theme tokens, never its own colours or fonts.

Fails on raw hex, rgb(), hsl() or named font families in patterns/*.css and in style="" attributes
of patterns/*.html. Swapping the design system must re-skin every slide (ADR 2).

usage: lint_patterns.py [pattern ...]
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = [
    (re.compile(r"#[0-9a-fA-F]{3,8}\b"), "raw hex colour"),
    (re.compile(r"\b(?:rgb|rgba|hsl|hsla|oklch|lab)\("), "raw colour function"),
    (re.compile(r"font-family\s*:\s*(?!var\()"), "font-family not from a token"),
    (re.compile(r"\bfont\s*:[^;{}]*['\"][A-Z][^'\"]+['\"]"), "named font in font shorthand"),
]


def lint(names=None):
    found = []
    for css in sorted((ROOT / "patterns").glob("*.css")):
        if names and css.stem not in names:
            continue
        for n, line in enumerate(css.read_text().splitlines(), 1):
            if line.strip().startswith("/*"):
                continue
            for rx, why in RULES:
                if rx.search(line):
                    found.append((css.name, n, why, line.strip()[:90]))
    for html in sorted((ROOT / "patterns").glob("*.html")):
        if names and html.stem not in names:
            continue
        body = re.sub(r"\{#---.*?---#\}", "", html.read_text(), flags=re.S)
        for m in re.finditer(r'style="([^"]*)"', body):
            for rx, why in RULES:
                if rx.search(m.group(1)):
                    found.append((html.name, body[:m.start()].count("\n") + 1, why, m.group(1)[:90]))
    return found


def main():
    found = lint(set(sys.argv[1:]) or None)
    for f, n, why, line in found:
        print(f"ERROR {f}:{n} {why}: {line}")
    print(f"{len(found)} brand leaks in patterns")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
