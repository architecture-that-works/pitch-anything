#!/usr/bin/env python3
"""Prepare one review round: build, check, render, and write a review packet for the reviewer agent.

Creates <deck>/build/review/round-N/ with
  REVIEW.md      what the reviewer reads: slide table, check findings, screenshots, rubric, output contract
  check.json     machine findings from check.py
  shots/         per-slide PNGs, contact sheets and a motion strip of the busiest slide
The reviewer writes findings.json next to REVIEW.md. The loop in SKILL.md decides what happens next.

usage: review.py deck.yaml [--round N]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import ROOT, default_out, load_deck, load_patterns, plain, render  # noqa: E402
from check import runtime_checks, static_checks, visible_words  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", type=Path)
    ap.add_argument("--round", type=int)
    a = ap.parse_args()
    deck_path = a.deck.resolve()
    base = deck_path.parent / "build" / "review"
    rnd = a.round or (max([int(p.name.split("-")[1]) for p in base.glob("round-*")] or [0]) + 1)
    out = base / f"round-{rnd}"
    out.mkdir(parents=True, exist_ok=True)

    deck = load_deck(deck_path)
    pats = load_patterns()
    html = default_out(deck_path)
    html.parent.mkdir(parents=True, exist_ok=True)
    html.write_text(render(deck, deck_path.parent))
    findings = static_checks(deck) + runtime_checks(str(html), len(deck["slides"]))
    (out / "check.json").write_text(json.dumps(findings, indent=2, ensure_ascii=False))

    # busiest slide gets a motion strip
    words = [visible_words(s, pats.get(s.get("pattern"), {})) for s in deck["slides"]]
    busiest = max(range(len(words)), key=lambda i: words[i]) + 1
    subprocess.run([sys.executable, str(ROOT / "scripts/render.py"), str(html), "--out", str(out / "shots"),
                    "--motion", str(busiest)], check=True)

    errs = [f for f in findings if f["level"] == "error"]
    warns = [f for f in findings if f["level"] == "warn"]
    prev = base / f"round-{rnd - 1}" / "findings.json"
    L = [f"# Review packet · {deck['meta']['title']} · round {rnd}", "",
         f"Deck: `{deck_path}`  ·  Built: `{html}`", "",
         f"Checks: **{len(errs)} errors**, {len(warns)} warnings. Errors must be fixed before any taste review.", "",
         "## Screens", "",
         f"- Desktop contact sheet: `{out / 'shots/sheet-desktop.png'}`",
         f"- Phone contact sheet: `{out / 'shots/sheet-phone.png'}`",
         f"- Motion strip of slide {busiest}: `{out / f'shots/motion-{busiest:02d}.png'}`",
         f"- Single slides: `{out / 'shots/desktop/NN.png'}` and `{out / 'shots/phone/NN.png'}`", "",
         "## Slides", "", "| # | pattern | title | words | notes | check findings |", "|---|---|---|---|---|---|"]
    for i, s in enumerate(deck["slides"], 1):
        t = plain(s.get("title") or s.get("text") or s.get("question") or "")[:60]
        nf = len([f for f in findings if f["slide"] == i])
        L.append(f"| {i} | {s.get('pattern')} | {t} | {words[i - 1]} | {'yes' if s.get('notes') else 'no'} | {nf} |")
    L += ["", "## Check findings", ""]
    L += [f"- {f['level']} · slide {f['slide']}{' · ' + f['viewport'] if f.get('viewport') else ''} · {f['code']} · {f['msg']}" for f in findings] or ["- none"]
    if prev.exists():
        L += ["", "## Previous round", "", f"Findings from round {rnd - 1} are in `{prev}`. Confirm each one is fixed; flag regressions."]
    L += ["", "## Rubric", "", (ROOT / "references/review-rubric.md").read_text(), "",
          "## Available patterns", "", ", ".join(pats), ""]
    (out / "REVIEW.md").write_text("\n".join(L))
    print(f"review packet: {out / 'REVIEW.md'}\n{len(errs)} errors · {len(warns)} warnings")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
