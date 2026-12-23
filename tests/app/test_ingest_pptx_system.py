"""``python -m src.ingest`` end to end on real files: an invented .pptx (ADR-009) in, a
deck.yaml and its picture written into a folder, then the deck checked, built with every text
and exported back to PowerPoint with its picture and caption."""

from pathlib import Path
from typing import Any

import pytest
from building import sections
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx_factory import PICTURE, deck
from test_ingest_pptx_unit import FIVE

from src import cli
from src.files import FileSystem
from src.ingest.__main__ import main

pytestmark = pytest.mark.system


def test_a_pptx_drafts_a_deck_that_checks_builds_and_exports_back(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, target = tmp_path / "draft.pptx", tmp_path / "out"
    source.write_bytes(deck(*FIVE))

    assert main([str(source), str(target)], FileSystem()) == 0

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
    assert cli.main(args) == 0
    shapes: list[Any] = list(Presentation(str(pptx)).slides[2].shapes)
    assert [s.name for s in shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE] == [
        "Visual src"
    ]
    words = " ".join(s.text_frame.text for s in shapes if s.has_text_frame)
    assert "The north pier" in words and "The pier at low tide" in words
    capsys.readouterr()
