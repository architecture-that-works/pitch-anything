"""The pictures of a slide drawn from its page (src/powerpoint/pictures.py, from_page.py) over
readings written by hand and read back from the file: a deck picture and a brand mark at their
place with alternative text, the choice of a picture's bytes, and the slide's background as a
picture or native. No browser: ``test_page_export_system.py`` reads a real page."""

import io
from dataclasses import replace
from typing import Any

import pytest
from building import DECK, FakeFiles, changed, example, fake_page_reader
from PIL import Image
from pptx import Presentation
from pptx.enum.dml import MSO_FILL
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from test_powerpoint_unit import png

from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.deck.structure import DeckError
from src.files import FileSystem
from src.powerpoint.from_page import draw_reading
from src.powerpoint.picture_format import Crop
from src.powerpoint.pictures import read_stored, shown_as_stored, slide_pictures
from src.powerpoint.reading_items import (
    Item,
    MarkItem,
    PageReading,
    PictureItem,
    Place,
    ShapeItem,
    SlideReading,
)
from src.powerpoint.shape_format import Fill, Stop
from src.preflight.reading import read_presentation
from src.styles.contract import Gradient

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))
PLACE = Place(100, 200, 800, 450)
EMU = (762_000, 1_524_000, 6_096_000, 3_429_000)  # PLACE, 7,620 to a page pixel
SOLID = Gradient(("#ffffff",), 180)
FADE = Gradient(("#ffffff", "#000000"), 90)
STORED = png()  # the file beside the deck; the browser's PNG is another picture


def _made() -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (32, 18), "#99336680").save(out, format="PNG")
    return out.getvalue()


MADE = _made()
DEMO = changed(example("demo"), "slides.0.title", "One *deck*, built")
SPLIT = changed(
    example("split"), "slides.0.visual", {"kind": "image", "src": "pier.png"}
)
CAPTIONED = changed(SPLIT, "slides.0.visual.caption", "The pier at 5 * 3")
COVER = example("cover")


def slide(*items: Item, backdrop: bytes | None = None) -> SlideReading:
    return SlideReading(SOLID, items, backdrop)


def export(deck: dict[str, Any], *slides: SlideReading) -> bytes:
    """The file of ``deck``, whose first slide is repeated for each of ``slides``."""
    typed = to_deck({**deck, "slides": deck["slides"][:1] * len(slides)}, LAYOUTS)
    reading = PageReading(slides)
    stored = {"pier.png": STORED}
    pictures = slide_pictures(DECK.name, typed, reading, stored, "fernhollow-studio")
    data = draw_reading(reading, [None] * len(slides), pictures).data
    assert data is not None
    return data


def slides_of(data: bytes) -> list[Any]:
    return list(Presentation(io.BytesIO(data)).slides)


CROP = Crop(top=0.25, bottom=0.125)
# The deck, what its slide shows, and the name, alternative text, crop, opacity and bytes read
# back; every place is PLACE.
SHOWN: dict[str, tuple[Any, Item, tuple[Any, ...]]] = {
    "a cropped poster, by its title without emphasis": (
        DEMO, PictureItem("Poster", PLACE, "poster", CROP, 1, MADE),
        ("Poster", "One deck, built", (0, 0.25, 0, 0.125), None, MADE),
    ),
    "a split image whole, by its caption": (
        CAPTIONED, PictureItem("Visual src", PLACE, "visual.src", Crop(), 1, MADE),
        ("Visual src", "The pier at 5 * 3", (0, 0, 0, 0), None, MADE),
    ),
    "a split image without a caption, by its title": (
        SPLIT, PictureItem("Visual src", PLACE, "visual.src", Crop(), 1, MADE),
        ("Visual src", SPLIT["slides"][0]["title"], (0, 0, 0, 0), None, MADE),
    ),
    "a picture shown as stored keeps its file": (
        SPLIT, PictureItem("Visual src", PLACE, "visual.src", CROP, 1, None),
        ("Visual src", SPLIT["slides"][0]["title"], (0, 0.25, 0, 0.125), None, STORED),
    ),
    "a faint logo": (
        COVER, MarkItem("Primary", PLACE, "primary", 0.2, MADE),
        ("Primary", "fernhollow-studio logo", (0, 0, 0, 0), "20000", MADE),
    ),
    "an emblem": (
        COVER, MarkItem("Emblem", PLACE, "emblem", 1, MADE),
        ("Emblem", "fernhollow-studio emblem", (0, 0, 0, 0), None, MADE),
    ),
}  # fmt: skip


@pytest.mark.parametrize(("deck", "shown", "expected"), SHOWN.values(), ids=SHOWN)
def test_a_picture_is_at_its_place_with_its_crop_and_alternative_text(
    deck: dict[str, Any], shown: Item, expected: tuple[Any, ...]
) -> None:
    name, alt, crop, opacity, data = expected

    file = export(deck, slide(shown))

    ((picture,),) = (s.shapes for s in slides_of(file))
    assert picture.shape_type == MSO_SHAPE_TYPE.PICTURE
    assert picture.name == name
    assert (picture.left, picture.top, picture.width, picture.height) == EMU
    assert (
        picture.crop_left, picture.crop_top, picture.crop_right, picture.crop_bottom,
    ) == crop  # fmt: skip
    faint = picture._element.find(f".//{qn('a:alphaModFix')}")
    assert (None if faint is None else faint.get("amt")) == opacity
    assert picture.image.blob == data
    # Where the preflight reads it (picture-no-alt).
    assert picture._element.nvPicPr.cNvPr.get("descr") == alt


def test_a_mark_is_drawn_in_the_page_s_paint_order() -> None:
    (read,) = fake_page_reader(to_deck(COVER, LAYOUTS), "neutral-light").slides
    box = ShapeItem("Panel", PLACE, Fill((Stop("#abcdef", 0),)), (None,) * 4, 0, False)
    mark = MarkItem("Primary", PLACE, "primary", 0.2, MADE)

    (shown,) = slides_of(export(COVER, slide(box, mark, *read.items)))

    assert [s.name for s in shown.shapes] == ["Panel", "Primary", "Title"]


def test_a_backdrop_is_the_slide_s_background_stored_once_and_no_shape() -> None:
    file = export(COVER, slide(backdrop=MADE), slide(backdrop=MADE))

    for shown in slides_of(file):
        assert shown.background.fill.type == MSO_FILL.PICTURE
        assert len(shown.shapes) == 0
        blip = shown.background._cSld.bg.find(f".//{qn('a:blip')}")
        assert shown.part.related_part(blip.get(qn("r:embed"))).blob == MADE
    assert len(read_presentation(file).media) == 1


@pytest.mark.parametrize(
    ("background", "kind"),
    [(SOLID, MSO_FILL.SOLID), (FADE, MSO_FILL.GRADIENT)],
    ids=["one colour", "a gradient"],
)
def test_a_slide_without_layers_keeps_its_native_background(
    background: Gradient, kind: MSO_FILL
) -> None:
    file = export(COVER, SlideReading(background, ()))

    (shown,) = slides_of(file)
    assert shown.background.fill.type == kind
    assert len(read_presentation(file).media) == 0


def test_only_the_files_of_pictures_shown_as_stored_are_read() -> None:
    deck = to_deck({**SPLIT, "slides": SPLIT["slides"] * 2}, LAYOUTS)
    kept, made = (
        PictureItem("P", PLACE, "visual.src", CROP, 1, p) for p in (None, MADE)
    )
    broken = replace(kept, decoded=False)

    def named(*slides: SlideReading) -> list[tuple[str, str]]:
        return shown_as_stored("deck.yaml", deck, PageReading(slides))

    assert named(slide(made), slide(kept)) == [
        ("pier.png", "deck.yaml: slide 2 (split): 'visual.src'")
    ]
    assert named(slide(broken), slide()) == []


def test_a_picture_that_cannot_be_read_is_refused_naming_its_field() -> None:
    deck = to_deck(DEMO, LAYOUTS)
    shown = PictureItem("Poster", PLACE, "poster", Crop(), 1, None)

    with pytest.raises(
        DeckError, match=r"^deck.yaml: slide 1 \(demo\): 'poster' cannot"
    ):
        read_stored(FakeFiles({}), DECK, deck, PageReading((slide(shown),)))
