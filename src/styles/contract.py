"""The one definition of a style (ADR-005, ADR-006): the token contract every style sets, the
contrast pairs it must pass, the typed registry and its error. Brand knows nothing of decks."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

COLOR = "color"
FONT = "fontFamily"
GRADIENT = "gradient"  # {stops: two or more #rrggbb, angle: degrees 0-360}
OPACITY = "opacity"  # a number from 0 to 1
# A font Office has on Windows and macOS: a key of FONT_METRICS.
OFFICE_FONT = "officeFont"

# Every token is required: the CSS custom property the page reads, and its type.
TOKENS: dict[str, str] = {
    "--bg": COLOR,  # slide background
    "--surface": COLOR,  # page surface behind the slides
    "--text": COLOR,
    "--muted": COLOR,
    "--accent": COLOR,  # marks and rules: the progress bar
    "--accent-text": COLOR,  # accent used as text: the cover kicker
    "--track": COLOR,  # hairline and progress track
    "--font-display": FONT,
    "--font-body": FONT,
    "--font-mono": FONT,  # code, kickers and counters
}

# The backdrop layers, in the order they are painted: the deeper field (a background colour, so
# CSS paints it under the images), the grid's lines, the glow (also painted as the beam), the
# vignette at the edges and the film grain over them. An opaque deep field must not hide the
# layers drawn over it from the contrast check.
BACKDROP_LAYERS: tuple[str, ...] = (
    "--deep",
    "--grid-line",
    "--glow",
    "--vignette",
    "--grain",
)

# Optional tokens: a style may set any of them, and src/styles/tokens.py (resolve_tokens) computes
# the ones it leaves out from the required tokens, so a style that sets none looks as before.
# Every colour is an opaque #rrggbb; translucency is carried only by the opacity numbers.
OPTIONAL_TOKENS: dict[str, str] = {
    "--bg-gradient": GRADIENT,  # the slide background
    "--card": COLOR,  # a card on the slide, painted at --card-opacity
    "--card-opacity": OPACITY,
    "--card-border": COLOR,
    "--inset": COLOR,  # a surface inside a card, for a number; at --inset-opacity
    "--inset-opacity": OPACITY,
    "--bar-gradient": GRADIENT,  # the one highlighted bar a slide rests on
    "--accent-fill": COLOR,  # a tint of the accent behind a lit box
    "--title": COLOR,
    "--tracker-passed": COLOR,  # progress tracker states
    "--tracker-current": COLOR,
    "--tracker-upcoming": COLOR,
    "--scrim": COLOR,  # the opaque dark surface laid on a picture
    "--scrim-text": COLOR,
    "--scrim-accent": COLOR,
    # A kind of thing on an architecture map (the layers layout): an edge and a tinted fill
    # per kind, bound to a slide's kinds by their order.
    **{f"--kind-{n}": COLOR for n in range(1, 5)},
    **{f"--kind-{n}-fill": COLOR for n in range(1, 5)},
    # Status marks (scorecard, options, execsummary, bricks rings): always paired with a glyph
    # and a word on the slide, so the meaning never rests on colour alone.
    "--positive": COLOR,
    "--warning": COLOR,
    "--danger": COLOR,
    # The font a PowerPoint file names for each font role (src/powerpoint/): one Office installs
    # on Windows and macOS, used because the style's own font is never embedded.
    "--font-display-fallback": OFFICE_FONT,
    "--font-body-fallback": OFFICE_FONT,
    "--font-mono-fallback": OFFICE_FONT,
    # The backdrop layers src/html/deck.css draws over --bg-gradient behind a slide, by the
    # backdrop its layout names (src/deck/contract.py, BACKDROPS). Each opacity is 0 unless a
    # style sets it, so a style that sets none draws no layer.
    **{
        token: kind
        for layer in BACKDROP_LAYERS
        for token, kind in ((layer, COLOR), (f"{layer}-opacity", OPACITY))
    },
}
# Each translucent surface and the opacity token it is painted at.
OPACITY_OF: dict[str, str] = {
    "--card": "--card-opacity",
    "--inset": "--inset-opacity",
    **{layer: f"{layer}-opacity" for layer in BACKDROP_LAYERS},
}


@dataclass(frozen=True)
class FontMetrics:
    """How much room a font's text takes, per em of its size, rounded up so a text measured
    with it never takes more room in Office: the advance of a narrow character (lowercase,
    digits, space, marks), of a wide one (capitals, ``m``, ``w``) and the line height."""

    average: float
    widest: float
    line: float


# The one definition of the Office fonts a style may name as its fallback, with their metrics
# (bold included); and the fallback of each font role when a style names none.
FONT_METRICS: dict[str, FontMetrics] = {
    "Arial": FontMetrics(average=0.6, widest=0.95, line=1.2),
    "Courier New": FontMetrics(average=0.61, widest=0.61, line=1.2),
}
OFFICE_FALLBACK: dict[str, str] = {
    "--font-display-fallback": "Arial",
    "--font-body-fallback": "Arial",
    "--font-mono-fallback": "Courier New",
}


@dataclass(frozen=True)
class TextRole:
    """How a kind of text is set. Drawn natively (the PowerPoint export): the font token of its
    role, the size it is set at, the smallest size it may take to fit its box, in points, and
    whether it is bold. On the page: ``share``, its size in percent of the slide's width, and
    ``floor``, the fewest pixels it takes in a small window."""

    font: str
    size: float
    min: float
    bold: bool = False
    share: float = field(kw_only=True)
    floor: int = field(kw_only=True)


# The one list of text roles and their sizes, for the page and the drawn slide alike, by the
# role a layout field plays. Drawn, text is set at the largest size from ``size`` down to ``min``
# that fits; below ``min`` it is a fit finding. On the page each role is the custom property
# ``--t-<role>`` (src/html/render.py), its share of the slide with no upper limit; a floor is the
# role's size on a 640-px-wide slide, never below 10px.
TEXT_ROLES: dict[str, TextRole] = {
    # a statement, a quote
    "display": TextRole("--font-display", 48, 28, bold=True, share=8.2, floor=53),
    "title": TextRole("--font-display", 36, 24, bold=True, share=5.4, floor=35),
    "kicker": TextRole("--font-mono", 14, 11, share=1.25, floor=10),
    # the line under a title
    "lede": TextRole("--font-body", 20, 14, share=2.25, floor=15),
    # a card's or column's name
    "heading": TextRole("--font-display", 18, 13, bold=True, share=3.5, floor=23),
    "body": TextRole("--font-body", 15, 11, share=1.75, floor=12),
    # tags, captions, a grid's small text
    "label": TextRole("--font-body", 11, 9, share=1.25, floor=10),
    # a slide's one hero figure; figures in a row or a card take display or title
    "number": TextRole("--font-display", 54, 28, bold=True, share=12, floor=77),
    "code": TextRole("--font-mono", 14, 10, share=1.25, floor=10),
}

# The one definition of the kind hues: the Okabe-Ito colour-blind-safe blue, orange, reddish
# purple and sky blue. src/styles/tokens.py turns each into a default edge and fill that read on
# the style's own background, light or dark; a style may set either token instead.
KIND_HUES: tuple[str, ...] = ("#0072B2", "#E69F00", "#CC79A7", "#56B4E9")
# The hue of each status token's default, from the same palette: bluish green, orange and
# vermillion. src/styles/tokens.py mixes each toward the text colour until it reads (ADR-008).
STATUS_HUES: dict[str, str] = {
    "--positive": "#009E73",
    "--warning": "#E69F00",
    "--danger": "#D55E00",
}

# (foreground, surface, required ratio): WCAG 1.4.3 for text, ADR-008 for accent, status and
# tracker marks. A pair on --bg, --card or --inset is judged at every --bg-gradient stop, at
# its lightest and its darkest backdrop point (the BACKDROP_LAYERS that lighten, or darken, the
# stop composited at their opacity), with the card and inset composited on top at theirs; a
# pair on --bar-gradient at every bar stop.
CONTRAST_PAIRS: tuple[tuple[str, str, float], ...] = (
    ("--text", "--bg", 4.5),
    ("--muted", "--bg", 4.5),
    ("--accent-text", "--bg", 4.5),
    ("--text", "--surface", 4.5),
    ("--muted", "--surface", 4.5),
    ("--accent-text", "--surface", 4.5),
    ("--accent", "--bg", 3.0),
    ("--text", "--card", 4.5),
    ("--muted", "--card", 4.5),
    ("--accent-text", "--card", 4.5),  # the card tag
    ("--text", "--inset", 4.5),
    ("--title", "--bg", 4.5),
    ("--title", "--card", 4.5),  # the card's own title
    # text on the bar and on an accent fill (the chosen tab pill): the contract has no
    # on-accent token, so paper text sits on the accent (ADR-008)
    ("--bg", "--bar-gradient", 4.5),
    ("--bg", "--accent", 4.5),  # also the number on the lit pipeline dot
    ("--text", "--accent-fill", 4.5),  # text in a lit box, as compare's right side
    ("--scrim-text", "--scrim", 4.5),
    ("--scrim-accent", "--scrim", 3.0),
    ("--tracker-passed", "--bg", 3.0),
    ("--tracker-current", "--bg", 3.0),
    ("--tracker-upcoming", "--bg", 3.0),
    *(
        pair
        for n in range(1, 5)
        for pair in (
            ("--text", f"--kind-{n}-fill", 4.5),  # cell text on a kind's tint
            (f"--kind-{n}", "--bg", 3.0),  # a kind's edge and legend swatch
        )
    ),
    *((token, on, 3.0) for token in STATUS_HUES for on in ("--bg", "--card")),
)


@dataclass(frozen=True)
class Scrim:
    """A translucent backing laid over a picture, and the colour of the marks on it."""

    backing: str
    alpha: float
    mark: str


# The page's one scrim (ADR-008): marks on a picture lie on it, so they read on a
# light and on a dark poster.
SCRIM = Scrim(backing="#000000", alpha=0.6, mark="#FFFFFF")
# The page's custom properties a layout may read besides TOKENS, set from SCRIM.
SCRIM_TOKENS = ("--scrim", "--scrim-mark")

Mode = Literal["light", "dark"]
MODES: tuple[Mode, ...] = ("light", "dark")

# The named places a layout puts a brand pack's marks; never a file name: the logo, a second
# logo and the square emblem the cover and closing slides draw large. The page carries a slot's
# mark as the CSS property ``--mark-<slot>`` of each style whose family has it, from the file
# of that style's mode.
MARK_SLOTS: tuple[str, ...] = ("primary", "secondary", "emblem")
BUILT_IN = "built-in"


class StyleError(Exception):
    """A style registry that cannot be used; the message names the style and the token, or
    the family and the missing variant."""


@dataclass(frozen=True)
class Gradient:
    """A linear gradient: two or more opaque stops, evenly spaced, at ``angle`` degrees."""

    stops: tuple[str, ...]
    angle: float


@dataclass(frozen=True)
class Style:
    """The required tokens, and the optional tokens the style sets (a colour as ``#rrggbb``,
    an opacity as a float, a gradient as a Gradient). Read both through resolve_tokens."""

    name: str
    tokens: Mapping[str, str]
    optional: Mapping[str, str | float | Gradient] = field(default_factory=dict)


@dataclass(frozen=True)
class FontFace:
    """An inlined ``@font-face``: its name, CSS font-weight and WOFF2 ``data:`` URI."""

    name: str
    weight: str
    uri: str


@dataclass(frozen=True)
class Family:
    """A family's light and dark style, its source (``built-in`` or a brand pack's name), its
    marks (slot -> mode -> ``data:`` URI) and fonts (token -> FontFace), inlined so the page is
    one file, and the signature line its pack draws at the foot of content slides."""

    name: str
    label: str
    light: str
    dark: str
    source: str = BUILT_IN
    marks: Mapping[str, Mapping[Mode, str]] = field(default_factory=dict)
    fonts: Mapping[str, FontFace] = field(default_factory=dict)
    footer: str | None = None


@dataclass(frozen=True)
class StyleRegistry:
    """Families in registry order, styles keyed by name, the style a deck starts in and the
    plain family, the one built-in family that travels beside a brand pack's families."""

    families: tuple[Family, ...]
    styles: Mapping[str, Style]
    default: str
    plain: str | None = None

    def names(self) -> list[str]:
        return sorted(self.styles)

    def get(self, name: str) -> Style:
        return self.styles[name]

    def family_of(self, name: str) -> tuple[Family, Mode]:
        for family in self.families:
            for mode in MODES:
                if getattr(family, mode) == name:
                    return family, mode
        raise KeyError(name)
