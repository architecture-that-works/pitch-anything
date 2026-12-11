#!/usr/bin/env python3
"""Render slides headless in this VM and feed the measured layout back into deck.yaml.

Every movable region (data-box) is measured at 1600×900 as a box in percent of its parent
(the slide for pattern regions, the canvas for canvas elements).

  measure.py deck.yaml                 print measured boxes for every slide
  measure.py deck.yaml --slide 4 --pin write them into slide 4 as explicit boxes
                                       (pattern regions → slide.boxes, canvas elements → element.box)
  measure.py deck.yaml --json out.json save all measurements

Pinning freezes the automatic layout so it can be fine-tuned by hand or in Deck Studio.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _browser import browser, open_deck, show  # noqa: E402
from _lib import MEASURE_BOXES_JS, default_out, load_deck, load_raw, render, round_box, save_deck  # noqa: E402


def measure(html: Path, slides=None) -> dict:
    res = {}
    with browser() as b:
        ctx, page, _ = open_deck(b, str(html), "desktop")
        page.evaluate("document.documentElement.classList.add('studio')")
        n = page.evaluate("deck.count")
        for i in (slides or range(n)):
            show(page, i, settle=80)
            res[i] = page.evaluate(MEASURE_BOXES_JS, i)
        ctx.close()
    return res


def pin(raw: dict, i: int, boxes: dict) -> int:
    s = raw["slides"][i]
    n = 0
    els = s.get("elements") or []
    for name, b in boxes.items():
        if b["canvas"]:
            for k, e in enumerate(els, 1):
                if (e.get("id") or f"el-{k}") == name:
                    e["box"] = round_box(b)
                    n += 1
        else:  # pattern regions keep an automatic height so text can still grow
            s.setdefault("boxes", {})[name] = {k: v for k, v in round_box(b).items() if k != "h"}
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", type=Path)
    ap.add_argument("--slide", type=int, help="1-based slide number")
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    deck = load_deck(a.deck)
    html = default_out(a.deck)
    html.parent.mkdir(parents=True, exist_ok=True)
    html.write_text(render(deck, a.deck.resolve().parent))
    idx = [a.slide - 1] if a.slide else None
    res = measure(html, idx)
    for i, boxes in res.items():
        print(f"slide {i + 1} · {deck['slides'][i].get('pattern')}")
        for name, b in boxes.items():
            flag = f"  overflow {b['overflow']}px" if b["overflow"] > 1 else ""
            print(f"  {name:<12} x {b['x']:5.1f}  y {b['y']:5.1f}  w {b['w']:5.1f}  h {b['h']:5.1f}{flag}")
    if a.json:
        a.json.write_text(json.dumps(res, indent=2))
    if a.pin:
        if not a.slide:
            raise SystemExit("--pin needs --slide")
        raw = load_raw(a.deck)
        n = pin(raw, a.slide - 1, res[a.slide - 1])
        save_deck(a.deck, raw)
        print(f"pinned {n} boxes into slide {a.slide}")


if __name__ == "__main__":
    main()
