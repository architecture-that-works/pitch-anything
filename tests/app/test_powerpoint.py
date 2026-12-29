"""``pitch pptx`` (src/powerpoint/command.py, ADR-003) through the command line over files in
memory: a deck is written as one editable PowerPoint file, at ``-o`` or else at
``build/deck.pptx`` beside the deck, and its summary line printed; a text that does not fit, a
picture or brand mark that is not one, a page that cannot be read, an existing file (at ``-o`` or the default path, also one saved during
the export or by a first run), an unknown style or start_style and a layout without a drawing each write nothing and
exit 1; and without ``--style`` the export follows meta.style, then the start_style setting,
then the registry's default, a brand pack's style included. What a drawing decides is in
``test_powerpoint_unit.py``; a cover-only deck takes a fake page reader here, and the real one
in ``test_page_export_system.py``. No browser and no PowerPoint: the file is read back with
python-pptx (ADR-012)."""

import io
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import pytest
from building import DARK, DECK, PACKS, FakeFiles, fake_page_reader, pack_files
from pptx import Presentation

from src.cli import main
from src.config import Settings
from src.deck.structure import Deck
from src.files import FileSystem
from src.powerpoint.export import DRAWINGS, FROM_PAGE
from src.powerpoint.look import look_of
from src.powerpoint.picture_format import Crop
from src.powerpoint.reading import parse_reading
from src.powerpoint.reading_fields import PageReadError
from src.powerpoint.reading_items import (
    Item,
    MarkItem,
    PageReader,
    PageReading,
    PictureItem,
    Place,
)
from src.styles.contract import TEXT_ROLES
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

pytestmark = pytest.mark.integration

FILES = FileSystem()
STYLES = load_styles(FILES)
OUT = Path("/decks/deck.pptx")
DEFAULT_OUT = DECK.parent / "build" / "deck.pptx"


def text_of(shape: Any) -> str:
    return shape.text_frame.text if shape.has_text_frame else ""


def texts(slide: Any) -> str:
    return "\n".join(text_of(shape) for shape in slide.shapes)


def notes_of(slide: Any) -> str:
    return slide.notes_slide.notes_text_frame.text


COVER = """meta: {title: Tracer}
slides:
  - pattern: cover
    kicker: The kicker
    title: The title
    notes: Say this first.
"""
STATEMENT = """meta: {title: Tracer}
slides:
  - pattern: statement
    kicker: The kicker
    text: The one line.
"""


# The -o given, and the path the deck is written to.
WRITTEN = {"at -o": (["-o", str(OUT)], OUT), "without -o": ([], DEFAULT_OUT)}


@pytest.mark.parametrize(("flags", "path"), WRITTEN.values(), ids=WRITTEN)
def test_a_deck_is_written_as_one_pptx_and_its_summary_printed(
    flags: list[str], path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = FakeFiles({DECK: COVER})
    args = ["pptx", str(DECK), "--style", "neutral-light", *flags]

    assert main(args, files, page_reader=fake_page_reader) == 0

    out = capsys.readouterr().out.strip()
    assert out.startswith(f"wrote {path} (1 slide, ") and out.endswith(" KB)")
    assert list(files.binary) == [path]
    (slide,) = Presentation(io.BytesIO(files.binary[path])).slides
    assert slide.shapes.title is not None
    assert slide.shapes.title.text_frame.text == "The title"
    assert notes_of(slide) == "Say this first."


class _SavedMeanwhile(FakeFiles):
    """A file saved at the output path after the export checked it and before it wrote."""

    def exists(self, path: Path) -> bool:
        return False if path == OUT else super().exists(path)

    def create_bytes(self, path: Path, data: bytes) -> None:
        raise FileExistsError(path)


LONG = " ".join(["Overflowing"] * 120)
OVERFLOW = COVER + "  - pattern: cards\n    title: Fine\n    cards:\n"
OVERFLOW += f"      - {{title: One}}\n      - {{title: Two, body: {LONG}}}\n"
POSTER = "meta: {title: Demo}\nslides:\n  - pattern: demo\n    title: Watch\n"
POSTER += "    poster: frame.png\n"
KNOWN = ", ".join(STYLES.names())
DRAWN = ", ".join(sorted(set(DRAWINGS) - {"statement"}))


@dataclass(frozen=True)
class Refusal:
    """A refused export: the deck, --style, the start_style setting, the -o path (None: no
    -o), whether a first identical run writes the file, the files beside the deck, the file
    fake, a layout whose drawing is taken away, the page reader, the brand packs, the layouts drawn
    from the page, and the one line on stderr."""

    line: str
    deck: str = COVER
    style: str = "neutral-light"
    setting: str | None = None
    out: Path | None = OUT
    twice: bool = False
    beside: Mapping[str, bytes] = field(default_factory=dict)
    fake: type[FakeFiles] = FakeFiles
    undrawn: str | None = None
    reader: PageReader = fake_page_reader
    packs: tuple[Path, ...] = ()
    from_page: frozenset[str] = FROM_PAGE


def _failing(line: str) -> PageReader:
    """A page reader that stops with ``line``, as with no browser or no answer in time."""

    def read(deck: Deck, style: str) -> PageReading:
        raise PageReadError(line)

    return read


def _malformed(deck: Deck, style: str) -> PageReading:
    return parse_reading(b"[]", len(deck.slides))


def _unread(deck: Deck, style: str) -> PageReading:
    raise AssertionError("the page is not read")


def _showing(item: Item) -> PageReader:
    """A page reader whose first slide shows ``item`` too."""

    def read(deck: Deck, style: str) -> PageReading:
        first, *rest = fake_page_reader(deck, style).slides
        return PageReading((replace(first, items=(*first.items, item)), *rest))

    return read


SPOT = Place(100, 200, 300, 200)
UNDECODED = PictureItem("Poster", SPOT, "poster", Crop(), 1, None, decoded=False)
PACK = PACKS / "fernhollow"
REFUSALS = {
    "a text that fits nowhere": Refusal(
        "deck.yaml: slide 2 (cards): field 'cards[2].body' does not fit its box at "
        f"{TEXT_ROLES['body'].min:g}pt",
        deck=OVERFLOW,
        reader=_unread,
    ),
    "a poster that is not a picture": Refusal(
        "deck.yaml: slide 1 (demo): 'poster' frame.png is not a picture",
        deck=POSTER,
        beside={"frame.png": b"not a picture"},
    ),
    "a poster the browser cannot decode": Refusal(
        "deck.yaml: slide 1 (demo): 'poster' frame.svg is not a picture",
        deck=POSTER.replace("frame.png", "frame.svg"),
        reader=_showing(UNDECODED),
        from_page=frozenset({"demo"}),
    ),
    "a brand mark the browser cannot decode": Refusal(
        "fernhollow-studio: marks.primary is not a picture",
        style="fernhollow-light",
        reader=_showing(MarkItem("Primary", SPOT, "primary", 1, None)),
        packs=(PACK,),
    ),
    "an existing path": Refusal(
        f"{OUT}: already exists; pptx never overwrites a file",
        beside={"deck.pptx": b"hand edits"},
        reader=_unread,
    ),
    "a file saved during the export": Refusal(
        f"{OUT}: already exists; pptx never overwrites a file", fake=_SavedMeanwhile
    ),
    "an existing default path": Refusal(
        f"{DEFAULT_OUT}: already exists; pptx never overwrites a file",
        out=None,
        beside={"build/deck.pptx": b"hand edits"},
    ),
    "a second run without -o": Refusal(
        f"{DEFAULT_OUT}: already exists; pptx never overwrites a file",
        out=None,
        twice=True,
    ),
    "an unknown style": Refusal(
        f"style 'sepia' is unknown; known styles: {KNOWN}",
        style="sepia",
        reader=_unread,
    ),
    "an unknown start_style, even with a style": Refusal(
        f"start_style 'nope' is unknown; known styles: {KNOWN}", setting="nope"
    ),
    "a layout without a drawing": Refusal(
        "deck.yaml: slide 1 (statement): layout 'statement' has no PowerPoint drawing; "
        f"layouts with one: {DRAWN}",
        deck=STATEMENT,
        undrawn="statement",
    ),
    "no installed browser": Refusal("no browser", reader=_failing("no browser")),
    "no answer in time": Refusal("no answer", reader=_failing("no answer")),
    "a malformed reading": Refusal(
        "the page's reading cannot be used: the page is not a map; run this again, and "
        "report it if it happens twice",
        reader=_malformed,
    ),
}


@pytest.mark.parametrize("case", REFUSALS.values(), ids=REFUSALS)
def test_a_refused_export_writes_nothing_and_says_why_on_one_line(
    case: Refusal,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if case.undrawn is not None:
        monkeypatch.delitem(DRAWINGS, case.undrawn)
    monkeypatch.setattr("src.powerpoint.export.FROM_PAGE", case.from_page)
    beside = {DECK.parent / k: v for k, v in case.beside.items()}
    files = case.fake({DECK: case.deck, **beside, **pack_files()})
    args = ["pptx", str(DECK), "--style", case.style]
    args += [] if case.out is None else ["-o", str(case.out)]
    config = Settings(start_style=case.setting, brand_packs=list(case.packs))
    if case.twice:
        assert main(args, files, config, case.reader) == 0
        capsys.readouterr()
    before = dict(files.binary)

    assert main(args, files, config, case.reader) == 1
    assert files.binary == before
    assert capsys.readouterr().err.splitlines() == [case.line]


def accent_of(data: bytes) -> str:
    """The colour of the statement's kicker: the style's --accent-text."""
    (slide,) = Presentation(io.BytesIO(data)).slides
    kicker: Any = next(s for s in slide.shapes if s.name == "Kicker")
    return f"#{kicker.text_frame.paragraphs[0].runs[0].font.color.rgb}"


def accent(style: str) -> str:
    return look_of(resolve_tokens(STYLES.get(style))).colour("--accent-text").upper()


IN_DARK = STATEMENT.replace("{title: Tracer}", "{title: Tracer, style: neutral-dark}")
# Without --style: the deck, the setting and the --accent-text the kicker is drawn in.
STYLE_ORDER = {
    "meta.style before the setting": (
        IN_DARK, Settings(start_style="atw-chart-room"), accent("neutral-dark"),
    ),
    "the start_style setting": (
        STATEMENT, Settings(start_style="atw-chart-room"), accent("atw-chart-room"),
    ),
    "the registry default": (STATEMENT, Settings(), accent(STYLES.default)),
    "a brand pack's style named by the setting": (
        STATEMENT, Settings(brand_packs=[PACK], start_style="fernhollow-dark"),
        DARK["--accent-text"].upper(),
    ),
}  # fmt: skip


@pytest.mark.parametrize(
    ("deck", "config", "colour"), STYLE_ORDER.values(), ids=STYLE_ORDER
)
def test_without_style_the_export_follows_meta_then_the_setting_then_the_default(
    deck: str, config: Settings, colour: str
) -> None:
    files = FakeFiles({DECK: deck, **pack_files()})

    assert main(["pptx", str(DECK), "-o", str(OUT)], files, config) == 0
    assert accent_of(files.binary[OUT]) == colour
