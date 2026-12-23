"""Building on the real file system: the page beside the deck, an unreadable or non-UTF-8 deck
as one line, and the library deck inlining its three faces. The page at a chosen path and the
first build command are proved in test_pitch_verbs.py."""

import re
from pathlib import Path

import pytest
import yaml
from test_build import ROOT, SLIDE, TWO_COVERS

from src.cli import main
from src.files import FileSystem
from src.styles.registry import STYLES_PATH, load_styles

pytestmark = pytest.mark.system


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
