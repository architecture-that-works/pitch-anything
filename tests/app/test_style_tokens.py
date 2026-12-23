"""Optional style tokens (src/styles/): a style may set a gradient page, translucent cards and
insets, a bar gradient, a title colour, tracker states and a scrim. Every token it leaves out is
computed from the required ones, and the contrast check judges what the audience sees: a
translucent surface composited over every background stop, at its lowest ratio. A layout's
own colours name tokens of the contract: the trend's axis, grid and end labels, the canvas's
fill and stroke."""

import re
from pathlib import Path

import pytest
import yaml

from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR
from src.files import FileSystem
from src.styles.colour import contrast_ratio, luminance, over
from src.styles.contract import (
    CONTRAST_PAIRS,
    KIND_HUES,
    OPTIONAL_TOKENS,
    STATUS_HUES,
    TOKENS,
    Gradient,
    Style,
    StyleError,
)
from src.styles.contrast import Point, check_contrast, evaluate
from src.styles.registry import load_styles
from src.styles.tokens import (
    KIND_TINT,
    backdrop_points,
    kind_edge,
    kind_fill,
    resolve_tokens,
)

pytestmark = pytest.mark.unit

GRADIENT = Path(__file__).parent / "fixtures" / "styles" / "gradient.yaml"
REGISTRY = Path("/styles/styles.yaml")
LIGHT, DARK = "#F6F4FB", "#C9C3E0"  # the fixture's background stops
# Card text that passes over the light stop and falls under 4.5:1 over the dark one; every
# other card pair is set to black so the text pair is the only finding.
LOW_TOKENS = {"--muted": "#000000", "--accent-text": "#000000"}
LOW_OPTIONAL = {"--card": "#6E6690", "--inset": "#FFFFFF", "--title": "#000000"}


class FakeReader:
    def __init__(self, text: str) -> None:
        self.text = text

    def read_text(self, path: Path) -> str:
        assert path == REGISTRY
        return self.text

    def read_bytes(self, path: Path) -> bytes:
        raise FileNotFoundError(path)

    def exists(self, path: Path) -> bool:
        return False


def fixture_data() -> dict:
    return yaml.safe_load(GRADIENT.read_text(encoding="utf-8"))


def load(data: dict):
    return load_styles(FakeReader(yaml.safe_dump(data, sort_keys=False)), REGISTRY)


def glow() -> Style:
    return load_styles(FileSystem(), GRADIENT).get("glow-light")


def low_contrast() -> Style:
    style = glow()
    return Style(
        "glow-low",
        {**style.tokens, **LOW_TOKENS},
        {**style.optional, **LOW_OPTIONAL},
    )


# Motion is the page's own (ADR-005): no token is named for a duration, an easing or an effect,
# and no style's resolved value names one.
MOTION_WORD = re.compile(r"motion|transition|animation|duration|ease")


@pytest.mark.parametrize(
    "style", sorted(load_styles(FileSystem()).styles), ids=lambda name: name
)
def test_no_style_token_sets_a_duration_easing_or_effect(style: str) -> None:
    resolved = resolve_tokens(load_styles(FileSystem()).get(style)).values

    for token in (*TOKENS, *OPTIONAL_TOKENS, *resolved):
        assert MOTION_WORD.search(token) is None, token
    for value in resolved.values():
        assert MOTION_WORD.search(str(value)) is None, value


def test_compositing_and_contrast_follow_wcag() -> None:
    assert over("#000000", 0.5, "#FFFFFF") == "#808080"
    assert over("#123456", 1.0, "#FFFFFF") == "#123456"
    assert over("#123456", 0.0, "#ABCDEF") == "#ABCDEF"
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)


# Every shipped style, by name and whether it is its family's dark one: read from the registry.
SHIPPED = [
    (name, mode == "dark")
    for family in load_styles(FileSystem()).families
    for mode, name in (("dark", family.dark), ("light", family.light))
]


@pytest.mark.parametrize(("name", "dark_page"), SHIPPED)
def test_every_default_is_computed_from_the_required_tokens(
    name: str, dark_page: bool
) -> None:
    # The required tokens of a shipped style, with none of its optional ones.
    style = Style(name, load_styles(FileSystem()).get(name).tokens)
    t = style.tokens
    # The scrim is the darker of page and text, its text the lighter.
    darker, lighter = (
        (t["--bg"], t["--text"]) if dark_page else (t["--text"], t["--bg"])
    )

    resolved = resolve_tokens(style).values

    assert list(resolved) == [*TOKENS, *OPTIONAL_TOKENS]
    assert {k: resolved[k] for k in TOKENS} == dict(t)
    # The status tokens are contract tokens (layouts may read them); their defaults are tested
    # on their own below.
    assert set(STATUS_HUES) <= set(OPTIONAL_TOKENS)
    computed = [k for k in OPTIONAL_TOKENS if k not in STATUS_HUES]
    assert {k: resolved[k] for k in computed if not k.startswith("--kind")} == {
        "--bg-gradient": Gradient((t["--bg"], t["--bg"]), 180.0),
        "--card": t["--surface"],
        "--card-opacity": 1.0,
        "--card-border": t["--track"],
        "--inset": t["--surface"],
        "--inset-opacity": 1.0,
        "--bar-gradient": Gradient((t["--accent"], t["--accent"]), 180.0),
        "--accent-fill": kind_fill(t["--accent"], t["--text"], t["--bg"]),
        "--title": t["--text"],
        "--tracker-passed": t["--muted"],
        "--tracker-current": t["--accent"],
        "--tracker-upcoming": t["--muted"],
        "--scrim": darker,
        "--scrim-text": lighter,
        "--scrim-accent": t["--accent"],
        "--font-display-fallback": "Arial",
        "--font-body-fallback": "Arial",
        "--font-mono-fallback": "Courier New",
        # No backdrop layer: each is painted at no opacity.
        "--grid-line": t["--track"],
        "--grid-line-opacity": 0.0,
        "--glow": t["--accent"],
        "--glow-opacity": 0.0,
        "--deep": darker,
        "--deep-opacity": 0.0,
        "--vignette": darker,
        "--vignette-opacity": 0.0,
        "--grain": t["--text"],
        "--grain-opacity": 0.0,
    }
    for n, hue in enumerate(KIND_HUES, 1):
        assert resolved[f"--kind-{n}"] == kind_edge(hue, t["--text"], (t["--bg"],))
        assert resolved[f"--kind-{n}-fill"] == kind_fill(hue, t["--text"], t["--bg"])


# Status tokens (#33): every shipped style sets its own; a style that leaves them out gets its
# hue mixed toward the text until it reads on the slide and on the card.


@pytest.mark.parametrize("name", [name for name, _ in SHIPPED])
def test_every_shipped_style_sets_each_status_token_and_it_reads(name: str) -> None:
    style = load_styles(FileSystem()).get(name)

    assert set(STATUS_HUES) <= set(style.optional)
    assert check_contrast(style) == []
    results = [r for r in evaluate(style) if r.fg in STATUS_HUES]
    assert {(r.fg, r.bg) for r in results} == {
        (token, surface) for token in STATUS_HUES for surface in ("--bg", "--card")
    }
    assert all(r.required == 3.0 for r in results)


def test_a_status_token_left_out_is_its_hue_made_to_read_on_slide_and_card() -> None:
    style = glow()
    t = style.tokens
    resolved = resolve_tokens(style)
    stops = resolved.gradient("--bg-gradient").stops
    cards = tuple(over("#FFFFFF", 0.85, stop) for stop in stops)

    assert not set(STATUS_HUES) & set(style.optional)
    for token, hue in STATUS_HUES.items():
        assert resolved.colour(token) == kind_edge(hue, t["--text"], (*stops, *cards))
    assert [f for f in check_contrast(style) if f.fg in STATUS_HUES] == []


@pytest.mark.parametrize("name", [name for name, _ in SHIPPED])
def test_a_shipped_style_without_status_tokens_gets_defaults_that_read(
    name: str,
) -> None:
    shipped = load_styles(FileSystem()).get(name)
    kept = {k: v for k, v in shipped.optional.items() if k not in STATUS_HUES}
    style = Style(name, shipped.tokens, kept)
    resolved = resolve_tokens(style)
    # Every stop, as it is and at its lightest and darkest backdrop point; and a card there.
    grounds = [
        shown
        for stop in resolved.gradient("--bg-gradient").stops
        for _, shown in backdrop_points(resolved, stop)
    ]
    card, alpha = resolved.colour("--card"), resolved.opacity("--card-opacity")
    backgrounds = (*grounds, *(over(card, alpha, ground) for ground in grounds))

    defaults = [resolved.colour(token) for token in STATUS_HUES]
    assert defaults == [
        kind_edge(hue, shipped.tokens["--text"], backgrounds)
        for hue in STATUS_HUES.values()
    ]
    assert len(set(defaults)) == len(STATUS_HUES)
    assert check_contrast(style) == []


def test_a_set_status_token_wins_and_is_checked() -> None:
    style = load_styles(FileSystem()).get("neutral-light")
    pale = Style(style.name, style.tokens, {"--danger": "#E0E0E0"})

    assert resolve_tokens(pale).colour("--danger") == "#E0E0E0"
    assert [str(f) for f in check_contrast(pale)] == [
        "--danger on --bg is 1.32:1, needs 3:1",
        "--danger on --card is 1.20:1, needs 3:1",
    ]


# Kind tokens (the layers layout): one edge and one tint per kind, from the Okabe-Ito hues.

KINDS = [f"--kind-{n}" for n in range(1, 5)]


@pytest.mark.parametrize("name", [name for name, _ in SHIPPED])
def test_kind_defaults_tint_the_background_and_pass_their_pairs(name: str) -> None:
    style = load_styles(FileSystem()).get(name)
    bg, text = style.tokens["--bg"], style.tokens["--text"]
    resolved = resolve_tokens(style)

    fills = [resolved.colour(f"{k}-fill") for k in KINDS]
    edges = [resolved.colour(k) for k in KINDS]
    assert len(set(fills)) == len(set(edges)) == 4
    for hue, fill, edge in zip(KIND_HUES, fills, edges, strict=True):
        assert fill != bg
        assert contrast_ratio(text, fill) >= 4.5
        assert contrast_ratio(edge, bg) >= 3.0


def test_a_kind_edge_stays_its_hue_where_it_already_reads() -> None:
    assert kind_edge("#0072B2", "#000000", ("#FFFFFF",)) == "#0072B2"
    orange = kind_edge("#E69F00", "#000000", ("#FFFFFF",))
    assert orange != "#E69F00"
    assert contrast_ratio(orange, "#FFFFFF") >= 3.0


def test_a_kind_edge_reads_on_every_background_stop() -> None:
    stops = ("#FFFFFF", "#C9C3E0")

    edge = kind_edge("#56B4E9", "#000000", stops)

    assert min(contrast_ratio(edge, s) for s in stops) >= 3.0


def test_a_kind_fill_lightens_its_tint_where_the_text_would_not_read() -> None:
    # Text with little headroom on the page: a full tint would pull it under 4.5:1.
    text, bg = "#6A6A6A", "#FFFFFF"

    full = over("#0072B2", KIND_TINT, bg)

    fill = kind_fill("#0072B2", text, bg)

    assert contrast_ratio(text, full) < 4.5
    assert contrast_ratio(text, fill) >= 4.5
    assert luminance(bg) > luminance(fill) > luminance(full)


def test_a_set_kind_token_wins_and_is_checked() -> None:
    style = load_styles(FileSystem()).get("neutral-light")
    chosen = Style(style.name, style.tokens, {"--kind-2-fill": "#FFF4D6"})
    pale = Style(style.name, style.tokens, {"--kind-1": "#E0E0E0"})

    assert resolve_tokens(chosen).colour("--kind-2-fill") == "#FFF4D6"
    assert [str(f) for f in check_contrast(pale)] == [
        "--kind-1 on --bg is 1.32:1, needs 3:1"
    ]


def test_a_set_token_wins_and_the_inset_defaults_to_the_set_card() -> None:
    style = load_styles(FileSystem()).get("neutral-light")
    chosen = Style(style.name, style.tokens, {"--card": "#FAFAFA"})

    resolved = resolve_tokens(chosen)

    assert resolved.colour("--card") == "#FAFAFA"
    assert resolved.colour("--inset") == "#FAFAFA"
    assert resolved.opacity("--inset-opacity") == 1.0


def test_the_gradient_fixture_builds_and_checks_card_text_at_every_stop() -> None:
    style = glow()

    assert resolve_tokens(style).gradient("--bg-gradient") == Gradient(
        (LIGHT, DARK), 135.0
    )
    assert style.optional["--card-opacity"] == 0.85
    card_text = [r for r in evaluate(style) if (r.fg, r.bg) == ("--text", "--card")]
    assert [r.point for r in card_text] == [
        Point("--bg-gradient", 1, LIGHT),
        Point("--bg-gradient", 2, DARK),
    ]
    assert [r.surface for r in card_text] == [
        over("#FFFFFF", 0.85, LIGHT),
        over("#FFFFFF", 0.85, DARK),
    ]
    assert check_contrast(style) == []


def test_every_new_pair_is_judged_on_the_surface_the_audience_sees() -> None:
    results = {(r.fg, r.bg, r.point): r for r in evaluate(glow())}
    stop2 = Point("--bg-gradient", 2, DARK)
    card = over("#FFFFFF", 0.85, DARK)

    assert results[("--text", "--inset", stop2)].surface == over("#EEEAF9", 0.9, card)
    assert results[("--title", "--bg", stop2)].surface == DARK
    bar = Point("--bar-gradient", 2, "#6A3FC9")
    assert results[("--bg", "--bar-gradient", bar)].surface == "#6A3FC9"
    scrim = results[("--scrim-accent", "--scrim", None)]
    assert (scrim.surface, scrim.required) == ("#1E1838", 3.0)
    for state in ("passed", "current", "upcoming"):
        assert results[(f"--tracker-{state}", "--bg", stop2)].required == 3.0


def test_card_text_under_4_5_at_one_stop_fails_naming_the_pair_and_the_stop() -> None:
    failures = check_contrast(low_contrast())

    assert len(failures) == 1
    assert (failures[0].fg, failures[0].bg) == ("--text", "--card")
    assert failures[0].point == Point("--bg-gradient", 2, DARK)
    assert str(failures[0]) == (
        "--text on --card over --bg-gradient stop 2 (#C9C3E0) is 4.19:1, needs 4.5:1"
    )


def test_a_low_pair_on_the_gradient_names_the_stop() -> None:
    style = glow()
    tokens = {**style.tokens, "--muted": "#8A84A6"}

    messages = [str(f) for f in check_contrast(Style("grey", tokens, style.optional))]

    assert messages[0].startswith("--muted on --bg-gradient stop 2 (#C9C3E0) is ")


def test_a_low_contrast_style_fails_loading_naming_style_pair_and_stop() -> None:
    data = fixture_data()
    data["styles"]["glow-light"].update({**LOW_TOKENS, **LOW_OPTIONAL})

    with pytest.raises(StyleError) as caught:
        load(data)

    assert str(caught.value) == (
        "glow-light: --text on --card over --bg-gradient stop 2 (#C9C3E0) "
        "is 4.19:1, needs 4.5:1"
    )


def _set(token: str, value: object):
    def change(data: dict) -> None:
        data["styles"]["glow-light"][token] = value

    change.__name__ = f"{token}={value!r}"
    return change


def _unknown_gradient_key(data: dict) -> None:
    data["styles"]["glow-light"]["--bg-gradient"]["kind"] = "radial"


BAD = [
    (_set("--sparkle", "#FFFFFF"), "token --sparkle is not in the contract"),
    (_set("--card-alpha", 0.5), "token --card-alpha is not in the contract"),
    (_set("--card", "#FFFFFF80"), "token --card must be a #rrggbb colour"),
    (_set("--scrim", 12), "token --scrim must be a #rrggbb colour"),
    (_set("--positive", "#0f0"), "token --positive must be a #rrggbb colour"),
    (_set("--card-opacity", 1.5), "token --card-opacity must be a number from 0 to 1"),
    (_set("--inset-opacity", -0.1), "--inset-opacity must be a number from 0 to 1"),
    (_set("--card-opacity", True), "token --card-opacity must be a number from 0 to 1"),
    (
        _set("--card-opacity", "0.5"),
        "token --card-opacity must be a number from 0 to 1",
    ),
    (
        _unknown_gradient_key,
        "--bg-gradient must be a mapping of exactly stops and angle",
    ),
    (_set("--bar-gradient", "#FFFFFF"), "--bar-gradient must be a mapping of exactly"),
    (
        _set("--bg-gradient", {"stops": ["#FFFFFF"], "angle": 0}),
        "--bg-gradient: stops must be a list of two or more colours",
    ),
    (
        _set("--bg-gradient", {"stops": ["#FFFFFF", "#fff"], "angle": 0}),
        "--bg-gradient: stop must be a #rrggbb colour, got '#fff'",
    ),
    (
        _set("--bg-gradient", {"stops": ["#FFFFFF", "#EEEEEE"], "angle": 361}),
        "--bg-gradient: angle must be a number from 0 to 360, got 361",
    ),
]


@pytest.mark.parametrize(
    ("break_it", "message"), BAD, ids=[case[0].__name__ for case in BAD]
)
def test_a_bad_optional_token_fails_naming_the_style_and_token(
    break_it, message: str
) -> None:
    data = fixture_data()
    break_it(data)

    with pytest.raises(StyleError) as caught:
        load(data)

    assert str(caught.value).startswith("glow-light: ")
    assert message in str(caught.value)


# Backdrops (#78): the layers a style paints behind a slide are judged with the slide. A pair on
# the slide is judged at every stop as it is and at its lightest and darkest backdrop point.

BACKDROP = {
    "--grid-line": "#FFFFFF",
    "--glow": "#60A5FA",
    "--deep": "#000000",
    "--vignette": "#000000",
    "--grain": "#FFFFFF",
}


def _dim_muted(optional: dict) -> Style:
    """neutral-dark with a --muted that passes on the plain slide with little to spare."""
    style = load_styles(FileSystem()).get("neutral-dark")
    return Style("dim", {**style.tokens, "--muted": "#8A8A93"}, optional)


def test_a_glow_that_brings_muted_under_4_5_is_one_finding_naming_the_glow() -> None:
    assert check_contrast(_dim_muted({})) == []

    failures = check_contrast(_dim_muted({"--glow": "#60A5FA", "--glow-opacity": 0.2}))

    assert [str(f) for f in failures] == [
        "--muted on --bg with --glow is 3.68:1, needs 4.5:1"
    ]
    assert failures[0].point == Point("--bg-gradient", None, "#18181B", ("--glow",))


def test_an_opaque_deep_field_does_not_hide_the_glow_painted_over_it() -> None:
    # On a light slide the deep field and the glow both darken it. The deep field is painted
    # first, under the glow, so the glow is still judged when the deep field is opaque.
    style = load_styles(FileSystem()).get("neutral-light")
    tokens = {**style.tokens, "--muted": "#6B6B73"}
    deep = {"--deep": "#FAFAFA", "--deep-opacity": 1}
    assert check_contrast(Style("dim", tokens, deep)) == []

    glow = {**deep, "--glow": "#2563EB", "--glow-opacity": 0.2}
    failures = check_contrast(Style("dim", tokens, glow))

    assert [str(f) for f in failures] == [
        "--muted on --bg with --deep, --glow is 3.83:1, needs 4.5:1"
    ]


def test_a_style_without_backdrop_opacity_is_judged_as_before() -> None:
    style = glow()
    unset = {**style.optional, **BACKDROP}

    resolved = resolve_tokens(style)

    assert all(resolved.opacity(f"{layer}-opacity") == 0.0 for layer in BACKDROP)
    assert evaluate(Style(style.name, style.tokens, unset)) == evaluate(style)
    assert all(r.point is None or not r.point.layers for r in evaluate(style))


def test_the_lightest_and_darkest_points_composite_the_layers_that_lighten_or_darken() -> (
    None
):
    style = glow()
    painted = {
        **style.optional,
        **BACKDROP,
        **{f"{layer}-opacity": 0.1 for layer in BACKDROP},
    }

    results = [
        r
        for r in evaluate(Style(style.name, style.tokens, painted))
        if (r.fg, r.bg) == ("--text", "--bg") and r.point and r.point.stop == 2
    ]

    lightest = over("#FFFFFF", 0.1, over("#FFFFFF", 0.1, DARK))
    darkest = over("#000000", 0.1, over("#60A5FA", 0.1, over("#000000", 0.1, DARK)))
    assert [(r.point.layers, r.surface) for r in results if r.point] == [
        ((), DARK),
        (("--grid-line", "--grain"), lightest),
        (("--deep", "--glow", "--vignette"), darkest),
    ]


# A layout's own colours: each a token of the contract.

BUILT_IN = {"atw-deep-water", "atw-chart-room", "neutral-dark", "neutral-light"}


def _trend_colours() -> dict[str, str]:
    css = (LAYOUTS_DIR / "trend" / "trend.html").read_text(encoding="utf-8")
    rules = re.findall(r"([^{}]+)\{([^}]*)\}", css.split("<style>")[1])
    return {
        selector.strip().split("\n")[-1].strip(): declaration
        for selector, declaration in rules
    }


def test_axis_grid_and_end_labels_take_their_colour_from_a_token() -> None:
    rules = _trend_colours()

    text = {
        ".trend-tick": "--muted",
        ".trend-end": "--muted",
        ".trend-end.focal": "--accent-text",
    }
    for selector, token in text.items():
        assert re.search(rf"(?<!-)color: var\({token}\)", rules[selector]), selector
        assert (token, "--bg", 4.5) in CONTRAST_PAIRS
    assert "stroke: var(--track)" in rules[".trend-grid"]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb", "".join(rules.values()))
    styles = load_styles(FileSystem())
    assert BUILT_IN <= set(styles.names())
    for name in BUILT_IN:
        assert check_contrast(styles.get(name)) == []


def canvas_values(key: str) -> list[str]:
    """The names the canvas contract allows for an element's ``key`` (fill, stroke)."""
    template = (LAYOUTS_DIR / "canvas" / "canvas.html").read_text(encoding="utf-8")
    contract, _ = split_contract("canvas", template)
    elements = next(f for f in contract.fields if f["name"] == "elements")
    return elements["items"][key]["values"]


@pytest.mark.parametrize("key", ["fill", "stroke"])
def test_every_fill_and_stroke_name_is_a_colour_token_of_the_style_contract(
    key: str,
) -> None:
    tokens = {**TOKENS, **OPTIONAL_TOKENS}
    for name in canvas_values(key):
        assert tokens.get(f"--{name}") == "color", (key, name)
