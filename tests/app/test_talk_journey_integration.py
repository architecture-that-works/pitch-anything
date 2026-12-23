"""A slide at an unknown station fails `pitch check`, naming the known stations."""

import pytest
from test_talk_journey import FIXTURES

from src.cli import main

pytestmark = pytest.mark.integration


def test_a_slide_at_an_unknown_station_fails_the_check_naming_the_known_stations(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["check", str(FIXTURES / "unknown_station.yaml")])

    assert code == 1
    assert capsys.readouterr().out == (
        "slide 3 (cover): unknown station 'nowhere'; "
        "known stations: Market, Sector, Team, Listener\n"
    )
