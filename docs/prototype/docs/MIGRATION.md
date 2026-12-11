# Moving pitch-anything to GitHub

The repository is ready to push: history is one commit per slice, versions are tagged, CI is in `.github/workflows/ci.yml`.

```bash
# from a git bundle (full history and tags)
git clone pitch-anything.bundle pitch-anything && cd pitch-anything
gh repo create architecture-that-works/pitch-anything --private --source . --push
git push origin --tags
```

After the first push:
1. Check that CI ran green on `main` (it installs Playwright's Chromium, so the first run takes a few minutes).
2. Point decks at the real design system: `meta.design_system: git+https://github.com/architecture-that-works/<design-system>@<tag>`. Its token files must pass `python scripts/tokens.py validate <path-or-git-ref> --theme <name>`; `examples/design-system` shows the expected shape.
3. Install the webhook forwarder once for live GitHub events in Deck Studio: `gh extension install cli/gh-webhook`, then `python scripts/studio.py <deck.yaml> --github`.
4. Optional: add the skill to Claude from this repository (SKILL.md at the root), so agents use the library and loop.

The coaching project keeps the research brief (`research/deck-library-deep-research-prompt.md`); the report lands here as described in `research/INTAKE.md`.
