"""The style registry (src/styles/): every style is in one family, sets every contract token and
passes the contrast check, or loading it fails naming what is wrong."""

from pathlib import Path

import pytest
import yaml

from src.files import FileSystem
from src.html.render import style_css
from src.styles.colour import contrast_ratio, over
from src.styles.contract import SCRIM, TOKENS, Scrim, Style, StyleError
from src.styles.contrast import check_contrast, check_scrim
from src.styles.registry import STYLES_PATH, load_styles

REGISTRY = Path("/styles/styles.yaml")


class FakeReader:
    def __init__(self, text: str) -> None:
        self.text = text

    def read_text(self, path: Path) -> str:
        assert path == REGISTRY
        return self.text


def shipped() -> dict:
    return yaml.safe_load(STYLES_PATH.read_text(encoding="utf-8"))


def load(data: dict):
    return load_styles(FakeReader(yaml.safe_dump(data, sort_keys=False)), REGISTRY)


def test_the_shipped_registry_holds_the_first_two_families_and_every_style_passes() -> (
    None
):
    registry = load_styles(FileSystem())

    # The families the first talks were written in stay; a new family is added beside them.
    assert [(f.name, f.light, f.dark) for f in registry.families][:2] == [
        ("atw", "atw-chartroom", "atw-night"),
        ("neutral", "neutral-light", "neutral-dark"),
    ]
    assert registry.names() == sorted(registry.styles)
    assert {s for f in registry.families for s in (f.light, f.dark)} == set(
        registry.styles
    )
    assert registry.default == "atw-night"
    for style in registry.styles.values():
        assert set(style.tokens) == set(TOKENS)
        assert check_contrast(style) == []
    assert registry.family_of("neutral-light")[1] == "light"


def test_the_atw_light_accent_is_teal_700() -> None:
    assert (
        load_styles(FileSystem()).get("atw-chartroom").tokens["--accent"] == "#0F766E"
    )


def test_contrast_uses_the_wcag_formula() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


def _without_token(data: dict) -> None:
    del data["styles"]["neutral-dark"]["--muted"]


def _extra_token(data: dict) -> None:
    data["styles"]["neutral-dark"]["--glow"] = "#FFFFFF"


def _short_hex(data: dict) -> None:
    data["styles"]["neutral-dark"]["--accent"] = "#fff"


def _empty_font(data: dict) -> None:
    data["styles"]["neutral-dark"]["--font-body"] = " "


def _css_in_font(data: dict) -> None:
    data["styles"]["neutral-dark"]["--font-body"] = "Inter; } body { color: red"


def _orphan_style(data: dict) -> None:
    data["styles"]["studio"] = dict(data["styles"]["neutral-dark"])


def _style_in_two(data: dict) -> None:
    data["families"]["neutral"]["dark"] = "atw-night"
    del data["styles"]["neutral-dark"]


def _no_dark(data: dict) -> None:
    del data["families"]["neutral"]["dark"]


def _undefined_variant(data: dict) -> None:
    data["families"]["neutral"]["dark"] = "nope"


def _unknown_top_key(data: dict) -> None:
    data["themes"] = {}


def _unknown_family_key(data: dict) -> None:
    data["families"]["atw"]["sepia"] = "atw-night"


def _unknown_default(data: dict) -> None:
    data["default"] = "nope"


def _low_text(data: dict) -> None:
    data["styles"]["neutral-light"]["--muted"] = "#AAAAAA"


def _low_accent(data: dict) -> None:
    data["styles"]["atw-chartroom"]["--accent"] = "#14B8A6"


CASES = [
    (_without_token, ["neutral-dark", "--muted is missing"]),
    (_extra_token, ["neutral-dark", "--glow is not in the contract"]),
    (_short_hex, ["neutral-dark", "--accent must be a #rrggbb colour"]),
    (_empty_font, ["neutral-dark", "--font-body must be a font-family stack"]),
    (_css_in_font, ["neutral-dark", "--font-body must be a font-family stack"]),
    (_orphan_style, ["studio: is in no family"]),
    (_style_in_two, ["atw-night: is in two families (atw and neutral)"]),
    (_no_dark, ["neutral/dark: missing variant"]),
    (_undefined_variant, ["family neutral: dark style 'nope' is not defined"]),
    (_unknown_top_key, ["unknown key themes"]),
    (_unknown_family_key, ["family atw: unknown key sepia"]),
    (_unknown_default, ["default 'nope' is unknown; known styles: atw-chartroom"]),
    (_low_text, ["neutral-light: --muted on --bg is 2.32:1, needs 4.5:1"]),
    (_low_accent, ["atw-chartroom: --accent on --bg is 2.28:1, needs 3:1"]),
]


@pytest.mark.parametrize(
    ("break_it", "parts"), CASES, ids=[c[0].__name__.strip("_") for c in CASES]
)
def test_a_bad_registry_fails_naming_the_style_and_token(break_it, parts) -> None:
    data = shipped()
    break_it(data)

    with pytest.raises(StyleError) as caught:
        load(data)

    for part in parts:
        assert part in str(caught.value)


def test_a_failing_pair_names_both_tokens_and_both_ratios() -> None:
    tokens = dict(load_styles(FileSystem()).get("neutral-light").tokens)
    tokens["--text"] = "#BBBBBB"

    failure = check_contrast(Style("grey", tokens))[0]

    assert (failure.fg, failure.bg, failure.required) == ("--text", "--bg", 4.5)
    assert failure.ratio < 4.5


def test_accent_text_on_the_surface_and_the_card_must_pass_as_text() -> None:
    # The card tag sets --accent-text on the card, which defaults to --surface; the old
    # chartroom teal was 4.27:1 there.
    tokens = dict(load_styles(FileSystem()).get("atw-chartroom").tokens)
    tokens["--accent-text"] = "#0B7A6E"

    failures = check_contrast(Style("old-teal", tokens))

    assert [(f.fg, f.bg, f.required) for f in failures] == [
        ("--accent-text", "--surface", 4.5),
        ("--accent-text", "--card", 4.5),
    ]


@pytest.mark.parametrize("text", ["- a\n", "default: [unclosed\n", "styles: {}\n"])
def test_a_registry_of_the_wrong_shape_fails(text: str) -> None:
    with pytest.raises(StyleError):
        load_styles(FakeReader(text), REGISTRY)


# The page's scrim: the demo marks lie on it over any poster (ADR-008).


def test_the_scrim_marks_pass_on_a_white_and_on_a_black_poster() -> None:
    assert check_scrim(SCRIM, ("#FFFFFF", "#000000")) == []


def test_a_scrim_too_faint_for_a_white_poster_fails_naming_each_mark() -> None:
    failures = check_scrim(Scrim(backing="#000000", alpha=0.1, mark="#FFFFFF"))

    assert [(f.fg, f.bg, f.required) for f in failures] == [
        ("play mark", "the scrim on #FFFFFF", 3.0),
        ("scrim text", "the scrim on #FFFFFF", 4.5),
    ]


def test_the_scrim_is_composited_onto_the_poster() -> None:
    assert over("#000000", 0.6, "#FFFFFF") == "#666666"
    assert over("#000000", 0.6, "#000000") == "#000000"


def test_the_page_sets_the_scrim_from_its_one_definition() -> None:
    css = style_css(load_styles(FileSystem()))

    assert css.splitlines()[0] == (
        ":root { --scrim: rgb(0 0 0 / 0.6); --scrim-mark: #FFFFFF; }"
    )
