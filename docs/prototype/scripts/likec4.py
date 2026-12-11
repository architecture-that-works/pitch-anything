#!/usr/bin/env python3
"""LikeC4 → c4 slides. The architecture model is the single source of truth; slides are views of it.

A c4 slide names a LikeC4 view instead of listing boxes:

  - pattern: c4
    title: One gateway sits between every team and every model provider
    model:
      likec4: ../architecture          # a LikeC4 workspace (needs the likec4 CLI) or a `likec4 export json` dump
      view: slide_exec_context         # a view made for slides: 4 to 8 boxes (include / exclude predicates)
      focus: gateway                   # optional: the element the slide is about
      kinds: {aiGateway: system}       # optional: your custom element kinds → person, system, container, store, external
      link: https://arch.example/view/slide_exec_context   # optional: deep link to the live docs, shown as the source

At build time the view's elements, nesting and relationships become the slide's nodes, boundary and edges,
drawn with the deck's own tokens, so the deck stays one offline file. LikeC4 layout positions are kept when
the export has them. Never point a slide at an engineering view: the chunk cap (8 boxes) fails the check.

  likec4.py views <workspace|dump.json>          list the views
  likec4.py slide <workspace|dump.json> <view>   print the c4 slide YAML for a view
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

CACHE = Path(os.environ.get("PITCH_CACHE", Path.home() / ".cache" / "pitch-anything")) / "likec4"
KINDS = {
    "person": "person", "actor": "person", "user": "person", "customer": "person", "team": "person",
    "system": "system", "softwaresystem": "system", "product": "system",
    "container": "container", "app": "container", "webapp": "container", "service": "container", "api": "container",
    "component": "container", "function": "container", "agent": "container", "gateway": "container",
    "database": "store", "db": "store", "store": "store", "queue": "store", "storage": "store", "bucket": "store",
    "index": "store", "topic": "store",
    "external": "external", "externalsystem": "external",
}


def _txt(v) -> str:
    if isinstance(v, dict):
        v = v.get("txt") or v.get("md") or v.get("text") or ""
    return re.sub(r"\s+", " ", str(v or "")).strip()


RINGS = ("adopt", "trial", "assess", "hold")


def _sid(fqn: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", fqn)


def load(src: str | Path, base: Path | None = None) -> dict:
    """A dump file, or a workspace exported once per change with the likec4 CLI (cached by content hash)."""
    p = Path(src)
    if not p.is_absolute() and base:
        p = (base / p).resolve()
    if p.suffix == ".json":
        return json.loads(p.read_text())
    files = sorted(p.rglob("*.c4")) + sorted(p.rglob("*.likec4")) if p.is_dir() else [p]
    h = hashlib.sha1(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]
    out = CACHE / f"{h}.json"
    if not out.exists():
        cli = shutil.which("likec4")
        cmd = [cli] if cli else ([shutil.which("npx"), "--no-install", "likec4"] if shutil.which("npx") else None)
        if not cmd:
            raise SystemExit(f"{p}: exporting a LikeC4 workspace needs the likec4 CLI (npm i -D likec4), "
                             f"or point model.likec4 at the output of `likec4 export json`")
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(cmd + ["export", "json", "-o", str(out), str(p if p.is_dir() else p.parent)], capture_output=True, text=True)
        if r.returncode or not out.exists():
            raise SystemExit(f"likec4 export json failed for {p}:\n{r.stderr.strip()[-800:]}")
    return json.loads(out.read_text())


def views(dump: dict) -> dict:
    v = dump.get("views") or {}
    return {x["id"]: x for x in v} if isinstance(v, list) else v


def to_slide(dump: dict, view_id: str, kinds: dict | None = None, focus: str | None = None) -> dict:
    vs = views(dump)
    if view_id not in vs:
        raise SystemExit(f"LikeC4 view '{view_id}' not found; views: {', '.join(sorted(vs)) or 'none'}")
    view = vs[view_id]
    elements = dump.get("elements") or {}
    kinds = {k.lower(): v for k, v in {**KINDS, **(kinds or {})}.items()}
    raw = view.get("nodes") or []
    if isinstance(raw, dict):
        raw = list(raw.values())
    by = {n["id"]: n for n in raw}
    groups = {n["id"] for n in raw if n.get("children")} | {n["parent"] for n in raw if n.get("parent") in by}
    leaves = [n for n in raw if n["id"] not in groups]

    def info(n, key):
        el = elements.get(n["id"]) or {}
        return n.get(key) if n.get(key) not in (None, "") else el.get(key)

    def ring(n):
        tags = {str(t).lstrip("#").lower() for t in (info(n, "tags") or [])}
        meta = info(n, "metadata") or {}
        r = str(meta.get("radarRing") or meta.get("ring") or "").lower()
        return r if r in RINGS else next((x for x in RINGS if x in tags), None)

    def kind(n):
        tags = {str(t).lstrip("#").lower() for t in (info(n, "tags") or [])}
        if "external" in tags:
            return "external"
        k = str(info(n, "kind") or "container")
        return kinds.get(k.lower(), "container")

    of = view.get("viewOf")
    boundary_id = of if of in groups else (sorted(groups, key=lambda g: -sum(1 for n in leaves if n.get("parent") == g))[0] if groups else None)
    inside = [n for n in leaves if boundary_id and n.get("parent") == boundary_id]
    container_view = bool(inside)
    nodes = []
    pos = [n for n in leaves if isinstance(n.get("position"), (list, tuple)) or ("x" in n and "y" in n)]
    if pos and len(pos) == len(leaves):                     # keep LikeC4's layout, scaled into the slide
        def xy(n):
            x, y = (n["position"][:2] if isinstance(n.get("position"), (list, tuple)) else (n["x"], n["y"]))
            return x + n.get("width", 0) / 2, y + n.get("height", 0) / 2
        cs = {n["id"]: xy(n) for n in leaves}
        xs, ys = [c[0] for c in cs.values()], [c[1] for c in cs.values()]
        sx = 76 / ((max(xs) - min(xs)) or 1)
        sy = 38 / ((max(ys) - min(ys)) or 1)     # leave room above and below for tall boxes
        place = {i: {"cx": 12 + (cx - min(xs)) * sx, "cy": 12.5 + (cy - min(ys)) * sy} for i, (cx, cy) in cs.items()}
    else:
        place = {}
    persons, others = 0, 0
    slots = ["left", "right", "bottom", "top"]
    col = {}
    for n in leaves:
        k = kind(n)
        node = {"id": _sid(n["id"]), "name": _txt(info(n, "title")) or n["id"].split(".")[-1], "kind": k}
        if container_view and k == "system":
            node["kind"] = "container"
        if ring(n):
            node["ring"] = ring(n)
        if _txt(info(n, "technology")):
            node["tech"] = _txt(info(n, "technology"))
        if _txt(info(n, "description")):
            node["desc"] = _txt(info(n, "description"))[:60]
        if focus and n["id"] in (focus, f"{boundary_id}.{focus}") or (not focus and n["id"] == of):
            node["focus"] = True
        if n["id"] in place:
            node["cx"], node["cy"] = place[n["id"]]["cx"], place[n["id"]]["cy"]
        elif container_view:                 # inside: containers on top, stores below; outside: a column on the right
            r = 1 if k == "store" else 0
            if n not in inside:
                r, node["col"] = (0 if k == "person" else 1), max(1, sum(1 for x in inside if kind(x) != "store"))
            else:
                node["col"] = col.get(r, 0)
                col[r] = col.get(r, 0) + 1
            node["row"] = r
        else:
            if node.get("focus") or k == "system" and not any(x.get("focus") for x in nodes) and not focus:
                node["at"] = "center"
                node["focus"] = True
            elif k == "person":
                node["at"] = "top"
                persons += 1
            else:
                node["at"] = slots[others % len(slots)]
                others += 1
        nodes.append(node)
    if not any(x.get("focus") for x in nodes):     # the slide is about the one system that is not external
        own = [x for x in nodes if x["kind"] == "system"]
        if len(own) == 1:
            own[0]["focus"] = True
            if "at" in own[0]:
                own[0]["at"] = "center"
    leaf_ids = {n["id"] for n in leaves}
    edges = []
    raw_e = view.get("edges") or []
    dynamic = view.get("dynamic") or view.get("_type") == "dynamic" or view.get("__") == "dynamic"
    for e in (raw_e.values() if isinstance(raw_e, dict) else raw_e):
        s, t = e.get("source"), e.get("target")
        if s in leaf_ids and t in leaf_ids and s != t:
            lab = _txt(e.get("label")) or _txt(e.get("technology")) or "uses"
            edge = {"from": _sid(s), "to": _sid(t), "label": re.sub(r"^\d+[a-z]?\.\s*", "", lab)}
            tags = {str(x).lstrip("#").lower() for x in (e.get("tags") or [])}
            line = str(e.get("line") or (e.get("style") or {}).get("line") or "").lower()
            if "hold" in tags or line == "dotted":
                edge["line"] = "dotted"
            elif line == "dashed":
                edge["line"] = "dashed"
            if dynamic:                            # a dynamic view is a sequence: each arrow is one click
                edge["step"] = len(edges) + 1
            edges.append(edge)
    out = {"view": "container" if container_view else "context", "nodes": nodes, "edges": edges}
    if container_view:
        b = by.get(boundary_id) or {}
        out["boundary"] = {"id": _sid(boundary_id), "name": _txt(info(b, "title")) or boundary_id, "nodes": [_sid(n["id"]) for n in inside]}
    return out


def to_bricks(dump: dict, m: dict) -> list[dict]:
    """Building blocks for a bricks slide: elements with a brick id (metadata.brickId by default), filtered by
    ids, tag or rings. Ring from metadata.radarRing or an adopt/trial/assess/hold tag."""
    key = m.get("brick_key", "brickId")
    want_ids, tag = m.get("ids"), (m.get("tag") or "").lstrip("#").lower()
    rings = {str(r).lower() for r in (m.get("rings") or [])}
    out = []
    for fqn, el in (dump.get("elements") or {}).items():
        meta = el.get("metadata") or {}
        tags = {str(x).lstrip("#").lower() for x in el.get("tags") or []}
        ring = str(meta.get("radarRing") or "").lower() or next((r for r in RINGS if r in tags), "")
        if want_ids and fqn not in want_ids and meta.get(key) not in want_ids:
            continue
        if not want_ids and not meta.get(key) and not tag:
            continue
        if tag and tag not in tags:
            continue
        if rings and ring not in rings:
            continue
        uc = meta.get("useCases")
        lim = meta.get("allowedDataTiers")
        b = {"id": meta.get(key) or _sid(fqn), "name": _txt(el.get("title")) or fqn, "ring": ring or None,
             "tech": _txt(el.get("technology")) or None,
             "use": " · ".join(map(str, uc)) if isinstance(uc, list) and uc else (str(uc) if uc else None),
             "limit": f"up to {lim[-1]}" if isinstance(lim, list) and lim else (str(lim) if lim else None),
             "link": ((el.get("links") or [{}])[0] or {}).get("url") if el.get("links") else None}
        out.append({k: v for k, v in b.items() if v})
    order = {r: i for i, r in enumerate(RINGS)}
    if want_ids:
        pos = {x: i for i, x in enumerate(want_ids)}
        return sorted(out, key=lambda b: pos.get(b["id"], 99))
    return sorted(out, key=lambda b: (order.get(b.get("ring"), 9), b["name"]))


def expand(slide: dict, base: Path) -> dict:
    """A slide with model: gets its content from LikeC4 (explicit fields win).
    c4: nodes, edges and boundary from a view. bricks: building blocks from the model's elements."""
    m = slide.get("model")
    if isinstance(m, dict) and m.get("likec4") and slide.get("pattern") == "bricks":
        slide.setdefault("bricks", to_bricks(load(m["likec4"], base), m))
        if not slide.get("source"):
            slide["source"] = {"text": "LikeC4 model", **({"url": m["link"]} if m.get("link") else {})}
        return slide
    if not isinstance(m, dict) or not m.get("likec4") or not m.get("view"):
        return slide
    got = to_slide(load(m["likec4"], base), m["view"], m.get("kinds"), m.get("focus"))
    for k, v in got.items():
        slide.setdefault(k, v)
    if not slide.get("source"):
        slide["source"] = {"text": f"LikeC4 view {m['view']}", **({"url": m["link"]} if m.get("link") else {})}
    return slide


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("views", "slide"):
        raise SystemExit(__doc__)
    dump = load(sys.argv[2], Path.cwd())
    if sys.argv[1] == "views":
        for vid, v in sorted(views(dump).items()):
            n = len(v.get("nodes") or [])
            print(f"{vid:<28} {n:>3} nodes{'  ← too many for a slide' if n > 8 else ''}  {_txt(v.get('title'))}")
        return 0
    print(yaml.safe_dump({"pattern": "c4", **to_slide(dump, sys.argv[3])}, sort_keys=False, allow_unicode=True, width=120))
    return 0


if __name__ == "__main__":
    sys.exit(main())
