"""A PowerPoint file is checked before it is sent (``pitch preflight``): one line per finding
with its slide, the media, hidden slides, fonts and storyline, an exit code from the one
severity table, and the file left as it was. Every .pptx is invented and built here (ADR-009)."""

import io
import re
from pathlib import Path
from typing import Any, get_args

import pytest
from pptx.presentation import Presentation as Deck
from pptx.slide import Slide
from pptx.util import Inches

from src.cli import main
from src.config import Settings
from src.files import FileSystem
from src.preflight.rules import SEVERITY, Rule
from tests.app.building import FakeFiles
from tests.app.pptx_factory import (
    PICTURE,
    TITLE_AND_CONTENT,
    TITLE_SLIDE,
    SlideMaker,
    deck,
    parts_of,
    zipped,
)

PPTX = Path("/talks/harbour.pptx")
LONG_TITLE = (
    "Lakeview harbour doubled its visitors this spring because the two new piers "
    "opened on time for everyone"
)
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def slide(
    title: str | None,
    body: str = "",
    *,
    subtitle: str = "",
    alt: str | None = None,
    font: str = "",
) -> SlideMaker:
    """A slide with a title (None leaves it empty), a body or a subtitle, and optionally a
    picture with the given alternative text, or a typeface on its title."""

    def make(prs: Deck) -> Slide:
        made = prs.slides.add_slide(
            prs.slide_layouts[TITLE_SLIDE if subtitle else TITLE_AND_CONTENT]
        )
        shapes: Any = made.shapes
        if title is not None:
            shapes.title.text = title
            if font:
                shapes.title.text_frame.paragraphs[0].runs[0].font.name = font
        placeholder: Any = made.placeholders[1]
        if subtitle or body:
            placeholder.text_frame.text = subtitle or body
        if alt is not None:
            picture = shapes.add_picture(io.BytesIO(PICTURE), Inches(1), Inches(1))
            picture._element._nvXxPr.cNvPr.set("descr", alt)
        return made

    return make


def hidden(maker: SlideMaker) -> SlideMaker:
    """The slide ``maker`` makes, hidden from the show."""

    def make(prs: Deck) -> Slide:
        made = maker(prs)
        made._element.set("show", "0")
        return made

    return make


def on_second_master(data: bytes, number: int, label: str) -> bytes:
    """``data`` with slide ``number`` moved to a second master whose footer reads ``label``."""
    parts = parts_of(data)
    master = parts["ppt/slideMasters/slideMaster1.xml"].decode()
    footer = master.index('type="ftr"')
    empty = '<a:p><a:endParaRPr lang="en-US"/></a:p>'
    at = master.index(empty, footer)
    master = (
        master[:at]
        + f"<a:p><a:r><a:t>{label}</a:t></a:r></a:p>"
        + master[at + len(empty) :]
    )
    master = re.sub(
        r"<p:sldLayoutIdLst>.*?</p:sldLayoutIdLst>",
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483700" r:id="rId1"/></p:sldLayoutIdLst>',
        master,
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{_R}/slideLayout" Target="../slideLayouts/slideLayout12.xml"/>'
        f'<Relationship Id="rId2" Type="{_R}/theme" Target="../theme/theme2.xml"/>'
        "</Relationships>"
    )
    kind = "application/vnd.openxmlformats-officedocument"
    overrides = (
        f'<Override PartName="/ppt/slideMasters/slideMaster2.xml" ContentType="{kind}.presentationml.slideMaster+xml"/>'
        f'<Override PartName="/ppt/slideLayouts/slideLayout12.xml" ContentType="{kind}.presentationml.slideLayout+xml"/>'
        f'<Override PartName="/ppt/theme/theme2.xml" ContentType="{kind}.theme+xml"/>'
    )
    slide_rels = f"ppt/slides/_rels/slide{number}.xml.rels"
    parts |= {
        "ppt/slideMasters/slideMaster2.xml": master.encode(),
        "ppt/slideMasters/_rels/slideMaster2.xml.rels": rels.encode(),
        "ppt/slideLayouts/slideLayout12.xml": parts[
            "ppt/slideLayouts/slideLayout2.xml"
        ],
        "ppt/slideLayouts/_rels/slideLayout12.xml.rels": parts[
            "ppt/slideLayouts/_rels/slideLayout2.xml.rels"
        ].replace(b"slideMaster1.xml", b"slideMaster2.xml"),
        "ppt/theme/theme2.xml": parts["ppt/theme/theme1.xml"],
        "ppt/presentation.xml": parts["ppt/presentation.xml"].replace(
            b"</p:sldMasterIdLst>",
            b'<p:sldMasterId id="2147483690" r:id="rId90"/></p:sldMasterIdLst>',
        ),
        "ppt/_rels/presentation.xml.rels": parts[
            "ppt/_rels/presentation.xml.rels"
        ].replace(
            b"</Relationships>",
            f'<Relationship Id="rId90" Type="{_R}/slideMaster" '
            'Target="slideMasters/slideMaster2.xml"/></Relationships>'.encode(),
        ),
        "[Content_Types].xml": parts["[Content_Types].xml"].replace(
            b"</Types>", overrides.encode() + b"</Types>"
        ),
        slide_rels: re.sub(
            rb"slideLayout\d+\.xml", b"slideLayout12.xml", parts[slide_rels]
        ),
    }
    return zipped(parts)


def words(count: int) -> str:
    return " ".join(["pier"] * count)


@pytest.fixture
def preflight(capsys: pytest.CaptureFixture[str]) -> Any:
    """Runs ``pitch preflight`` on a .pptx held in memory: its exit code and printed lines."""

    def call(
        data: bytes,
        *options: str,
        limit: float = 20,
        extra: dict[Path, bytes] | None = None,
    ) -> tuple[int, list[str]]:
        files = FakeFiles({PPTX: data, **(extra or {})})
        config = Settings(pptx_size_limit_mb=limit)
        code = main(["preflight", str(PPTX), *options], files, config)
        return code, capsys.readouterr().out.splitlines()

    return call


def findings(lines: list[str]) -> list[str]:
    return [line for line in lines if re.match(r"(slide \d+|file): ", line)]


def section(lines: list[str], name: str) -> list[str]:
    """The indented lines under ``name:``, or the text after it on its own line."""
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{name}:"))
    rest = lines[start].removeprefix(f"{name}:").strip()
    body = []
    for line in lines[start + 1 :]:
        if not line.startswith(" "):
            break
        body.append(line)
    return body or [rest]


CLEAN = (
    slide(
        "Lakeview harbour doubled its visitors this spring",
        words(20),
        font="Invented Text",
    ),
    slide("Two new piers carry the growth", words(30), alt="Two piers at dusk"),
)


def test_a_too_long_title_is_the_one_error_and_both_titles_make_the_storyline(
    preflight: Any,
) -> None:
    code, lines = preflight(deck(slide(LONG_TITLE, words(10)), CLEAN[1]))
    assert findings(lines) == [
        f"slide 1: error title-too-long: the title has 17 words, more than 15: {LONG_TITLE!r}"
    ]
    assert section(lines, "storyline") == [
        f"  {LONG_TITLE}",
        "  Two new piers carry the growth",
    ]
    assert code == 1


def test_a_file_with_four_problems_gives_exactly_those_four_findings(
    preflight: Any,
) -> None:
    data = deck(
        slide(LONG_TITLE, words(10)),
        slide("The north pier carries most of the traffic", words(90)),
        slide("The south pier opens a week later", words(10)),
        slide("Visitors stay longer near the water", words(10), alt=""),
        slide("We ask for a third pier by autumn", words(10)),
    )
    code, lines = preflight(on_second_master(data, 3, "Public"))
    assert [
        line.split(":")[0] + ":" + line.split(":")[1] for line in findings(lines)
    ] == [
        "slide 1: error title-too-long",
        "slide 2: error words-over-budget",
        "slide 3: error master-label-differs",
        "slide 4: warning picture-no-alt",
    ]
    assert "'Public'" in findings(lines)[2]
    assert "98 words, over the briefing budget of 70" in findings(lines)[1]
    assert code == 1


def test_a_clean_file_gives_no_finding_and_exits_0(preflight: Any) -> None:
    code, lines = preflight(deck(*CLEAN))
    assert findings(lines) == []
    assert section(lines, "fonts") == ["none"]  # the theme's own font is not listed
    assert section(lines, "media")[0].startswith("  ppt/media/image")
    assert code == 0


def test_a_non_theme_font_is_listed_once(preflight: Any) -> None:
    data = deck(
        slide("Lakeview harbour doubled its visitors", font="Mono Invented"),
        slide("Two new piers carry the growth", font="Mono Invented"),
    )
    code, lines = preflight(data)
    assert section(lines, "fonts") == ["Mono Invented"]
    assert code == 0


def test_a_size_limit_below_the_file_s_size_warns_naming_both_sizes(
    preflight: Any,
) -> None:
    data = deck(*CLEAN)
    code, lines = preflight(data, limit=0.01)
    size = f"{len(data) / (1024 * 1024):.2f} MB"
    assert findings(lines) == [
        f"file: warning file-too-large: the file is {size}, over the limit of 0.01 MB"
    ]
    assert code == 0


def test_a_lock_file_beside_it_is_an_error(preflight: Any) -> None:
    lock = PPTX.with_name("~$" + PPTX.name)
    code, lines = preflight(deck(*CLEAN), extra={lock: b"owner"})
    assert findings(lines) == [
        (
            "file: error file-locked: ~$harbour.pptx is beside it: the file is open in "
            "PowerPoint, maybe unsaved"
        )
    ]
    assert code == 1


def test_a_hidden_slide_is_listed_and_its_words_not_counted(preflight: Any) -> None:
    data = deck(CLEAN[0], hidden(slide("Backup figures per pier", words(200))))
    code, lines = preflight(data)
    assert findings(lines) == []
    assert section(lines, "hidden") == ["2"]
    assert code == 0


def test_the_purpose_sets_the_word_budget(preflight: Any) -> None:
    data = deck(slide("The north pier carries most of the traffic", words(100)))
    assert preflight(data)[0] == 1
    code, lines = preflight(data, "--purpose", "reference")
    assert (code, findings(lines)) == (0, [])


def test_a_subtitle_is_shown_under_its_title_and_held_to_the_title_rules(
    preflight: Any,
) -> None:
    data = deck(slide("Lakeview harbour grew", subtitle=LONG_TITLE), CLEAN[1])
    code, lines = preflight(data)
    assert findings(lines) == [
        f"slide 1: error title-too-long: the subtitle has 17 words, more than 15: {LONG_TITLE!r}"
    ]
    assert section(lines, "storyline")[:2] == [
        "  Lakeview harbour grew",
        f"    {LONG_TITLE}",
    ]
    assert code == 1


def test_a_subtitle_is_checked_when_its_slide_has_no_title(preflight: Any) -> None:
    data = deck(slide(None, subtitle=LONG_TITLE), CLEAN[1])
    code, lines = preflight(data)
    assert findings(lines) == [
        "slide 1: error title-missing: the slide has no title",
        f"slide 1: error title-too-long: the subtitle has 17 words, more than 15: {LONG_TITLE!r}",
    ]
    assert code == 1


def test_missing_repeated_and_colon_titles_are_found(preflight: Any) -> None:
    data = deck(
        slide(None, words(5)),
        slide("Piers: north: south", words(5)),
        slide("Piers: north: south.", words(5)),
    )
    code, lines = preflight(data)
    assert [line.split(": ")[1] for line in findings(lines)] == [
        "error title-missing",
        "warning title-colons",
        "warning title-repeated",
        "warning title-colons",
    ]
    assert section(lines, "storyline")[0] == "  (no title)"
    assert code == 1


@pytest.mark.parametrize(
    ("data", "cause"),
    [
        (b"not a zip", "not a PowerPoint file"),
        (zipped({"a.txt": b"x"}), "not a PowerPoint file"),
    ],
)
def test_an_unreadable_file_prints_the_cause_and_exits_1(
    preflight: Any, data: bytes, cause: str
) -> None:
    code, lines = preflight(data)
    assert code == 1
    assert len(lines) == 1 and cause in lines[0]


def test_a_missing_file_exits_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    path = str(tmp_path / "gone.pptx")
    assert main(["preflight", path], FileSystem(), Settings()) == 1
    assert "no such file" in capsys.readouterr().out


def test_the_command_leaves_the_file_s_bytes_and_time_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "harbour.pptx"
    path.write_bytes(deck(slide(LONG_TITLE, words(10)), *CLEAN))
    before = (path.read_bytes(), path.stat().st_mtime_ns)
    assert main(["preflight", str(path)], FileSystem(), Settings()) == 1
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["harbour.pptx"]
    capsys.readouterr()


def test_every_rule_has_one_severity() -> None:
    assert set(SEVERITY) == set(get_args(Rule))
    assert set(SEVERITY.values()) <= {"error", "warning"}
