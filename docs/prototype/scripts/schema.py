#!/usr/bin/env python3
"""The deck YAML structure, defined once and enforced everywhere.

Sources of truth
  design/slide.yaml      fields every deck, every slide and every snippet may carry
  design/purposes.yaml   purposes and the text budget each one justifies
  patterns/<name>.html   each layout's own fields (its contract header)

  schema.py fields                 print the common fields as a table
  schema.py json [-o FILE]         JSON Schema for editors (yaml-language-server)
  schema.py check                  fail if schema/deck.schema.json is out of date (CI)
"""
from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SLIDE = ROOT / "design" / "slide.yaml"
PURPOSES = ROOT / "design" / "purposes.yaml"
OUT = ROOT / "schema" / "deck.schema.json"
TYPES = {"str": str, "int": int, "bool": bool, "list": list, "map": dict, "number": (int, float), "float": float}
JS = {"str": "string", "int": "integer", "bool": "boolean", "list": "array", "map": "object", "number": "number", "float": "number"}


@lru_cache(None)
def spec() -> dict:
    return yaml.safe_load(SLIDE.read_text())


@lru_cache(None)
def purposes() -> dict:
    return yaml.safe_load(PURPOSES.read_text())["purposes"]


def enum_of(f: dict):
    if "enum" in f:
        return f["enum"]
    if f.get("enum_from") == "design/purposes.yaml":
        return sorted(purposes())
    return None


def type_ok(v, t) -> bool:
    ts = t if isinstance(t, list) else [t or "str"]
    for x in ts:
        if x == "str" and isinstance(v, (str, int, float)) and not isinstance(v, bool):
            return True
        if x in ("int", "number", "float") and isinstance(v, bool):
            continue
        if isinstance(v, TYPES.get(x, str)):
            return True
    return False


def check_fields(obj: dict, fields: dict, where: str, strict: bool = True, allow=()) -> list[tuple[str, str, str]]:
    """→ [(level, code, message)] for one mapping against a field table."""
    out = []
    for k, f in fields.items():
        v = obj.get(k)
        if f.get("required") and v in (None, "", []):
            out.append(("error", "missing-field", f"{where}: '{k}' is required"))
            continue
        if v is None:
            continue
        if not type_ok(v, f.get("type")):
            out.append(("error", "bad-type", f"{where}: '{k}' should be {f.get('type')}"))
            continue
        en = enum_of(f)
        if en and v not in en:
            out.append(("error", "bad-enum", f"{where}: '{k}' must be one of {', '.join(map(str, en))}"))
        if isinstance(v, dict) and f.get("keys"):
            for extra in sorted(set(v) - set(f["keys"])):
                out.append(("error" if strict else "warn", "unknown-key", f"{where}: '{k}' has unknown key '{extra}' (allowed: {', '.join(f['keys'])})"))
    if strict is not None:
        for k in sorted(set(obj) - set(fields) - set(allow)):
            out.append(("error" if strict else "warn", "unknown-field", f"{where}: '{k}' is not a known field"))
    return out


# ---------- JSON Schema ----------
def _prop(f: dict) -> dict:
    t = f.get("type", "str")
    ts = t if isinstance(t, list) else [t]
    p: dict = {"type": [JS.get(x, "string") for x in ts] if len(ts) > 1 else JS.get(ts[0], "string")}
    if p["type"] == "string" or "string" in p["type"]:
        p["type"] = sorted(set((p["type"] if isinstance(p["type"], list) else [p["type"]]) + ["number"])) if t == "str" else p["type"]
    en = enum_of(f)
    if en:
        p = {"enum": en}
    if f.get("keys") and "map" in ts:
        p["properties"] = {k: {} for k in f["keys"]}
        if len(ts) == 1:
            p["additionalProperties"] = False
    if "min" in f:
        p["minItems"] = f["min"]
    if "max" in f:
        p["maxItems"] = f["max"]
    if f.get("keys") and ts == ["list"]:
        p["items"] = {"anyOf": [{"type": "object", "properties": {k: {} for k in f["keys"]}, "additionalProperties": False,
                                 "required": f.get("required_keys", [])}, {"type": "string"}]}
    if f.get("use"):
        p["description"] = str(f["use"])
    return p


def json_schema() -> dict:
    sys.path.insert(0, str(ROOT / "scripts"))
    from _lib import load_patterns
    s = spec()
    common = s["slide"]
    per = []
    for name, pm in sorted(load_patterns().items()):
        params = pm.get("params") or {}
        props = {k: _prop(f) for k, f in common.items()}
        props.update({k: _prop(f or {}) for k, f in params.items()})
        props["pattern"] = {"const": name, "description": str(pm.get("summary", ""))[:300]}
        req = ["pattern"] + [k for k, f in params.items() if (f or {}).get("required")]
        per.append({"if": {"properties": {"pattern": {"const": name}}, "required": ["pattern"]},
                    "then": {"properties": props, "required": req, "additionalProperties": not s.get("strict", True)}})
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://github.com/architecture-that-works/pitch-anything/schema/deck.schema.json",
        "title": "pitch-anything deck",
        "description": f"Generated by scripts/schema.py from design/slide.yaml v{s['version']}, design/purposes.yaml and the pattern contracts. Do not edit.",
        "type": "object",
        "properties": {
            "meta": {"type": "object", "properties": {**{k: _prop(f) for k, f in s["meta"].items()}, **{k: _prop(f) for k, f in s["snippet"].items()}}},
            "lint": {"type": "object", "properties": {k: _prop(f) for k, f in s["lint"].items()}, "additionalProperties": False},
            "slides": {"type": "array", "items": {"type": "object", "properties": {"pattern": {"enum": sorted(load_patterns())}},
                                                  "required": ["pattern"], "allOf": per}},
        },
        "required": ["slides"],
    }


def fields_table() -> str:
    s = spec()
    rows = ["| Field | Type | Values | What it is for |", "|---|---|---|---|"]
    for k, f in s["slide"].items():
        en = enum_of(f)
        t = f.get("type", "str")
        rows.append(f"| `{k}` | {'/'.join(t) if isinstance(t, list) else t}{' · required' if f.get('required') else ''} | {', '.join(map(str, en)) if en else ''} | {f.get('use', '')} |")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["fields", "json", "check"])
    ap.add_argument("-o", "--out", type=Path, default=OUT)
    a = ap.parse_args()
    if a.cmd == "fields":
        print(fields_table())
        return 0
    text = json.dumps(json_schema(), indent=1, ensure_ascii=False) + "\n"
    if a.cmd == "json":
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text)
        print(f"wrote {a.out.relative_to(ROOT) if a.out.is_relative_to(ROOT) else a.out}")
        return 0
    if not OUT.exists() or OUT.read_text() != text:
        print("schema/deck.schema.json is out of date: run python scripts/schema.py json")
        return 1
    print("schema up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
