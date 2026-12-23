"""The style registry (src/styles/): every style is in one family, sets every contract token and
passes the contrast check, or loading it fails naming what is wrong."""

from pathlib import Path

import pytest
import yaml

from src.files import FileSystem
from src.html.render import style_css
from src.styles.colour import contrast_ratio, over
from src.styles.contract import SCRIM, TOKENS, Style, StyleError
from src.styles.contrast import check_contrast
from src.styles.registry import STYLES_PATH, load_styles

pytestmark = pytest.mark.unit

REGISTRY = Path("/styles/styles.yaml")


class FakeReader:
    """The registry's text, and the files beside it by name."""

    def __init__(self, text: str, files: dict[str, bytes] | None = None) -> None:
        self.text = text
        self.files = {REGISTRY.parent / n: data for n, data in (files or {}).items()}

    def read_text(self, path: Path) -> str:
        assert path == REGISTRY
        return self.text

    def read_bytes(self, path: Path) -> bytes:
        return self.files[path]

    def exists(self, path: Path) -> bool:
        return path in self.files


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
        ("atw", "atw-chart-room", "atw-deep-water"),
        ("neutral", "neutral-light", "neutral-dark"),
    ]
    assert registry.names() == sorted(registry.styles)
    assert {s for f in registry.families for s in (f.light, f.dark)} == set(
        registry.styles
    )
    assert registry.default == "atw-deep-water"
    for style in registry.styles.values():
        assert check_contrast(style) == []
    assert registry.family_of("neutral-light")[1] == "light"


@pytest.mark.parametrize("name", sorted(shipped()["styles"]))
def test_a_built_in_style_sets_every_contract_token(name: str) -> None:
    # Read as data, not through load_styles: a style missing a token fails its own row, not
    # the whole registry. Optional tokens have defaults and are not required.
    entry = shipped()["styles"][name]

    assert [token for token in TOKENS if token not in entry] == []


def test_contrast_uses_the_wcag_formula() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


def _without_token(data: dict) -> None:
    del data["styles"]["neutral-dark"]["--muted"]


def _extra_token(data: dict) -> None:
    data["styles"]["neutral-dark"]["--sparkle"] = "#FFFFFF"


def _short_hex(data: dict) -> None:
    data["styles"]["neutral-dark"]["--accent"] = "#fff"


def _empty_font(data: dict) -> None:
    data["styles"]["neutral-dark"]["--font-body"] = " "


def _css_in_font(data: dict) -> None:
    data["styles"]["neutral-dark"]["--font-body"] = "Inter; } body { color: red"


def _orphan_style(data: dict) -> None:
    data["styles"]["studio"] = dict(data["styles"]["neutral-dark"])


def _style_in_two(data: dict) -> None:
    data["families"]["neutral"]["dark"] = "atw-deep-water"
    del data["styles"]["neutral-dark"]


def _no_dark(data: dict) -> None:
    del data["families"]["neutral"]["dark"]


def _undefined_variant(data: dict) -> None:
    data["families"]["neutral"]["dark"] = "nope"


def _unknown_top_key(data: dict) -> None:
    data["themes"] = {}


def _unknown_family_key(data: dict) -> None:
    data["families"]["atw"]["sepia"] = "atw-deep-water"


def _unknown_default(data: dict) -> None:
    data["default"] = "nope"


def _low_text(data: dict) -> None:
    data["styles"]["neutral-light"]["--muted"] = "#AAAAAA"


def _low_accent(data: dict) -> None:
    data["styles"]["atw-chart-room"]["--accent"] = "#14B8A6"


CASES = [
    (_without_token, ["neutral-dark", "--muted is missing"]),
    (_extra_token, ["neutral-dark", "--sparkle is not in the contract"]),
    (_short_hex, ["neutral-dark", "--accent must be a #rrggbb colour"]),
    (_empty_font, ["neutral-dark", "--font-body must be a font-family stack"]),
    (_css_in_font, ["neutral-dark", "--font-body must be a font-family stack"]),
    (_orphan_style, ["studio: is in no family"]),
    (_style_in_two, ["atw-deep-water: is in two families (atw and neutral)"]),
    (_no_dark, ["neutral/dark: missing variant"]),
    (_undefined_variant, ["family neutral: dark style 'nope' is not defined"]),
    (_unknown_top_key, ["unknown key themes"]),
    (_unknown_family_key, ["family atw: unknown key sepia"]),
    (_unknown_default, ["default 'nope' is unknown; known styles: atw-chart-room"]),
    (_low_text, ["neutral-light: --muted on --bg is 2.32:1, needs 4.5:1"]),
    (
        _low_accent,
        [
            "atw-chart-room: --accent on --bg with --deep, --grid-line, --glow, --vignette",
            "--vignette is 1.38:1, needs 3:1",
        ],
    ),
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
    # chart-room teal was 4.27:1 there.
    style = load_styles(FileSystem()).get("atw-chart-room")
    tokens = {**style.tokens, "--accent-text": "#0B7A6E"}

    scrim = {"--scrim-accent": style.optional["--scrim-accent"]}

    failures = check_contrast(Style("old-teal", tokens, scrim))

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
    # The play mark is a mark (3:1); the duration and the note are text (4.5:1).
    for poster in ("#FFFFFF", "#000000"):
        backing = over(SCRIM.backing, SCRIM.alpha, poster)

        assert contrast_ratio(SCRIM.mark, backing) >= 4.5, poster


def test_the_page_sets_the_scrim_from_its_one_definition() -> None:
    css = style_css(load_styles(FileSystem()))

    assert (
        ":root { --scrim: rgb(0 0 0 / 0.6); --scrim-mark: #FFFFFF; }"
        in css.splitlines()
    )


# Fonts (src/styles/faces.py): the atw family carries its three brand font files (#98); neutral
# names none and shows system fonts.


def test_only_atw_carries_font_files_and_neutral_names_system_fonts() -> None:
    registry = load_styles(FileSystem())

    atw, neutral = registry.families
    assert set(atw.fonts) == {"--font-display", "--font-body", "--font-mono"}
    assert neutral.fonts == {}
    for name in ("neutral-light", "neutral-dark"):
        tokens = registry.get(name).tokens
        assert tokens["--font-display"].startswith("ui-sans-serif")
        assert tokens["--font-body"].startswith("ui-sans-serif")
        assert tokens["--font-mono"].startswith("ui-monospace")


def test_both_atw_styles_name_jetbrains_mono_first_and_fall_back_to_system_mono() -> (
    None
):
    registry = load_styles(FileSystem())

    for name in ("atw-deep-water", "atw-chart-room"):
        mono = registry.get(name).tokens["--font-mono"]
        assert mono.startswith('"JetBrains Mono", ui-monospace')
        assert mono.endswith("monospace")


def test_a_built_in_family_naming_a_font_file_beside_the_registry_inlines_it() -> None:
    data = shipped()
    data["families"]["atw"]["fonts"] = {
        "--font-body": {"file": "fonts/inter.woff2", "weight": "400 600"}
    }
    reader = FakeReader(
        yaml.safe_dump(data, sort_keys=False), {"fonts/inter.woff2": b"wOF2body"}
    )

    registry = load_styles(reader, REGISTRY)

    face = registry.families[0].fonts["--font-body"]
    assert (face.name, face.weight) == ("Inter", "400 600")
    assert face.uri.startswith("data:font/woff2;base64,")
    assert registry.families[1].fonts == {}
    css = style_css(registry)
    assert css.splitlines()[0].startswith(
        '@font-face { font-family: "Inter"; src: url('
    )
    assert css.count("@font-face") == 1


def test_a_built_in_font_file_that_is_missing_fails_naming_the_token() -> None:
    data = shipped()
    data["families"]["atw"]["fonts"] = {
        "--font-mono": {"file": "mono.woff2", "weight": 400}
    }

    with pytest.raises(StyleError) as caught:
        load(data)

    assert str(caught.value) == "fonts.--font-mono: mono.woff2: not found"
