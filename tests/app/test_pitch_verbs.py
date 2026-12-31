"""Each ``pitch`` verb outcome, proved once end to end on real files in a temporary folder:
build (a page), check (clean, a finding, an unknown style refused as the build refuses it, a
pack named by ``--brand-pack``, a plain style under ``--packs-only``), owners, schema, library
(list, add), pptx (a file in a new build/ folder beside the deck), preflight (the exit code
from the one severity table) and import (a deck.yaml and its picture in a folder, and an import
where the library and the settings cannot load), the library's default deck in both formats,
and settings that cannot be loaded stopping a check as they stop a build. One table holds every
verb's refusal: exit 1 with nothing on stdout and why it stopped on stderr (a build or pptx
finding, ``--final`` with open slides, check and owners of an unreadable deck, owners of a deck
with a finding, a refused library add, preflight of a missing or unimportable file, an import
into a folder that holds a deck.yaml), and wrong
usage exiting 2 with its usage on stderr.

Every case reaches the command line through ``src.cli.main(argv, files, config)``, on the real
file system; every deck and .pptx is invented (ADR-009) and a page is read as text, never
rendered (ADR-012): pptx takes the fake page reader. Budget: 1 second per case, 3 seconds for the one case that starts a process
of its own; no case asserts its time, and how CI measures the run is in tests/README.md § Time."""

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple, cast

import pytest
import yaml
from building import build_deck, fake_page_reader, write_pack
from pptx import Presentation
from test_check import FIXTURES, LAYOUTS, LIBRARY, ROOT
from test_pptx_preflight import CLEAN, LONG_TITLE, slide, words

from src import cli
from src.cli import main
from src.config import Settings
from src.deck.library import DEFAULT_DECK, LIBRARY_DIR, entry_path, load_library
from src.deck.schema import build_deck_schema
from src.files import FileSystem
from src.preflight.rules import SEVERITY, Rule
from tests.app.pptx_factory import deck as pptx_deck
from tests.app.pptx_factory import picture

pytestmark = pytest.mark.system

TWO_COVERS: dict[str, Any] = {
    "meta": {"title": "Harbour plan"},
    "slides": [
        {"pattern": "cover", "title": "Opening pier", "kicker": "Q3"},
        {"pattern": "cover", "title": "Closing pier"},
    ],
}
# One strict-check finding: a cover without its title.
ONE_FINDING: dict[str, Any] = {
    "meta": {"title": "Harbour plan"},
    "slides": [{"pattern": "cover"}],
}
# Two open slides, each with its own owner, after a final one.
TWO_OPEN: dict[str, Any] = {
    "meta": {"title": "Harbour plan"},
    "slides": [
        {"pattern": "cover", "title": "Signed off", "status": "final"},
        {
            "pattern": "cover",
            "title": "In the making",
            "status": "draft",
            "owner": "Ana",
        },
        {"pattern": "cover", "title": "Being read", "status": "review", "owner": "Ben"},
    ],
}


def written(folder: Path, deck: dict[str, Any]) -> Path:
    """``deck`` written into ``folder`` as deck.yaml."""
    path = folder / "deck.yaml"
    path.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    return path


def names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


# build


def test_build_writes_the_page(tmp_path: Path) -> None:
    code, page = build_deck(tmp_path, TWO_COVERS)

    assert code == 0
    assert "Opening pier" in page and "Closing pier" in page


# Every verb's refusal: exit 1, nothing on stdout, why it stopped on stderr


def outcome(argv: list[str], files: FileSystem | None = None) -> int:
    """``main(argv, files)``'s exit code, or the argument parser's own on wrong usage."""
    try:
        return main(argv, files, Settings())
    except SystemExit as ended:
        return cast(int, ended.code)


def _deck(deck: dict[str, Any], *argv: str) -> Any:
    def setup(folder: Path) -> tuple[list[str], FileSystem | None]:
        verb, *rest = argv
        return [verb, str(written(folder, deck)), *rest], None

    return setup


def _missing(verb: str) -> Any:
    def setup(folder: Path) -> tuple[list[str], FileSystem | None]:
        return [verb, str(folder / "missing.yaml")], None

    return setup


def _library_add(folder: Path) -> tuple[list[str], FileSystem | None]:
    copy = folder / "library"
    shutil.copytree(LIBRARY_DIR, copy)
    argv = ["library", "add", str(folder / "missing.yaml"), "--slide", "1"]
    return [*argv, "--as", "hook/gone", "--title", "T", "--when", "W"], LibraryCopy(
        copy
    )


def _preflight_gone(folder: Path) -> tuple[list[str], FileSystem | None]:
    return ["preflight", str(folder / "gone.pptx")], None


def _preflight_broken(folder: Path) -> tuple[list[str], FileSystem | None]:
    path = folder / "broken.pptx"
    path.write_bytes(b"not a PowerPoint file")
    return ["preflight", str(path)], None


def _import_over_a_deck(folder: Path) -> tuple[list[str], FileSystem | None]:
    written(folder, TWO_COVERS)
    return ["import", str(folder / "draft.pptx"), str(folder)], None


def _usage(folder: Path) -> tuple[list[str], FileSystem | None]:
    return ["check"], None


FINDING_LINE = "slide 1 (cover): "


class Refusal(NamedTuple):
    """A verb run on an invented input: its exit code, the starts of its stderr lines, and the
    folder's names after it (None: not compared)."""

    setup: Callable[[Path], tuple[list[str], FileSystem | None]]
    code: int
    starts: list[str]
    left: list[str] | None


REFUSALS: dict[str, Refusal] = {
    "build with a finding": Refusal(
        _deck(ONE_FINDING, "build"),
        1,
        [f"deck.yaml: {FINDING_LINE}"],
        ["deck.yaml"],
    ),
    "build --final with open slides": Refusal(
        _deck(TWO_OPEN, "build", "--final"),
        1,
        ["deck.yaml: slide 2 (cover): draft", "deck.yaml: slide 3 (cover): review"],
        ["deck.yaml"],
    ),
    "check of an unreadable deck": Refusal(
        _missing("check"),
        1,
        ["missing.yaml: cannot be read"],
        [],
    ),
    "owners of an unreadable deck": Refusal(
        _missing("owners"),
        1,
        ["missing.yaml: cannot be read"],
        [],
    ),
    "owners of a deck with a finding": Refusal(
        _deck(ONE_FINDING, "owners"),
        1,
        [FINDING_LINE],
        ["deck.yaml"],
    ),
    "pptx with a finding": Refusal(
        _deck(ONE_FINDING, "pptx"),
        1,
        [f"deck.yaml: {FINDING_LINE}"],
        ["deck.yaml"],
    ),
    "library add refused": Refusal(
        _library_add,
        1,
        ["missing.yaml: cannot be read"],
        None,
    ),
    "preflight of a missing file": Refusal(
        _preflight_gone,
        1,
        ["gone.pptx: no such file"],
        [],
    ),
    "preflight of an unimportable file": Refusal(
        _preflight_broken,
        1,
        ["broken.pptx: "],
        ["broken.pptx"],
    ),
    "import into a folder holding a deck": Refusal(
        _import_over_a_deck,
        1,
        ["deck.yaml: already exists; nothing written"],
        ["deck.yaml"],
    ),
    "wrong usage": Refusal(_usage, 2, ["usage: pitch"], []),
}


@pytest.mark.parametrize("row", REFUSALS.values(), ids=REFUSALS)
def test_a_refused_verb_prints_only_its_reason_on_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], row: Refusal
) -> None:
    argv, files = row.setup(tmp_path)

    assert outcome(argv, files) == row.code
    printed = capsys.readouterr()
    assert printed.out == ""
    if row.code == 2:
        assert printed.err.startswith(row.starts[0])
    else:
        # A line naming a file by its full path is read from the folder's name on.
        lines = [
            line.removeprefix(f"{tmp_path}{os.sep}")
            for line in printed.err.splitlines()
        ]
        assert len(lines) == len(row.starts)
        assert all(map(str.startswith, lines, row.starts))
    if row.left is not None:
        assert names(tmp_path) == row.left


# check, owners, schema


def test_check_of_a_clean_deck_exits_0_saying_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(written(tmp_path, TWO_COVERS))]) == 0
    assert capsys.readouterr().out == ""


def test_check_prints_one_line_per_finding_and_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(written(tmp_path, ONE_FINDING))]) == 1
    (line,) = capsys.readouterr().out.splitlines()
    assert line.startswith("slide 1 (cover): ")


UNKNOWN_STYLE: dict[str, Any] = {**TWO_COVERS, "meta": {"title": "T", "style": "nope"}}


def test_check_and_build_refuse_an_unknown_style_for_the_same_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(written(tmp_path, UNKNOWN_STYLE))]) == 1
    (line,) = capsys.readouterr().out.splitlines()
    assert line.startswith("deck.yaml: meta.style 'nope' is unknown; known styles: ")

    assert build_deck(tmp_path, UNKNOWN_STYLE) == (1, "")
    assert capsys.readouterr().err == line + "\n"


PACK_STYLED: dict[str, Any] = {
    **TWO_COVERS,
    "meta": {"title": "T", "style": "fernhollow-dark"},
}
PLAIN_STYLED: dict[str, Any] = {
    **TWO_COVERS,
    "meta": {"title": "T", "style": "neutral-dark"},
}
PACK_FLAGS = {
    "a pack style passes with its pack": (PACK_STYLED, (), 0),
    "a plain style is refused with --packs-only": (PLAIN_STYLED, ("--packs-only",), 1),
}


@pytest.mark.parametrize(("deck", "flags", "code"), PACK_FLAGS.values(), ids=PACK_FLAGS)
def test_check_reads_the_pack_options_as_build_does(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    deck: dict[str, Any],
    flags: tuple[str, ...],
    code: int,
) -> None:
    pack = ["--brand-pack", str(write_pack(tmp_path / "packs"))]
    source = written(tmp_path, deck)

    assert main(["check", str(source), *pack, *flags]) == code
    printed = capsys.readouterr()
    assert printed.err == ""
    assert (printed.out == "") == (code == 0)
    assert build_deck(tmp_path, deck, *pack, *flags)[0] == code


def test_owners_prints_one_line_per_owner_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["owners", str(written(tmp_path, TWO_OPEN))]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "Ana: slide 2 (cover) draft",
        "Ben: slide 3 (cover) review",
    ]


def test_schema_writes_the_deck_schema_to_a_file(tmp_path: Path) -> None:
    out = tmp_path / "deck.schema.json"

    assert main(["schema", "-o", str(out)]) == 0

    schema = json.loads(out.read_text(encoding="utf-8"))
    assert schema == build_deck_schema(LAYOUTS, LIBRARY)


# library


def test_library_lists_each_entry_by_kind_variant_layout_and_title(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["library"]) == 0

    lines = capsys.readouterr().out.splitlines()
    library = load_library(FileSystem())
    assert lines == sorted(lines)
    rows = [line.split("\t") for line in lines]
    assert [f"{kind}/{variant}" for kind, variant, _, _ in rows] == sorted(library)
    for kind, variant, layout, title in rows:
        held = library[f"{kind}/{variant}"]
        assert (layout, title) == (held.layout, held.title)


class LibraryCopy(FileSystem):
    """The real file system with the library folder (src/library/) moved to ``copy``: every
    path under it is read and written in the copy, every other path where it is."""

    def __init__(self, copy: Path) -> None:
        self.copy = copy

    def _at(self, path: Path) -> Path:
        inside = path.is_relative_to(LIBRARY_DIR)
        return self.copy / path.relative_to(LIBRARY_DIR) if inside else path

    def read_text(self, path: Path) -> str:
        return super().read_text(self._at(path))

    def read_bytes(self, path: Path) -> bytes:
        return super().read_bytes(self._at(path))

    def exists(self, path: Path) -> bool:
        return super().exists(self._at(path))

    def size(self, path: Path) -> int:
        return super().size(self._at(path))

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        return super().list_names(self._at(folder), suffix)

    def list_folders(self, folder: Path) -> list[str]:
        return super().list_folders(self._at(folder))

    def write_text(self, path: Path, text: str) -> None:
        super().write_text(self._at(path), text)

    def create_bytes(self, path: Path, data: bytes) -> None:
        super().create_bytes(self._at(path), data)


def test_library_add_writes_the_entry_and_one_use_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    copy = tmp_path / "library"
    shutil.copytree(LIBRARY_DIR, copy)
    lifted = {"pattern": "statement", "text": "A lifted line.", "sub": "Under it."}
    source = written(tmp_path, {"meta": {"title": "T"}, "slides": [lifted]})
    before = DEFAULT_DECK.read_text(encoding="utf-8")
    name = "hook/system-line"
    argv = ["library", "add", str(source), "--slide", "1", "--as", name]

    code = main([*argv, "--title", "A line", "--when", "Any time."], LibraryCopy(copy))

    assert code == 0
    assert capsys.readouterr().out.startswith(f"added {name} (statement)")
    assert entry_path(name, copy).is_file()
    after = (copy / DEFAULT_DECK.name).read_text(encoding="utf-8").splitlines()
    assert len(after) == len(before.splitlines()) + 1
    assert after.count(f"  - use: {name}") == 1
    # The repository's library is untouched.
    assert not entry_path(name).exists()
    assert DEFAULT_DECK.read_text(encoding="utf-8") == before


# pptx


TWO_STATEMENTS: dict[str, Any] = {
    "meta": {"title": "Harbour plan"},
    "slides": [
        {"pattern": "statement", "text": "The pier opens in May."},
        {"pattern": "statement", "text": "It closes in autumn."},
    ],
}


def test_pptx_writes_a_powerpoint_file_that_opens(tmp_path: Path) -> None:
    build = tmp_path / "build"
    assert not build.exists()

    argv = ["pptx", str(written(tmp_path, TWO_STATEMENTS))]
    assert main(argv, page_reader=fake_page_reader) == 0
    assert len(Presentation(str(build / "deck.pptx")).slides) == 2


# preflight

FINDING = re.compile(r"^(?:file|slide \d+): (?:error|warning) ([a-z-]+): ")


def test_preflight_exits_by_the_severity_of_its_finding_leaving_the_file_as_it_was(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "harbour.pptx"
    path.write_bytes(pptx_deck(slide(LONG_TITLE, words(10)), *CLEAN))
    before = (path.read_bytes(), path.stat().st_mtime_ns)

    code = main(["preflight", str(path)], FileSystem(), Settings())

    lines = capsys.readouterr().out.splitlines()
    (rule,) = [m[1] for m in map(FINDING.match, lines) if m]
    assert code == (1 if SEVERITY[cast(Rule, rule)] == "error" else 0)
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert names(tmp_path) == ["harbour.pptx"]


# The default deck, in both formats


def test_the_default_deck_builds_and_exports_with_no_finding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    page, pptx = tmp_path / "default.html", tmp_path / "default.pptx"

    assert main(["build", str(DEFAULT_DECK), "-o", str(page)]) == 0
    assert capsys.readouterr().err == ""
    argv = ["pptx", str(DEFAULT_DECK), "-o", str(pptx)]
    assert main(argv, page_reader=fake_page_reader) == 0
    assert capsys.readouterr().err == ""
    assert names(tmp_path) == ["default.html", "default.pptx"]


# import


def test_import_writes_the_deck_and_its_picture(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, target = tmp_path / "draft.pptx", tmp_path / "harbour"
    source.write_bytes(pptx_deck(picture("Pier", "At dusk")))

    assert main(["import", str(source), str(target)]) == 0

    assert capsys.readouterr().out != ""
    assert names(target) == ["deck.yaml", "slide01-1.png"]


def _unreadable_settings(config: Settings | None) -> Settings:
    raise ValueError("settings cannot be read")


def test_an_import_runs_where_the_library_and_the_settings_cannot_load(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    copy = tmp_path / "library"
    shutil.copytree(LIBRARY_DIR, copy)
    (copy / "hook" / "broken.yaml").write_text("title: [unclosed\n", encoding="utf-8")
    monkeypatch.setattr(cli, "_settings", _unreadable_settings)
    source, target = tmp_path / "draft.pptx", tmp_path / "harbour"
    source.write_bytes(pptx_deck(picture("Pier", "At dusk")))
    files = LibraryCopy(copy)

    assert main(["import", str(source), str(target)], files) == 0
    assert (target / "deck.yaml").is_file()
    # The control: the same broken library stops a check.
    assert main(["check", str(FIXTURES / "valid.yaml")], files) == 1
    assert "library entry hook/broken" in capsys.readouterr().err


# Settings that stop a check as they stop a build


def test_settings_that_cannot_be_loaded_stop_a_check_as_they_stop_a_build() -> None:
    """Check and build both read the settings (src/config.py). The one case that starts a
    process of its own, with a budget of 3 seconds: the command line imports the settings
    lazily (``_settings`` in src/cli.py) and PORT comes from the environment, so only a fresh
    process loads them anew."""
    deck = str(FIXTURES / "valid.yaml")
    for verb in (["check", deck], ["build", deck, "-o", os.devnull]):
        run = subprocess.run(
            [sys.executable, "-m", "src.cli", *verb],
            cwd=ROOT,
            env={**os.environ, "PORT": "not a number"},
            capture_output=True,
            text=True,
            check=False,
        )

        assert run.returncode != 0
        assert "port" in run.stderr
