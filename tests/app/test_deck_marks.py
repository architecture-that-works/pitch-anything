"""Working marks (src/deck/open_slides.py, ADR-006): while a deck is in the making, each open slide
shows an owner chip and every slide a draft note; ``--final`` refuses a deck with open slides
and otherwise writes no mark; ``owners`` lists each owner's open slides. Checked on the built
HTML text, the exit codes and the printed lines (ADR-012)."""

from pathlib import Path

import pytest

from src.deck import commands
from src.deck.build import main
from src.files import FileSystem

TEAM = Path(__file__).parent / "fixtures" / "deck_marks" / "team.yaml"
DECK = Path("/decks/team.yaml")
OUT = Path("/decks/build/deck.html")

ALL_FINAL = """\
meta:
  title: Done
slides:
  - pattern: cover
    status: final
    owner: Ana
    title: Signed off
  - pattern: cover
    title: No status counts as final
"""


class FakeFiles:
    """The deck text in memory, writes recorded; the engine's own assets come from disk."""

    def __init__(self, deck_text: str) -> None:
        self.deck_text = deck_text
        self.writes: dict[Path, str] = {}

    def read_text(self, path: Path) -> str:
        return self.deck_text if path == DECK else FileSystem().read_text(path)

    def read_bytes(self, path: Path) -> bytes:
        return FileSystem().read_bytes(path)

    def exists(self, path: Path) -> bool:
        return path == DECK or FileSystem().exists(path)

    def size(self, path: Path) -> int:
        return FileSystem().size(path)

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        return FileSystem().list_names(folder, suffix)

    def list_folders(self, folder: Path) -> list[str]:
        return FileSystem().list_folders(folder)

    def write_text(self, path: Path, text: str) -> None:
        self.writes[path] = text


def team() -> str:
    return TEAM.read_text(encoding="utf-8")


def build(deck_text: str, *flags: str) -> tuple[int, FakeFiles]:
    files = FakeFiles(deck_text)
    return main([str(DECK), *flags], files), files


def owners(deck_text: str) -> tuple[int, FakeFiles]:
    files = FakeFiles(deck_text)
    return commands.main(["owners", str(DECK)], files), files


def sections(page: str) -> list[str]:
    return page.split('<section class="slide"')[1:]


def test_a_draft_build_marks_the_open_slides_and_leaves_the_final_one_clean() -> None:
    code, files = build(team())

    assert code == 0
    final, draft, brief = sections(files.writes[OUT])
    assert 'data-mark="owner-chip"' not in final
    assert draft.count('data-mark="owner-chip"') == 1
    assert 'data-mark="owner-chip">draft · Ana</span>' in draft
    assert 'class="brief"' in brief
    assert 'data-mark="owner-chip">brief · Ben</span>' in brief
    for section in (final, draft, brief):
        assert section.count('data-mark="draft-note"') == 1
        assert "Working draft — 2 open slides" in section


def test_a_review_slide_shows_a_review_chip() -> None:
    code, files = build(team().replace("status: draft", "status: review"))

    assert code == 0
    assert 'data-mark="owner-chip">review · Ana</span>' in files.writes[OUT]


def test_a_chip_without_an_owner_shows_the_status_alone() -> None:
    _, files = build(team().replace("    owner: Ana\n", ""))

    assert 'data-mark="owner-chip">draft</span>' in files.writes[OUT]


def test_one_open_slide_reads_in_the_singular() -> None:
    _, files = build(ALL_FINAL.replace("status: final", "status: review"))

    assert "Working draft — 1 open slide</p>" in files.writes[OUT]


def test_a_final_build_refuses_open_slides_naming_each_and_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = build(team(), "--final")

    assert code == 1
    assert files.writes == {}
    assert capsys.readouterr().err.splitlines() == [
        "team.yaml: slide 2 (cover): draft",
        "team.yaml: slide 3 (brief): brief",
    ]


def test_a_brief_fails_a_final_build_even_when_marked_final(
    capsys: pytest.CaptureFixture[str],
) -> None:
    deck = (
        team()
        .replace("status: draft", "status: final")
        .replace("  - pattern: brief\n", "  - pattern: brief\n    status: final\n")
    )

    code, files = build(deck, "--final")

    assert (code, files.writes) == (1, {})
    assert capsys.readouterr().err.splitlines() == ["team.yaml: slide 3 (brief): brief"]


def test_a_final_build_of_a_finished_deck_carries_no_working_mark() -> None:
    code, files = build(ALL_FINAL, "--final")

    assert code == 0
    page = files.writes[OUT]
    assert "data-mark" not in page
    assert 'class="brief"' not in page
    assert "Working draft" not in page


def test_a_finished_deck_built_without_final_carries_no_mark_either() -> None:
    _, files = build(ALL_FINAL)

    assert 'data-mark="' not in files.writes[OUT]


def test_the_owner_list_prints_each_owner_with_their_open_slides(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = owners(team())

    assert (code, files.writes) == (0, {})
    assert capsys.readouterr().out.splitlines() == [
        "Ana: slide 2 (cover) draft",
        "Ben: slide 3 (brief) brief",
    ]


def test_the_owner_list_sorts_owners_names_ids_and_puts_unowned_slides_last(
    capsys: pytest.CaptureFixture[str],
) -> None:
    deck = (
        team()
        .replace("owner: Ana", "owner: Zoe\n    id: findings")
        .replace("owner: Ben", "owner: Zoe")
        .replace("    status: final\n", "    status: review\n")
    )

    code, _ = owners(deck)

    assert code == 0
    assert capsys.readouterr().out.splitlines() == [
        "Zoe: slide 2 (cover, findings) draft, slide 3 (brief) brief",
        "(no owner): slide 1 (cover) review",
    ]


def test_a_deck_with_no_open_slide_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = owners(ALL_FINAL)

    assert code == 0
    assert capsys.readouterr().out == "no open slides\n"


def test_the_owner_list_of_an_invalid_deck_prints_its_finding(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, _ = owners(team().replace("status: draft", "status: done"))

    assert code == 1
    assert "slide 2 (cover): 'status' must be one of draft, review, final" in (
        capsys.readouterr().out
    )
