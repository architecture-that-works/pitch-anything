"""Each ``pitch`` verb outcome, proved once end to end on real files in a temporary folder:
build (a page, a refused deck, ``--final`` with an open slide), check (clean, a finding, an
unknown style refused as the build refuses it, a pack named by ``--brand-pack``, a plain style
under ``--packs-only``), owners, schema, library (list, add), pptx (a file in a new build/
folder beside the deck, a refused deck) and preflight (the exit code from the one severity
table), the library's default deck in both formats, the first build command run through its
module entry, and settings that cannot be loaded stopping a check as they stop a build.

Every case reaches the command line through ``src.cli.main(argv, files, config)`` or the first
build command's module entry, on the real file system; every deck and .pptx is invented
(ADR-009) and a page is read as text, never rendered (ADR-012). Budget: 1 second per case, 3
seconds for the one case that starts a process of its own; no case asserts its time, and how CI
measures the run is in tests/README.md § Time."""

import json
import os
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
import yaml
from building import build_deck, write_pack
from pptx import Presentation
from test_check import FIXTURES, LAYOUTS, LIBRARY, ROOT
from test_pptx_preflight import CLEAN, LONG_TITLE, slide, words

from src.cli import main
from src.config import Settings
from src.deck.library import DEFAULT_DECK, LIBRARY_DIR, entry_path, load_library
from src.deck.schema import build_deck_schema
from src.files import FileSystem
from src.preflight.rules import SEVERITY, Rule
from tests.app.pptx_factory import deck as pptx_deck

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


def test_build_refuses_a_deck_with_a_finding_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, page = build_deck(tmp_path, ONE_FINDING)

    assert (code, page) == (1, "")
    (line,) = capsys.readouterr().err.splitlines()
    assert line.startswith("deck.yaml: slide 1 (cover): ")
    assert names(tmp_path) == ["deck.yaml"]


def test_a_final_build_refuses_open_slides_one_line_each_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, page = build_deck(tmp_path, TWO_OPEN, "--final")

    assert (code, page) == (1, "")
    assert capsys.readouterr().err.splitlines() == [
        "deck.yaml: slide 2 (cover): draft",
        "deck.yaml: slide 3 (cover): review",
    ]
    assert names(tmp_path) == ["deck.yaml"]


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


def test_pptx_writes_a_powerpoint_file_that_opens(tmp_path: Path) -> None:
    build = tmp_path / "build"
    assert not build.exists()

    assert main(["pptx", str(written(tmp_path, TWO_COVERS))]) == 0
    assert len(Presentation(str(build / "deck.pptx")).slides) == 2


def test_pptx_refuses_a_deck_with_a_finding_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = written(tmp_path, ONE_FINDING)

    assert main(["pptx", str(source), "-o", str(tmp_path / "deck.pptx")]) == 1
    assert capsys.readouterr().err.startswith("deck.yaml: slide 1 (cover): ")
    assert names(tmp_path) == ["deck.yaml"]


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
    assert main(["pptx", str(DEFAULT_DECK), "-o", str(pptx)]) == 0
    assert capsys.readouterr().err == ""
    assert names(tmp_path) == ["default.html", "default.pptx"]


# The first build command, and settings that stop a check as they stop a build


def test_the_first_build_command_builds_the_same_file_as_pitch_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run through its module entry, ``python -m src.deck.build``, in this process."""
    assert build_deck(tmp_path, TWO_COVERS)[0] == 0
    first = tmp_path / "first.html"
    argv = ["src.deck.build", str(tmp_path / "deck.yaml"), "-o", str(first)]
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.delitem(sys.modules, "src.deck.build", raising=False)

    with pytest.raises(SystemExit) as ended:
        runpy.run_module("src.deck.build", run_name="__main__")

    assert ended.value.code == 0
    assert first.read_bytes() == (tmp_path / "deck.html").read_bytes()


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
