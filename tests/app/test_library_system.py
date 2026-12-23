"""The slide library built in a temporary folder: three `use` slides with an overridden
title and list, and the default deck with no working mark, starting in atw dark with the
markup of atw light."""

from pathlib import Path

import pytest
import yaml
from building import sections
from markupsafe import escape
from test_library import LIBRARY

from src.cli import main
from src.deck.library import (
    DEFAULT_DECK,
    LIBRARY_DIR,
)
from src.deck.loader import read_deck
from src.files import FileSystem

pytestmark = pytest.mark.system


FIXTURES = Path(__file__).parent / "fixtures" / "library"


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
