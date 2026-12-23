"""Building a deck.yaml into one self-contained HTML file (`pitch build`: src/cli.py, src/html/),
by what the build does."""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml
from building import DECK, OUT, FakeFiles, build_text

from src.cli import main
from src.config import Settings
from src.deck import build as first_build
from src.deck.layouts import load_layouts
from src.files import FileSystem
from src.styles.contract import OPTIONAL_TOKENS, TOKENS, Gradient
from src.styles.registry import STYLES_PATH, load_styles
from src.styles.tokens import resolve_tokens

ROOT = Path(__file__).parents[2]
# Every layout and every style is named in a message or carried by the page: read from the
# layout folders and the registry, so that adding one changes no line here.
LAYOUT_NAMES = ", ".join(sorted(load_layouts(FileSystem())))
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
    assert f"{OUT} (2 slides)" in capsys.readouterr().out


def test_the_page_script_navigates_from_the_keyboard_and_shows_progress() -> None:
    _, files = build_text(TWO_COVERS)
    page = files.writes[OUT]

    keys = ("ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp", "PageUp", "PageDown")
    for key in (*keys, "Home", "End", "Space"):
        assert key in page
    for modifier in ("ctrlKey", "metaKey", "altKey"):
        assert modifier in page
    assert 'id="hud-bar"' in page
    assert '<span id="hud-count"' in page and "1 / 2" in page


def test_each_slide_is_a_section_with_its_number_and_title() -> None:
    _, files = build_text(TWO_COVERS)
    page = files.writes[OUT]

    assert '<main id="deck">' in page
    assert (
        '<section class="slide" id="slide-1" data-pattern="cover" data-backdrop="glow" '
        'data-title="Opening act" aria-label="Slide 1 of 2">'
    ) in page
    assert 'id="slide-2"' in page and 'aria-label="Slide 2 of 2"' in page
    assert '<h1 data-entrance="blur">Opening act</h1>' in page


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


SLIDE = "  - pattern: cover\n    title: A\n"


@pytest.mark.parametrize(
    ("deck_text", "message"),
    [
        ("meta:\n  title: ''\nslides:\n" + SLIDE, "meta: 'title' is required"),
        ("slides:\n" + SLIDE, "deck: 'meta' is required"),
        ("meta:\n  title: T\n", "deck: 'slides' is required"),
        ("meta:\n  title: T\nslides: []\n", "deck: 'slides' is required"),
        ("meta:\n  title: T\nslides: cover\n", "deck: 'slides' must be list"),
        (
            "meta:\n  title: T\nslides:\n" + SLIDE + "extra: 1\n",
            "deck: unknown field 'extra'",
        ),
        (
            "meta:\n  title: T\n  foo: nl\nslides:\n" + SLIDE,
            "meta: unknown field 'foo'",
        ),
        (
            "meta:\n  title: T\nslides:\n" + SLIDE + "    foo: x\n",
            "slide 1 (cover): unknown field 'foo'",
        ),
        (
            "meta:\n  title: T\nslides:\n  - pattern: gallery\n    title: A\n",
            f"slide 1: unknown pattern 'gallery'; known patterns: {LAYOUT_NAMES}",
        ),
        (
            "meta:\n  title: T\nslides:\n  - title: A\n",
            "slide 1: 'pattern' is required",
        ),
        (
            "meta:\n  title: T\nslides:\n  - pattern: [cover]\n    title: A\n",
            f"known patterns: {LAYOUT_NAMES}",
        ),
        (
            "meta:\n  title: T\nslides:\n  - pattern: cover\n",
            "slide 1 (cover): 'title' is required",
        ),
        (
            "meta:\n  title: T\nslides:\n  - pattern: cover\n    title: true\n",
            "slide 1 (cover): 'title' must be string",
        ),
        ("meta:\n  title: [T]\nslides:\n" + SLIDE, "meta: 'title' must be string"),
        ("meta: T\nslides:\n" + SLIDE, "deck: 'meta' must be map"),
        ("meta:\n  title: T\nslides:\n  - cover\n", "slide 1: 'slide' must be map"),
        ("- a\n- b\n", "deck: 'deck' must be map"),
        ("meta: [unclosed\n", "not valid YAML"),
        (
            "meta:\n  title: T\n  style: x\nslides:\n" + SLIDE,
            f"deck.yaml: meta.style 'x' is unknown; known styles: {STYLE_NAMES}",
        ),
        (
            "meta:\n  title: T\n  style: [x]\nslides:\n" + SLIDE,
            "meta: 'style' must be string",
        ),
    ],
    ids=[
        "empty title",
        "no meta",
        "no slides",
        "empty slides",
        "slides not a list",
        "unknown top-level key",
        "unknown meta key",
        "unknown slide key",
        "unknown pattern",
        "no pattern",
        "pattern not a string",
        "no slide title",
        "slide title not a string",
        "meta title not a string",
        "meta not a mapping",
        "slide not a mapping",
        "deck not a mapping",
        "invalid yaml",
        "unknown style",
        "style not a string",
    ],
)
def test_an_invalid_deck_fails_naming_the_field_and_writes_nothing(
    deck_text: str, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, files = build_text(deck_text)

    assert code == 1
    assert files.writes == {}
    err = capsys.readouterr().err
    assert err.startswith("deck.yaml: ")
    assert message in err


def test_the_real_filesystem_writes_build_deck_html_beside_the_deck(
    tmp_path: Path,
) -> None:
    deck = tmp_path / "talk" / "deck.yaml"
    deck.parent.mkdir()
    deck.write_text(TWO_COVERS, encoding="utf-8")

    assert main(["build", str(deck)]) == 0

    page = (tmp_path / "talk" / "build" / "deck.html").read_text(encoding="utf-8")
    assert "Closing act" in page


def test_a_deck_file_that_cannot_be_read_fails_with_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["build", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().err.startswith("missing.yaml: cannot be read")
    assert list(tmp_path.iterdir()) == []


def test_a_deck_file_that_is_not_utf8_fails_with_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    deck = tmp_path / "deck.yaml"
    deck.write_bytes(b"meta:\n  title: Caf\xe9 pitch\nslides:\n" + SLIDE.encode())

    assert main(["build", str(deck)]) == 1
    assert capsys.readouterr().err == "deck.yaml: is not UTF-8 text\n"
    assert list(tmp_path.iterdir()) == [deck]


def test_the_output_path_can_be_chosen(tmp_path: Path) -> None:
    files = FakeFiles({DECK: TWO_COVERS})
    out = tmp_path / "elsewhere.html"

    assert main(["build", str(DECK), "-o", str(out)], files) == 0
    assert list(files.writes) == [out]


# One command line: `pitch <verb>`; the first build command stays as another name for it.


def test_the_pitch_command_is_the_one_command_line() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert project["project"]["scripts"] == {"pitch": "src.cli:main"}


def test_the_first_build_command_builds_the_same_file_as_pitch_build(
    tmp_path: Path,
) -> None:
    """Takes about two seconds: it starts ``python -m src.deck.build`` in a process of its own,
    the only way to prove that the first command line still runs."""
    deck, first = tmp_path / "deck.yaml", tmp_path / "first.html"
    deck.write_text(TWO_COVERS, encoding="utf-8")
    assert main(["build", str(deck), "-o", str(tmp_path / "pitch.html")]) == 0

    run = subprocess.run(
        [sys.executable, "-m", "src.deck.build", str(deck), "-o", str(first)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert (run.returncode, run.stderr) == (0, "")
    assert run.stdout == f"wrote {first} (2 slides)\n"
    assert first.read_bytes() == (tmp_path / "pitch.html").read_bytes()
    # Called as a function it is the same command.
    assert first_build.main([str(deck), "-o", str(tmp_path / "called.html")]) == 0
    assert (tmp_path / "called.html").read_bytes() == first.read_bytes()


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


def test_the_page_css_uses_contract_tokens_only() -> None:
    css = (Path(__file__).parents[2] / "src/html/deck.css").read_text(encoding="utf-8")

    assert re.search(r"#[0-9A-Fa-f]{3,8}\b", css) is None
    assert "rgb" not in css and "hsl" not in css
    for prop in ("color", "background", "font-family"):
        for value in re.findall(rf"(?<![-\w]){prop}: ([^;]+);", css):
            assert value.startswith("var(--"), (prop, value)


def test_the_page_script_switches_family_mode_and_url_parameter() -> None:
    page = styled("atw-deep-water")
    script = page.split("<script>")[1]

    assert "s: () => setStyle(nextFamily(), mode)" in script
    assert "m: () => setStyle(family, mode === 'dark' ? 'light' : 'dark')" in script
    assert "e.key.toLowerCase()" in script
    assert "new URLSearchParams(location.search)" in script
    assert "params.get('style')" in script and "params.get('mode')" in script
    assert "document.documentElement.dataset.style = f[m]" in script
    assert "location.reload" not in script and "innerHTML" not in script
    # The look keys sit behind the same guard as navigation: modifiers and typing.
    guard = script.index("typing(e.target)) return;")
    assert guard < script.index("looksKeys[e.key.toLowerCase()]")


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


def test_the_library_deck_inlines_the_three_atw_faces_and_requests_nothing_from_outside(
    tmp_path: Path,
) -> None:
    # The atw family names three font files in the registry (#98); neutral names none.
    faces = load_styles(FileSystem()).families[0].fonts
    assert len(faces) == 3
    out = tmp_path / "deck.html"

    code = main(["build", str(ROOT / "src/library/deck.yaml"), "-o", str(out)])

    assert code == 0
    page = out.read_text(encoding="utf-8")
    rules = re.findall(r"@font-face \{[^}]*\}", page)
    assert len(rules) == 3
    for face in faces.values():
        [rule] = [r for r in rules if face.uri in r]
        assert 'src: url("data:font/woff2;base64,' in rule and 'format("woff2")' in rule
        assert f"font-weight: {face.weight};" in rule
        assert face.name and face.weight and face.uri.startswith("data:font/woff2")
    named = yaml.safe_load(Path(STYLES_PATH).read_text(encoding="utf-8"))
    for entry in named["families"]["atw"]["fonts"].values():
        licence = Path(STYLES_PATH).parent / entry["file"]
        assert licence.with_suffix(".OFL.txt").is_file()
    # What a page loads, as against a link the audience may follow (the closing slide's).
    loads = r"""(url\(|src=|<link[^>]*href=|@import\s*)["']?(https?:)?//"""
    assert not re.search(loads, page)
