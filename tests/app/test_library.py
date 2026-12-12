"""The library (src/library/): every deck it holds builds as it is, as a final deck. A deck is
added by adding its file; nothing here names one."""

from pathlib import Path

import pytest

from src.cli import main
from src.deck.loader import read_deck
from src.files import FileSystem

LIBRARY = Path(__file__).parents[2] / "src" / "library"
DECKS = sorted(LIBRARY.glob("**/deck.yaml"))


def test_the_library_holds_a_starter_deck() -> None:
    assert LIBRARY / "deck.yaml" in DECKS


@pytest.mark.parametrize("deck", DECKS, ids=lambda p: p.relative_to(LIBRARY).as_posix())
def test_a_library_deck_builds_as_a_final_deck(
    deck: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "deck.html"

    code = main(["build", str(deck), "-o", str(out), "--final"])

    assert (code, capsys.readouterr().err) == (0, "")
    slides = read_deck(FileSystem(), deck)["slides"]
    assert out.read_text(encoding="utf-8").count('<section class="slide"') == len(
        slides
    )
