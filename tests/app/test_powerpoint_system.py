"""The PowerPoint export on the real file system: an existing file is never overwritten, the
file interface creates bytes and tells whether a path exists, the start style may name a
brand pack's style, the canvas example exports with its two arrows through `pitch pptx`, and
the default deck keeps the four finished layouts' drawings."""

from pathlib import Path

import pytest
from building import CANVAS_EXAMPLE, DECK, FakeFiles
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from test_brand_packs import DARK, write_pack
from test_powerpoint import COVER, FILES, OUT, accent_of

from src.cli import main
from src.config import Settings
from src.deck.library import DEFAULT_DECK
from src.powerpoint.drawings import items, words
from src.powerpoint.export import DRAWINGS

pytestmark = pytest.mark.system


def test_an_existing_file_is_never_overwritten(tmp_path: Path) -> None:
    deck = tmp_path / "deck.yaml"
    deck.write_text(COVER, encoding="utf-8")
    out = tmp_path / "deck.pptx"
    args = ["pptx", str(deck), "--style", "atw-deep-water", "-o", str(out)]
    assert main(args) == 0
    before = out.read_bytes()

    assert main(args) == 1
    assert out.read_bytes() == before


def test_files_create_bytes_and_tell_whether_a_path_exists(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "out.pptx"
    assert not FILES.exists(path)

    FILES.create_bytes(path, b"PK")

    assert FILES.exists(path) and FILES.read_bytes(path) == b"PK"
    with pytest.raises(FileExistsError):
        FILES.create_bytes(path, b"other")
    assert FILES.read_bytes(path) == b"PK"


def test_the_setting_may_name_a_style_of_a_brand_pack(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "packs")
    fake = FakeFiles({DECK: COVER})
    config = Settings(brand_packs=[pack], start_style="fernhollow-dark")

    assert main(["pptx", str(DECK), "-o", str(OUT)], fake, config) == 0
    assert accent_of(fake.binary[OUT]) == DARK["--accent-text"].upper()


def test_pitch_pptx_exports_the_example_with_its_two_arrows(tmp_path: Path) -> None:
    out = tmp_path / "canvas.pptx"

    assert main(["pptx", str(CANVAS_EXAMPLE), "-o", str(out)]) == 0
    shapes = list(Presentation(str(out)).slides[0].shapes)
    lines = [s for s in shapes if s.shape_type == MSO_SHAPE_TYPE.LINE]
    assert len(lines) == 2
    assert (
        sum(s.name.endswith(" text") and s.name != "Element 7 text" for s in shapes)
        == 3
    )


def test_the_default_deck_exports_with_the_four_layouts_keeping_their_drawings(
    tmp_path: Path,
) -> None:
    out = tmp_path / "deck.pptx"

    assert main(["pptx", str(DEFAULT_DECK), "-o", str(out)]) == 0
    assert out.stat().st_size > 0
    assert DRAWINGS["agenda"] is words.agenda
    assert {DRAWINGS[name] for name in ("cards", "compare", "tabs")} == {
        items.cards,
        items.compare,
        items.tabs,
    }
