"""A deck exported through ``pitch pptx`` with the real page reader: rendered, served on
127.0.0.1, read in an installed browser and written as native items, its pictures, brand mark
and backdrop as pictures. The refusals and the general drawing's rules need no browser and are
in ``test_powerpoint.py``, ``test_page_reading_unit.py`` and ``test_powerpoint_pictures_unit.py``."""

import io
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image, ImageStat
from pptx import Presentation
from pptx.enum.dml import MSO_FILL
from pptx.enum.shapes import MSO_SHAPE_TYPE
from test_powerpoint import notes_of

from src.cli import main
from src.config import Settings
from src.files import FileSystem
from tests.app.building import changed, example, installed_browser, write_pack

pytestmark = pytest.mark.system

# As wide as it is high and red above blue, so the crop to 16:9 can be told; a size of its own
# is left out, as in the marks of the invented pack.
SQUARE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
    '<rect width="10" height="5" fill="#f00"/>'
    '<rect y="5" width="10" height="5" fill="#00f"/></svg>'
)
# Rounded to whole pixels it would be 4 by 1.
LOGO = SQUARE.replace("0 0 10 10", "0 0 4.4 1")
WEBP = {"kind": "image", "src": "pier.webp", "caption": "The pier"}


def test_a_deck_is_exported_from_its_page_in_a_browser(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Budget 3 seconds (tests/README.md § Time): the one browser start of the export."""
    installed_browser()
    # Until their layouts are on the list (ADR-003), a deck with pictures is put on it here.
    layouts = ("cover", "demo", "split", "execsummary")
    monkeypatch.setattr("src.powerpoint.export.FROM_PAGE", frozenset(layouts))
    slides = [example(name)["slides"][0] for name in layouts]
    deck = {"meta": {"title": "Pictures"}, "slides": slides}
    deck = changed(deck, "slides.0.notes", "Welcome everyone.")
    deck = changed(deck, "slides.2.visual", WEBP)
    source, out = tmp_path / "deck.yaml", tmp_path / "deck.pptx"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    (tmp_path / "poster.svg").write_text(SQUARE, encoding="utf-8")
    Image.new("RGB", (40, 20), "#336699").save(tmp_path / "pier.webp")
    pack = _pack_with_a_grid(tmp_path)
    args = ["pptx", str(source), "-o", str(out), "--style", "fernhollow-light"]

    code = main(args, FileSystem(), Settings(brand_packs=[pack]))

    assert (code, capsys.readouterr().err) == (0, "")
    presentation: Any = Presentation(str(out))
    cover, demo, split, summary = presentation.slides
    _check_texts(cover, presentation)

    logo, poster, pier = (_picture(s, presentation) for s in (cover, demo, split))
    assert (logo.name, _alt(logo)) == ("Primary", "fernhollow-studio logo")
    assert logo.width / logo.height == pytest.approx(4.4, abs=1e-3)
    assert (poster.name, _alt(poster)) == ("Poster", slides[1]["title"])
    assert (pier.name, _alt(pier)) == ("Visual src", "The pier")
    # The square poster fills its 16:9 frame: 7/16 of its height is cut off, half at each edge.
    crop = (poster.crop_left, poster.crop_top, poster.crop_right, poster.crop_bottom)
    assert crop == pytest.approx((0, 7 / 32, 0, 7 / 32), abs=1e-3)
    assert poster.width / poster.height == pytest.approx(16 / 9, abs=1e-3)
    pixels = _pixels(poster.image.blob)
    # Twice the size shown, at 7,620 EMU to a page pixel, and the whole picture.
    assert pixels.width >= 2 * poster.width / 7_620 - 1
    assert (_at(pixels, 0.5, 0.1), _at(pixels, 0.5, 0.9)) == ((255, 0, 0), (0, 0, 255))
    assert (pier.crop_left, pier.crop_top) == (0, 0)
    assert pier.width == pytest.approx(2 * pier.height, abs=2)
    assert _at(_pixels(pier.image.blob), 0.5, 0.5) == pytest.approx(
        (51, 102, 153), abs=3
    )

    stored = _background(demo)
    assert len(stored) < 1_000_000  # as a PNG of twice the page it took 1.5 MB
    grid = Image.open(io.BytesIO(stored))
    assert (grid.format, grid.size) == ("JPEG", (1920, 1080))
    # The grid's first line against the inside of its first cell, 96 pixels wide.
    line, cell = (_mean(grid, (10, y, 86, y + h)) for y, h in ((0, 1), (10, 76)))
    assert cell > 240
    assert line < cell - 8
    assert cover.background.fill.type == MSO_FILL.PICTURE
    assert summary.background.fill.type == MSO_FILL.SOLID  # its backdrop is plain


def _pack_with_a_grid(folder: Path) -> Path:
    """The invented pack with a logo of a fractional size, and a light style that paints the
    grid and the grain behind its slides."""
    pack = write_pack(folder)
    manifest = yaml.safe_load((pack / "pack.yaml").read_text(encoding="utf-8"))
    layers = {"--grid-line-opacity": 0.5, "--grain-opacity": 0.07}
    manifest["styles"]["fernhollow-light"] |= layers
    (pack / manifest["marks"]["primary"]).write_text(LOGO, encoding="utf-8")
    (pack / "pack.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return pack


def _check_texts(cover: Any, presentation: Any) -> None:
    title = cover.shapes.title
    assert (title.name, title.text_frame.text) == ("Title", "Every layout once")
    boxes = [s for s in cover.shapes if s.has_text_frame]
    (kicker,) = [s for s in boxes if s.text_frame.text == "A field guide"]
    assert not kicker.is_placeholder
    _check_inside(kicker, presentation)
    (run,) = kicker.text_frame.paragraphs[0].runs
    # The page is read at 1600 pixels in the style's Office font: 1.25% of its width is 12 pt.
    assert (run.font.name, run.font.size.pt) == ("Courier New", 12)
    assert notes_of(cover) == "Welcome everyone."


def _check_inside(shape: Any, presentation: Any) -> None:
    assert min(shape.left, shape.top, shape.width, shape.height) > 0
    assert shape.left + shape.width <= presentation.slide_width
    assert shape.top + shape.height <= presentation.slide_height


def _picture(slide: Any, presentation: Any) -> Any:
    """The one picture on ``slide``, a PNG that lies inside it."""
    (found,) = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    _check_inside(found, presentation)
    assert found.image.ext == "png"
    return found


def _alt(picture: Any) -> str:
    return picture._element.nvPicPr.cNvPr.get("descr")


def _background(slide: Any) -> bytes:
    (blip,) = slide.background._cSld.bg.xpath(".//a:blip/@r:embed")
    return slide.part.related_part(blip).blob


def _mean(image: Image.Image, box: tuple[int, int, int, int]) -> float:
    """How light ``box`` is on average, from 0 to 255."""
    return ImageStat.Stat(image.convert("L").crop(box)).mean[0]


def _pixels(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def _at(image: Image.Image, x: float, y: float) -> Any:
    return image.getpixel((round(x * image.width), round(y * image.height)))
