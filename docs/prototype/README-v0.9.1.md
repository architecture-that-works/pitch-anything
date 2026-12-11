# pitch-anything

A personal best-practice slide library that renders as cinematic, interactive HTML. Pull proven slides, adjust the words, present. Write `deck.yaml`, get one self-contained HTML file that swipes on phones and runs on stage, then let scripts and a reviewer agent loop until it is good.

Hands-on architecture you can run, not just admire on a slide.

```bash
pip install -r requirements.txt && python -m playwright install chromium
python scripts/build.py   examples/drift-talk/deck.yaml   # → examples/drift-talk/build/deck.html
python scripts/check.py   examples/drift-talk/deck.yaml   # schema, voice, overflow at 3 viewports
python scripts/review.py  examples/drift-talk/deck.yaml   # review packet for the reviewer agent
python scripts/catalog.py                                 # every pattern as a deck + references/patterns.md
python scripts/library.py coverage                        # what the library can say, and what is missing
python scripts/library.py add roadmap/now-next-later --into talks/x/deck.yaml
python scripts/tokens.py validate ../design-system --theme atw-night
python scripts/export.py  examples/drift-talk/deck.yaml --pdf --pptx --mode light   # PDF and PowerPoint
python scripts/verify.py                                  # everything CI checks, in one command
python scripts/schema.py fields                           # the fields every slide can carry
python scripts/likec4.py views ../architecture            # LikeC4 views you can put on a c4 slide
python scripts/new_deck.py talks/x --title "…" --storyline strong-20   # 20 minute decision pitch skeleton
python scripts/studio.py  examples/drift-talk/deck.yaml   # Deck Studio at http://127.0.0.1:8765
python scripts/studio.py  talks/x/deck.yaml --github      # + live GitHub events (gh extension install cli/gh-webhook)
```

- **Engine** · `engine/` · navigation, motion grammar, presenter tools, live components.
- **Patterns** · `patterns/` · one layout per file with a parameter contract and its own CSS. Index in `references/patterns.md`.
- **Library** · `library/` · concepts a deck has to say, and proven slides per concept. `scripts/library.py list | add | harvest | coverage`.
- **Design system** · consumed, never copied. `design/contract.yaml` lists the tokens; point a deck at your design system with `meta.design_system` (path or `git+<url>@<tag>`).
- **Themes** · `themes/` · built-in fallbacks. `examples/design-system` stands in for the real design system repo.
- **Scripts** · `scripts/` · scaffold, build, check, render, review, catalog.
- **Deck Studio** · `studio/` + `scripts/studio.py` · PowerPoint-style editing that writes straight back to deck.yaml, with headless VM renders as feedback.
- **Skill** · `SKILL.md` · the agent loop. Reviewer prompt in `agents/reviewer.md`.
- **Styles** · `design/styles.yaml` · every deck switches between them live (M light or dark, S style): Architecture that Works and Neutral.
- **Structure** · `design/slide.yaml`, `design/purposes.yaml` · the fields every slide can carry and the text each purpose justifies; strict, and exported to `schema/deck.schema.json` for editors.
- **Extending** · `docs/EXTENDING.md` · add a theme, a style, a layout or a field.
- **Plan** · `docs/IMPLEMENTATION-PLAN.md` · every recommendation and next step.
- **Changes** · `CHANGELOG.md`.
