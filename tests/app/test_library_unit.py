"""The slide library read without a build (src/deck/library.py, src/deck/uses.py): an
overridden list, a slide without `use`, the default deck's use of every entry and layout,
the loader and its malformed entries, and which clips may be lifted."""

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_library import LIBRARY, LOCAL

from src.deck.layouts import load_layouts
from src.deck.library import (
    DEFAULT_DECK,
    Entry,
    lift_problem,
    load_library,
)
from src.deck.loader import read_deck
from src.deck.open_slides import BRIEF
from src.deck.structure import DefinitionError
from src.deck.uses import resolve_uses
from src.files import FileSystem

pytestmark = pytest.mark.unit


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


def test_the_loader_reads_each_entry_by_kind_and_variant() -> None:
    library = load_library(FakeLibrary({"hook/a-line": entry()}), Path("lib"))

    assert library == {
        "hook/a-line": Entry(
            title="A slide",
            when="Any time.",
            slide={"pattern": "statement", "text": "A line."},
        )
    }


# Loading: a malformed entry names itself and its cause.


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
