"""A deck of covers only exported through ``pitch pptx`` with the real page reader: rendered,
served on 127.0.0.1, read in an installed browser and written as native items. The refusals and
the general drawing's rules need no browser and are in ``test_powerpoint.py`` and
``test_page_reading_unit.py``."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from pptx import Presentation
from test_powerpoint import notes_of

from src.cli import main
from src.config import Settings
from src.files import FileSystem
from tests.app.building import changed, example, installed_browser

pytestmark = pytest.mark.system


def test_the_cover_example_is_exported_from_its_page_in_a_browser(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Budget 3 seconds (tests/README.md § Time): the one browser start of the export."""
    installed_browser()
    deck = changed(example("cover"), "slides.0.notes", "Welcome everyone.")
    source, out = tmp_path / "deck.yaml", tmp_path / "deck.pptx"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")

    code = main(["pptx", str(source), "-o", str(out)], FileSystem(), Settings())

    assert (code, capsys.readouterr().err) == (0, "")
    presentation = Presentation(str(out))
    (slide,) = presentation.slides
    title: Any = slide.shapes.title
    assert (title.name, title.text_frame.text) == ("Title", "Every layout once")
    shapes: list[Any] = list(slide.shapes)
    (kicker,) = [s for s in shapes if s.text_frame.text == "A field guide"]
    assert not kicker.is_placeholder
    assert min(kicker.left, kicker.top, kicker.width, kicker.height) > 0
    assert kicker.left + kicker.width <= presentation.slide_width
    assert kicker.top + kicker.height <= presentation.slide_height
    (run,) = kicker.text_frame.paragraphs[0].runs
    # The page is read at 1600 pixels in the style's Office font: 1.25% of its width is 12 pt.
    assert (run.font.name, run.font.size.pt) == ("Courier New", 12)
    assert notes_of(slide) == "Welcome everyone."
