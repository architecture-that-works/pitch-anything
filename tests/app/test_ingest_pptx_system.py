"""``pitch import`` end to end on real files: an invented .pptx (ADR-009) in, a
deck.yaml and its picture written into a folder, then the deck checked, built with every text
and exported back to PowerPoint with its picture and caption, from a recorded reading of the
page: no browser opens (tests/README.md § Time)."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from building import fake_page_reader, sections
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx_factory import PICTURE, deck
from test_ingest_pptx_unit import FIVE

from src import cli
from src.deck.structure import Deck
from src.files import FileSystem
from src.powerpoint.picture_format import Crop
from src.powerpoint.reading_items import PageReading, PictureItem, Place

pytestmark = pytest.mark.system


def with_the_picture(deck: Deck, style: str) -> PageReading:
    """The fake page reader's titles, and the picture of the third slide shown as it is
    stored, so its file beside the drafted deck is what the export writes."""
    slides = list(fake_page_reader(deck, style).slides)
    shown = PictureItem(
        "Visual src", Place(900, 200, 300, 200), "visual.src", Crop(), 1, None
    )
    slides[2] = replace(slides[2], items=(*slides[2].items, shown))
    return PageReading(tuple(slides))


def test_a_pptx_drafts_a_deck_that_checks_builds_and_exports_back(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, target = tmp_path / "draft.pptx", tmp_path / "out"
    source.write_bytes(deck(*FIVE))

    assert cli.main(["import", str(source), str(target)], FileSystem()) == 0

    assert (target / "slide03-1.png").read_bytes() == PICTURE
    deck_file, page_file, pptx = (
        target / n for n in ("deck.yaml", "deck.html", "deck.pptx")
    )
    assert cli.main(["check", str(deck_file)]) == 0
    assert cli.main(["build", str(deck_file), "-o", str(page_file)]) == 0
    page = page_file.read_text(encoding="utf-8")
    texts = [
        "Field notes from Lakeview", "A tour of an invented harbour", "What we found",
        "Three piers, one ferry", "Gulls outnumber visitors", "The north pier",
        "The pier at low tide", "Then and now", "Then", "Now", "Wooden boards",
        "Stone slabs", "One lamp", "Ten lamps", "Questions?", "Thank you for listening",
    ]  # fmt: skip
    assert all(text in page for text in texts)
    assert 'src="data:image/png;base64,' in page
    assert "http://" not in page and "https://" not in page
    assert "Pause after the gulls." not in sections(page)[1]
    args = ["pptx", str(deck_file), "--style", "neutral-light", "-o", str(pptx)]
    assert cli.main(args, page_reader=with_the_picture) == 0
    slide: Any = Presentation(str(pptx)).slides[2]
    (shown,) = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert (shown.name, shown.image.blob) == ("Visual src", PICTURE)
    # The caption is the picture's alternative text.
    assert shown._element.nvPicPr.cNvPr.get("descr") == "The pier at low tide"
    assert slide.shapes.title.text_frame.text == "The north pier"
    capsys.readouterr()
