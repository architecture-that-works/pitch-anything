"""The page reading and the general drawing in memory (src/powerpoint/reading.py, from_page.py):
each malformed reading is refused naming what is wrong, and a reading is written as native items,
read back with python-pptx, or is one finding per text outside its slide."""

import base64
import copy
import io
import json
from typing import Any

import pytest
from building import changed
from pptx import Presentation
from pptx.util import Pt
from test_powerpoint import notes_of
from test_powerpoint_unit import fill_of, named, png

from src.powerpoint.from_page import draw_reading
from src.powerpoint.reading import PageReadError, parse_reading

pytestmark = pytest.mark.unit


def run(text: str, **keys: Any) -> dict[str, Any]:
    held = {"text": text, "font": "Arial", "size": 100, "bold": True}
    return {**held, "colour": "#102030", "spacing": 0, "caps": False, **keys}


def block(y: float, *runs: dict[str, Any], **keys: Any) -> dict[str, Any]:
    held = {"x": 100, "y": y, "w": 1000, "h": 120, "align": "left"}
    return {**held, "line_height": 110, "title": False, "runs": list(runs), **keys}


KICKER = run("A guide", font="Courier New", size=20, bold=False, spacing=2.5, caps=True)
AT = {"x": 10, "y": 20, "w": 300, "h": 200, "opacity": 1, "image": 0}
MARK = {**AT, "slot": "primary"}
EDGES = {"left": 0, "top": 0.25, "right": 0, "bottom": 0.25}
PICTURE = {**AT, "field": "poster", "crop": EDGES, "decoded": True}
READING: dict[str, Any] = {
    "width": 1600,
    "height": 900,
    "images": [base64.b64encode(png()).decode()],
    "slides": [
        {
            "background": {"angle": 90, "stops": ["#ffffff", "#c0c0c0", "#000000"]},
            "backdrop": None,
            "marks": [MARK],
            "pictures": [PICTURE],
            "boxes": [{"x": 0, "y": 0, "w": 800, "h": 900, "fill": "#abcdef"}],
            "texts": [
                block(100, KICKER, align="center"),
                block(200, run("Every "), run("layout", colour="#ff0000"), title=True),
                block(400, run("The team", bold=False), align="right"),
            ],
        },
        {
            "background": {"angle": 180, "stops": ["#ffffff"]},
            "backdrop": None,
            "marks": [],
            "pictures": [],
            "boxes": [],
            "texts": [block(100, run("No title here"))],
        },
    ],
}
FIRST = "slides.0."
TEXT = f"{FIRST}texts.0."
RUN = f"{TEXT}runs.0."
SHOWN = f"{FIRST}pictures.0."
NO_PNG = base64.b64encode(b"GIF89a").decode()
NO_HEADER = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()

# The key changed, its value (None leaves it out) and what the line names.
MALFORMED: dict[str, tuple[str, Any, str]] = {
    "a missing key": (f"{TEXT}align", None, "slide 1 text 1 has missing or unknown keys"),
    "an unknown key": (f"{RUN}link", "x", "slide 1 text 1 run 1 has missing or unknown"),
    "another size": ("width", 1280, "not read at 1600×900"),
    "a slide too few": ("slides", READING["slides"][:1], "it has 1 of 2 slides"),
    "a slide that is no map": ("slides.0", "x", "slide 1 is not a map"),
    "boxes that are no list": (f"{FIRST}boxes", {}, "slide 1 boxes is not a list"),
    "a place that is a text": (f"{TEXT}x", "1", "slide 1 text 1 x is not a number"),
    "a place that is a bool": (f"{TEXT}x", True, "slide 1 text 1 x is not a number"),
    "a place that is no number": (f"{TEXT}x", float("nan"), "text 1 x is not between"),
    "an infinite place": (f"{TEXT}y", float("inf"), "text 1 y is not between"),
    "a negative width": (f"{TEXT}w", -1, "slide 1 text 1 w is not between"),
    "a negative box height": (f"{FIRST}boxes.0.h", -1, "slide 1 box 1 h is not between"),
    "a type size of 0": (f"{RUN}size", 0, "run 1 size is not between"),
    "a size past a float": (f"{RUN}size", 10**400, "run 1 size is not between"),
    "an unknown alignment": (f"{TEXT}align", "justify", "align is not left, center"),
    "a title that is no flag": (f"{TEXT}title", 1, "title is not true or false"),
    "a second title": (f"{TEXT}title", True, "slide 1 has more than one title"),
    "a text block without a run": (f"{TEXT}runs", [], "text 1 runs is empty"),
    "a run without text": (f"{RUN}text", "", "run 1 text is not a text"),
    "a translucent colour": (f"{RUN}colour", "rgba(0, 0, 0, 0.5)", "is not a colour"),
    "a short fill": (f"{FIRST}boxes.0.fill", "#abc", "box 1 fill is not a colour"),
    "a background without a stop": (f"{FIRST}background.stops", [], "stops is empty"),
    "an image that is no base64": ("images.0", "*", "image 0 is not base64"),
    "an image that is no PNG": ("images.0", NO_PNG, "image 0 is not a PNG"),
    "a PNG without a header": ("images.0", NO_HEADER, "image 0 is not a PNG"),
    "a backdrop that is no image": (f"{FIRST}backdrop", 1, "not one of the 1 images"),
    "an image before the first": (f"{SHOWN}image", -1, "not one of the 1 images"),
    "an image that is a bool": (f"{SHOWN}image", True, "image is not a position"),
    "an unknown mark slot": (f"{FIRST}marks.0.slot", "logo", "mark 1 slot is not primary"),
    "an opacity past 1": (f"{FIRST}marks.0.opacity", 1.5, "mark 1 opacity is not between"),
    "a crop past the picture": (f"{SHOWN}crop.left", -0.1, "crop left is not between"),
    "a crop of all": (f"{SHOWN}crop.top", 0.75, "picture 1 crop leaves nothing"),
    "a decoded that is no flag": (f"{SHOWN}decoded", 1, "decoded is not true or false"),
}  # fmt: skip


@pytest.mark.parametrize(("path", "value", "named_"), MALFORMED.values(), ids=MALFORMED)
def test_a_malformed_reading_is_refused_naming_what_is_wrong(
    path: str, value: Any, named_: str
) -> None:
    raw = json.dumps(changed(READING, path, value)).encode()

    with pytest.raises(PageReadError) as refused:
        parse_reading(raw, 2)

    assert named_ in str(refused.value)
    assert len(str(refused.value).splitlines()) == 1


@pytest.mark.parametrize(
    "raw", [b"", b"\xff", b"[" * 200_000], ids=["empty", "bytes", "deep"]
)
def test_a_reading_that_is_no_json_is_refused(raw: bytes) -> None:
    with pytest.raises(PageReadError, match="it is not JSON"):
        parse_reading(raw, 2)


def test_a_reading_s_images_are_those_its_entries_name() -> None:
    first, second = parse_reading(json.dumps(READING).encode(), 2).slides

    (mark,), (picture,) = first.marks, first.pictures
    assert mark.png == picture.png == png()
    assert (picture.crop.top, picture.crop.bottom, picture.place.w) == (0.25, 0.25, 300)
    assert (first.backdrop, second.marks, second.pictures) == (None, (), ())


def written(reading: dict[str, Any], *notes: str | None) -> Any:
    raw = json.dumps(reading).encode()
    drawn = draw_reading(parse_reading(raw, len(notes)), notes, [()] * len(notes))
    assert drawn.findings == [] and drawn.data is not None
    return Presentation(io.BytesIO(drawn.data))


@pytest.fixture(scope="module")
def slides() -> list[Any]:
    return list(written(READING, "Say this.", None).slides)


def test_a_reading_is_drawn_in_order_with_stable_names(slides: list[Any]) -> None:
    # In the order drawn: the box is behind the title.
    assert [s.name for s in slides[0].shapes] == ["Box 1", "Text 1", "Title", "Text 2"]
    assert fill_of(named(slides[0])["Box 1"]) == "ABCDEF"
    assert slides[0].shapes.title.name == "Title"
    assert notes_of(slides[0]) == "Say this."


def test_a_slide_without_a_marked_title_keeps_no_placeholder(slides: list[Any]) -> None:
    assert [s.name for s in slides[1].shapes] == ["Text 1"]
    assert slides[1].shapes.title is None
    assert not slides[1].has_notes_slide


def test_each_run_is_native_at_the_page_s_size_and_place(slides: list[Any]) -> None:
    title = slides[0].shapes.title
    paragraph = title.text_frame.paragraphs[0]

    assert [r.text for r in paragraph.runs] == ["Every ", "layout"]
    assert [str(r.font.color.rgb) for r in paragraph.runs] == ["102030", "FF0000"]
    assert [(r.font.name, r.font.size.pt, r.font.bold) for r in paragraph.runs] == [
        ("Arial", 60, True)
    ] * 2
    assert paragraph.line_spacing == Pt(66)
    # 1600 page pixels are the slide's 12,192,000 EMU.
    assert (title.left, title.top, title.width, title.height) == (
        762_000, 1_524_000, 7_620_000, 914_400,
    )  # fmt: skip


def test_capitals_and_letter_spacing_leave_the_text_as_written(
    slides: list[Any],
) -> None:
    (kicker,) = named(slides[0])["Text 1"].text_frame.paragraphs[0].runs

    assert kicker.text == "A guide"
    properties = kicker._r.rPr
    assert (properties.get("cap"), properties.get("spc")) == ("all", "150")


def test_the_background_is_a_native_gradient_or_one_colour(slides: list[Any]) -> None:
    gradient, plain = (s.background.fill for s in slides)

    assert [str(g.color.rgb) for g in gradient.gradient_stops] == [
        "FFFFFF", "C0C0C0", "000000",
    ]  # fmt: skip
    assert gradient.gradient_angle == 0  # CSS 90deg: to the right
    assert str(plain.fore_color.rgb) == "FFFFFF"


# A place of the 1000×120 text, and whether it is outside the slide of 1600×900.
PLACES = {
    "at the edges": ({"x": 600, "y": 780}, False),
    "a pixel of rounding": ({"x": -1, "y": 781}, False),
    "past the left": ({"x": -2}, True),
    "past the top": ({"y": -2}, True),
    "past the right": ({"x": 602}, True),
    "past the bottom": ({"y": 782}, True),
}


@pytest.mark.parametrize(("at", "outside"), PLACES.values(), ids=PLACES)
def test_a_text_outside_its_slide_is_one_finding_quoting_it(
    at: dict[str, float], outside: bool
) -> None:
    reading = copy.deepcopy(READING)
    reading["slides"][1]["texts"][0].update(at)
    raw = json.dumps(reading).encode()

    drawn = draw_reading(parse_reading(raw, 2), [None, None], [(), ()])

    line = (
        'slide 2: the text "No title here" lies outside its slide; '
        "shorten the slide's text"
    )
    assert drawn.findings == ([line] if outside else [])
    assert (drawn.data is None) == outside
