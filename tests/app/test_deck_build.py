"""Building a deck.yaml into one self-contained HTML file (src/deck/), by what the build does."""

from pathlib import Path

import pytest

from src.deck.build import main
from src.deck.files import FileSystem

DECK = Path("/decks/deck.yaml")
OUT = Path("/decks/build/deck.html")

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


class FakeFiles:
    """The deck text in memory, writes recorded; the engine's own assets come from disk."""

    def __init__(self, files: dict[Path, str]) -> None:
        self.files = files
        self.writes: dict[Path, str] = {}

    def read_text(self, path: Path) -> str:
        if path in self.files:
            return self.files[path]
        return FileSystem().read_text(path)

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        return FileSystem().list_names(folder, suffix)

    def write_text(self, path: Path, text: str) -> None:
        self.writes[path] = text


def build(deck_text: str) -> tuple[int, FakeFiles]:
    files = FakeFiles({DECK: deck_text})
    return main([str(DECK)], files), files


def test_a_two_slide_deck_builds_into_one_offline_html_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = build(TWO_COVERS)

    assert code == 0
    assert list(files.writes) == [OUT]
    page = files.writes[OUT]
    assert page.startswith("<!doctype html>")
    assert '<html lang="en">' in page
    assert "<title>Quarterly pitch</title>" in page
    assert "Opening act" in page and "Closing act" in page
    assert "<style>" in page and "<script>" in page
    assert "<!-- contract" not in page
    assert "http://" not in page and "https://" not in page
    assert f"{OUT} (2 slides)" in capsys.readouterr().out


def test_the_page_script_navigates_from_the_keyboard_and_shows_progress() -> None:
    _, files = build(TWO_COVERS)
    page = files.writes[OUT]

    keys = ("ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp", "PageUp", "PageDown")
    for key in (*keys, "Home", "End", "Space"):
        assert key in page
    for modifier in ("ctrlKey", "metaKey", "altKey"):
        assert modifier in page
    assert 'id="hud-bar"' in page
    assert '<span id="hud-count"' in page and "1 / 2" in page


def test_each_slide_is_a_section_with_its_number_and_title() -> None:
    _, files = build(TWO_COVERS)
    page = files.writes[OUT]

    assert '<main id="deck">' in page
    assert (
        '<section class="slide" id="slide-1" data-pattern="cover" '
        'data-title="Opening act" aria-label="Slide 1 of 2">'
    ) in page
    assert 'id="slide-2"' in page and 'aria-label="Slide 2 of 2"' in page
    assert "<h1>Opening act</h1>" in page


def test_optional_cover_fields_render_only_when_present() -> None:
    _, files = build(TWO_COVERS)
    first, second = files.writes[OUT].split('id="slide-2"')

    assert '<p class="kicker">Q3</p>' in first
    assert '<p class="lead">Where we stand</p>' in first
    assert '<p class="byline">The team</p>' in first
    for cls in ("kicker", "lead", "byline"):
        assert f'class="{cls}"' not in second


def test_slide_text_is_html_escaped() -> None:
    deck = TWO_COVERS.replace("Opening act", "<b>Bold & co</b>")
    _, files = build(deck)
    page = files.writes[OUT]

    assert "<b>Bold" not in page
    assert "&lt;b&gt;Bold &amp; co&lt;/b&gt;" in page


def test_a_deck_without_meta_title_fails_and_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = build("meta: {}\nslides:\n  - pattern: cover\n    title: A\n")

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
            (
                "slide 1: unknown pattern 'gallery'; known patterns: agenda, cards, "
                "chapter, closing, compare, cover, quote, split, statement, stats, timeline"
            ),
        ),
        (
            "meta:\n  title: T\nslides:\n  - title: A\n",
            "slide 1: 'pattern' is required",
        ),
        (
            "meta:\n  title: T\nslides:\n  - pattern: [cover]\n    title: A\n",
            "known patterns: agenda, cards",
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
    ],
)
def test_an_invalid_deck_fails_naming_the_field_and_writes_nothing(
    deck_text: str, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, files = build(deck_text)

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

    assert main([str(deck)]) == 0

    page = (tmp_path / "talk" / "build" / "deck.html").read_text(encoding="utf-8")
    assert "Closing act" in page


def test_a_deck_file_that_cannot_be_read_fails_with_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().err.startswith("missing.yaml: cannot be read")
    assert list(tmp_path.iterdir()) == []


def test_a_deck_file_that_is_not_utf8_fails_with_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    deck = tmp_path / "deck.yaml"
    deck.write_bytes(b"meta:\n  title: Caf\xe9 pitch\nslides:\n" + SLIDE.encode())

    assert main([str(deck)]) == 1
    assert capsys.readouterr().err == "deck.yaml: is not UTF-8 text\n"
    assert list(tmp_path.iterdir()) == [deck]


def test_the_output_path_can_be_chosen(tmp_path: Path) -> None:
    files = FakeFiles({DECK: TWO_COVERS})
    out = tmp_path / "elsewhere.html"

    assert main([str(DECK), "-o", str(out)], files) == 0
    assert list(files.writes) == [out]
