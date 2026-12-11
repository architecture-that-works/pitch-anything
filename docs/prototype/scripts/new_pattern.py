#!/usr/bin/env python3
"""Scaffold a new slide pattern: template with a parameter contract, its own CSS, and a working example.

usage: new_pattern.py <name> --concept <concept-id> --summary "…" --when "…"
                      [--params "title:str!,body:str,steps:list!"] [--bg grid]

Creates patterns/<name>.html and patterns/<name>.css, links the pattern to the concept in
library/concepts.yaml, and prints the next steps (fill the example, style, catalog, check, harvest).
Param syntax: name:type with ! for required. Types: str, int, number, bool, list, map.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--concept", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--when", required=True)
    ap.add_argument("--params", default="kicker:str,title:str!,body:str")
    ap.add_argument("--bg", default="grid")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]*", a.name):
        raise SystemExit("pattern names are lowercase letters, digits and hyphens")
    html, css = ROOT / f"patterns/{a.name}.html", ROOT / f"patterns/{a.name}.css"
    if html.exists():
        raise SystemExit(f"{html} exists")
    params, example = {}, {}
    for spec in filter(None, a.params.split(",")):
        k, _, t = spec.partition(":")
        req = t.endswith("!")
        t = (t.rstrip("!") or "str")
        params[k] = {"type": t, **({"required": True} if req else {})}
        example[k] = {"str": f"Example {k}", "int": 3, "number": 1.5, "bool": True, "list": ["First", "Second", "Third"], "map": {}}[t]
    head = yaml.safe_dump({"name": a.name, "summary": a.summary, "when": a.when, "concept": a.concept, "bg": a.bg,
                           "params": params, "example": example}, sort_keys=False, allow_unicode=True, width=110,
                          default_flow_style=None)
    lists = [k for k, v in params.items() if v["type"] == "list"]
    body = "\n".join(f'''  <ul class="{a.name}-{k}" data-box="{k}">
    {{% for x in s.{k} or [] %}}<li class="f">{{{{ x|md }}}}</li>{{% endfor %}}
  </ul>''' for k in lists)
    html.write_text(f'''{{#---
{head.rstrip()}
---#}}
{{% from "_macros.html" import head %}}
<div class="{a.name}">
  {{{{ head(s, 't-h1', box='head') }}}}
{body}
</div>
''')
    css.write_text(f'''/* pattern: {a.name} · {a.summary}
   Tokens only (var(--…)); sizes from the slide scale (--t-*, --u, --gap). Add narrow rules in the container query. */
.{a.name}{{display:flex;flex-direction:column;gap:calc(var(--gap)*1.4)}}
{''.join(f".{a.name}-{k}{{list-style:none;padding:0;margin:0;display:grid;gap:calc(var(--gap)*.6);font-size:var(--t-body)}}" + chr(10) for k in lists)}@container slide (max-width:760px){{
  .{a.name}{{gap:var(--gap)}}
}}
''')
    cp = ROOT / "library/concepts.yaml"
    text = cp.read_text()
    c = yaml.safe_load(text)["concepts"]
    if a.concept in c and a.name not in (c[a.concept].get("patterns") or []):
        text = re.sub(rf"(^  {re.escape(a.concept)}:.*?patterns: \[)([^\]]*)\]", lambda m: m.group(1) + (m.group(2) + ", " if m.group(2) else "") + a.name + "]", text, count=1, flags=re.M)
        cp.write_text(text)
    print(f"""created {html.relative_to(ROOT)} and {css.relative_to(ROOT)}{' · linked to concept ' + a.concept if a.concept in c else ' · concept not in library/concepts.yaml yet'}
next:
  1. write the markup and a realistic example in the header (real content, no lorem)
  2. style it in {css.name} with tokens only
  3. python scripts/catalog.py && python scripts/check.py examples/catalog/deck.yaml
  4. python scripts/render.py examples/catalog/build/deck.html   (look at both sheets)
  5. python scripts/library.py harvest examples/catalog/deck.yaml --slide N --as {a.concept}/<variant>
  6. CHANGELOG.md under Unreleased""")


if __name__ == "__main__":
    sys.exit(main())
