#!/usr/bin/env python3
"""Personal slide library: pull proven slides into a deck, harvest good slides back, track coverage.

A snippet is one or more slides plus metadata, stored as library/snippets/<concept>/<variant>.yaml.
Concepts come from library/concepts.yaml.

  library.py list [--concept roadmap] [--audience executives]
  library.py search [words] [--audience finance] [--profile exec-brief] [--tier 1]
  library.py show <concept>/<variant>
  library.py add <concept>/<variant> --into deck.yaml [--after 3]      pull into a deck
  library.py harvest deck.yaml --slide 5 --as roadmap/now-next-later   save a slide as a snippet
             [--title "…"] [--audience executives,peers] [--minutes 1]
  library.py coverage                                                   concepts × patterns × snippets
"""
from __future__ import annotations

import argparse
import copy
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import ROOT, load_patterns, load_raw, plain, save_deck  # noqa: E402

LIB = ROOT / "library"
SNIP = LIB / "snippets"


def concepts() -> dict:
    return yaml.safe_load((LIB / "concepts.yaml").read_text())["concepts"]


def snippets() -> list[dict]:
    out = []
    for p in sorted(SNIP.glob("*/*.yaml")):
        d = yaml.safe_load(p.read_text()) or {}
        m = d.get("meta", {})
        m["id"] = f"{p.parent.name}/{p.stem}"
        m["path"] = p
        m["slides"] = d.get("slides", [])
        out.append(m)
    return out


def get(sid: str) -> dict:
    for s in snippets():
        if s["id"] == sid:
            return s
    raise SystemExit(f"no snippet '{sid}'. Try: library.py list")


def cmd_list(a):
    cs = concepts()
    for s in snippets():
        if a.concept and s.get("concept") != a.concept:
            continue
        if a.audience and a.audience not in (s.get("audience") or []):
            continue
        pats = ", ".join(x.get("pattern", "?") for x in s["slides"])
        print(f"{s['id']:<38} {cs.get(s.get('concept'), {}).get('name', '?'):<30} {pats:<22} {s.get('title', '')}")


def cmd_search(a):
    """Find proven slides by concept, audience, profile, tier or free text, best ranked concepts first."""
    cs = concepts()
    q = (a.text or "").lower()
    hits = []
    for s in snippets():
        c = cs.get(s.get("concept"), {})
        if a.concept and s.get("concept") != a.concept:
            continue
        if a.audience and a.audience not in (s.get("audience") or []):
            continue
        if a.profile and c.get("profiles") and a.profile not in c["profiles"]:
            continue
        if a.tier and c.get("tier") != a.tier:
            continue
        hay = " ".join(str(x) for x in (s["id"], s.get("title"), c.get("name"), c.get("job"), " ".join(x.get("pattern", "") for x in s["slides"]))).lower()
        if q and not all(w in hay for w in q.split()):
            continue
        hits.append((c.get("rank") or 99, s, c))
    for rank, s, c in sorted(hits, key=lambda h: (h[0], h[1]["id"])):
        print(f"{s['id']:<42} rank {str(rank if rank != 99 else '·'):<3} {', '.join(s.get('audience') or []):<26} {s.get('title', '')}")
    print(f"\n{len(hits)} snippets · pull one with: library.py add <id> --into <deck.yaml>")


def cmd_show(a):
    s = get(a.id)
    print(yaml.safe_dump({k: v for k, v in s.items() if k not in ("path",)}, sort_keys=False, allow_unicode=True, width=110))


def cmd_add(a):
    s = get(a.id)
    raw = load_raw(a.into)
    slides = raw.setdefault("slides", [])
    at = len(slides) if a.after is None else max(0, min(a.after, len(slides)))
    new = [{k: v for k, v in copy.deepcopy(x).items() if k != "id"} for x in s["slides"]]
    for k, x in enumerate(new):
        x.setdefault("notes", "What to say on this slide.")
        slides.insert(at + k, x)
    save_deck(a.into, raw)
    print(f"added {s['id']} ({len(new)} slide{'s' * (len(new) > 1)}) at position {at + 1} in {a.into}. Adjust the text, then run check.py.")


def cmd_harvest(a):
    raw = load_raw(a.deck)
    idx = [int(x) - 1 for x in str(a.slide).split(",")]
    slides = [{k: v for k, v in copy.deepcopy(raw["slides"][i]).items() if k != "id"} for i in idx]
    concept, _, variant = a.as_.partition("/")
    if concept not in concepts():
        raise SystemExit(f"unknown concept '{concept}'. Add it to library/concepts.yaml first. Known: {', '.join(concepts())}")
    if not variant:
        raise SystemExit("name the variant: --as <concept>/<variant>")
    first = slides[0]
    meta = {
        "concept": concept, "variant": variant,
        "title": a.title or plain(first.get("title") or first.get("text") or first.get("question") or variant),
        "audience": [x.strip() for x in (a.audience or "peers,executives").split(",")],
        "minutes": a.minutes, "data_needs": a.data or "none",
        "evidence": "untested",     # set from the research: strong, moderate, weak, contested
        "source": f"{Path(a.deck).resolve().parent.name} slide {a.slide}", "added": date.today().isoformat(),
    }
    out = SNIP / concept / f"{variant}.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and not a.force:
        raise SystemExit(f"{out} exists; use --force to replace it")
    from _lib import dump_deck
    body = dump_deck({"slides": slides})
    out.write_text("# Snippet · pull with: library.py add " + a.as_ + " --into <deck.yaml>\n"
                   + yaml.safe_dump({"meta": meta}, sort_keys=False, allow_unicode=True, width=110) + "\n" + body)
    print(f"harvested slide {a.slide} of {a.deck} as {a.as_}")


def cmd_coverage(a):
    cs, pats, snips = concepts(), load_patterns(), snippets()
    by = {}
    for s in snips:
        by.setdefault(s.get("concept"), []).append(s["id"].split("/")[1])
    rows = sorted(cs.items(), key=lambda kv: (kv[1].get("rank") or 99, kv[0]))
    print(f"{'rank':<5}{'tier':<5}{'status':<9}{'concept':<26}{'patterns':<30}snippets · gap")
    for cid, c in rows:
        unknown = [p for p in c.get("patterns", []) if p not in pats]
        gap = c.get("gap") or ("" if c.get("status") == "covered" else c.get("job", ""))
        flag = f"  ← unknown pattern {', '.join(unknown)}" if unknown else ""
        print(f"{str(c.get('rank', '·')):<5}{str(c.get('tier', '·')):<5}{c.get('status', '?'):<9}{cid:<26}"
              f"{', '.join(c.get('patterns', [])) or '·':<30}{len(by.get(cid, []))} · {gap}{flag}")
    st = [c.get("status") for c in cs.values()]
    t1 = [c for c in cs.values() if c.get("tier") == 1]
    print(f"\n{st.count('covered')} covered · {st.count('partial')} partial · {st.count('missing')} missing of {len(cs)} concepts · "
          f"tier 1: {sum(c.get('status') == 'covered' for c in t1)} of {len(t1)} covered · {len(snips)} snippets")


def cmd_validate(a):
    """Every snippet must pass the static checks on its own (run in CI)."""
    from check import static_checks
    from _lib import DEFAULT_META, DEFAULT_LINT
    errs = 0
    for s in snippets():
        slides = [{**x, "notes": x.get("notes") or "snippet"} for x in s["slides"]]
        deck = {"meta": {**DEFAULT_META, "title": s["id"]}, "lint": {**DEFAULT_LINT, "require_notes": False}, "slides": slides, "_base": "."}
        for f in static_checks(deck):
            if f["level"] == "error" and f["code"] not in ("pacing-open", "pacing-close"):
                errs += 1
                print(f"ERROR {s['id']}: {f['code']} · {f['msg']}")
    print(f"{len(snippets())} snippets · {errs} errors")
    return 1 if errs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--concept"); p.add_argument("--audience"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("show"); p.add_argument("id"); p.set_defaults(fn=cmd_show)
    p = sub.add_parser("search"); p.add_argument("text", nargs="?"); p.add_argument("--concept"); p.add_argument("--audience")
    p.add_argument("--profile", choices=["exec-brief", "stage-keynote"]); p.add_argument("--tier", type=int); p.set_defaults(fn=cmd_search)
    p = sub.add_parser("add"); p.add_argument("id"); p.add_argument("--into", type=Path, required=True); p.add_argument("--after", type=int); p.set_defaults(fn=cmd_add)
    p = sub.add_parser("harvest"); p.add_argument("deck", type=Path); p.add_argument("--slide", required=True)
    p.add_argument("--as", dest="as_", required=True); p.add_argument("--title"); p.add_argument("--audience")
    p.add_argument("--minutes", type=float, default=1); p.add_argument("--data"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_harvest)
    p = sub.add_parser("coverage"); p.set_defaults(fn=cmd_coverage)
    p = sub.add_parser("validate"); p.set_defaults(fn=cmd_validate)
    a = ap.parse_args()
    raise SystemExit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
