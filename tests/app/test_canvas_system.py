"""The canvas example built and exported from a temporary folder: three labelled shapes
joined by two arrows, on the page and through `pitch pptx`."""

from pathlib import Path

import pytest
from building import sections
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from test_canvas import EXAMPLE

from src.cli import main

pytestmark = pytest.mark.system


def test_the_example_joins_three_labelled_shapes_with_two_arrows(
    tmp_path: Path,
) -> None:
    out = tmp_path / "canvas.html"
    assert main(["build", str(EXAMPLE), "-o", str(out)]) == 0
    section = sections(out.read_text(encoding="utf-8"))[0]

    assert section.count("canvas-shape--") == 3
    assert section.count("canvas-label") == 3
    assert section.count("canvas-arrow--") == 2


def test_pitch_pptx_exports_the_example_with_its_two_arrows(tmp_path: Path) -> None:
    out = tmp_path / "canvas.pptx"

    assert main(["pptx", str(EXAMPLE), "-o", str(out)]) == 0
    shapes = list(Presentation(str(out)).slides[0].shapes)
    lines = [s for s in shapes if s.shape_type == MSO_SHAPE_TYPE.LINE]
    assert len(lines) == 2
    assert (
        sum(s.name.endswith(" text") and s.name != "Element 7 text" for s in shapes)
        == 3
    )
