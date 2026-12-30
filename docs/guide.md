# The guide

The one guide to using and extending pitch-anything (ADR-006). Every definition named here
lives in one place in `src/`; this guide points to it and never copies it. The talk folder,
every verb and where it writes, the exit codes, the page's keys and the version 1 promise are
in [the interface](interface.md). Where each thing lives is in the README, under "Where things
are".

| You want to | Go to |
|---|---|
| write a talk | [Write a deck](#write-a-deck) |
| turn a good slide into a default slide | [Add a default slide](#add-a-default-slide) |
| start from a PowerPoint draft | [Start from a PowerPoint file](#start-from-a-powerpoint-file) |
| change how it looks | [Switch styles](#switch-styles) |
| check a PowerPoint file before you send it | [Check a PowerPoint file before it is sent](#check-a-powerpoint-file-before-it-is-sent) |
| present in a client's look | [Load a brand pack](#load-a-brand-pack) |
| start every deck in your own look, mark and signature line | [Make your own style the default](#make-your-own-style-the-default) |
| add a kind of slide | [Add a layout](#add-a-layout) |
| add a look of your own | [Add a style](#add-a-style) |

## Write a deck

A deck is one YAML file: `meta` for the talk, `slides` for its slides. Each slide names a
layout with `pattern:` and fills in that layout's fields.

```yaml
meta:
  title: A talk in one file
slides:
  - pattern: cover
    title: A talk in one file
  - pattern: statement
    text: One message per slide.
```

Start from the default deck, `src/library/deck.yaml`: it shows every default slide of the
library once but the open brief (see [Start from the library](#start-from-the-library)).

Build it with `pitch build`, check it with `pitch check` and give your editor the deck's JSON
Schema with `pitch schema`; where each writes is in [Retrieve](interface.md#retrieve).

The page carries every style, every used layout and every poster inside. Only a clip that is
online or too large to inline is linked, and the build prints a line naming it. The strict
check runs first, and each finding names the slide and the field.

What you can write:

- **The fields of `meta` and the fields every slide shares** (notes, status, owner, source,
  station and the rest) are defined once, in `src/deck/structure.py`.
- **The fields of a layout** are declared at the top of its template, in the contract header
  of `src/layouts/<name>/<name>.html`. The `example.yaml` beside it is a deck of one slide:
  build it to see the layout, for example
  `uv run pitch build src/layouts/cards/example.yaml -o build/cards.html`.
- **A field that is not declared is an error**, as is a missing required one (ADR-006).

Two YAML traps:

- **A comma ends a value in a one-line map.** In
  `{title: Requests, body: One request, then a check}` the words after the comma become a field
  of their own, and the check stops the build with a finding on that item. Quote a value that
  holds a comma: `{title: Requests, body: "One request, then a check"}`.
- **A bare number or a bare yes is not text.** `title: 1.10` shows as 1.1 on the slide, with no
  finding, and `body: Yes` fails the check. Quote such a value: `title: "1.10"`.

A slide's `title`, and the `text` of a `statement` or a `quote`, may set a word in the accent
colour with `*word*` or strong with `**word**`, as in `text: Motion that *means* something.`
The page and the PowerPoint export show the word without its asterisks; an asterisk with no
partner, as in `5 * 3`, shows as written. No other field reads them.

While a deck is in the making, a slide with `status: draft` or `status: review`, and every
`brief` slide, is an open slide: the page shows who owns it and a draft note.
`uv run pitch owners talk/deck.yaml` lists the open slides per owner, and
`uv run pitch build talk/deck.yaml --final` refuses to build while one is open.

A talk with stations names them once in `meta.journey`; a slide with `station:` then shows the
tracker, and the `journey` layout draws the overview.

The `tabs` layout (two to five options) and the `cycle` layout (a ring of three to six steps)
switch on a click, with no script of their own: the first tab is open, and a click on another
opens it. The cycle opens the step its `focus` names (1 when left out) and lights that step's
arc of the ring; a click on another step opens it and moves the lit arc. The `pipeline` layout
lights the stage its `focus` names and dims the others. The arrow keys still move the slides
after a click.

On a `canvas` slide, an element of `kind: arrow` joins shapes: it runs along the middle line of
its box toward `to` (`right`, `left`, `down` or `up`; `right` when left out) in its `stroke`
token (`muted` when left out). A shape's `text` is its label, centred inside it.

### Start from the library

The library, `src/library/`, holds the default slides: one file per slide at
`<kind>/<variant>.yaml`, with a one-line `title`, a one-line `when` and the complete `slide`.
A slide in your deck names one with `use:` and sets only the fields your talk changes:

```yaml
meta:
  title: Our quarterly review
slides:
  - use: hook/cover-with-mark
    title: Our quarterly review       # replaces the default slide's title
  - use: agenda/road-ahead
    points: [Where we stand, What we change, What we ask]   # replaces its list
  - use: close/closing-question
```

Each field you set replaces the default slide's field of the same name whole: a list or a map
is never merged item by item, so `points` above holds three items, not the default's plus
three. Every other field, notes included, comes from the library. The slide that results is
checked like any other, and a `use:` that names no default slide fails the check naming the
slide and the known entries of its kind. A slide without `use:` works as before.

```bash
uv run pitch library          # kind, variant, layout and title of every default slide
```

The default deck `src/library/deck.yaml` uses every default slide once, except the open brief
`hook/open-brief`: a `brief` is always open and would put a draft note on every slide, so add
`- use: hook/open-brief` to your own deck to see it. The default deck sets no
`meta.style`, so it starts in Architecture that Works dark; `M` or `?style=atw&mode=light`
opens it in light. A default slide that names a file, such as the poster of `demo/live-clip`,
names it beside the default deck: set that field to your own file.

### Add a default slide

A default slide is two things: its file, `src/library/<kind>/<variant>.yaml`, with a one-line
`title`, a one-line `when` and the complete `slide`, and one `- use: <kind>/<variant>` line in
the default deck `src/library/deck.yaml`. One command writes both from a slide of a deck:

```bash
uv run pitch library add talk/deck.yaml --slide 3 --as roadmap/three-horizons \
  --title "Three horizons on one page" --when "To show what comes now, next and later."
```

`--slide` counts from 1, as the findings of `pitch check` do. The slide is written as the deck
shows it: a slide that came from `use:` is written out whole, with your own fields in place.
The `use:` line goes after the last line of its kind in the default deck, or at the end of
the slides for a new kind; every other line, the comments included, stays as it was.

The command writes nothing and prints why when the entry exists already, when the name is not
lowercase words joined by hyphens, when the title or when is not one line, when the deck does
not pass the check (one line per finding), when the deck has no slide of that number, when the
slide is open (a `brief`, a draft or a review), when it names a local file (a poster or a
picture; an http(s) clip is fine), or when the default deck with the new slide would not pass
the check, for example on a `station` that is not in its journey.

A default slide holds invented content only (ADR-009): no real company, person or figure. The
command cannot tell, so a new entry is read against the rubric in `docs/review.md` before it
merges.

## Start from a PowerPoint file

A draft in PowerPoint becomes a deck you can build and improve with one command, the `import`
verb of [Retrieve](interface.md#retrieve):

```bash
uv run pitch import draft.pptx talks/harbour
```

It writes `talks/harbour/deck.yaml` and one file per picture beside it (`slide03-1.png`: the
slide number and the picture's place on it, never a name from the file). It then prints the
import report. Every title, line and speaker note is kept word for word and in reading order:
the title first, then the subtitle, then the bodies, then any other shapes top to bottom and
left to right. Only the spaces inside a line are tidied. Speaker notes go to `notes`, which is
never on screen.

Each slide lands on the first layout in this table that fits what it holds. The table is
`RULES` in `src/ingest/placing.py`:

| The slide holds | It becomes |
|---|---|
| the first slide: a title and a subtitle of at most two lines | `cover` (the second line is the byline) |
| the last slide: a title and at most one line of twelve words or fewer | `closing` (the line is `sub`) |
| a title and one picture, with at most one body | `split` with an image visual; a body of one line is its caption, a longer one the bullets |
| a title and one body | `split`, its lines as the bullets |
| a title and two bodies of the same length | `compare`: each body's first line is its column's label, the lines after it pair up row by row |
| anything else | the fallback: `split`, its first line as the title, every other line as a bullet, its first picture as the visual |

Text longer than a layout holds (five bullets, four rows) carries on over more slides with the
same title and layout. A slide holding a shape a deck cannot show (a chart, table, SmartArt,
group, video or audio) takes the fallback when that shape carries text, and that text is added
to its bullets. Every such shape and every picture not shown is named in the report. The
pictures inside it are still written as files. A picture is written in the format it was
stored in, WebP included. A picture linked to a file outside the .pptx ("Link to File") has
no bytes to write, so it is reported as not placed (kind `other`).

The report has one line per slide: its number, title, layout, whether it took the fallback,
and the slides it carried over to. Under that line come the shapes not placed. The report
ends with the file's theme colours and its major and minor fonts. They are only reported; pick
a style of your own (see [Switch styles](#switch-styles)).

The command refuses, writing nothing, when the target already holds a `deck.yaml` or a file
with a picture's name (it never replaces a file), or when the file is not a PowerPoint file. It also refuses a file over its caps (`MAX_PARTS` parts or
`MAX_UNCOMPRESSED` bytes unpacked), a file whose XML declares a DTD or entity, a damaged
archive (a part that fails its checksum or cannot be unpacked) and a file with a part it
cannot parse. A target folder that cannot be written is named on one line. The written
deck passes `pitch check`. `pitch build` inlines its pictures, so the page stays one offline
file, and `pitch pptx` draws a `split` image visual as a picture with its caption under it.

## Switch styles

A built deck carries every built-in style. It starts in the first of these that is set:

1. `meta.style` in the deck;
2. the `start_style` setting, in `pitch.local.yaml` (see
   [Make your own style the default](#make-your-own-style-the-default));
3. the registry's `default` in `src/styles/styles.yaml`, or, with a brand pack loaded, the
   first pack family's light style.

A `start_style` that names no style the build carries stops every build and every `pitch pptx`
run with one line, `start_style 'sepia' is unknown; known styles: …`, even when the deck sets
`meta.style`.

The Architecture that Works styles take the design system's theme names, `atw-deep-water` and
`atw-chart-room`. A deck whose `meta.style` still names a retired style fails `pitch check`,
and so every build, with one line that names the new style, such as
`meta: 'style' … was renamed; use atw-deep-water`.

On the page, `M`, `S` and the address pick the look; the keys and the address parameters are
in [Retrieve](interface.md#retrieve). The families and styles are listed in `src/styles/styles.yaml`. Motion belongs to the layouts
and the page, never to a style, so a deck moves the same way in every style (ADR-005).

## Export to PowerPoint

```bash
uv run pitch pptx deck.yaml --style atw-chart-room
```

This writes one 16:9 PowerPoint file in the style you name, so co-editors can change the slides
by hand. Where it writes is in [Retrieve](interface.md#retrieve); the `build/` folder is
created if it is missing. An existing file is never overwritten, since it may hold your edits
made in PowerPoint. Without `--style` it uses the style the build starts in (`meta.style`, then
`start_style`, then the default; see [Switch styles](#switch-styles)), and a style of a pack in
`brand_packs` may be named. The signature line is not drawn in the file yet, and a brand pack's marks only in a deck of covers (below). Each title sits in the slide's title placeholder, every text is a live text box, every
shape is a native shape, and `notes` become the speaker notes. A shape is named after its field
(`Title`, `Kicker`, `Card 2 body`), and the names are the same in every style. The file names
each style's Office font (`--font-display-fallback`, `--font-body-fallback`,
`--font-mono-fallback`; Arial and Courier New by default), so it looks the same without the
style's own fonts; the fonts a family carries for the page (see
[Fonts](#fonts)) are never embedded in the file (ADR-003). A raster poster or `split` image (PNG, JPEG, GIF) becomes a picture. Any other
format (SVG, WebP) is drawn as a frame in its place and named in a notice.

**A deck of covers only** is made another way, which the other layouts will follow: the command
opens the deck's rendered page in a browser on your machine and writes what the page shows, so
the file has the page's sizes, places and line breaks. It uses the first installed of Chrome,
Edge and Chromium, without a window and with a temporary profile. With none of them installed it
opens a tab in your default browser; leave that tab open until it says `You can close this tab.`
The page is served on your own machine only. There a shape other than `Title` is named after its
part of the layout (`Kicker`), a mark after its slot (`Primary`, `Emblem`) and a picture after its
field (`Poster`, `Visual src`). A deck that uses any other layout needs no browser.

Three things of the page are written as pictures this way, and nothing else is:

- **The deck's own pictures**, at their place and with the page's crop. A PNG, JPEG, GIF or BMP
  keeps its file; the browser turns an SVG, a WebP or a photo stored on its side into a PNG, so
  there is no empty frame and no notice. The alternative text is the caption, or else the slide's
  title. No layout with a picture is made this way yet, so `demo` and `split` still follow the
  rule above.
- **A brand pack's marks** that the page shows, the logo and the emblem, each a picture of its own
  whose alternative text is the pack's name and the kind (`fernhollow-studio logo`).
- **The backdrop**, when the style paints one behind the slide: the grid, the glow, the deeper
  field, the beam, the vignette and the grain become the slide's background picture, together with
  `--bg-gradient`. It cannot be selected on the slide. A slide without painted layers keeps a
  native colour or gradient. Such a picture is a JPEG of 1920×1080,
  stored once per kind of backdrop.

In every other deck the slide is filled from `--bg-gradient` alone, a flat colour in every built-in
style, without the backdrop.

The command refuses, as [When it fails](interface.md#when-it-fails) describes, when the output
exists, the style is unknown, the deck has findings, a layout has no PowerPoint drawing, or a text does not
fit its box at its smallest size (`slide 3 (cards): field 'cards[2].body' does not fit its box
at 11pt`). Shorten that text; it is never shrunk further or cut off. The sizes are set in
`TEXT_ROLES` in `src/styles/contract.py`. A picture or clip that cannot be read is refused too, one
line each, in the same words as `pitch build`.

A deck of covers only is also refused when:

- the page cannot be served on your machine, as in a sandbox that allows no local connection: let
  the command listen on `127.0.0.1` and run it again;
- no browser can be opened: install Chrome, Edge or Chromium, or set a default browser, and run it
  again;
- the default browser does not answer within 30 seconds: run it again and leave the tab open, or
  install one of the three;
- the installed browser does not start, closes before it answers, or does not answer within 30
  seconds: check that it opens and run it again, or update or repair that browser. The default
  browser is not tried then;
- the browser cannot decode a mark (`fernhollow-studio: marks.primary is not a picture`): replace
  that file;
- the page does not show a text whole, in the style you export: shorten that text.

Every text the page does not show whole gets a line, and nothing is written:

```text
deck.yaml: slide 1 (cover): "A title that is far too long" lies outside its slide
deck.yaml: slide 2 (cover): "A long signature line" is cut off by its box
```

**Closed panels.** A file made from the page holds what the page shows, so of a slide that shows
one panel at a time it holds only the open one. The command then prints one line for that slide
after its summary, such as `slide 4 (tabs): 2 closed panels are not in the file`. No layout with
panels is made from the page yet: `tabs` and `cycle` are still drawn with every panel.

## Check a PowerPoint file before it is sent

```bash
uv run pitch preflight talks/harbour.pptx --purpose briefing
```

A deck others edit in PowerPoint drifts from its `deck.yaml`, and the file you mail or present
is the one that counts. This command reads the `.pptx` and reports; it changes nothing, writes
nothing and needs no PowerPoint. It prints one line per finding, then four sections that are
shown only and are never findings:

```text
slide 1: error title-too-long: the title has 17 words, more than 15: '…'
slide 4: warning picture-no-alt: picture 'Picture 3' has no alt text
media:
  ppt/media/image1.png  70 bytes
hidden: 5
fonts: Courier New
storyline:
  Lakeview harbour doubled its visitors this spring
    a subtitle, indented under its title
```

| Rule | What it finds |
|---|---|
| `file-too-large` | the file is larger than `pptx_size_limit_mb` in `pitch.yaml` (default 20); set it in `pitch.local.yaml` to the limit of the channel you send through |
| `file-locked` | PowerPoint's lock file `~$<name>` is beside the file: it is open, and maybe not saved |
| `title-missing` | the slide has no title |
| `title-repeated` | a later slide repeats an earlier slide's title |
| `title-too-long` | a title or subtitle has more words than the title rules allow (`src/deck/titles.py`) |
| `title-colons` | a title or subtitle has more than one colon |
| `words-over-budget` | a shown slide has more words than the budget of `--purpose` (`WORD_BUDGETS` in `src/deck/structure.py`; default `briefing`); a hidden slide is listed under `hidden` and not counted |
| `master-label-differs` | the footer label of the slide's master differs from the label most slides carry |
| `picture-no-alt` | a picture has no alternative text |

Which rule is an error and which a warning is the one table `SEVERITY` in
`src/preflight/rules.py`; an error finding fails the run and a warning does not (the exit codes
are in [When it fails](interface.md#when-it-fails)). `fonts` lists every typeface named on a slide, layout
or master that is not one of the theme's two fonts. `storyline` prints the titles alone, in
order: read them to judge whether they tell the story, as no rule judges a title that names a
topic and makes no point.

## Load a brand pack

A brand pack gives a deck the look of an organisation you present for: its colours in light
and dark, or a built-in family it dresses, its marks, its signature line and, later, its
PowerPoint template. The pack is a folder **outside this repository**. The build reads it in
place and never copies it (ADR-001). Nothing of a real organisation is ever written into this
repository (ADR-009). That covers its colours, its logo, its line and its name, in tests,
fixtures and documents alike.

The example below is an invented brand, *Fernhollow Studio*. The tests write the same pack
into a temporary folder at run time (`write_pack` in `tests/app/test_brand_packs.py`).

### The folder

```text
~/brands/fernhollow/          # anywhere outside the repository
├── pack.yaml                 # the manifest (required)
├── mark.svg                  # the primary mark (optional)
├── fernhollow-sans.woff2     # a font the family names (optional)
└── template.pptx             # a PowerPoint template (optional)
```

### The manifest, `pack.yaml`

```yaml
name: fernhollow-studio          # required: the pack's id, named in every error line
families:                        # its own families; this or `dresses` is required
  fernhollow:
    label: Fernhollow Studio
    light: fernhollow-light
    dark: fernhollow-dark
    fonts:                       # optional: font token -> one WOFF2 file in the pack
      --font-display: { file: fernhollow-sans.woff2, weight: "500 700" }
styles:                          # required with families: every style of those families
  fernhollow-light:
    --bg: "#FFFFFF"
    --surface: "#F4F6F2"
    --text: "#13201A"
    --muted: "#3F5248"
    --accent: "#337D5A"
    --accent-text: "#2A5F46"
    --track: "#D9DED9"
    --font-display: '"Fernhollow Sans", ui-sans-serif, system-ui, sans-serif'
    --font-body: "ui-sans-serif, system-ui, sans-serif"
    --font-mono: "ui-monospace, Menlo, Consolas, monospace"
  fernhollow-dark:
    --bg: "#10201A"
    --surface: "#0A1712"
    --text: "#F1F5F2"
    --muted: "#C3D0C8"
    --accent: "#5FC49A"
    --accent-text: "#8FDAB8"
    --track: "#24372E"
    --font-display: '"Fernhollow Sans", ui-sans-serif, system-ui, sans-serif'
    --font-body: "ui-sans-serif, system-ui, sans-serif"
    --font-mono: "ui-monospace, Menlo, Consolas, monospace"
marks:                           # optional: slot -> file in the pack, SVG or PNG
  primary: mark.svg
footer: Fernhollow Studio · fernhollow.example   # optional: the signature line, one line
pptx_template: template.pptx     # optional: checked to exist; see below
```

The manifest is checked strictly. Any other key is an error.

`families` and `styles` have exactly the shape of the built-in registry,
`src/styles/styles.yaml`. The tokens come from the one contract in `src/styles/contract.py`:
every token in `TOKENS` is required, and a style may also set any token in `OPTIONAL_TOKENS`.
Every family has a `light` and a `dark` variant (ADR-005).

Family ids and style names use lowercase letters, digits and hyphens. A family id or style name
that is already used by a built-in family or by an earlier pack fails the build, and the error
names both sources.

### Dress a built-in family

A pack that likes a built-in family's colours does not repeat them. It names the family with
`dresses` and adds only its marks and its signature line:

```yaml
name: brightwater-notes
dresses: neutral                 # one built-in family; its label and colours stay as they are
marks:
  primary: logo.svg
footer: Brightwater Notes · brightwater.example
```

The dressed family takes the pack's place in the switch and shows there once. A pack may dress
one family and also define families of its own. Each of these fails with one line naming the
pack: dressing a name that is not a built-in family, two packs dressing the same family (the
line names both), and a pack defining a family with the name of the one it dresses.

### The checks

A pack passes exactly the check a built-in family passes. That is the contrast pairs in
`CONTRAST_PAIRS` (`src/styles/contract.py`):

- Text must reach **4.5:1** on its surface. This includes `--accent-text` on `--bg`, on
  `--surface` and on the card.
- Accent marks, rules and tracker states must reach **3:1** (ADR-008). So must the status
  colours `--positive`, `--warning` and `--danger`, on the background and on the card. A style
  or pack that leaves them out gets computed defaults that pass.

Brand colours often fail as text. A mid-blue accent can reach 3:1 as a rule and still fall
short of 4.5:1 as a small kicker. In that case, set a darker `--accent-text` and keep the
brand colour as `--accent`.

A failing pack stops the build ([When it fails](interface.md#when-it-fails)), which prints one
line per finding in this form:

```text
fernhollow-studio: fernhollow/light: --accent-text on --bg is 3.34:1, needs 4.5:1
fernhollow-studio: fernhollow/dark: missing variant
fernhollow-studio: pptx_template: template.pptx: not found
fernhollow-studio: fonts.--font-display: fernhollow-sans.woff2: not found
```

A family's [fonts](#fonts) are checked too, each font token on its own line:

```text
fernhollow-studio: fonts.--font-display: fernhollow-sans.woff2: not found
fernhollow-studio: fonts.--font-display: fernhollow-sans.woff2: is not a WOFF2 file
fernhollow-studio: fonts.--font-display: fernhollow-sans.woff2: is 140 KB, over the 128 KB limit
fernhollow-studio: fonts.--font-display: the light and dark styles start the stack with different names
```

### Marks

A layout places a mark through a named slot and never names a file. The slots are `MARK_SLOTS`
in `src/styles/contract.py`:

- `primary`: the logo. The cover draws it small above the title when the pack has no emblem;
  the full-bleed hook and the profile draw it too.
- `secondary`: a second logo.
- `emblem`: a square mark. The cover draws it large beside the title, in place of the logo, and
  the closing slide draws it beside its heading. `mark: false` on a cover or closing slide
  hides the mark it draws.

A slot names one file for both light and dark, or one file per mode, so a light logo does not
vanish on a light style:

```yaml
marks:
  primary: {light: logo-on-light.svg, dark: logo-on-dark.svg}
  emblem: emblem.svg
```

Mark files are inlined as `data:` URIs, so the built HTML stays one offline file (ADR-003).
Only SVG and PNG files are accepted, and every file must lie inside the pack folder. Any other
file fails, naming the pack and the slot (`marks.primary.dark: logo.svg: not found`). A slot
with no mark renders nothing, and in a style whose family lacks a slot another family has, that
slot's marks are hidden.

In a layout, `{% if marks.emblem %}` tells whether a family on the page has that mark. The CSS
property `--mark-emblem` paints it for the current style and mode.

### The signature line

A pack's `footer` is the line drawn at the foot of every content slide while one of the pack's
families is on (`S` away to another family hides it). The cover, the hook and the closing slide
never carry it: their contracts say `footer: false`. In a deck:

- `meta.footer: <text>` replaces the pack's line, in every style, and shows without a pack too;
- `meta.footer: false` hides the line on every slide;
- `footer: false` on one slide hides it there.

### Fonts

A family may carry its own fonts, so the deck shows the same type on any screen, also without
the font installed and without a network. Under the family's optional `fonts` key, name one
WOFF2 file for any of the font tokens `--font-display`, `--font-body` and `--font-mono`:

- `file` is relative to the pack folder (the folder of `styles.yaml` for a built-in family). A
  name that resolves outside it is refused, as a mark's is.
- `weight` is the CSS font-weight the file covers: one weight (`700`) or, for a variable font,
  a range (`"500 700"`). Name the range of the weights the text roles use: display, title,
  heading and number text is bold, the rest regular.
- One file per token, upright only. Subset and compress the file before you add it; the build
  inlines it as it is.

The build writes each file into the page as an `@font-face` rule with the file inlined as a
`data:` URI, so the page stays one offline file (ADR-003); no font is ever linked from a font
service. The face takes the first name of that token's stack in the family's styles
(`"Fernhollow Sans"` above), so the stack shows it with no other change, and falls back to the
names after it while the page loads. The family's light and dark styles must start that stack
with the same name.

A file must exist, be a WOFF2 file (the `.woff2` suffix and the WOFF2 signature) and be at most
**128 KB** (`FONT_MAX_KB` in `src/styles/faces.py`). A family that names no file shows the
fonts its stacks name where they are installed, and system fonts elsewhere. The Architecture
that Works family names three files beside `src/styles/styles.yaml` (Space Grotesk, Inter and
JetBrains Mono, each with its SIL Open Font License text beside it), so its styles show the
brand fonts on any screen; the neutral family names none and uses system fonts. The page built
from `src/library/deck.yaml` grows by about 276 KB with the three faces (115,594 to 397,739
bytes, inlined as base64). Every build that carries the built-in families pays this, also a
deck that starts in a neutral style; a build with only brand packs named carries no built-in
face.

The page grows by about **4/3 of each font file's size**, as base64 takes four characters for
every three bytes: a 60 KB file adds about 80 KB, and three 100 KB files about 400 KB. Only the
fonts of the families on the page are inlined, so with a pack named only the pack's fonts are.
The PowerPoint export never embeds them; it names the `-fallback` Office fonts instead.

### The PowerPoint template

The build checks only that the file named by `pptx_template` exists. `pitch pptx` does not
use it yet: building on the template's masters, with the master's own footer and label shapes,
is a later issue.

### Use a pack

Name one or more pack folders in either of two ways:

- **The setting.** List them under `brand_packs` in `pitch.local.yaml`, beside `pitch.yaml` at
  the root of the repository. That file is git-ignored, so your paths never enter the
  repository; any key it sets replaces the value in `pitch.yaml`. Both are read through
  `src/config.py`, by `pitch build` and `pitch pptx` alike:

  ```yaml
  brand_packs:
    - /home/me/brands/fernhollow
  ```

- **The build option.** `--brand-pack` names a pack for one run, as
  [Retrieve](interface.md#retrieve) defines it:

  ```bash
  uv run pitch build talk/deck.yaml --brand-pack ~/brands/fernhollow
  ```

A relative path is read from the current working directory.

A folder that does not exist, or that has no `pack.yaml`, fails the build with one line naming
the path.

When a pack is named, the built file carries **the packs' families, then the plain built-in
family** (`plain: neutral` in `src/styles/styles.yaml`), so `S` still reaches the plain look and
`M` switches light and dark. No other built-in family travels with a pack. The page carries the
[fonts](#fonts) of exactly the families it carries. The deck starts in the first pack family's
light style unless `meta.style` or `start_style` names another. For a deck handed to a client,
`--packs-only` leaves the plain family out:

```bash
uv run pitch build talk/deck.yaml --packs-only
```

With no pack named, the build carries the built-in families.

## Make your own style the default

One change on your machine makes every deck you build start in your own look, with your mark
and your signature line, and keeps the plain look one `S` away. The walkthrough uses an invented
brand, *Brightwater Notes*: use your own name, files and line, and keep them outside this
repository (ADR-001, ADR-009).

1. **Make the pack folder**, anywhere outside the repository:

   ```text
   ~/brands/brightwater/
   ├── pack.yaml
   ├── logo-light.svg     # the logo for light styles: dark ink
   ├── logo-dark.svg      # the logo for dark styles: light ink
   └── emblem.svg         # a square mark, drawn large on the cover and on the closing slide
   ```

2. **Write `pack.yaml`.** Dress the plain family to keep its colours, and add your marks and
   your line:

   ```yaml
   name: brightwater-notes
   dresses: neutral
   marks:
     primary: {light: logo-light.svg, dark: logo-dark.svg}
     emblem: emblem.svg
   footer: Brightwater Notes · brightwater.example
   ```

   To use your own colours instead, give `families` and `styles` as in
   [The manifest](#the-manifest-packyaml) and leave `dresses` out.

3. **Name the pack and the start style** in `pitch.local.yaml` at the root of the repository
   (create it; git ignores it):

   ```yaml
   brand_packs:
     - /home/me/brands/brightwater
   start_style: neutral-light
   ```

   `start_style` may name any style the build carries: one of your pack's, or the plain
   family's.

4. **Build** as always. Nothing is needed per deck or per command:

   ```bash
   uv run pitch build talk/deck.yaml
   uv run pitch pptx talk/deck.yaml
   ```

   The deck starts in your start style unless its `meta.style` names another. The cover shows
   your emblem beside the title, the closing slide beside its heading, and every content slide
   your line at its foot. `M` swaps the light and dark logo; `S` moves to the plain family.

To leave a slide plain, set `mark: false` on a cover or closing slide, or `footer: false` on a
content slide; `meta.footer` changes or hides the line for one deck. To go back to the shipped
look, delete `pitch.local.yaml`.

## Add a layout

A layout is one folder in `src/layouts/`. The build and the tests find it there; no file lists
the layouts.

```text
src/layouts/<name>/
├── <name>.html       # the contract header, the markup and the layout's own CSS
└── example.yaml      # a deck of one slide that shows the layout
```

Copy a small one to start from, such as `src/layouts/statement/`.

**`<name>.html`** has three parts, in this order (ADR-002):

1. The contract header, `<!-- contract ... -->`: the `backdrop` the page draws behind the
   layout's slides, a YAML list of `fields`, each with a `name`, a `type` and a `use` line,
   and optionally `budget`, the layout's own word budget, and `fit`,
   the most characters a `number` field shows with its sibling `prefix`, `decimals` and
   `suffix` (`fit: {value: 10}` in `bignum`): the deck check reports a longer one, so the
   layout can size the number to fit (`src/deck/numbers.py` defines the shown text; a template
   prints it with `|shown(decimals, prefix, suffix)`, the figure alone with `|number`). The type
   names are the keys of `TYPES` in `src/deck/structure.py`; what else a field may declare
   (`required`, `values`, `items`, `keys`, `min`, `max`) is read in `src/deck/contract.py`, and
   the rules between fields (`in`, `within`, `grid`, `one_of`, `unique`, `span`, `per`, `required_when`) in
   `src/deck/rules.py`, checked in `src/deck/rule_checks.py`. `required_when: {kind: image}` on a record key asks for it whenever that sibling holds that
   value. A list holds text
   (`items: str`), whole numbers (`items: int`), numbers (`items: number`) or records (`items`
   a key table); `per: x` on a list asks for one item per item of the list field `x`, as a
   trend's values follow its axis. `backdrop` is required and is one of `BACKDROPS` in
   `src/deck/contract.py`: `grid` (a fine grid), `glow` (the grid with a soft glow), `deep`
   (a deeper field), `beam` (a beam of light) or `plain` (nothing); the page stylesheet draws
   it from the style's backdrop tokens, so the layout's own CSS never sets a background on the
   slide. A malformed contract stops every build with an error naming the layout.
2. The markup, a Jinja template. It reads the slide as `s`, the deck as `deck`, a demo slide's
   media as `m` and the brand mark slots as `marks`. `{% include "_heading" %}` draws the
   shared kicker and title (`src/layouts/_heading.html`; a file starting with `_` beside the
   folders is a partial, not a layout). It marks the title with `data-slide-title`; a layout
   with its own title element puts that attribute on it, once per slide and only when the slide
   has a title, so that a script finds the title without knowing the layout. A list's bullets
   and numbers are elements holding their character, never a list marker, a CSS counter or
   generated `content`. Decoration without text is an `aria-hidden` element.
3. One `<style>` block with the layout's own CSS. Colour and type come from the style tokens
   only (`var(--accent)`), never a raw colour (ADR-005). A slide is a 16:9 box that scales with
   the window: every font size is a text role, `var(--t-<role>)` for a role of `TEXT_ROLES` in
   `src/styles/contract.py` (display, title, heading, lede, body, kicker, label, number, code),
   and every gap, padding and position is a multiple of the slide unit, `calc(2 * var(--u))`, or
   an `em` of a role. No size is in `rem`, `vw` or `vh`, and none is capped. `data-step` on an
   element makes it a build step, and `data-enter` lets it enter in sequence; the timing lives
   in the page stylesheet.
   An element with `data-meter`, holding a `data-meter-fill` and a `data-meter-count`, is a
   meter: the page script fills it and writes `<done> of <total>` as the slide's steps enter,
   and fills every meter before the page prints. Build it full, as the `checklist` layout does,
   so a page without the script, under reduced motion or in print shows it whole.
   `data-panel`, without a value, marks each panel of a layout that shows one at a time, as
   `tabs` and `cycle` do; it does not say which one is open, which the checked radio decides.

**`example.yaml`** is a deck like any other, with one slide of the layout: invented content
only (ADR-009), and in `meta` whatever the slide needs. A file the slide names, such as a
poster, sits beside it in the folder. Build it to look at the layout:

```bash
uv run pitch build src/layouts/<name>/example.yaml -o build/<name>.html
```

**The tests** live in `tests/app/`, never in the folder. `tests/app/test_examples.py` builds
every example once as a page and once as a PowerPoint file, and looks for its text in each
without naming the layout, and
`tests/app/test_layout_rules.py` runs every example through the strict check without a build.
Two tables hold what only your layout needs:

- `RULES` (`test_layout_rules.py`): a change to the example slide that its contract refuses,
  one row per rule, at least one per layout. A row is the path changed (such as `cards.1.tag`,
  positions counted from 0), the value put there (`None` leaves the field out), the one
  message the check must then report and the field that finding names.
- `NOT_SHOWN` (`test_examples.py`): a field that steers the layout or names a file or a link
  target, so its value is not text on the slide.

**The default slide.** A new layout adds one default slide to the library in the same pull
request, `src/library/<kind>/<variant>.yaml` with invented content (ADR-009), and the default
deck `src/library/deck.yaml` uses it. `tests/app/test_library.py` fails, naming the layout,
while no default slide shows it, and `test_examples.py` builds the default deck in every
built-in style with the same slide markup.

**The PowerPoint drawing.** Because the default deck uses the layout, it also needs a
PowerPoint drawing: a function in `src/powerpoint/drawings/` and an entry in `DRAWINGS` in
`src/powerpoint/export.py`. `tests/app/test_powerpoint.py` exports the whole default deck in
every style, and fails, naming the layout, while it has no drawing. A drawing places each field
through the `Painter`, by text role and colour token, never a colour or a font of its own.

What this layout draws that no other does is a case in `tests/app/test_layout_rendering.py`,
the file named for that behaviour; no test file is named after one layout. Code
that a template calls, such as a geometry helper, is a function of the renderer in
`src/html/`, not a file in the folder. `src/html/charts.py` holds the ones there are:
`chart(lines, count, zero, target, event)` turns the values of one or more lines into SVG path
data in a fixed viewBox (the `scorecard` sparkline); `trend_chart(lines, count, zero, target,
event)` does the same for a trend's named lines and adds its value axis (three to five round
ticks the scale widens to) and where each line's end label sits, with whether they fit; and the `number`
filter writes a number as written or with a set number of decimals.

Then run the layout tests. They build the example, look for its text on the page, run each
`RULES` row and check that the CSS reads tokens only and sizes text by role only:

```bash
uv run pytest tests/app/test_examples.py tests/app/test_layout_rules.py tests/app/test_layouts_unit.py tests/app/test_type_scale.py tests/app/test_library.py tests/app/test_repo_shape.py
```

## Add a style

A style is a set of token values; a family is a light and a dark style that belong together.
Both live in one file, `src/styles/styles.yaml`: add the family under `families` and its two
styles under `styles`.

- Every style sets every token in `TOKENS` and may set any in `OPTIONAL_TOKENS`
  (`src/styles/contract.py`). A token left out of the optional ones is computed from the
  required ones (`src/styles/tokens.py`).
- The backdrop a layout names (see [Add a layout](#add-a-layout)) is painted from five optional
  pairs of tokens, each an opaque `#rrggbb` colour and an opacity from 0 to 1. Every opacity is
  0 unless the style sets it, so a style or brand pack that sets none draws no backdrop.

  | Tokens | What they draw |
  |---|---|
  | `--grid-line`, `--grid-line-opacity` | the lines of the grid (`grid` and `glow`) |
  | `--glow`, `--glow-opacity` | the soft glow (`glow`) and the beam of light (`beam`) |
  | `--deep`, `--deep-opacity` | the deeper field (`deep`) |
  | `--vignette`, `--vignette-opacity` | the darkened edges, over every backdrop but `plain` |
  | `--grain`, `--grain-opacity` | the film grain, over every backdrop but `plain` |

  The Architecture that Works styles set all five; the neutral styles set none and stay flat.
- Every style passes the contrast pairs in `CONTRAST_PAIRS` (`src/styles/contract.py`), or the
  registry does not load and every build fails naming the style, the pair and the ratio. A pair
  on the slide, a card or an inset is judged at each `--bg-gradient` stop as it is and at its
  lightest and darkest backdrop point, with the layers composited there named in the message
  (`--muted on --bg with --glow is 3.68:1, needs 4.5:1`).
- Each font token is a font stack: name the brand font first and end on system fonts, so a
  screen without the brand font still shows the deck. A family may carry its fonts under the
  optional `fonts` key, one WOFF2 file per token of at most 128 KB beside `styles.yaml`, inlined
  into the page; see [Fonts](#fonts) for the key, its checks and by how much it grows the page.
  A family with no `fonts` key, such as neutral, stays on the fonts its stacks name.
- Nothing else changes: the build carries the new family, and `S` reaches it.

```bash
uv run pytest tests/app/test_styles.py tests/app/test_style_tokens.py
```

A look that belongs to a client does not go into this file: it is a
[brand pack](#load-a-brand-pack), outside the repository (ADR-009).

### Take a new design system version

The Architecture that Works styles take every colour and backdrop opacity from the design
system. `src/styles/design-system/` holds an unmodified snapshot of its `tokens.json` and
`mapping.yaml`, which names the design system token behind each atw style token. Only an
offline test reads them (`tests/app/test_design_system_tokens.py`), never a build (ADR-001).

1. Replace `src/styles/design-system/tokens.json` with the new file as it is, unmodified.
2. Raise `design_system_version` in `mapping.yaml` to the file's `meta.brandVersion` (its
   top-level `version` is the file format, not the design system version).
3. Run the test and set in `styles.yaml` each value it names
   (`atw-deep-water --surface ← surface-sunken: styles.yaml #071528, design system 1.8.0 #071529`):

   ```bash
   uv run pytest tests/app/test_design_system_tokens.py tests/app/test_styles.py
   ```

4. If a new value fails the contrast check, do not change it here: report the failing pair to
   the design system's owner, so it is fixed in the design system.
5. In the pull request, list each changed token with its old value, its new value and its
   contrast.

An atw style sets no colour or backdrop opacity without a mapping entry; the test fails naming
the token. A value a deck needs enters the design system first, then the mapping.
