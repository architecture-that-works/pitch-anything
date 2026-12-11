#!/usr/bin/env python3
"""Design tokens → deck theme. The design system lives in its own repository; decks consume it, never copy it.

A design system provides one DTCG token file per theme (<design-system>/tokens/<theme>.tokens.json).
This script validates it against design/contract.yaml and turns it into the CSS custom properties
the engine reads.

  tokens.py validate <ds-or-tokens.json> [--theme atw-night]
  tokens.py css      <ds-or-tokens.json> [--theme atw-night] [-o theme.css]
  tokens.py themes   <ds>                       list themes a design system offers

Two formats are read: DTCG (one <ds>/tokens/<theme>.tokens.json per theme) and a Claude Design System
(tokens.json with per-theme values, mapped by design/adapters/claude-design-system.yaml).

<ds> may be a folder, or a git reference  git+<url>@<tag>  cloned once into a local cache.
Decks point at it with  meta.design_system: ../design-system  (or the env var PITCH_DESIGN_SYSTEM).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "design" / "contract.yaml"
CACHE = Path(os.environ.get("PITCH_CACHE", Path.home() / ".cache" / "pitch-anything"))
ALIAS = re.compile(r"^\{([^}]+)\}$")


def contract() -> dict:
    return yaml.safe_load(CONTRACT.read_text())


# ---------- locating a design system ----------
def resolve(ds: str, base: Path | None = None) -> Path:
    """Folder path, git+<url>@<ref> cloned once (shallow) into the cache, or claude:<artifact-slug> for a
    Claude Design System whose files an agent has pulled into the cache (the shell cannot reach claude.ai)."""
    if ds.startswith("claude:"):
        dest = CACHE / "design-systems" / f"claude-{ds[7:].strip()[:8]}"
        if not dest.exists():
            raise SystemExit(f"design system {ds} is not in {dest}. It lives in claude.ai: have the agent read its "
                             f"project/ files (tokens.json, design-system.json) into that folder, or point "
                             f"meta.design_system at a folder or git repo with the same files.")
        return dest
    if ds.startswith("git+"):
        url, _, ref = ds[4:].partition("@")
        ref = ref or "main"
        dest = CACHE / "design-systems" / hashlib.sha1(f"{url}@{ref}".encode()).hexdigest()[:12]
        if not (dest / ".git").exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth", "1", "--branch", ref, url, str(dest)], check=True)
        return dest
    p = Path(ds).expanduser()
    if not p.is_absolute() and base:
        p = (base / p).resolve()
    return p


def token_file(ds: Path, theme: str) -> Path:
    if ds.suffix == ".json":
        return ds
    return ds / "tokens" / f"{theme}.tokens.json"


def themes(ds: Path) -> list[str]:
    import ds_claude
    if ds_claude.tokens_path(ds):
        return ds_claude.themes(ds)
    return sorted(p.name.removesuffix(".tokens.json") for p in (ds / "tokens").glob("*.tokens.json"))


def theme_tokens(ds: Path, theme: str) -> tuple[dict, str] | None:
    """The DTCG tree for one theme of a design system, in either format, or None if it has no such theme.
    DTCG: <ds>/tokens/<theme>.tokens.json. Claude Design System: tokens.json read through the adapter."""
    import ds_claude
    if ds_claude.tokens_path(ds):
        if theme not in ds_claude.themes(ds):
            return None
        return ds_claude.to_dtcg(ds, theme), theme
    tf = token_file(ds, theme)
    if not tf.exists():
        return None
    return json.loads(tf.read_text()), tf.name.removesuffix(".tokens.json")


# ---------- reading DTCG ----------
def flatten(tree: dict, prefix="", inherited_type=None, out=None) -> dict:
    out = {} if out is None else out
    t = tree.get("$type", inherited_type)
    for k, v in tree.items():
        if k.startswith("$"):
            continue
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict) and "$value" in v:
            out[path] = {"value": v["$value"], "type": v.get("$type", t)}
        elif isinstance(v, dict):
            flatten(v, path, v.get("$type", t), out)
    return out


def deref(flat: dict, path: str, seen=()):
    tok = flat.get(path)
    if tok is None:
        return None, None
    v = tok["value"]
    if isinstance(v, str) and ALIAS.match(v):
        ref = ALIAS.match(v).group(1)
        if ref in seen:
            raise ValueError(f"alias loop at {path}")
        rv, rt = deref(flat, ref, seen + (path,))
        return rv, tok["type"] or rt
    return v, tok["type"]


def css_value(v, t) -> str:
    if t == "color":
        if isinstance(v, dict):                               # DTCG 2025 colour object
            a = v.get("alpha", 1)
            if v.get("hex") and a == 1:
                return v["hex"]
            if v.get("colorSpace", "srgb") == "srgb" and "components" in v:
                r, g, b = (round(float(c) * 255) for c in v["components"])
                return f"rgba({r},{g},{b},{a})" if a != 1 else f"#{r:02x}{g:02x}{b:02x}"
            raise ValueError(f"unsupported colour {v}")
        return str(v)
    if t == "dimension" or t == "duration":
        if isinstance(v, dict):
            return f"{v['value']}{v['unit']}"
        return str(v)
    if t == "fontFamily":
        names = v if isinstance(v, list) else [x.strip() for x in str(v).split(",")]
        generic = {"serif", "sans-serif", "monospace", "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace", "cursive"}
        return ",".join(n if n in generic or not re.search(r"\s", n) else f'"{n}"' for n in names)
    if t == "cubicBezier":
        return "cubic-bezier({})".format(",".join(str(x) for x in v)) if isinstance(v, list) else str(v)
    return str(v)


# ---------- contract ----------
def build(tokens_path: Path) -> tuple[str, str | None, list[str], list[str]]:
    """→ (css, fonts_url, errors, warnings)"""
    return build_data(json.loads(tokens_path.read_text()), tokens_path.name.removesuffix(".tokens.json"))


def build_data(data: dict, name: str) -> tuple[str, str | None, list[str], list[str]]:
    flat = flatten(data)
    c = contract()
    root_vars, scoped, errors, warnings, fonts = [], {}, [], [], None
    for path, spec in c["tokens"].items():
        try:
            v, t = deref(flat, path)
        except ValueError as e:
            errors.append(str(e))
            continue
        if v is None:
            if spec.get("required"):
                errors.append(f"missing required token {path} ({spec.get('use', '')})")
            elif "default" in spec and spec.get("css"):
                root_vars.append(f"  {spec['css']}:{spec['default']};")
            continue
        if path == "font.import":
            fonts = str(v)
            continue
        try:
            val = css_value(v, t or spec["type"])
        except Exception as e:  # noqa: BLE001
            errors.append(f"{path}: {e}")
            continue
        if spec.get("scope"):
            scoped.setdefault(spec["scope"], []).append(f"{spec['prop']}:{val}")
        elif spec.get("css"):
            root_vars.append(f"  {spec['css']}:{val};")
    ext = (data.get("$extensions") or {}).get("com.pitch-anything", {})
    scheme = ext.get("colorScheme", "dark")
    src = ext.get("source") or f"{name}.tokens.json"
    head = f"/* theme: {name} · generated from {src} by scripts/tokens.py (contract v{c['version']}). Do not edit; change the design system.\n"
    head += f"   fonts: {fonts} */\n" if fonts else "*/\n"
    css = head + ":root{\n  color-scheme:" + scheme + ";\n" + "\n".join(root_vars) + "\n}\n"
    for sel, decl in scoped.items():
        css += f"{sel}{{{';'.join(decl)}}}\n"
    extra = set(flat) - set(c["tokens"])
    used_by_alias = {ALIAS.match(str(t["value"])).group(1) for t in flat.values() if isinstance(t["value"], str) and ALIAS.match(t["value"])}
    unused = sorted(p for p in extra - used_by_alias if not p.startswith(("primitive.", "core.", "base.")))
    if unused:
        warnings.append(f"{len(unused)} semantic tokens not in the contract (ignored): {', '.join(unused[:6])}{' …' if len(unused) > 6 else ''}")
    return css, fonts, errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["validate", "css", "themes"])
    ap.add_argument("source")
    ap.add_argument("--theme", default="atw-night")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    ds = resolve(a.source, Path.cwd())
    if a.cmd == "themes":
        print("\n".join(themes(ds)))
        return 0
    tt = theme_tokens(ds, a.theme)
    if tt is None:
        print(f"ERROR design system has no theme '{a.theme}'; it offers {', '.join(themes(ds))}")
        return 1
    css, fonts, errors, warnings = build_data(*tt)
    if a.cmd == "validate" and not errors:
        from contrast import check_css
        from _lib import contract_defaults_css
        for r in check_css(contract_defaults_css() + css):
            if not r["ok"]:
                errors.append(f"contrast {r['fg']} on {r['bg']} is {r['ratio']}:1, needs {r['need']}:1 ({r['what']})")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    if a.cmd == "css" and not errors:
        if a.out:
            a.out.write_text(css)
            print(f"wrote {a.out}")
        else:
            print(css)
    if a.cmd == "validate":
        print(f"{len(errors)} errors · {len(warnings)} warnings · contract v{contract()['version']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
