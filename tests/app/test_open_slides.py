"""Working marks (src/deck/open_slides.py, ADR-006): while a deck is in the making, each open slide
shows an owner chip and every slide a draft note; a finished deck carries no mark, with or
without ``--final``; ``owners`` of an invalid deck prints its finding on stderr. Checked on the built HTML
text, the exit codes and the printed lines (ADR-012). Which slides are open and the owner list's
order are unit rows of test_open_slides_unit.py; ``--final`` refusing open slides and ``owners``
printing its lines are proved in test_pitch_verbs.py."""

from pathlib import Path
from typing import Any

import pytest
from building import DECK, OUT, FakeFiles, build_text, sections

from src.cli import main

pytestmark = pytest.mark.integration

TEAM = Path(__file__).parent / "fixtures" / "open_slides" / "team.yaml"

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


def team() -> str:
    return TEAM.read_text(encoding="utf-8")


def owners(deck_text: str) -> tuple[int, FakeFiles]:
    files = FakeFiles({DECK: deck_text})
    return main(["owners", str(DECK)], files), files


def test_a_draft_build_marks_the_open_slides_and_leaves_the_final_one_clean() -> None:
    code, files = build_text(team())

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


@pytest.mark.parametrize(
    ("deck", "shown"),
    [
        (
            lambda: team().replace("status: draft", "status: review"),
            'data-mark="owner-chip">review · Ana</span>',
        ),
        (
            lambda: team().replace("    owner: Ana\n", ""),
            'data-mark="owner-chip">draft</span>',
        ),
        (
            lambda: ALL_FINAL.replace("status: final", "status: review"),
            "Working draft — 1 open slide</p>",
        ),
    ],
    ids=["a review chip", "a chip without an owner", "one open slide in the singular"],
)
def test_an_open_slide_s_mark_shows_its_status_owner_and_count(
    deck: Any, shown: str
) -> None:
    code, files = build_text(deck())

    assert code == 0
    assert shown in files.writes[OUT]


@pytest.mark.parametrize("flags", [("--final",), ()], ids=["final", "draft"])
def test_a_finished_deck_carries_no_working_mark(flags: tuple[str, ...]) -> None:
    code, files = build_text(ALL_FINAL, *flags)

    assert code == 0
    page = files.writes[OUT]
    assert 'data-mark="' not in page
    assert 'class="brief"' not in page
    assert "Working draft" not in page


def test_the_owner_list_of_an_invalid_deck_prints_its_finding(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, _ = owners(team().replace("status: draft", "status: done"))

    assert code == 1
    printed = capsys.readouterr()
    assert (
        "slide 2 (cover): 'status' must be one of draft, review, final" in printed.err
    )
    assert printed.out == ""
