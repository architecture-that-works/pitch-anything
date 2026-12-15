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
from src.deck.library import DEFAULT_DECK, LIBRARY_DIR, Entry, load_library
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
    data["meta"]["style"] = "atw-chartroom"  # what ?style=atw&mode=light selects
    light.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    assert main(["build", str(DEFAULT_DECK), "-o", str(tmp_path / "dark.html")]) == 0
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "live-clip.svg").write_bytes(
        (LIBRARY_DIR / "demo" / "live-clip.svg").read_bytes()
    )
    assert main(["build", str(light), "-o", str(tmp_path / "light.html")]) == 0

    dark_page = (tmp_path / "dark.html").read_text(encoding="utf-8")
    light_page = (tmp_path / "light.html").read_text(encoding="utf-8")
    assert '<html lang="en" data-style="atw-night">' in dark_page
    assert '<html lang="en" data-style="atw-chartroom">' in light_page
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
