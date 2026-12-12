# Extending the decks

The one guide to extending this project (ADR-006). Every definition named here lives in one
place in `src/`; this guide points to it and never copies it.

## Make a brand pack

A brand pack gives a deck the look of an organisation you present for: its colours in light
and dark, its marks and, later, its PowerPoint template. The pack is a folder **outside this
repository**. The build reads it in place and never copies it (ADR-001). Nothing of a real
organisation is ever written into this repository (ADR-009). That covers its colours, its logo
and its name, in tests, fixtures and documents alike.

The example below is an invented brand, *Fernhollow Studio*. The tests write the same pack
into a temporary folder at run time (`tests/app/brand_pack.py`).

### The folder

```text
~/brands/fernhollow/          # anywhere outside the repository
├── pack.yaml                 # the manifest (required)
├── mark.svg                  # the primary mark (optional)
└── template.pptx             # a PowerPoint template (optional)
```

### The manifest, `pack.yaml`

```yaml
name: fernhollow-studio          # required: the pack's id, named in every error line
families:                        # required: at least one family
  fernhollow:
    label: Fernhollow Studio
    light: fernhollow-light
    dark: fernhollow-dark
styles:                          # required: every style of those families
  fernhollow-light:
    --bg: "#FFFFFF"
    --surface: "#F4F6F2"
    --text: "#13201A"
    --muted: "#3F5248"
    --accent: "#337D5A"
    --accent-text: "#2A5F46"
    --track: "#D9DED9"
    --font-display: "ui-sans-serif, system-ui, sans-serif"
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
    --font-display: "ui-sans-serif, system-ui, sans-serif"
    --font-body: "ui-sans-serif, system-ui, sans-serif"
    --font-mono: "ui-monospace, Menlo, Consolas, monospace"
marks:                           # optional: slot -> file in the pack, SVG or PNG
  primary: mark.svg
pptx_template: template.pptx     # optional: checked to exist; see below
```

The manifest is checked strictly. Any other key is an error.

`families` and `styles` have exactly the shape of the built-in registry,
`src/styles/styles.yaml`. The tokens come from the one contract in `src/styles/contract.py`:
every token in `TOKENS` is required, and a style may also set any token in `OPTIONAL_TOKENS`.
Every family has a `light` and a `dark` variant (ADR-005).

Family ids and style names use lowercase letters, digits and hyphens. A pack only adds
families. A family id or style name that is already used by a built-in family or by an earlier
pack fails the build, and the error names both sources.

### The checks

A pack passes exactly the check a built-in family passes. That is the contrast pairs in
`CONTRAST_PAIRS` (`src/styles/contract.py`):

- Text must reach **4.5:1** on its surface. This includes `--accent-text` on `--bg`, on
  `--surface` and on the card.
- Accent marks, rules and tracker states must reach **3:1** (ADR-008).

Brand colours often fail as text. A mid-blue accent can reach 3:1 as a rule and still fall
short of 4.5:1 as a small kicker. In that case, set a darker `--accent-text` and keep the
brand colour as `--accent`.

A failing pack stops the build. The build writes nothing and exits 1, and prints one line per
finding in this form:

```text
fernhollow-studio: fernhollow/light: --accent-text on --bg is 3.34:1, needs 4.5:1
fernhollow-studio: fernhollow/dark: missing variant
fernhollow-studio: pptx_template: template.pptx: not found
```

### Marks

A layout places a mark through a named slot, `primary` or `secondary`, and never names a file.
The cover layout places the primary mark.

Mark files are inlined as `data:` URIs, so the built HTML stays one offline file (ADR-003).
Only SVG and PNG files are accepted. Any other format fails, naming the pack and the slot. A
slot with no mark renders nothing.

In a layout, `{% if marks.primary %}` tells whether a family on the page has that mark. The CSS
property `--mark-primary` paints it for the current style.

### The PowerPoint template

The build checks only that the file named by `pptx_template` exists. A later issue covers the
PowerPoint export that builds on the template's masters, keeping the master's own footer and
label shapes.

### Use a pack

Name one or more pack folders in either of two ways:

- **The setting.** Set `BRAND_PACKS` in `.env` or the environment, as JSON. This is read
  through `src/config.py`:

  ```bash
  BRAND_PACKS='["/home/me/brands/fernhollow"]'
  ```

- **The build option.** The `--brand-pack` option is repeatable. When you give it, it replaces
  the setting for that run:

  ```bash
  uv run python -m src.deck.build talk/deck.yaml --brand-pack ~/brands/fernhollow
  ```

A relative path is read from the current working directory.

A folder that does not exist, or that has no `pack.yaml`, fails the build with one line naming
the path.

When a pack is named, the built file carries **only the packs' families**. The live switch
(`S` for the family, `M` for light and dark) moves between those families only. The deck
starts in the first pack family's light style. A `meta.style` in the deck must therefore name
one of the pack's styles. With no pack named, the build carries the built-in families.
