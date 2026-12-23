"""The slide library read without a build (src/deck/library.py, src/deck/uses.py): how a `use:`
slide resolves and when it is a finding, the default deck's use of every entry and layout, the
loader and its malformed entries, and which clips may be lifted."""

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_library import LIBRARY, LOCAL

from src.deck.layouts import load_layouts, models
from src.deck.library import (
    DEFAULT_DECK,
    Entry,
    lift_problem,
    load_library,
)
from src.deck.loader import read_deck
from src.deck.open_slides import BRIEF
from src.deck.structure import DefinitionError
from src.deck.uses import resolve_and_check, resolve_uses
from src.files import FileSystem

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))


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


def _slides(*slides: Any) -> dict[str, Any]:
    return {"meta": {"title": "T"}, "slides": list(slides)}


def _entry(name: str, **own: Any) -> dict[str, Any]:
    return {**LIBRARY[name].slide, **own}


STATEMENT = {"pattern": "statement", "text": "A line."}


# A `use:` slide becomes its entry's slide with each of its own fields replacing the entry's,
# whole; a slide without `use`, or a deck or slide of the wrong shape, is left for the check.
@pytest.mark.parametrize(
    ("deck", "resolved"),
    [
        (
            _slides({"use": "hook/two-line-statement", "text": "Ours."}),
            _slides(_entry("hook/two-line-statement", text="Ours.")),
        ),
        (
            _slides({"use": "team/six-cards", "cards": []}),
            _slides(_entry("team/six-cards", cards=[])),
        ),
        (_slides(STATEMENT, "not a slide"), _slides(STATEMENT, "not a slide")),
        (["a list"], ["a list"]),
    ],
    ids=[
        "the entry's fields with its own text",
        "an overridden list replaces the entry's whole",
        "a slide without use",
        "a deck that is a list",
    ],
)
def test_a_use_slide_takes_the_entry_s_fields_with_its_own_replacing_them(
    deck: Any, resolved: Any
) -> None:
    assert resolve_uses(deck, LIBRARY) == (resolved, [])
    assert LIBRARY["team/six-cards"].slide["cards"]  # the entry itself is left as it is


def _known(kind: str) -> str:
    return ", ".join(sorted(n for n in LIBRARY if n.startswith(f"{kind}/")))


FORM = "slide 1: 'use' must be a library entry as '<kind>/<variant>'"


# A `use` naming no entry is one finding naming the slide and the entries it may have meant; a
# resolved slide is then checked like any other (resolve_and_check, as every command runs it).
@pytest.mark.parametrize(
    ("slide", "message"),
    [
        (
            {"use": "hook/nowhere"},
            f"slide 1: unknown use 'hook/nowhere'; known entries of 'hook': {_known('hook')}",
        ),
        (
            {"use": "metric/three-numbers"},
            ("slide 1: unknown use 'metric/three-numbers'; nearest entries: "
            "metrics/three-numbers, "),
        ),
        ({"use": "hook"}, FORM),
        ({"use": 42}, FORM),
        ({"use": "quote/peer-words", "x": 1}, "slide 1 (quote): unknown field 'x'"),
    ],
    ids=[
        "an unknown variant",
        "an unknown kind",
        "no variant",
        "a number",
        "a resolved slide with a field its layout lacks",
    ],
)  # fmt: skip
def test_a_use_naming_no_entry_or_a_resolved_slide_that_fails_is_one_finding(
    slide: dict[str, Any], message: str
) -> None:
    _, findings = resolve_and_check(_slides(slide), LIBRARY, LAYOUTS)

    (finding,) = findings
    assert finding.slide == 1
    assert finding.message.startswith(message)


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
