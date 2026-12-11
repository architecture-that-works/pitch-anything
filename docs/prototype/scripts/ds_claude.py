#!/usr/bin/env python3
"""Read a Claude Design System (the files of a claude.ai Design System artifact, or the same layout in a repo)
and present one of its themes as the DTCG tree the token contract expects.

The mapping lives in design/adapters/claude-design-system.yaml. Nothing is copied into pitch-anything:
the build reads the design system where it lives and records which version it used.

  ds_claude.py themes <ds>
  ds_claude.py dtcg   <ds> --theme deep-water        print the DTCG tree the contract reads
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ADAPTER = ROOT / "design" / "adapters" / "claude-design-system.yaml"
REF = re.compile(r"^\{([^}]+)\}$")
FN = re.compile(r"^(alpha|family)\(\s*([\w-]+)\s*(?:,\s*([\d.]+))?\s*\)$")


def tokens_path(ds: Path) -> Path | None:
    """A Claude design system has tokens.json with color.tokens (at the root or under project/)."""
    for p in (ds / "tokens.json", ds / "project" / "tokens.json") if ds.is_dir() else (ds,):
        if p.is_file() and p.name == "tokens.json":
            try:
                d = json.loads(p.read_text())
            except ValueError:
                continue
            if isinstance(d.get("color"), dict) and "tokens" in d["color"]:
                return p
    return None


def adapter() -> dict:
    return yaml.safe_load(ADAPTER.read_text())


def themes(ds: Path) -> list[str]:
    return sorted(adapter()["themes"]) if tokens_path(ds) else []


def version(ds: Path) -> str:
    p = tokens_path(ds)
    meta = p.parent / "design-system.json"
    note = ""
    if meta.exists():
        lc = json.loads(meta.read_text()).get("lastChange") or {}
        note = f"{lc.get('at', '')} {lc.get('note', '')}".strip()
    return f"{json.loads(p.read_text()).get('name', 'design system')} · tokens {hashlib.sha256(p.read_bytes()).hexdigest()[:10]}" + (f" · {note[:80]}" if note else "")


def _hex_rgba(hex_: str, a: float) -> str:
    h = hex_.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{a})"


def to_dtcg(ds: Path, theme: str) -> dict:
    ad = adapter()
    if theme not in ad["themes"]:
        raise KeyError(f"theme '{theme}' not in the adapter; one of {', '.join(sorted(ad['themes']))}")
    spec = ad["themes"][theme]
    tid = spec["id"]
    data = json.loads(tokens_path(ds).read_text())
    by = {t["name"]: t["value"] for t in data["color"]["tokens"]}

    def colour(name: str, seen=()) -> str:
        if name not in by:
            raise KeyError(f"design system has no colour token '{name}'")
        v = by[name]
        if isinstance(v, dict):
            v = v.get(tid) or next(iter(v.values()))
        m = REF.match(str(v))
        if m:
            if m.group(1) in seen:
                raise ValueError(f"alias loop at {name}")
            return colour(m.group(1), seen + (name,))
        return str(v)

    families = (data.get("type") or {}).get("families", {})
    radii = {t["name"]: t["value"] for t in (data.get("radius") or {}).get("tokens", [])}

    def value(expr):
        if isinstance(expr, dict):
            expr = expr.get(tid) or next(iter(expr.values()))
        expr = str(expr)
        m = FN.match(expr)
        if m and m.group(1) == "alpha":
            c = colour(m.group(2))
            return _hex_rgba(c, float(m.group(3))) if c.startswith("#") else c, "color"
        if m and m.group(1) == "family":
            return families[m.group(2)], "fontFamily"
        if expr in radii:
            return radii[expr], "dimension"
        return colour(expr), "color"

    rows = {**ad["map"], **(spec.get("override") or {})}
    tree: dict = {}
    for path, expr in rows.items():
        v, t = value(expr)
        node = tree
        *parents, leaf = path.split(".")
        for k in parents:
            node = node.setdefault(k, {})
        node[leaf] = {"$value": v, "$type": t}
    if ad.get("font_import"):
        tree.setdefault("font", {})["import"] = {"$value": ad["font_import"], "$type": "string"}
    tree["$extensions"] = {"com.pitch-anything": {"colorScheme": spec.get("scheme", "dark"), "source": version(ds)}}
    return tree


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["themes", "dtcg"])
    ap.add_argument("ds", type=Path)
    ap.add_argument("--theme", default="deep-water")
    a = ap.parse_args()
    if not tokens_path(a.ds):
        print(f"{a.ds} is not a Claude design system (no tokens.json with color.tokens)", file=sys.stderr)
        return 1
    if a.cmd == "themes":
        print("\n".join(themes(a.ds)))
    else:
        print(json.dumps(to_dtcg(a.ds, a.theme), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
