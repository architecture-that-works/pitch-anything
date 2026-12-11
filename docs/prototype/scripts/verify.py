#!/usr/bin/env python3
"""Everything CI checks, in one command. Run it after adding a theme, a style, a layout or a field.

  python scripts/verify.py            static checks plus rendered checks of every deck
  python scripts/verify.py --fast     static checks only (no browser)

What it proves
  design system     the stand-in and any Claude design system in the cache honour the token contract
  styles            every theme in design/styles.yaml passes contrast (text 4.5:1, marks 3:1)
  layouts           patterns stay brand-neutral; the catalog renders every layout in every check
  structure         schema/deck.schema.json matches design/slide.yaml, purposes and pattern contracts;
                    every slide of every deck and library snippet passes the strict field check
"""
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(label, *args):
    r = subprocess.run([PY, *map(str, args)], cwd=ROOT, capture_output=True, text=True)
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    print(f"{'PASS' if r.returncode == 0 else 'FAIL'}  {label:<44} {tail[:90]}")
    if r.returncode:
        print("\n".join("      " + l for l in (r.stdout + r.stderr).strip().splitlines()[-15:]))
    return r.returncode == 0


def main():
    fast = "--fast" in sys.argv
    ok = True
    ok &= run("patterns are brand-neutral", "scripts/lint_patterns.py")
    ok &= run("schema matches the definitions", "scripts/schema.py", "check")
    for th in ("atw-night", "atw-chartroom"):
        ok &= run(f"design system stand-in · {th}", "scripts/tokens.py", "validate", "examples/design-system", "--theme", th)
    reg = yaml.safe_load((ROOT / "design/styles.yaml").read_text())
    themes = sorted({row[m] for row in reg["styles"].values() for m in ("dark", "light") if row.get(m)})
    for th in themes:
        ok &= run(f"style contrast · {th}", "scripts/contrast.py", th)
    ok &= run("library snippets", "scripts/library.py", "validate")
    ok &= run("catalog regenerates", "scripts/catalog.py")
    if (ROOT / ".git").exists():
        r = subprocess.run(["git", "diff", "--quiet", "--", "examples/catalog/deck.yaml", "references/patterns.md"], cwd=ROOT)
        print(f"{'PASS' if r.returncode == 0 else 'FAIL'}  {'catalog is committed up to date':<44} {'' if r.returncode == 0 else 'run scripts/catalog.py and commit the result'}")
        ok &= r.returncode == 0
    decks = ["examples/catalog/deck.yaml", "examples/drift-talk/deck.yaml", *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests/decks").glob("*/deck.yaml"))]
    for d in decks:
        ok &= run(f"deck · {d}", "scripts/check.py", d, *(["--static-only"] if fast else []))
    import tempfile
    for sl in sorted((ROOT / "library/storylines").glob("*.yaml")):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([PY, "scripts/new_deck.py", f"{tmp}/d", "--title", "Storyline check", "--storyline", sl.stem], cwd=ROOT, capture_output=True)
            r = subprocess.run([PY, "scripts/check.py", f"{tmp}/d/deck.yaml", "--static-only"], cwd=ROOT, capture_output=True, text=True)
            bad = [l for l in r.stdout.splitlines() if l.startswith("ERROR") and "placeholder" not in l]
            print(f"{'PASS' if not bad else 'FAIL'}  {'storyline · ' + sl.stem:<44} {'only TODO placeholders left' if not bad else bad[0][:90]}")
            ok &= not bad
    print("\nall checks pass" if ok else "\nsome checks fail")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
