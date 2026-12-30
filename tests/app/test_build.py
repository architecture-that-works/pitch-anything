"""Building a deck.yaml into one self-contained HTML file (`pitch build`: src/cli.py, src/html/),
by what the build does."""

import json
import re
from pathlib import Path

import pytest
import yaml
from building import (
    DECK,
    OUT,
    FakeFiles,
    build_at,
    build_text,
    default_deck,
    sections,
    single,
)

from src.cli import main
from src.config import Settings
from src.deck.layouts import LAYOUTS_DIR
from src.deck.library import DEFAULT_DECK
from src.files import FileSystem
from src.html.reading_copy import load_reading_script, reading_copy
from src.styles.contract import OPTIONAL_TOKENS, TOKENS, Gradient
from src.styles.registry import STYLES_PATH, load_styles
from src.styles.tokens import resolve_tokens

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[2]
# Every style is named in a message or carried by the page: read from the registry, so that
# adding one changes no line here.
STYLES = load_styles(FileSystem())
STYLE_NAMES = ", ".join(sorted(STYLES.styles))

TWO_COVERS = """\
meta:
  title: Quarterly pitch
slides:
  - pattern: cover
    title: Opening act
    kicker: Q3
    subtitle: Where we stand
    byline: The team
  - pattern: cover
    title: Closing act
"""


def test_a_two_slide_deck_builds_into_one_offline_html_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = build_text(TWO_COVERS)

    assert code == 0
    assert list(files.writes) == [OUT]
    page = files.writes[OUT]
    assert page.startswith("<!doctype html>")
    assert '<html lang="en" data-style="atw-deep-water">' in page
    assert "<title>Quarterly pitch</title>" in page
    assert "Opening act" in page and "Closing act" in page
    assert "<style>" in page and "<script>" in page
    assert "<!-- contract" not in page
    assert "http://" not in page and "https://" not in page
    assert '<span id="hud-count"' in page and "1 / 2" in page
    assert f"{OUT} (2 slides)" in capsys.readouterr().out


def test_a_built_page_does_not_contain_the_reading_script() -> None:
    script = load_reading_script(FileSystem())
    _, files = build_text(TWO_COVERS)
    page = files.writes[OUT]

    assert script not in page
    assert "method: 'POST'" in script and "method: 'POST'" not in page
    assert "unfitTexts" in script and "unfitTexts" not in page
    assert script in reading_copy(page, script)


def test_each_slide_is_a_section_with_its_number_and_title() -> None:
    _, files = build_text(TWO_COVERS)
    page = files.writes[OUT]

    assert '<main id="deck">' in page
    assert (
        '<section class="slide" id="slide-1" data-pattern="cover" data-backdrop="glow" '
        'data-title="Opening act" aria-label="Slide 1 of 2">'
    ) in page
    assert 'id="slide-2"' in page and 'aria-label="Slide 2 of 2"' in page
    assert '<h1 data-slide-title data-entrance="blur">Opening act</h1>' in page


def test_optional_cover_fields_render_only_when_present() -> None:
    _, files = build_text(TWO_COVERS)
    first, second = files.writes[OUT].split('id="slide-2"')

    assert '<p class="kicker">Q3</p>' in first
    assert '<p class="lead">Where we stand</p>' in first
    assert '<p class="byline">The team</p>' in first
    for cls in ("kicker", "lead", "byline"):
        assert f'class="{cls}"' not in second


def test_slide_text_is_html_escaped() -> None:
    deck = TWO_COVERS.replace("Opening act", "<b>Bold & co</b>")
    _, files = build_text(deck)
    page = files.writes[OUT]

    assert "<b>Bold" not in page
    assert "&lt;b&gt;Bold &amp; co&lt;/b&gt;" in page


def test_a_deck_without_meta_title_fails_and_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = build_text("meta: {}\nslides:\n  - pattern: cover\n    title: A\n")

    assert code != 0
    assert files.writes == {}
    assert capsys.readouterr().err == "deck.yaml: meta: 'title' is required\n"


# One command line: `pitch <verb>`.


COVER = """\
meta:
  title: Styled pitch
  style: {style}
slides:
  - pattern: cover
    title: One look, four styles
    kicker: Brand
    byline: The team
"""


def styled(style: str) -> str:
    code, files = build_text(COVER.format(style=style))
    assert code == 0
    return files.writes[OUT]


def test_a_built_deck_holds_every_style_and_starts_in_meta_style() -> None:
    page = styled("neutral-light")

    assert '<html lang="en" data-style="neutral-light">' in page
    blocks = dict(re.findall(r':root\[data-style="([a-z-]+)"\] \{([^}]*)\}', page))
    assert sorted(blocks) == sorted(STYLES.styles)
    for body in blocks.values():
        for token in (*TOKENS, *OPTIONAL_TOKENS):
            assert f"{token}: " in body
    data = re.search(
        r'<script type="application/json" id="deck-styles">(.*?)</script>', page
    )
    assert data is not None
    looks = json.loads(data.group(1))
    assert [(f["name"], f["light"], f["dark"]) for f in looks["families"]] == [
        (f.name, f.light, f.dark) for f in STYLES.families
    ]
    assert looks["start"] == {"family": "neutral", "mode": "light"}


def test_slide_markup_is_identical_whichever_style_the_deck_starts_in() -> None:
    pages = [styled(s) for s in ("atw-deep-water", "neutral-light", "neutral-dark")]

    assert slides(pages[0]) == slides(pages[1]) == slides(pages[2])
    assert "One look, four styles" in slides(pages[0])
    assert (
        styled("atw-deep-water")
        == build_text(COVER.replace("  style: {style}\n", ""))[1].writes[OUT]
    )


def test_a_bad_style_registry_fails_the_build_and_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    broken = STYLES_PATH.read_text(encoding="utf-8").replace(
        '    --muted: "#374151"\n', ""
    )
    files = FakeFiles({DECK: TWO_COVERS, STYLES_PATH: broken})

    assert main(["build", str(DECK)], files) == 1
    assert files.writes == {}
    assert capsys.readouterr().err == "neutral-light: token --muted is missing\n"


# The start style setting (src/config.py; the order is src/deck/loader.py, start_style).


def build_with(deck_text: str, config: Settings) -> tuple[int, FakeFiles]:
    files = FakeFiles({DECK: deck_text})
    return main(["build", str(DECK)], files, config), files


def test_the_start_style_setting_starts_a_deck_that_names_no_style() -> None:
    code, files = build_with(TWO_COVERS, Settings(start_style="neutral-light"))

    assert code == 0
    assert '<html lang="en" data-style="neutral-light">' in files.writes[OUT]
    # meta.style still comes first.
    _, files = build_with(
        COVER.format(style="neutral-dark"), Settings(start_style="neutral-light")
    )
    assert '<html lang="en" data-style="neutral-dark">' in files.writes[OUT]


def test_without_the_setting_a_deck_starts_in_the_registry_default() -> None:
    code, files = build_with(TWO_COVERS, Settings())

    assert code == 0
    assert f'<html lang="en" data-style="{STYLES.default}">' in files.writes[OUT]


@pytest.mark.parametrize(
    "deck", [TWO_COVERS, COVER.format(style="neutral-dark")], ids=["no", "own style"]
)
def test_an_unknown_start_style_fails_with_one_line_and_writes_nothing(
    deck: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, files = build_with(deck, Settings(start_style="nope"))

    assert code == 1
    assert files.writes == {}
    assert capsys.readouterr().err == (
        f"start_style 'nope' is unknown; known styles: {STYLE_NAMES}\n"
    )


GRADIENT_STYLES = Path(__file__).parent / "fixtures" / "styles" / "gradient.yaml"
GLOW = COVER.format(style="glow-light")


def build_with_styles(deck_text: str, styles_text: str) -> tuple[int, FakeFiles]:
    files = FakeFiles({DECK: deck_text, STYLES_PATH: styles_text})
    return main(["build", str(DECK)], files), files


def slides(page: str) -> str:
    return page[page.index('<main id="deck">') : page.index("</main>")]


def _yaml_value(value: object) -> object:
    if isinstance(value, Gradient):
        return {"stops": list(value.stops), "angle": value.angle}
    return value


def test_setting_every_optional_token_to_its_default_changes_nothing() -> None:
    data = yaml.safe_load(STYLES_PATH.read_text(encoding="utf-8"))
    for style in load_styles(FileSystem()).styles.values():
        resolved = resolve_tokens(style).values
        data["styles"][style.name].update(
            {token: _yaml_value(resolved[token]) for token in OPTIONAL_TOKENS}
        )
    explicit = yaml.safe_dump(data, sort_keys=False)

    code, files = build_with_styles(COVER.format(style="atw-deep-water"), explicit)

    assert code == 0
    assert files.writes[OUT] == styled("atw-deep-water")


def test_the_gradient_fixture_deck_has_the_same_slide_markup_as_a_plain_one() -> None:
    fixture = GRADIENT_STYLES.read_text(encoding="utf-8")
    code, files = build_with_styles(GLOW, fixture)
    plain = yaml.safe_load(fixture)
    for token in OPTIONAL_TOKENS:
        plain["styles"]["glow-light"].pop(token, None)
    plain_code, plain_files = build_with_styles(GLOW, yaml.safe_dump(plain))

    assert (code, plain_code) == (0, 0)
    page = files.writes[OUT]
    assert slides(page) == slides(plain_files.writes[OUT])
    glow = re.search(r':root\[data-style="glow-light"\] \{([^}]*)\}', page)
    assert glow is not None
    assert "--bg-gradient: linear-gradient(135deg, #F6F4FB, #C9C3E0);" in glow.group(1)
    assert "--bar-gradient: linear-gradient(90deg, #4B2FA8, #6A3FC9);" in glow.group(1)
    assert "--card: rgb(255 255 255 / 0.85);" in glow.group(1)
    assert "--card-opacity: 0.85;" in glow.group(1)
    assert "--inset: rgb(238 234 249 / 0.9);" in glow.group(1)


def test_a_style_failing_contrast_on_a_gradient_fails_the_build(
    capsys: pytest.CaptureFixture[str],
) -> None:
    data = yaml.safe_load(GRADIENT_STYLES.read_text(encoding="utf-8"))
    data["styles"]["glow-light"]["--card"] = "#6E6690"

    code, files = build_with_styles(GLOW, yaml.safe_dump(data))

    assert code == 1
    assert files.writes == {}
    err = capsys.readouterr().err
    assert err.startswith(
        "glow-light: --text on --card over --bg-gradient stop 2 (#C9C3E0) is "
    )
    # One line per failing pair, each naming the style.
    lines = err.splitlines()
    assert len(lines) == 4
    assert all(line.startswith("glow-light: --") for line in lines)


# Backdrops (#78): each slide carries the backdrop its layout names, and the page draws it from
# the style's backdrop tokens.

PAINTED_WITH = {"glow": "--glow", "beam": "--glow", "deep": "--deep"}


@pytest.mark.parametrize(
    ("layout", "backdrop"), [("cover", "glow"), ("quote", "beam"), ("agenda", "deep")]
)
def test_an_example_built_in_atw_deep_water_carries_its_layouts_backdrop(
    layout: str, backdrop: str
) -> None:
    example = ROOT / "src" / "layouts" / layout / "example.yaml"
    deck = yaml.safe_load(example.read_text(encoding="utf-8"))
    deck["meta"]["style"] = "atw-deep-water"

    code, files = build_text(yaml.safe_dump(deck))

    assert code == 0
    page = files.writes[OUT]
    assert f'data-pattern="{layout}" data-backdrop="{backdrop}"' in page
    rule = re.search(
        rf'\.slide\[data-backdrop="{backdrop}"\]::before \{{([^}}]*)\}}', page
    )
    assert rule is not None
    assert f"var({PAINTED_WITH[backdrop]})" in rule.group(1)
    deep_water = re.search(r':root\[data-style="atw-deep-water"\] \{([^}]*)\}', page)
    assert deep_water is not None
    for token in ("--grid-line", "--glow", "--vignette", "--grain"):
        value = re.search(rf"{token}: ([^;]+);", deep_water.group(1))
        assert value is not None and value.group(1).startswith("rgb("), token
        assert not value.group(1).endswith("/ 0)"), token
    deep = load_styles(FileSystem()).get("atw-deep-water").optional["--deep"]
    assert f"--deep: {deep};" in deep_water.group(1)


# The default deck and the examples built at their own paths, so the pictures they name are read
# beside them on disk.


def test_a_slide_without_a_title_has_no_title_attribute() -> None:
    _, files = build_at(DEFAULT_DECK, default_deck())
    page = files.writes[OUT]
    by_layout = {s.split('data-pattern="')[1].split('"')[0]: s for s in sections(page)}

    for layout in ("quote", "statement"):
        assert "data-title" not in by_layout[layout].split(">")[0]
    cards = next(s for s in default_deck()["slides"] if s["pattern"] == "cards")
    assert f'data-title="{cards["title"]}"' in by_layout["cards"]


def test_layout_text_in_records_is_html_escaped() -> None:
    deck = default_deck()
    slides = {s["pattern"]: s for s in deck["slides"]}
    slides["cards"]["cards"][0]["title"] = "<b>Bold & co</b>"
    slides["closing"]["links"][0]["url"] = 'https://example.org/?a=1&b="2"'

    _, files = build_at(DEFAULT_DECK, deck)
    page = files.writes[OUT]

    assert "<b>Bold" not in page
    assert "&lt;b&gt;Bold &amp; co&lt;/b&gt;" in page
    assert 'href="https://example.org/?a=1&amp;b=&#34;2&#34;"' in page


def test_only_the_layouts_a_deck_uses_ship_their_css() -> None:
    def page_of(name: str) -> str:
        _, files = build_at(LAYOUTS_DIR / name / "example.yaml", single(name))
        return files.writes[OUT]

    covers, cards = page_of("cover"), page_of("cards")

    assert ".cover {" in covers and ".card {" not in covers and ".head {" not in covers
    assert ".card {" in cards and ".head {" in cards and ".cover {" not in cards
    assert cards.count(".head {") == 1
    assert "<style>" not in cards.split("<body")[1]
