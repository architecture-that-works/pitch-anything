# The interface

How to give pitch-anything a talk, how to get the page and the PowerPoint file back, how a
failure shows, and what version 1 promises to keep.

## Purpose

pitch-anything turns one YAML file, `deck.yaml`, into two outputs: one self-contained HTML page
and one editable PowerPoint file (ADR-003). This page is the contract: the talk folder, every
command and where it writes, how a refusal shows, and what stays stable. How to write a deck,
switch styles, load a brand pack or add a layout is in [the guide](guide.md).

## Submit

A talk is one folder, anywhere inside or outside this repository:

```text
harbour-talk/
├── input/          # what the talk starts from: a PowerPoint draft (.pptx); optional
├── deck.yaml       # the one source of truth: meta and slides (ADR-014)
└── build/          # outputs only: deck.html and deck.pptx; git ignores every build/ folder
```

- **`input/`** holds the material you start from. A PowerPoint draft becomes a first
  `deck.yaml` with one command, run from the repository:

  ```bash
  uv run pitch import harbour-talk/input/outline.pptx harbour-talk
  ```

  It writes `deck.yaml` and the slides' pictures into the talk folder and prints the import
  report. Without a draft, write `deck.yaml` yourself or copy the default deck,
  `src/library/deck.yaml`.
- **`deck.yaml`** is the only file you edit. Each slide names a layout with `pattern:` or a
  default slide with `use:`; what it may hold is in [Promise](#promise).
- **`build/`** is written by the commands and never read back. Edit `deck.yaml`, then build
  again.

## Retrieve

```bash
uv run pitch check harbour-talk/deck.yaml   # says what is wrong, writes nothing
uv run pitch build harbour-talk/deck.yaml   # writes harbour-talk/build/deck.html
uv run pitch pptx harbour-talk/deck.yaml    # writes harbour-talk/build/deck.pptx
```

Every command is `uv run pitch <verb>`, run from the repository. A path is read from the folder
you run it in.

| Verb and options | What it does | Where it writes |
|---|---|---|
| `import <file.pptx> <folder>` | drafts a deck from a PowerPoint file | `<folder>/deck.yaml` and its pictures beside it; refuses a folder that already holds a `deck.yaml` |
| `build <deck.yaml> [-o FILE] [--final] [--brand-pack PATH]... [--packs-only]` | builds the deck into one HTML page carrying every style; `--final` refuses a deck with open slides | `build/deck.html` beside the deck, or `-o FILE` |
| `pptx <deck.yaml> [--style NAME] [-o FILE]` | writes the deck as an editable 16:9 PowerPoint file in one style, made from its page in a browser on your machine | `build/deck.pptx` beside the deck, or `-o FILE`; never overwrites a file |
| `check <deck.yaml> [--brand-pack PATH]... [--packs-only]` | refuses exactly what `build` without `--final` refuses | nothing |
| `owners <deck.yaml>` | lists the open slides per owner | nothing |
| `schema [-o FILE]` | writes the deck's JSON Schema, for an editor that checks YAML | stdout, or `-o FILE` |
| `library` | lists the default slides: kind, variant, layout and title | nothing |
| `library add <deck.yaml> --slide N --as KIND/VARIANT --title LINE --when LINE` | lifts slide N (from 1) of a deck into the library | `src/library/KIND/VARIANT.yaml` and its `use:` line in `src/library/deck.yaml` |
| `preflight <file.pptx> [--purpose NAME]` | checks a PowerPoint file before it is sent, against the word budget of `--purpose` (default `briefing`) | nothing |

`-o` is also written `--out`. `--brand-pack` is repeatable and replaces the `brand_packs`
setting for that run. `uv run pitch <verb> --help` prints a verb's options.

Open `build/deck.html` in a browser. These keys work on the page:

| Key | What it does |
|---|---|
| `ArrowRight`, `ArrowDown`, `PageDown`, `Space` | the next step or slide |
| `ArrowLeft`, `ArrowUp`, `PageUp` | the previous step or slide |
| `Home`, `End` | the first slide, the last slide |
| `M` | switches between light and dark |
| `S` | moves to the next style family |
| `Enter` | plays the clip of a demo slide |

The page's address picks where it opens: `?style=<family>&mode=<light|dark>` starts it in that
family and mode, and `#slide-<n>` opens slide n (from 1) fully built. An unknown value keeps
the start.

## When it fails

A command either does all of its work or writes nothing. It prints one line per thing it
reports, and splits them over two streams:

- **stdout** carries what you asked for: the `wrote …` line of `build` and `pptx` and their
  notices about linked clips, pictures or closed panels that are not in the PowerPoint file, the
  import report, the owner list, the library
  listing, the schema without `-o`, the findings of `check` on the deck, and the findings and
  report of `preflight`.
- **stderr** carries why a command stopped: a deck that cannot be read, the findings of
  `build`, `pptx` and `library add` (prefixed with the deck file) and of `owners`, a picture or
  clip that `build` or `pptx` cannot read, a style, brand pack or setting that does not load, an existing output file, a file that cannot be read or
  imported, what else stops `pptx` (below), and wrong usage.

`pptx` makes every deck's file from its rendered page, whatever layouts it uses, so it needs a
browser on your machine: the installed Chrome, Edge or Chromium first, without a window, and only
with none of them installed a tab in your default browser. No other verb needs one. Beside what
stops a `build`, it writes nothing, says why on stderr and exits `1` when:

- the output file exists, or `--style` names an unknown style;
- the page cannot be served on this machine, no browser can be opened, the installed one does not
  start or closes before it answers, or the one used does not answer within 30 seconds: one line
  says what to do;
- the page does not show a text whole: one line per text, naming the slide;
- the browser cannot decode a picture of the deck or a mark of the brand pack: one line names it.

A slide that shows one panel at a time (`tabs`, `cycle`) has only its open panel in the file. After
the `wrote …` line, `pptx` prints one line on stdout per such slide:
`slide 4 (tabs): 2 closed panels are not in the file`.

The exit code says how it ended:

| Exit | Meaning |
|---|---|
| `0` | done; for `check`, the deck has no finding; for `preflight`, no finding is an error |
| `1` | refused: the deck, a style, a brand pack, a setting or a file was refused, and nothing was written |
| `2` | wrong usage: an unknown verb or option, or a missing argument; the parser's message is on stderr |

## Promise

From version 1.0.0, the public surface below keeps working across every patch and minor
release.

These kinds of surface are promised as their one definition holds them; this page does not copy
them:

- **The deck fields**: the fields of `meta` and of every slide, and each layout's own fields,
  as `pitch schema` writes them from `src/deck/structure.py` and the layouts' contract headers.
- **The layouts**: the folder names in `src/layouts/`, with the fields each contract header
  declares.
- **The styles and families**: the names in the style registry, `src/styles/styles.yaml`.
- **The default slides**: the `<kind>/<variant>` names `pitch library` lists.
- **The `pack.yaml` keys**: the manifest of a brand pack, as
  [the guide's manifest section](guide.md#the-manifest-packyaml) describes it.

`tests/app/test_deck_interface_v1.py` holds the deck fields, layouts, styles, default slides and
verbs against a frozen copy of version 1.

These are promised in full as this page lists them:

- **The verbs and their options**, and **where each writes**, as in [Retrieve](#retrieve).
- **The two streams and the exit codes** `0`, `1` and `2`, as in [When it fails](#when-it-fails).
- **The page's keys and its address parameters** `?style=`, `&mode=` and `#slide-<n>`, as in
  [Retrieve](#retrieve).
- **The settings**, read from the committed `pitch.yaml` with your git-ignored
  `pitch.local.yaml` over it:

  | Setting | What it sets |
  |---|---|
  | `brand_packs` | the brand pack folders `build`, `check` and `pptx` load |
  | `start_style` | the style a deck starts in when it sets no `meta.style` |
  | `pptx_size_limit_mb` | the largest `.pptx` `preflight` passes without a warning, in MB |

Everything else may change in any release: the look of a style, the PowerPoint shape names,
the page's HTML markup, CSS classes and tokens, the wording of a finding or a message, and the
Python modules in `src/`.

A release is named for the largest change it holds:

- **Patch**: nothing public changes: fixes, looks and speed. `pitch check` newly refusing a deck
  that `pitch build` already refused is a patch.
- **Minor**: something is added to the surface, such as a layout, a style, a default slide, a
  verb, an option or an optional field, including a rename where the old name keeps working.
- **Major**: something on the surface is removed, is renamed so the old name no longer works, or
  changes its meaning, or the check refuses a deck that used to build.

## Extend

A layout, a style or a default slide added to this repository adds to the surface, so it is a
minor change. A brand pack stays outside the repository and changes no release.

- **A layout** is one folder in `src/layouts/`, found by the build and never listed. It needs no
  PowerPoint drawing of its own, because that file is made from the page:
  [Add a layout](guide.md#add-a-layout).
- **A style** is a light and a dark style added to `src/styles/styles.yaml`:
  [Add a style](guide.md#add-a-style).
- **A brand pack** is a folder outside this repository, named by `brand_packs` or
  `--brand-pack`: [Load a brand pack](guide.md#load-a-brand-pack).
- **A default slide** is one file in `src/library/` and one `use:` line in the default deck:
  [Add a default slide](guide.md#add-a-default-slide).
