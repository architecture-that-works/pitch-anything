"""The preflight rules (src/preflight/rules.py) on the facts of a PowerPoint file held in memory:
one row per rule and per boundary of the size limit and the word budget, the sections that are
only shown, and the one severity table every rule has exactly one row of. Reading the facts
from a .pptx and the exit code are in test_pptx_preflight.py."""

from dataclasses import replace
from typing import get_args

import pytest

from src.deck.structure import WORD_BUDGETS, Purpose
from src.ingest.theme import Theme
from src.preflight.reading import PictureInfo, Presentation, SlideInfo
from src.preflight.rules import MB, SEVERITY, Rule, info, preflight

pytestmark = pytest.mark.unit

THEME = Theme(major="Invented Head", minor="Invented Text")
LONG = (
    "Lakeview harbour doubled its visitors this spring because the two new piers "
    "opened on time for everyone"
)  # 17 words, over the 15 a title may have
SIZE = 1000


def shown(
    title: str | None,
    words: int = 10,
    *,
    subtitle: str | None = None,
    label: str = "",
    alt: str | None = None,
) -> SlideInfo:
    """A shown slide; its number is set by ``pres``."""
    pictures = () if alt is None else (PictureInfo("Picture 3", alt),)
    return SlideInfo(0, False, title, subtitle, words, label, pictures)


def hidden(slide: SlideInfo) -> SlideInfo:
    return replace(slide, hidden=True)


def pres(
    *slides: SlideInfo,
    media: tuple[tuple[str, int], ...] = (),
    fonts: tuple[str, ...] = (),
) -> Presentation:
    numbered = tuple(replace(s, number=n) for n, s in enumerate(slides, 1))
    return Presentation(numbered, media, fonts, THEME)


def lines(p: Presentation, size: int = SIZE, limit_mb: float = 20, lock: str | None = None,
          purpose: Purpose = "briefing") -> list[str]:  # fmt: skip
    return [f.line() for f in preflight(p, size, limit_mb, lock, purpose)]


GOOD = (shown("Lakeview harbour grew"), shown("Two new piers carry the growth"))


@pytest.mark.parametrize(
    ("presentation", "found"),
    [
        (pres(*GOOD), []),
        (
            pres(shown(LONG), GOOD[1]),
            [f"slide 1: error title-too-long: the title has 17 words, more than 15: {LONG!r}"],
        ),
        (pres(shown(None), GOOD[1]), ["slide 1: error title-missing: the slide has no title"]),
        (
            pres(shown("The north pier"), shown("the north  pier.")),
            ["slide 2: warning title-repeated: the title repeats slide 1: 'the north  pier.'"],
        ),
        (
            pres(shown("Piers: north: south")),
            [("slide 1: warning title-colons: the title has more than one colon: "
             "'Piers: north: south'")],
        ),
        (
            pres(shown("Lakeview harbour grew", subtitle=LONG)),
            [f"slide 1: error title-too-long: the subtitle has 17 words, more than 15: {LONG!r}"],
        ),
        (
            pres(shown(None, subtitle=LONG)),
            [
                "slide 1: error title-missing: the slide has no title",
                f"slide 1: error title-too-long: the subtitle has 17 words, more than 15: {LONG!r}",
            ],
        ),
        (
            pres(shown("A pier at dusk", alt=""), shown("Two piers", alt="Two piers at dusk")),
            ["slide 1: warning picture-no-alt: picture 'Picture 3' has no alt text"],
        ),
        (
            pres(*GOOD, shown("We ask for a third pier", label="Public")),
            [("slide 3: error master-label-differs: its master's footer label is 'Public'; "
             "most slides carry none")],
        ),
        (pres(GOOD[0], hidden(shown("Backup figures per pier", 200))), []),
    ],
    ids=[
        "a clean file",
        "a too-long title",
        "a missing title",
        "a repeated title",
        "a title of two colons",
        "a too-long subtitle under its title",
        "a subtitle on a slide without a title",
        "a picture without alt text",
        "a master's label that differs",
        "a hidden slide's words not counted",
    ],
)  # fmt: skip
def test_each_rule_is_one_finding_naming_the_slide_and_what_is_wrong(
    presentation: Presentation, found: list[str]
) -> None:
    assert lines(presentation) == found


def test_a_lock_file_beside_it_is_an_error_naming_it() -> None:
    assert lines(pres(*GOOD), lock="~$harbour.pptx") == [
        (
            "file: error file-locked: ~$harbour.pptx is beside it: the file is open in "
            "PowerPoint, maybe unsaved"
        )
    ]


@pytest.mark.parametrize(
    ("size", "found"),
    [
        (MB - 1, []),
        (MB, []),
        (MB + MB // 100, ["file: warning file-too-large: the file is 1.01 MB, over the limit of 1 MB"]),
    ],
    ids=["under the limit", "at the limit", "over the limit"],
)  # fmt: skip
def test_a_file_over_the_size_limit_warns_naming_both_sizes(
    size: int, found: list[str]
) -> None:
    assert lines(pres(*GOOD), size=size, limit_mb=1) == found


@pytest.mark.parametrize(
    ("purpose", "over"),
    [(purpose, over) for purpose in get_args(Purpose) for over in (False, True)],
    ids=[f"{p} {w}" for p in get_args(Purpose) for w in ("at", "over")],
)
def test_a_shown_slide_over_its_purpose_s_word_budget_is_an_error(
    purpose: Purpose, over: bool
) -> None:
    budget = WORD_BUDGETS[purpose]
    words = budget + over

    found = lines(pres(shown("The north pier", words)), purpose=purpose)

    assert found == (
        [f"slide 1: error words-over-budget: {words} words, over the {purpose} budget of {budget}"]
        if over
        else []
    )  # fmt: skip


@pytest.mark.parametrize(
    ("presentation", "section"),
    [
        (pres(*GOOD), ["media: none", "hidden: none", "fonts: none"]),
        (
            pres(*GOOD, media=(("ppt/media/image1.png", 512), ("ppt/media/clip.mp4", 2 * MB))),
            ["media:", "  ppt/media/image1.png  512 bytes", "  ppt/media/clip.mp4  2.00 MB"],
        ),
        (pres(GOOD[0], hidden(shown("Backup"))), ["hidden: 2"]),
        (
            pres(*GOOD, fonts=("+mj-lt", "Invented Head", "Invented Text", "Mono Invented")),
            ["fonts: Mono Invented"],
        ),
        (
            pres(shown(None), shown("Lakeview harbour grew", subtitle="Two piers")),
            ["storyline:", "  (no title)", "  Lakeview harbour grew", "    Two piers"],
        ),
    ],
    ids=["nothing to show", "media with sizes", "hidden slides", "non-theme fonts", "storyline"],
)  # fmt: skip
def test_the_shown_sections_list_media_hidden_slides_fonts_and_the_storyline(
    presentation: Presentation, section: list[str]
) -> None:
    shown_lines = info(presentation)

    start = shown_lines.index(section[0])
    assert shown_lines[start : start + len(section)] == section


def test_every_rule_has_one_severity() -> None:
    assert set(SEVERITY) == set(get_args(Rule))
    assert set(SEVERITY.values()) <= {"error", "warning"}
