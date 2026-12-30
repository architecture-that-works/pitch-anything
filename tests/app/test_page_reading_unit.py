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
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.util import Pt
from test_powerpoint import notes_of
from test_powerpoint_unit import fill_of, named, png

from src.powerpoint.from_page import draw_reading
from src.powerpoint.picture_format import Crop, Raster
from src.powerpoint.reading import parse_reading
from src.powerpoint.reading_fields import PageReadError
from src.powerpoint.reading_items import MarkItem, PictureItem

pytestmark = pytest.mark.unit


def place(
    x: float, y: float, w: float, h: float, rotation: float = 0
) -> dict[str, Any]:
    return {"x": x, "y": y, "w": w, "h": h, "rotation": rotation}


def run(text: str, **keys: Any) -> dict[str, Any]:
    held = {"text": text, "font": "Arial", "size": 100, "bold": True, "italic": False}
    held |= {"colour": "#102030", "opacity": 1, "spacing": 0, "caps": False}
    held |= {"gap": 0}
    return {**held, "link": None, **keys}


def block(name: str, y: float, *runs: dict[str, Any], **keys: Any) -> dict[str, Any]:
    held = {"kind": "text", "name": name, "place": place(100, y, 1000, 120)}
    held |= {"align": "left", "line_height": 110, "title": name == "Title"}
    return {**held, "runs": list(runs), **keys}


def line(width: float = 2, colour: str = "#ff0000", **keys: Any) -> dict[str, Any]:
    return {"width": width, "colour": colour, "opacity": 1, "style": "solid", **keys}


def fill(*stops: tuple[str, float, float], angle: float = 180) -> dict[str, Any]:
    """Each stop its colour, where it is and its opacity."""
    return {
        "angle": angle,
        "stops": [{"colour": c, "at": at, "opacity": o} for c, at, o in stops],
    }


def shape(name: str = "Card", **keys: Any) -> dict[str, Any]:
    """A plain box; ``border`` holds the painted sides."""
    held = {"kind": "shape", "name": name, "place": place(100, 200, 400, 100)}
    held |= {"fill": fill(("#abcdef", 0, 1)), "radius": 0, "oval": False}
    sides = dict.fromkeys(("top", "right", "bottom", "left"))
    return {**held, **keys, "border": {**sides, **keys.get("border", {})}}


def path(*steps: tuple[str, *tuple[float, ...]], **keys: Any) -> dict[str, Any]:
    """A path of commands, each with its x and y values in turn, in a box of 200×100 at 100,
    200."""
    held = {"kind": "path", "name": "Curve", "place": place(100, 200, 200, 100)}
    read = [
        {
            "command": command,
            "points": [{"x": x, "y": y} for x, y in zip(v[::2], v[1::2], strict=True)],
        }
        for command, *v in steps
    ]
    return {**held, "steps": read, "fill": None, "stroke": line(), **keys}


def slide(*items: dict[str, Any]) -> dict[str, Any]:
    return {
        "background": {"angle": 180, "stops": ["#ffffff"]},
        "backdrop": None,
        "items": list(items),
    }


def _jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (160, 90), "#336699").save(out, format="JPEG")
    return out.getvalue()


JPEG = _jpeg()


def page(*slides: dict[str, Any]) -> dict[str, Any]:
    images = [base64.b64encode(data).decode() for data in (png(), JPEG)]
    return {"width": 1600, "height": 900, "images": images, "slides": list(slides)}


KICKER = run("A guide", font="Courier New", size=20, bold=False, spacing=2.5, caps=True)
AT = {"place": place(10, 20, 300, 200), "opacity": 1, "image": 0}
MARK = {"kind": "mark", "name": "Primary", **AT, "slot": "primary"}
EDGES = {"left": 0, "top": 0.25, "right": 0, "bottom": 0.25}
PICTURE = {"kind": "picture", "name": "Poster", **AT, "field": "poster"}
PICTURE |= {"crop": EDGES, "decoded": True}
READING = page(
    {
        "background": {"angle": 90, "stops": ["#ffffff", "#c0c0c0", "#000000"]},
        "items": [
            block("Kicker", 100, KICKER, align="center"),
            shape("Panel", place=place(0, 0, 800, 900)),
            block("Title", 200, run("Every "), run("layout", colour="#ff0000")),
            block("Byline", 400, run("The team", bold=False), align="right"),
            path(("move", 100, 200), ("line", 300, 300)),
            MARK,
            PICTURE,
        ],
        "backdrop": None,
    },
    slide(block("Statement", 100, run("No title here"))),
)
FIRST = "slides.0.items."
TEXT = f"{FIRST}0."
RUN = f"{TEXT}runs.0."
SHAPE = f"{FIRST}1."
PATH = f"{FIRST}4."
LOGO = f"{FIRST}5."
SHOWN = f"{FIRST}6."
GIF = base64.b64encode(b"GIF89a").decode()
NO_HEADER = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()

# The key changed, its value (None leaves it out) and what the line names.
MALFORMED: dict[str, tuple[str, Any, str]] = {
    "a missing key": (f"{TEXT}align", None, "slide 1 item 1 has missing or unknown keys"),
    "an unknown key": (f"{RUN}href", "x", "slide 1 item 1 run 1 has missing or unknown"),
    "another size": ("width", 1280, "not read at 1600×900"),
    "a slide too few": ("slides", READING["slides"][:1], "it has 1 of 2 slides"),
    "a slide that is no map": ("slides.0", "x", "slide 1 is not a map"),
    "items that are no list": ("slides.0.items", {}, "slide 1 items is not a list"),
    "an item that is no map": (f"{FIRST}1", "x", "slide 1 item 2 kind is not text, shape"),
    "an unknown kind": (f"{SHAPE}kind", "table", "item 2 kind is not text, shape, path, picture"),
    "no kind": (f"{SHAPE}kind", None, "slide 1 item 2 kind is not text, shape, path, picture"),
    "a missing place": (f"{SHAPE}place", None, "slide 1 item 2 has missing or unknown keys"),
    "an incomplete place": (f"{SHAPE}place.w", None, "item 2 place has missing or unknown"),
    "a place that is a text": (f"{TEXT}place.x", "1", "item 1 place x is not a number"),
    "a place that is a bool": (f"{TEXT}place.x", True, "item 1 place x is not a number"),
    "a place that is no number": (f"{TEXT}place.x", float("nan"), "place x is not between"),
    "an infinite place": (f"{TEXT}place.y", float("inf"), "place y is not between"),
    "a negative width": (f"{TEXT}place.w", -1, "item 1 place w is not between"),
    "a turn past a circle": (f"{TEXT}place.rotation", 400, "rotation is not between"),
    "a repeated name": (f"{SHAPE}name", "Kicker", "item 2 has a name used before ('Kicker')"),
    "a type size of 0": (f"{RUN}size", 0, "run 1 size is not between"),
    "a size past a float": (f"{RUN}size", 10**400, "run 1 size is not between"),
    "an unknown alignment": (f"{TEXT}align", "justify", "align is not left, center, right"),
    "a title that is no flag": (f"{TEXT}title", 1, "title is not true or false"),
    "a title of another name": (f"{TEXT}title", True, "item 1 is the title and not named"),
    "a text block without a run": (f"{TEXT}runs", [], "item 1 runs is empty"),
    "a run without text": (f"{RUN}text", "", "run 1 text is not a text"),
    "a translucent colour": (f"{RUN}colour", "rgba(0, 0, 0, 0.5)", "is not a colour"),
    "a link that runs a script": (f"{RUN}link", "javascript:x()", "link is not a link"),
    "a run without its gap": (f"{RUN}gap", None, "slide 1 item 1 run 1 has missing or unknown"),
    "a gap past the slide": (f"{RUN}gap", 1_001, "run 1 gap is not between"),
    "an opacity past 1": (f"{RUN}opacity", 1.5, "run 1 opacity is not between"),
    "a short fill": (f"{SHAPE}fill.stops.0.colour", "#abc", "stop 1 colour is not a colour"),
    "a fill without a stop": (f"{SHAPE}fill.stops", [], "item 2 fill stops is empty"),
    "a border without a side": (f"{SHAPE}border.top", None, "item 2 border has missing"),
    "an unknown border style": (
        f"{SHAPE}border.top", line(style="groove"),
        "item 2 border top style is not solid, dashed, dotted",
    ),
    "an unknown path command": (
        f"{PATH}steps.1.command", "arc", "step 2 command is not move, line, cubic, close",
    ),
    "a command short of a point": (f"{PATH}steps.1.points", [], "the number of points a line"),
    "a path that starts nowhere": (f"{PATH}steps.0.command", "line", "start with a move"),
    "a background without a stop": ("slides.0.background.stops", [], "stops is empty"),
    "an image that is no base64": ("images.0", "*", "image 1 is not base64"),
    "an image of another format": ("images.0", GIF, "image 1 is not a PNG or a JPEG"),
    "a PNG without a header": ("images.0", NO_HEADER, "image 1 is not a PNG or a JPEG"),
    "a backdrop that is no image": ("slides.0.backdrop", 2, "not one of the 2 images"),
    "a backdrop that is a PNG": ("slides.0.backdrop", 0, "slide 1 backdrop is not a JPEG"),
    "a mark that is a JPEG": (f"{LOGO}image", 1, "item 6 image is not a PNG"),
    "a picture that is a JPEG": (f"{SHOWN}image", 1, "item 7 image is not a PNG"),
    "an image before the first": (f"{SHOWN}image", -1, "not one of the 2 images"),
    "an image that is a bool": (f"{SHOWN}image", True, "image is not a position"),
    "an unknown mark slot": (f"{LOGO}slot", "logo", "item 6 slot is not primary"),
    "a mark's opacity past 1": (f"{LOGO}opacity", 1.5, "item 6 opacity is not between"),
    "a crop past the picture": (f"{SHOWN}crop.left", -0.1, "crop left is not between"),
    "a crop of all": (f"{SHOWN}crop.top", 0.75, "item 7 crop leaves nothing"),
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


# What the reading script posts when it fails, and the reason the line quotes.
FAILED = {
    "a reason": ("Error: a background of none", "stopped with 'Error: a background of none'"),
    "over two lines": ("Error: one\n  two", "stopped with 'Error: one two'"),
    "a long one": ("x" * 5000, f"stopped with '{'x' * 200}'"),
    "one that is no text": (None, "the page has missing or unknown keys"),
}  # fmt: skip


@pytest.mark.parametrize(("error", "quoted"), FAILED.values(), ids=FAILED)
def test_a_reading_script_that_failed_is_refused_with_its_own_reason(
    error: str | None, quoted: str
) -> None:
    with pytest.raises(PageReadError) as refused:
        parse_reading(json.dumps({"error": error}).encode(), 2)

    assert quoted in str(refused.value)
    assert len(str(refused.value).splitlines()) == 1


def test_a_reading_s_images_are_those_its_entries_name() -> None:
    reading = changed(READING, "slides.0.backdrop", 1)
    first, second = parse_reading(json.dumps(reading).encode(), 2).slides

    mark, picture = first.items[-2:]
    assert isinstance(mark, MarkItem) and isinstance(picture, PictureItem)
    assert mark.png == picture.png == png()
    assert (picture.crop.top, picture.crop.bottom, picture.place.w) == (0.25, 0.25, 300)
    assert (first.backdrop, second.backdrop) == (JPEG, None)


# What pictures.py makes of the reading's mark and picture.
RASTERS = {
    n: Raster(n, "What it shows", png(), Crop(), 1) for n in ("Primary", "Poster")
}


def written(reading: dict[str, Any], *notes: str | None) -> Any:
    raw = json.dumps(reading).encode()
    drawn = draw_reading(parse_reading(raw, len(notes)), notes, [RASTERS] * len(notes))
    assert drawn.findings == [] and drawn.data is not None
    return Presentation(io.BytesIO(drawn.data))


@pytest.fixture(scope="module")
def slides() -> list[Any]:
    return list(written(READING, "Say this.", None).slides)


def test_a_reading_is_drawn_in_paint_order_under_the_names_it_has(
    slides: list[Any],
) -> None:
    # The page's paint order: the title's placeholder has its place in it too.
    assert [s.name for s in slides[0].shapes] == [
        "Kicker", "Panel", "Title", "Byline", "Curve", "Primary", "Poster",
    ]  # fmt: skip
    assert fill_of(named(slides[0])["Panel"]) == "ABCDEF"
    assert slides[0].shapes.title.name == "Title"
    assert notes_of(slides[0]) == "Say this."


def test_a_slide_without_a_marked_title_keeps_no_placeholder(slides: list[Any]) -> None:
    assert [s.name for s in slides[1].shapes] == ["Statement"]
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
    (kicker,) = named(slides[0])["Kicker"].text_frame.paragraphs[0].runs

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


def drawn(*items: dict[str, Any]) -> list[Any]:
    """The shapes of a slide of ``items``, written and read back."""
    (only,) = written(page(slide(*items)), None).slides
    return list(only.shapes)


def alphas(shape: Any) -> list[str]:
    return shape.element.xpath(".//a:alpha/@val")


def test_a_block_of_mixed_runs_keeps_each_run_s_own_formatting() -> None:
    link = "https://example.org/"
    (text,) = drawn(
        block(
            "Lead", 100,
            run("Plain ", bold=False),
            run("strong ", colour="#0000ff"),
            run("read more", bold=False, italic=True, caps=True, link=link),
        )
    )  # fmt: skip

    (paragraph,) = text.text_frame.paragraphs
    assert [(r.text, r.font.bold, bool(r.font.italic)) for r in paragraph.runs] == [
        ("Plain ", False, False), ("strong ", True, False), ("read more", False, True),
    ]  # fmt: skip
    assert [str(r.font.color.rgb) for r in paragraph.runs] == [
        "102030", "0000FF", "102030",
    ]  # fmt: skip
    assert [r.hyperlink.address for r in paragraph.runs] == [None, None, link]
    assert [r._r.rPr.get("cap") for r in paragraph.runs] == [None, None, "all"]
    assert not text.element.xpath(".//a:br")
    # The link keeps the run's colour, not the theme's.
    assert text.element.xpath(".//*[local-name()='hlinkClr']/@val") == ["tx"]


# The first run, then the text and ``spc`` (hundredths of a point) of its native runs; a page
# pixel is 0.6 points.
GAPS = {
    "alone": (run("For", gap=10), [("Fo", None), ("r", "600")]),
    "with letter spacing": (
        run("For", gap=10, spacing=2), [("Fo", "120"), ("r", "720")],
    ),
    "negative": (run("For", gap=-5), [("Fo", None), ("r", "-300")]),
    "after one character": (run("F", gap=10), [("F", "600")]),
    "after a break": (run("a\nFor", gap=10), [("a", None), ("Fo", None), ("r", "600")]),
    "after a letter with its accent": (
        run("Cafe\u0301", gap=10), [("Caf", None), ("e\u0301", "600")],
    ),
    "after a joined emoji": (
        run("Hi \U0001F469\U0001F3FD\u200D\U0001F4BB", gap=10),
        [("Hi ", None), ("\U0001F469\U0001F3FD\u200D\U0001F4BB", "600")],
    ),
    "after an emoji joined to an arrow": (
        run("Hi \U0001F642\u200D\u2194\uFE0F", gap=10),
        [("Hi ", None), ("\U0001F642\u200D\u2194\uFE0F", "600")],
    ),
    "after a letter behind a joiner": (
        run("a\u200Db", gap=10), [("a\u200D", None), ("b", "600")],
    ),
    "after two flags": (
        run("\U0001F1E9\U0001F1EA\U0001F1EB\U0001F1F7", gap=10),
        [("\U0001F1E9\U0001F1EA", None), ("\U0001F1EB\U0001F1F7", "600")],
    ),
}  # fmt: skip


@pytest.mark.parametrize(("first", "native"), GAPS.values(), ids=GAPS)
def test_a_gap_is_room_after_the_last_character_only(
    first: dict[str, Any], native: list[tuple[str, str | None]]
) -> None:
    (text,) = drawn(block("Lead", 100, first, run(" reads")))

    (paragraph,) = text.text_frame.paragraphs
    assert paragraph.text == f"{first['text']} reads".replace("\n", "\v")
    assert [(r.text, r._r.rPr.get("spc")) for r in paragraph.runs] == [
        *native, (" reads", None),
    ]  # fmt: skip


def test_the_character_before_a_gap_keeps_the_run_s_formatting() -> None:
    link = "https://example.org/"
    look = {"font": "Courier New", "colour": "#0000ff", "italic": True, "caps": True}
    (text,) = drawn(block("Lead", 100, run("For", gap=10, link=link, **look), run("x")))

    (head, last, _) = text.text_frame.paragraphs[0].runs
    for native in (head, last):
        assert (native.font.name, native.font.size) == ("Courier New", Pt(60))
        assert (native.font.bold, native.font.italic) == (True, True)
        assert str(native.font.color.rgb) == "0000FF"
        assert native._r.rPr.get("cap") == "all"
        assert native.hyperlink.address == link


def test_only_a_break_in_the_text_is_a_line_break() -> None:
    (text,) = drawn(block("Code", 100, run("one\n  two\n"), run("three")))

    (paragraph,) = text.text_frame.paragraphs
    assert paragraph.text == "one\v  two\vthree"


@pytest.mark.parametrize(
    ("align", "native"), [("left", "l"), ("center", "ctr"), ("right", "r")]
)
def test_a_block_is_aligned_as_the_page_aligns_it(align: str, native: str) -> None:
    (text,) = drawn(block("Lead", 100, run("Words"), align=align))

    assert text.element.xpath(".//a:pPr/@algn") == [native]


def test_opacity_is_written_as_native_transparency() -> None:
    card, curve, lead = drawn(
        shape(fill=fill(("#abcdef", 0, 0.5))),
        path(("move", 100, 200), ("line", 300, 300), stroke=line(opacity=0.4)),
        block("Lead", 100, run("Faint", opacity=0.6), run("full")),
    )

    assert (fill_of(card), alphas(card)) == ("ABCDEF", ["50000"])
    assert alphas(curve) == ["40000"]
    assert alphas(lead) == ["60000"]


# EMU of a page pixel: 12,192,000 / 1600.
PX = 7_620


def test_a_border_alike_on_all_sides_is_the_outline_inside_the_box() -> None:
    sides = dict.fromkeys(("top", "right", "bottom", "left"), line(4))
    (card,) = drawn(shape(border=sides))

    assert (card.name, str(card.line.color.rgb)) == ("Card", "FF0000")
    assert card.line.width == Pt(4 * 0.6)
    assert (card.left, card.top) == (102 * PX, 202 * PX)
    assert (card.width, card.height) == (396 * PX, 96 * PX)


def test_a_one_sided_border_is_one_native_line_over_the_fill() -> None:
    card, side = drawn(shape(border={"left": line(4)}))

    assert (card.name, side.name) == ("Card", "Card left")
    assert fill_of(card) == "ABCDEF"
    assert card.element.xpath("./p:spPr/a:ln/a:noFill")
    assert side.shape_type == MSO_SHAPE_TYPE.LINE
    assert (side.begin_x, side.begin_y) == (102 * PX, 200 * PX)
    assert (side.end_x, side.end_y) == (102 * PX, 300 * PX)
    assert (side.line.color.rgb, side.line.width) == (RGBColor(255, 0, 0), 4 * PX)
    # No theme shadow on the line or the fill. PowerPoint takes the empty effect list;
    # LibreOffice needs the style to reference no effect.
    for element in (card.element, side.element):
        assert element.xpath("./p:spPr/a:effectLst[not(*)]")
        assert element.xpath("./p:style/a:effectRef[@idx='0']")


def test_the_sides_of_a_turned_shape_without_a_fill_turn_with_it() -> None:
    turned = place(100, 200, 100, 100, rotation=90)
    (side,) = drawn(shape(fill=None, place=turned, border={"top": line(2)}))

    # The top side of a box turned a quarter clockwise is at its right.
    assert (side.begin_x, side.begin_y) == (199 * PX, 200 * PX)
    assert (side.end_x, side.end_y) == (199 * PX, 300 * PX)


@pytest.mark.parametrize(
    ("style", "dash"),
    [
        ("solid", None),
        ("dashed", MSO_LINE_DASH_STYLE.DASH),
        ("dotted", MSO_LINE_DASH_STYLE.ROUND_DOT),
    ],
)
def test_a_border_is_dashed_as_on_the_page(style: str, dash: Any) -> None:
    sides = dict.fromkeys(("top", "right", "bottom", "left"), line(style=style))
    outlined, side = drawn(
        shape(border=sides), shape("Rule", fill=None, border={"top": line(style=style)})
    )

    assert outlined.line.dash_style == side.line.dash_style == dash


# The radius read and whether it is an oval, then the native shape and its corner, as a share
# of the 100 pixels of the shorter side.
CORNERS = {
    "square": (0, False, MSO_SHAPE.RECTANGLE, None),
    "rounded": (10, False, MSO_SHAPE.ROUNDED_RECTANGLE, 0.1),
    "fully rounded ends": (999, False, MSO_SHAPE.ROUNDED_RECTANGLE, 0.5),
    "a radius of 50%": (0, True, MSO_SHAPE.OVAL, None),
}


@pytest.mark.parametrize(
    ("radius", "oval", "native", "corner"), CORNERS.values(), ids=CORNERS
)
def test_a_corner_radius_is_a_native_corner(
    radius: float, oval: bool, native: Any, corner: float | None
) -> None:
    (card,) = drawn(shape(radius=radius, oval=oval))

    assert card.auto_shape_type == native
    assert [round(a, 3) for a in card.adjustments] == (
        [] if corner is None else [corner]
    )


def test_a_gradient_keeps_the_place_and_opacity_of_each_stop() -> None:
    stops = fill(("#ff0000", 0, 1), ("#00ff00", 0.2, 1), ("#0000ff", 1, 0.5), angle=90)
    (bar,) = drawn(shape(fill=stops))

    assert [(str(s.color.rgb), s.position) for s in bar.fill.gradient_stops] == [
        ("FF0000", 0), ("00FF00", 0.2), ("0000FF", 1),
    ]  # fmt: skip
    assert (bar.fill.gradient_angle, alphas(bar)) == (0, ["50000"])


def test_a_turned_item_is_turned_about_its_own_centre() -> None:
    at = place(100, 200, 400, 100, rotation=270)
    card, label = drawn(shape(place=at), block("Axis", 100, run("Up"), place=at))

    for item in (card, label):
        assert item.rotation == 270
        assert (item.left, item.top) == (100 * PX, 200 * PX)
        assert (item.width, item.height) == (400 * PX, 100 * PX)


def test_a_straight_path_of_one_segment_is_a_native_line() -> None:
    (rule,) = drawn(path(("move", 300, 200), ("line", 100, 300)))

    assert (rule.name, rule.shape_type) == ("Curve", MSO_SHAPE_TYPE.LINE)
    assert (rule.begin_x, rule.begin_y) == (300 * PX, 200 * PX)
    assert (rule.end_x, rule.end_y) == (100 * PX, 300 * PX)


def test_a_curved_and_closed_path_is_a_native_freeform_of_real_curves() -> None:
    (curve,) = drawn(
        path(
            ("move", 100, 300), ("cubic", 100, 200, 300, 200, 300, 300),
            ("line", 200, 300), ("close",), fill=fill(("#abcdef", 0, 1)),
        )
    )  # fmt: skip

    assert (curve.shape_type, fill_of(curve)) == (MSO_SHAPE_TYPE.FREEFORM, "ABCDEF")
    assert str(curve.line.color.rgb) == "FF0000"
    (native,) = curve.element.xpath(".//a:path")
    assert (int(native.get("w")), int(native.get("h"))) == (200 * PX, 100 * PX)
    assert [step.tag.split("}")[1] for step in native] == [
        "moveTo", "cubicBezTo", "lnTo", "close",
    ]  # fmt: skip
    points = [
        (int(p.get("x")), int(p.get("y"))) for p in native.xpath("./a:cubicBezTo/a:pt")
    ]
    assert points == [(0, 0), (200 * PX, 0), (200 * PX, 100 * PX)]


def test_names_are_unique_and_the_same_for_two_styles() -> None:
    """A line split off for a border side takes a name nothing else on the slide has."""

    def names(colour: str) -> list[str]:
        items = [
            shape("Card", border={"top": line(colour=colour), "left": line(3, colour)}),
            shape("Card top", fill=fill((colour, 0, 1))),
            block("Title", 100, run("Words", colour=colour)),
            block("Card text", 300, run("Words", colour=colour)),
        ]
        return [item.name for item in drawn(*items)]

    light, dark = names("#ff0000"), names("#00ff00")

    assert light == dark
    assert light == [
        "Card", "Card top 2", "Card left", "Card top", "Title", "Card text",
    ]  # fmt: skip


# A place of the 1000×120 text, and whether it is outside the slide of 1600×900.
PLACES = {
    "at the edges": ({"x": 600, "y": 780}, False),
    "a pixel of rounding": ({"x": -1, "y": 781}, False),
    "past the left": ({"x": -2}, True),
    "past the top": ({"y": -2}, True),
    "past the right": ({"x": 602}, True),
    "past the bottom": ({"y": 782}, True),
    "turned upright within it": ({"x": 100, "y": 390, "rotation": 90, "w": 800}, False),
    "turned past the bottom": ({"x": 100, "y": 390, "rotation": 90}, True),
}


@pytest.mark.parametrize(("at", "outside"), PLACES.values(), ids=PLACES)
def test_a_text_outside_its_slide_is_one_finding_quoting_it(
    at: dict[str, float], outside: bool
) -> None:
    reading = copy.deepcopy(READING)
    reading["slides"][1]["items"][0]["place"].update(at)
    raw = json.dumps(reading).encode()

    drawn = draw_reading(parse_reading(raw, 2), [None, None], [RASTERS] * 2)

    line = (
        'slide 2: the text "No title here" lies outside its slide; '
        "shorten the slide's text"
    )
    assert drawn.findings == ([line] if outside else [])
    assert (drawn.data is None) == outside
