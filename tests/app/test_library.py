"""The slide library (src/library/, src/deck/library.py, src/deck/uses.py): default slides a deck
names with ``use: <kind>/<variant>``, setting only the fields it changes, and the default deck
that uses every entry that is not an open slide once and every layout at least once except the
always-open ``brief``, so it carries no working mark. A new entry or layout is covered by adding
its file; nothing here names one."""

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml
from building import DECK, OUT, FakeFiles, build_text, sections
from markupsafe import escape

from src.cli import main
from src.deck.layouts import load_layouts
from src.deck.library import (
    DEFAULT_DECK,
    LIBRARY_DIR,
    Entry,
    entry_path,
    lift_problem,
    load_library,
)
from src.deck.loader import read_deck
from src.deck.open_slides import BRIEF
from src.deck.structure import DefinitionError
from src.deck.uses import resolve_uses
from src.files import FileSystem

FIXTURES = Path(__file__).parent / "fixtures" / "library"
LIBRARY = load_library(FileSystem())
# A `brief` is always open, so the default deck leaves out every entry of that layout.
OPEN = {name for name, held in LIBRARY.items() if held.layout == BRIEF}
USED = Counter(
    slide["use"] for slide in read_deck(FileSystem(), DEFAULT_DECK)["slides"]
)


class FakeLibrary:
    """A library folder in memory: ``{"<kind>/<variant>": yaml text}``."""

    def __init__(self, entries: dict[str, str]) -> None:
        self.entries = entries

    def read_text(self, path: Path) -> str:
        return self.entries[f"{path.parent.name}/{path.stem}"]

    def read_bytes(self, path: Path) -> bytes:
        return self.read_text(path).encode()

    def exists(self, path: Path) -> bool:
        return f"{path.parent.name}/{path.stem}" in self.entries

    def size(self, path: Path) -> int:
        return len(self.read_bytes(path))

    def list_folders(self, folder: Path) -> list[str]:
        return sorted({name.split("/")[0] for name in self.entries})

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        return sorted(
            name.split("/")[1]
            for name in self.entries
            if name.split("/")[0] == folder.name
        )


def entry(**fields: Any) -> str:
    return yaml.safe_dump(
        {
            "title": "A slide",
            "when": "Any time.",
            "slide": {"pattern": "statement", "text": "A line."},
            **fields,
        }
    )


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


def test_three_use_slides_build_with_an_overridden_title_and_list(
    tmp_path: Path,
) -> None:
    out = tmp_path / "deck.html"

    assert main(["build", str(FIXTURES / "use_three.yaml"), "-o", str(out)]) == 0

    cover, agenda, closing = sections(out.read_text(encoding="utf-8"))
    library = {name: e.slide for name, e in LIBRARY.items()}
    assert "Our own opening line" in cover
    assert library["hook/cover-with-mark"]["subtitle"] in cover
    assert library["hook/cover-with-mark"]["title"] not in cover
    assert "Where we stand" in agenda and "Where we go" in agenda
    assert library["agenda/road-ahead"]["title"] in agenda
    assert all(p not in agenda for p in library["agenda/road-ahead"]["points"])
    assert str(escape(library["close/closing-question"]["title"])) in closing


def test_an_overridden_list_replaces_the_entry_s_list_whole() -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"use": "team/six-cards", "cards": []}]}

    resolved, findings = resolve_uses(deck, LIBRARY)

    assert findings == []
    assert resolved["slides"][0]["cards"] == []
    assert "use" not in resolved["slides"][0]
    assert LIBRARY["team/six-cards"].slide["cards"]


def test_a_slide_without_use_is_left_as_it_is() -> None:
    slide = {"pattern": "statement", "text": "A line."}
    deck = {"meta": {"title": "T"}, "slides": [slide, "not a slide"]}

    assert resolve_uses(deck, LIBRARY) == (deck, [])
    assert resolve_uses(["a list"], LIBRARY) == (["a list"], [])


# The default deck: every entry that is not an open slide once, every layout at least once
# except `brief`.


def test_the_default_deck_uses_every_final_library_entry_exactly_once() -> None:
    unused = sorted(set(LIBRARY) - OPEN - set(USED))
    repeated = sorted(name for name, count in USED.items() if count > 1)

    assert unused == [], f"the default deck does not use {', '.join(unused)}"
    assert repeated == [], f"the default deck uses more than once {', '.join(repeated)}"
    assert "hook/open-brief" in OPEN
    assert set(USED) & OPEN == set(), "the default deck uses an open slide"


def test_the_default_deck_uses_every_layout_but_the_brief_at_least_once() -> None:
    layouts = {LIBRARY[name].layout for name in USED if name in LIBRARY}

    missing = sorted(set(load_layouts(FileSystem())) - layouts - {BRIEF})

    assert missing == [], f"no default slide shows layout {', '.join(missing)}"


def test_the_default_deck_names_only_library_slides() -> None:
    assert set(USED) <= set(LIBRARY)
    assert sum(USED.values()) == len(read_deck(FileSystem(), DEFAULT_DECK)["slides"])


def test_the_default_deck_checks_clean_and_no_slide_is_open(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(DEFAULT_DECK)]) == 0
    assert capsys.readouterr().out == ""
    assert main(["owners", str(DEFAULT_DECK)]) == 0
    assert capsys.readouterr().out == "no open slides\n"


def test_the_default_deck_builds_with_no_working_mark(tmp_path: Path) -> None:
    out = tmp_path / "default.html"

    assert main(["build", str(DEFAULT_DECK), "-o", str(out)]) == 0

    page = out.read_text(encoding="utf-8")
    assert 'data-mark="draft-note"' not in page
    assert 'data-mark="owner-chip"' not in page


def test_the_default_deck_starts_in_atw_dark_with_the_markup_of_atw_light(
    tmp_path: Path,
) -> None:
    data = read_deck(FileSystem(), DEFAULT_DECK)
    assert "style" not in data["meta"]
    light = tmp_path / "light.yaml"
    data["meta"]["style"] = "atw-chart-room"  # what ?style=atw&mode=light selects
    light.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    assert main(["build", str(DEFAULT_DECK), "-o", str(tmp_path / "dark.html")]) == 0
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "live-clip.svg").write_bytes(
        (LIBRARY_DIR / "demo" / "live-clip.svg").read_bytes()
    )
    assert main(["build", str(light), "-o", str(tmp_path / "light.html")]) == 0

    dark_page = (tmp_path / "dark.html").read_text(encoding="utf-8")
    light_page = (tmp_path / "light.html").read_text(encoding="utf-8")
    assert '<html lang="en" data-style="atw-deep-water">' in dark_page
    assert '<html lang="en" data-style="atw-chart-room">' in light_page
    assert sections(dark_page) == sections(light_page)
    assert len(sections(dark_page)) == len(data["slides"])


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


# Loading: a malformed entry names itself and its cause.


def test_the_loader_reads_each_entry_by_kind_and_variant() -> None:
    library = load_library(FakeLibrary({"hook/a-line": entry()}), Path("lib"))

    assert library == {
        "hook/a-line": Entry(
            title="A slide",
            when="Any time.",
            slide={"pattern": "statement", "text": "A line."},
        )
    }


@pytest.mark.parametrize(
    ("name", "text", "cause"),
    [
        ("hook/Upper", entry(), "lowercase words joined by hyphens"),
        ("hook/a-line", "[1, 2]", "must be a map of title, when and slide"),
        ("hook/a-line", entry(audience="peers"), "unknown key audience"),
        ("hook/a-line", entry(when=""), "'when' is required"),
        ("hook/a-line", entry(title="One\nTwo"), "'title' must be one line"),
        ("hook/a-line", entry(slide=["statement"]), "'slide' must be a map"),
        (
            "hook/a-line",
            entry(slide={"use": "hook/other", "pattern": "statement"}),
            "'slide' may not carry 'use'",
        ),
        ("hook/a-line", entry(slide={"text": "A"}), "must name its layout"),
        ("hook/a-line", "title: [unclosed", "not valid YAML"),
    ],
    ids=[
        "a name in capitals",
        "not a map",
        "an unknown key",
        "no when",
        "a title of two lines",
        "a slide that is a list",
        "a slide using another entry",
        "a slide without a layout",
        "broken YAML",
    ],
)
def test_a_malformed_entry_fails_to_load_naming_the_entry(
    name: str, text: str, cause: str
) -> None:
    with pytest.raises(DefinitionError) as raised:
        load_library(FakeLibrary({name: text}), Path("lib"))

    assert str(raised.value).startswith(f"library entry {name}: ")
    assert cause in str(raised.value)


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


@pytest.mark.parametrize(
    ("clip", "refused"),
    [("https://example.com/run.mp4", False), ("http://example.com/run.mp4", False)]
    + [("run.mp4", True)],
)
def test_an_online_clip_may_be_lifted_and_a_local_one_not(
    clip: str, refused: bool
) -> None:
    # A demo's poster is always a local file, so only the rule itself shows the clip's.
    problem = lift_problem(3, {"pattern": "demo", "clip": clip})

    assert (problem is not None) == refused
    assert problem is None or problem.startswith(f"slide 3: clip {LOCAL}")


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
