"""The slide library's commands (src/deck/library_command.py, src/cli.py): a library that cannot
load stops every command, and ``pitch library add`` lifts a slide of a checked deck into a new
entry with one ``use`` line, or writes nothing and says why. How a ``use:`` slide resolves and
the default deck's use of every entry and layout are unit rows of test_library_unit.py. A new
entry or layout is covered by adding its file; nothing here names one."""

from typing import Any

import pytest
import yaml
from building import DECK, OUT, FakeFiles, sections

from src.cli import main
from src.deck.library import (
    DEFAULT_DECK,
    LIBRARY_DIR,
    entry_path,
    load_library,
)
from src.files import FileSystem

pytestmark = pytest.mark.integration

LIBRARY = load_library(FileSystem())


# The `library` command.


@pytest.mark.parametrize(
    "verb",
    [
        ["build", str(DECK)],
        ["check", str(DECK)],
        ["library"],
        ["library", "add", str(DECK), "--slide", "1", "--as", "hook/x"]
        + ["--title", "A line", "--when", "Any time."],
    ],
    ids=["build", "check", "library", "library add"],
)
def test_a_library_that_cannot_load_stops_every_command(
    verb: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    broken = LIBRARY_DIR / "hook" / "cover-with-mark.yaml"
    files = FakeFiles({broken: "title: [unclosed", DECK: "meta: {title: T}"})

    assert main(verb, files) == 1
    assert capsys.readouterr().err.startswith("library entry hook/cover-with-mark: ")
    assert (files.writes, files.binary) == ({}, {})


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
        (deck_of("{use: demo/live-clip}"), (1, "demo/x"), f"slide 1: poster {LOCAL}"),
        (deck_of(SPLIT), (1, "demo/x"), f"slide 1: visual.src {LOCAL}"),
        (
            deck_of("{pattern: statement, text: A., station: Ours}", meta=JOURNEY),
            (1, "hook/x"),
            "default deck: slide 6 (statement): unknown station 'Ours'",
        ),
        (
            deck_of("{use: hook/nothing}", "{use: hook/neither}"),
            (1, "hook/x"),
            (
                "deck.yaml: slide 1: unknown use 'hook/nothing'",
                "deck.yaml: slide 2: unknown use 'hook/neither'",
            ),
        ),
        (
            deck_of("{pattern: statement, text: A., txt: B.}", "{pattern: statement}"),
            (1, "hook/x"),
            (
                "deck.yaml: slide 1 (statement): unknown field 'txt'",
                "deck.yaml: slide 2 (statement): 'text' is required",
            ),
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
        "a draft or a review",
        "a local poster",
        "a local picture",
        "a default deck that fails the check",
        "a deck with unknown uses",
        "a deck with check findings",
    ],
)
def test_a_refused_add_writes_nothing_and_says_why_in_one_line_each(
    deck: str,
    call: tuple[Any, ...],
    said: str | tuple[str, ...],
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = FakeFiles({DECK: deck})

    assert add(files, *call) == 1

    lines = capsys.readouterr().err.splitlines()
    expected = (said,) if isinstance(said, str) else said
    assert len(lines) == len(expected), lines
    assert all(part in line for part, line in zip(expected, lines, strict=True)), lines
    assert (files.writes, files.binary) == ({}, {})
