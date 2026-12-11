# Pattern builder agent

Give one concept from the research report to one subagent. Fill in the three placeholders, then pass everything below the line as the prompt.

---
You are adding one slide pattern to the pitch-anything deck library at `{REPO}`. Read `references/engine-api.md`, `references/design-principles.md`, `references/authoring.md` and two existing patterns (`patterns/compare.html` and `patterns/pipeline.html` with their CSS in `engine/deck.css`) before writing anything.

The concept, from the research report:
{CONCEPT_SECTION}

Build it:
1. `python scripts/new_pattern.py {NAME} --concept <concept-id> --summary "…" --when "…" --params "…"` to scaffold.
2. Write the template. Mark every movable region with `data-box` (top level only). Use `.r` for reveals on entry and `.f` for steps that follow speech. Use the shared classes (`head`, `kicker`, `lead`, `body`, `list`).
3. Write a realistic example in the header (real content an architect would show, no lorem ipsum, no invented quotes or results presented as real).
4. Style it in `patterns/{NAME}.css` with theme tokens and the slide scale only. Never hard-code a colour or a font. Add narrow rules under `@container slide (max-width:760px)` so it reads as one column on a phone.
5. Run `python scripts/catalog.py` and `python scripts/check.py examples/catalog/deck.yaml`. Fix until there are 0 errors.
6. Run `python scripts/render.py examples/catalog/build/deck.html` and look at your slide on both contact sheets.
7. Harvest each layout variant the research recommends as a snippet: `python scripts/library.py harvest …`.
8. Report the files you changed, the variants you harvested, and anything from the research you could not express with the engine.

Touch only your pattern's files, its snippets and its concept entry. Do not edit the engine, other patterns or the design contract; propose such changes in your report instead.
