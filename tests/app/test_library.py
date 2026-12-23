"""The slide library (src/library/, src/deck/library.py, src/deck/uses.py): default slides a deck
names with ``use: <kind>/<variant>``, setting only the fields it changes, and the default deck
that uses every entry that is not an open slide once and every layout at least once except the
always-open ``brief``, so it carries no working mark. A new entry or layout is covered by adding
its file; nothing here names one."""

from typing import Any

import pytest
import yaml
from building import DECK, OUT, FakeFiles, build_text, sections
from markupsafe import escape

from src.cli import main
from src.deck.library import (
    DEFAULT_DECK,
    LIBRARY_DIR,
    entry_path,
    load_library,
)
from src.deck.open_slides import BRIEF
from src.files import FileSystem

pytestmark = pytest.mark.integration

LIBRARY = load_library(FileSystem())


# The tracer: one entry, one deck slide naming it.


def test_a_use_slide_shows_its_own_text_and_the_entry_s_other_fields() -> None:
    deck = (
        "meta: {title: T}\nslides:\n  - use: hook/two-line-statement\n    text: Ours.\n"
    )

    code, files = build_text(deck)

    assert code == 0
    (section,) = sections(files.writes[OUT])
    assert "Ours." in section
    assert str(escape(LIBRARY["hook/two-line-statement"].slide["sub"])) in section
    assert LIBRARY["hook/two-line-statement"].slide["text"] not in section


# The default deck: every entry that is not an open slide once, every layout at least once
# except `brief`.


def test_the_default_deck_checks_clean_and_no_slide_is_open(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(DEFAULT_DECK)]) == 0
    assert capsys.readouterr().out == ""
    assert main(["owners", str(DEFAULT_DECK)]) == 0
    assert capsys.readouterr().out == "no open slides\n"


# The `library` command.


def test_the_library_command_lists_each_entry_by_kind_variant_layout_and_title(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["library"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines == sorted(lines)
    rows = [line.split("\t") for line in lines]
    assert [f"{kind}/{variant}" for kind, variant, _, _ in rows] == sorted(LIBRARY)
    for kind, variant, layout, title in rows:
        held = LIBRARY[f"{kind}/{variant}"]
        assert (layout, title) == (held.layout, held.title)
    # The default deck leaves the open brief out; the library still holds it.
    assert ["hook", "open-brief", BRIEF] in [row[:3] for row in rows]


@pytest.mark.parametrize(
    "verb", [["build", str(DECK)], ["check", str(DECK)], ["library"]]
)
def test_a_library_that_cannot_load_stops_every_command(
    verb: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    broken = LIBRARY_DIR / "hook" / "cover-with-mark.yaml"
    files = FakeFiles({broken: "title: [unclosed", DECK: "meta: {title: T}"})

    assert main(verb, files) == 1
    assert capsys.readouterr().err.startswith("library entry hook/cover-with-mark: ")
    assert files.writes == {}


# `pitch library add`: a slide of a checked deck becomes a default slide in one step, or the
# command writes nothing.

STATEMENT = "{pattern: statement, text: One.}"
LIFTED = "{pattern: statement, text: A lifted line., sub: Under it.}"
ADD = ["--title", "A line", "--when", "Any time."]
LOCAL = "names a local file; lift a slide without local files"


def deck_of(*slides: str, meta: str = "{title: T}") -> str:
    return f"meta: {meta}\nslides:\n" + "".join(f"  - {s}\n" for s in slides)


def add(files: FakeFiles, number: int, name: str, *options: str) -> int:
    argv = ["library", "add", str(DECK), "--slide", str(number), "--as", name]
    return main([*argv, *(options or ADD)], files)


def after(files: FakeFiles, name: str) -> FakeFiles:
    """The files the next command sees: the given ones with what ``files`` wrote."""
    written = {entry_path(name): files.binary[entry_path(name)].decode("utf-8")}
    return FakeFiles({**files.files, **written, **files.writes})


def test_adding_a_deck_s_third_slide_writes_an_entry_and_one_use_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = FakeFiles({DECK: deck_of(STATEMENT, STATEMENT, LIFTED)})

    assert add(files, 3, "hook/new-line") == 0

    assert "added hook/new-line (statement)" in capsys.readouterr().out
    text = files.binary[entry_path("hook/new-line")].decode("utf-8")
    assert list(yaml.safe_load(text)) == ["title", "when", "slide"]
    assert yaml.safe_load(text) == {
        "title": "A line",
        "when": "Any time.",
        "slide": {"pattern": "statement", "text": "A lifted line.", "sub": "Under it."},
    }
    old = DEFAULT_DECK.read_text(encoding="utf-8")
    anchor = "  - use: hook/thesis-with-terminal\n"
    expected = old.replace(anchor, anchor + "  - use: hook/new-line\n")
    assert files.writes == {DEFAULT_DECK: expected}

    then = after(files, "hook/new-line")
    assert main(["library"], then) == 0
    assert "hook\tnew-line\tstatement\tA line" in capsys.readouterr().out.splitlines()
    assert main(["check", str(DEFAULT_DECK)], then) == 0
    assert capsys.readouterr().out == ""
    assert main(["build", str(DEFAULT_DECK), "-o", str(OUT)], then) == 0
    assert any("A lifted line." in s for s in sections(then.writes[OUT]))


def test_adding_the_same_name_twice_changes_nothing_the_second_time(
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = FakeFiles({DECK: deck_of(STATEMENT, STATEMENT, LIFTED)})
    assert add(first, 3, "hook/new-line") == 0
    second = after(first, "hook/new-line")
    capsys.readouterr()

    assert add(second, 3, "hook/new-line") == 1

    assert capsys.readouterr().err == "library entry hook/new-line already exists\n"
    assert (second.writes, second.binary) == ({}, {})


def test_a_slide_from_use_is_written_whole_with_the_deck_s_own_fields() -> None:
    files = FakeFiles({DECK: deck_of("{use: hook/two-line-statement, text: Ours.}")})

    assert add(files, 1, "hook/our-line") == 0

    slide = yaml.safe_load(files.binary[entry_path("hook/our-line")])["slide"]
    assert slide == {**LIBRARY["hook/two-line-statement"].slide, "text": "Ours."}
    assert "use" not in slide


def test_a_new_kind_s_line_goes_at_the_end_of_the_slides() -> None:
    files = FakeFiles({DECK: deck_of(LIFTED)})

    assert add(files, 1, "aside/new-line") == 0

    assert files.writes[DEFAULT_DECK].endswith(
        "  - use: close/closing-question\n  - use: aside/new-line\n"
    )


DRAFT = "{pattern: statement, text: A., status: draft, owner: The deck team}"
REVIEW = "{pattern: statement, text: A., status: review}"
BRIEF_SLIDE = "{pattern: brief, owner: The deck team, title: T, asks: [One], due: Soon}"
SPLIT = "{pattern: split, title: T, visual: {kind: image, src: shot.png}}"
JOURNEY = (
    "{title: T, journey: {picture: line, stations: [{name: Ours, line: a}, {name: B, line: b}, "
    "{name: C, line: c}]}}"
)


TITLED = ("--when", "Any time.", "--title")


@pytest.mark.parametrize(
    ("deck", "call", "said"),
    [
        (deck_of(LIFTED), (1, "Hook/x"), "library entry Hook/x: kind and variant"),
        (deck_of(LIFTED), (1, "hook/a/b"), "library entry hook/a/b: kind and variant"),
        (
            deck_of(LIFTED),
            (1, "hook/two-line-statement"),
            "library entry hook/two-line-statement already exists",
        ),
        (deck_of(LIFTED), (1, "hook/x", *TITLED, " "), "--title must be one line"),
        (deck_of(LIFTED), (1, "hook/x", *TITLED, "a\nb"), "--title must be one line"),
        ("slides: [unclosed", (1, "hook/x"), "deck.yaml: not valid YAML"),
        (deck_of(LIFTED), (4, "hook/x"), "deck.yaml: has no slide 4; it has 1 slides"),
        (deck_of(LIFTED), (0, "hook/x"), "deck.yaml: has no slide 0"),
        (deck_of(BRIEF_SLIDE), (1, "hook/x"), "slide 1 is open (brief); finish it"),
        (deck_of(DRAFT), (1, "hook/x"), "slide 1 is open (draft)"),
        (deck_of(REVIEW), (1, "hook/x"), "slide 1 is open (review)"),
        (deck_of("{use: demo/live-clip}"), (1, "demo/x"), f"slide 1: poster {LOCAL}"),
        (deck_of(SPLIT), (1, "demo/x"), f"slide 1: visual.src {LOCAL}"),
        (
            deck_of("{pattern: statement, text: A., station: Ours}", meta=JOURNEY),
            (1, "hook/x"),
            "default deck: slide 6 (statement): unknown station 'Ours'",
        ),
    ],
    ids=[
        "a name in capitals",
        "a name of three parts",
        "an existing entry",
        "an empty title",
        "a title of two lines",
        "a deck that cannot be read",
        "no such slide",
        "slide zero",
        "a brief",
        "a draft",
        "a review",
        "a local poster",
        "a local picture",
        "a default deck that fails the check",
    ],
)
def test_a_refused_add_writes_nothing_and_says_why_in_one_line(
    deck: str,
    call: tuple[Any, ...],
    said: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = FakeFiles({DECK: deck})

    assert add(files, *call) == 1

    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and said in lines[0], lines
    assert (files.writes, files.binary) == ({}, {})


@pytest.mark.parametrize(
    ("slides", "expected"),
    [
        (
            ("{use: hook/nothing}", "{use: hook/neither}"),
            ["slide 1: unknown use 'hook/nothing'", "slide 2: unknown use"],
        ),
        (
            ("{pattern: statement, txt: A.}", "{pattern: statement}"),
            ["slide 1 (statement)", "slide 2 (statement)"],
        ),
    ],
    ids=["unknown uses", "check findings"],
)
def test_a_deck_with_findings_prints_each_finding_and_writes_nothing(
    slides: tuple[str, ...],
    expected: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = FakeFiles({DECK: deck_of(*slides)})

    assert add(files, 1, "hook/x") == 1

    lines = capsys.readouterr().err.splitlines()
    assert all(line.startswith("deck.yaml: ") for line in lines)
    for start in expected:
        assert any(start in line for line in lines), lines
    assert (files.writes, files.binary) == ({}, {})


def test_add_stops_on_a_library_that_cannot_load(
    capsys: pytest.CaptureFixture[str],
) -> None:
    broken = LIBRARY_DIR / "hook" / "cover-with-mark.yaml"
    files = FakeFiles({broken: "title: [unclosed", DECK: deck_of(LIFTED)})

    assert add(files, 1, "hook/x") == 1
    assert capsys.readouterr().err.startswith("library entry hook/cover-with-mark: ")
    assert (files.writes, files.binary) == ({}, {})
