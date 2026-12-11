# Extending pitch-anything

Everything that defines how decks look and what a slide may contain lives in one place, `design/`, plus one file per layout in `patterns/`. Change it there and `python scripts/verify.py` proves every deck, snippet and the catalog still pass. CI runs the same command.

| What | Where it is defined | Who reads it |
|---|---|---|
| Token contract (the variables every layout may use) | `design/contract.yaml` | `tokens.py`, `check.py`, every theme |
| Styles a deck can switch between | `design/styles.yaml` | build (all styles in one HTML), HUD switch, `export.py --style --mode`, contrast check |
| Purposes and their text budgets | `design/purposes.yaml` | `check.py` (words, chunk cap), engine (density, reading type sizes) |
| Fields every deck, slide and snippet may carry | `design/slide.yaml` | `check.py` (strict), `schema/deck.schema.json` for editors |
| A layout's own fields | the header of `patterns/<name>.html` | `check.py`, Deck Studio inspector, JSON Schema, catalog |
| Claude Design System mapping | `design/adapters/claude-design-system.yaml` | `tokens.py` when a deck points at a Claude design system |

## Add a theme

A theme is one look: colours, fonts, radius. It only sets contract tokens, so every layout works in it.

1. Copy `themes/_template.css` to `themes/<name>.css`. Set `color-scheme` and every required token. Put the Google Fonts URL in the `fonts:` comment.
2. `python scripts/contrast.py <name>` until all 13 pairs pass.
3. Add it to a style in `design/styles.yaml` (next section). A theme that is in no style still works with `meta.theme: <name>`, but readers can't switch to it.

A theme can also come from the design system instead of a file. Then `tokens.py validate <design-system> --theme <name>` replaces steps 1 and 2.

## Add a style

A style is a family with a dark and a light theme, such as Architecture that Works or Neutral. Readers switch with the HUD buttons, the keys M (light or dark) and S (style), or `?style=neutral&mode=light` in the URL.

```yaml
# design/styles.yaml
styles:
  board:
    label: Board pack
    dark: board-dark
    light: board-light
```

Add it to `default:` to give every deck the style, or list it per deck in `meta.styles: [atw, board]`. Use `meta.styles: false` for one fixed look.

## Add a slide layout

```bash
python scripts/new_pattern.py waterfall --concept business-case \
  --summary "Baseline to net in labelled steps" --when "Business cases" \
  --params "title:str!,steps:list!,source:str"
```

This creates `patterns/waterfall.html` with its field contract in the header, `patterns/waterfall.css`, and links the concept in `library/concepts.yaml`. Then:

1. Fill the `example:` in the header with realistic content. The catalog renders it.
2. Style with contract tokens only. `lint_patterns.py` fails raw colours and named fonts.
3. `python scripts/catalog.py && python scripts/check.py examples/catalog/deck.yaml`, then look at the shots in every style.
4. `python scripts/schema.py json` so editors know the new layout.
5. Harvest a snippet from a real deck: `python scripts/library.py harvest <deck.yaml> --slide <n> --as <concept>/<variant>`.

## Change the YAML structure

Every slide is checked strictly. A field that is not in its layout's contract or in `design/slide.yaml` is an error, so a rename or removal shows up on every slide that still uses the old name.

- **A field every slide shares** (like `source`, `purpose`, `owner`): add it under `slide:` in `design/slide.yaml`. See the field list below.
- **A field of one layout**: edit the `params:` in that layout's header.
- **A new purpose or a different budget**: edit `design/purposes.yaml`.

Then run `python scripts/schema.py json` and `python scripts/verify.py`. Fix what fails: those are the slides the change affects.

### Fields every slide can carry

| Field | Type | Values | What it is for |
|---|---|---|---|
| `pattern` | str · required |  | the layout (patterns/<name>.html) |
| `id` | str |  | stable id for links, Deck Studio and morphs |
| `purpose` | str | analysis, briefing, comparison, decision, hook, keynote, project-summary, reference, story | why this slide exists; sets its text budget and density (overrides meta.purpose) |
| `takeaway` | str |  | the one sentence the audience must keep; ghost.py reads it, defaults to the title |
| `source` | str/map |  | shown in the source band; a string or {text, url, date}; required on numeric exhibits in exec-brief |
| `status` | str | draft, review, final | check.py lists drafts; a final deck should have none |
| `owner` | str |  | who answers for the content |
| `updated` | str |  | date the content was last checked (YYYY-MM-DD) |
| `tags` | list |  | free tags for search and reuse |
| `notes` | str |  | speaker notes, never on screen |
| `profile` | str | exec-brief, stage-keynote | delivery mode for this slide (overrides meta.profile) |
| `bg` | str |  | background treatment |
| `footer` | bool |  | false hides the signature line |
| `boxes` | map |  | Deck Studio positions in percent of the slide |

`python scripts/schema.py fields` prints this table from the source.

### Purposes and text budgets

| Purpose | Words | Items | Renders | For |
|---|---|---|---|---|
| hook | 12 | 3 | animated | an opening that lands in one glance |
| keynote | 12 | 3 | animated | billboard slides behind a speaker |
| story | 35 | 4 | animated | narrative beats, one idea |
| briefing | 70 | 4 | animated | executive briefings, the default |
| decision | 80 | 4 | complete | the ask, options and the recommendation |
| comparison | 130 | 6 | complete, reading sizes | options side by side, before and after |
| analysis | 150 | 6 | complete, reading sizes | findings with their evidence |
| project-summary | 170 | 7 | complete, reading sizes | status, scope, milestones, risks and asks |
| reference | 250 | 8 | complete, reading sizes | appendix and read-ahead pages |

Without a purpose, the profile decides: 12 words on stage-keynote, 70 on exec-brief. A layout's own limits (such as at most 4 rows) still apply.

## Use your design system

`meta.design_system` accepts three forms, all read in place and never copied into this repository:

- `claude:<artifact-slug>` · the Architecture that Works design system in claude.ai. The shell cannot reach claude.ai, so the agent reads `project/tokens.json` and `project/design-system.json` into `~/.cache/pitch-anything/design-systems/claude-<first 8 characters>/project/` first. Its themes are `deep-water`, `chart-room` and `night-watch`.
- `git+https://github.com/architecture-that-works/<repo>@<tag>` · once the design system has its own repository.
- A local folder with either `tokens.json` (Claude Design System format) or `tokens/<theme>.tokens.json` (DTCG).

When the design system offers `deep-water` and `chart-room`, the Architecture that Works style uses them instead of the built-in themes. The mapping from design system tokens to contract roles is `design/adapters/claude-design-system.yaml`. It holds token names only, never colour values.

## Architecture diagrams from LikeC4

A c4 slide can take its boxes and arrows from a LikeC4 view instead of listing them:

```yaml
- pattern: c4
  title: One gateway sits between every team and every model provider
  model: {likec4: ../architecture, view: slide_exec_context, link: "https://arch.example/view/slide_exec_context"}
```

Keep one LikeC4 model and add views made for slides, of 4 to 8 boxes, with `include` and `exclude` (see `examples/likec4/model.c4`). The most stable input is the slide generator in `integrations/likec4/pitch-slides.generator.ts`: add it to your `likec4.config.ts`, run `npx likec4 gen pitch-slides`, and point `model.likec4` at the `slides/likec4-slides.json` it writes. The build can also run `likec4 export json` itself (the CLI must be installed) or read any export you point at.

What comes across: boxes, nesting (the boundary), arrows with labels, LikeC4's layout, adoption rings from `#adopt`, `#trial`, `#assess`, `#hold` tags or `metadata.radarRing`, dotted arrows for `#hold` relationships, and dynamic views as numbered steps. Neighbouring c4 slides morph boxes that share an id, so a context view followed by a view of the focus system zooms in. A `bricks` slide with `model: {likec4: …}` lists the elements that carry `metadata.brickId`. It draws the view with the deck's tokens, so the deck stays one offline file. `python scripts/likec4.py views <workspace>` lists the views and flags any too big for a slide.

## Add a storyline

A storyline is a proven slide sequence with timing and the speaker's move for each slide in its notes. Add `library/storylines/<name>.yaml` with `name`, `summary`, `minutes`, `meta` (profile, purpose) and `slides`. Put `TODO` in every field the author must write, since each one is a check error until replaced. `verify.py` scaffolds every storyline and fails if anything but a TODO is wrong. `python scripts/new_deck.py --storylines` lists them.

## Export

```bash
python scripts/export.py deck.yaml --pdf --pptx --mode light     # PDF and PowerPoint in the light look
python scripts/export.py deck.yaml --png --style neutral          # PNGs in the neutral look
```
