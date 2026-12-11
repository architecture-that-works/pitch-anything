#!/usr/bin/env python3
"""Scaffold a new deck folder with a deck.yaml that follows the three act shape.
Every TODO is a check error, so nothing half-written can ship.

usage: new_deck.py path/to/talk --title "My talk" [--theme atw-night] [--minutes 10] [--storyline strong-20]
       new_deck.py --storylines        list the storylines in library/storylines/

A storyline is a proven slide sequence with timing and speaker moves in the notes (library/storylines/<name>.yaml).
"""
import argparse
from pathlib import Path

TEMPLATE = """# {title}
# yaml-language-server: $schema={schema}
meta:
  title: {title}
  theme: {theme}
  purpose: briefing        # why this deck exists; sets text budgets (design/purposes.yaml)
  design:
    voice: TODO the tone in five words
    idea: TODO the one image from the subject's world this deck behaves like
    picture: TODO what the audience will remember seeing
lint:
  no_dashes: true
  max_colons: 1
  max_words: 70

# About {n} slides for {minutes} minutes. Act one hooks, act two proves, act three lands.
slides:
  - pattern: cover
    kicker: TODO context in a few words
    title: {title}
    subtitle: TODO the promise of the talk in one line
    byline: Yannic · Architecture that Works
    notes: TODO who you are in two sentences

  - pattern: question
    question: TODO the hook question your audience recognises
    notes: TODO pause, ask for hands

  - pattern: statement
    text: TODO the one message
    notes: TODO why it matters now

  # act two · pick patterns from references/patterns.md, one idea per slide

  - pattern: statement
    text: TODO the line to remember
    notes: TODO pause after it

  - pattern: closing
    title: TODO end on an invitation or a question
    byline: Yannic · Architecture that Works · Hands-on architecture you can run, not just admire on a slide.
    notes: TODO the ask
"""


STORYLINES = Path(__file__).resolve().parent.parent / "library" / "storylines"


def from_storyline(name: str, title: str, theme: str, schema: str) -> str:
    import sys
    import yaml
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _lib import dump_deck
    f = STORYLINES / f"{name}.yaml"
    if not f.exists():
        raise SystemExit(f"no storyline '{name}'; available: {', '.join(p.stem for p in sorted(STORYLINES.glob('*.yaml')))}")
    sl = yaml.safe_load(f.read_text())
    raw = {"meta": {"title": title, "theme": theme, **(sl.get("meta") or {}),
                    "design": {"voice": "TODO the tone in five words",
                               "idea": "TODO the one image from the subject's world this deck behaves like",
                               "picture": "TODO what the audience will remember seeing"}},
           "lint": {"no_dashes": True, "max_colons": 1, "max_words": 70},
           "slides": sl["slides"]}
    head = (f"# {title}\n# yaml-language-server: $schema={schema}\n"
            f"# Storyline {sl['name']} · {sl.get('summary', '')} · {sl.get('minutes', '')} minutes. Timing and the move for each\n"
            f"# slide are in its notes; the tags give the step. Replace every TODO, then run ghost.py on the titles.\n")
    return head + dump_deck(raw)


def main():
    import sys
    if "--storylines" in sys.argv:
        import yaml
        for f in sorted(STORYLINES.glob("*.yaml")):
            sl = yaml.safe_load(f.read_text())
            print(f"{f.stem:<16} {sl.get('minutes', '?'):>3} min · {len(sl['slides']):>2} slides · {sl.get('summary', '')}")
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir", type=Path)
    ap.add_argument("--title", required=True)
    ap.add_argument("--theme", default="atw-night")
    ap.add_argument("--minutes", type=int, default=10)
    ap.add_argument("--storyline", help="start from library/storylines/<name>.yaml")
    a = ap.parse_args()
    a.dir.mkdir(parents=True, exist_ok=True)
    p = a.dir / "deck.yaml"
    if p.exists():
        raise SystemExit(f"{p} already exists")
    import os
    schema = os.path.relpath(Path(__file__).resolve().parent.parent / 'schema' / 'deck.schema.json', p.resolve().parent)
    if a.storyline:
        p.write_text(from_storyline(a.storyline, a.title, a.theme, schema))
    else:
        p.write_text(TEMPLATE.format(title=a.title, theme=a.theme, minutes=a.minutes, n=max(5, round(a.minutes * 1.2)), schema=schema))
    print(f"created {p}")


if __name__ == "__main__":
    main()
