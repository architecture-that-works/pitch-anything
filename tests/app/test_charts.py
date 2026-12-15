"""The chart geometry a template calls (src/html/charts.py): a line's values become SVG path
data in one fixed viewBox, pure and deterministic, so the same slide always builds the same
markup in every style (ADR-005) and the chart is in the page text (ADR-012)."""

import re

from src.deck.numbers import figure, shown_number
from src.html.charts import VIEWBOX, chart


def points(d: str) -> list[tuple[float, float]]:
    return [(float(x), float(y)) for x, y in re.findall(r"([\d.]+),([\d.]+)", d)]


def test_a_line_runs_left_to_right_with_higher_values_higher_up() -> None:
    drawn = chart([[1, 3, 2]], 3)

    (line,) = drawn.paths
    assert line.startswith("M")
    (x1, y1), (x2, y2), (x3, y3) = points(line)
    assert (x1, x2, x3) == (0, 500, 1000)
    assert y2 < y3 < y1
    assert drawn.view == VIEWBOX == "0 0 1000 400"


def test_the_same_values_always_draw_the_same_path() -> None:
    assert chart([[1.5, 2.25, 9]], 3) == chart([[1.5, 2.25, 9]], 3)


def test_zero_starts_the_scale_at_zero_and_a_flat_line_still_draws() -> None:
    lifted = chart([[50, 100]], 2, zero=True)
    tight = chart([[50, 100]], 2)
    flat = chart([[4, 4, 4]], 3)

    assert points(tight.paths[0])[0][1] == 390
    assert 200 < points(lifted.paths[0])[0][1] < 390
    assert len({y for _, y in points(flat.paths[0])}) == 1


def test_lines_share_one_scale_with_the_target_and_mark_the_event() -> None:
    drawn = chart([[0, 10], [5, 5]], 2, target=20, event=1)

    a, b = (points(p) for p in drawn.paths)
    assert a[1][1] < b[1][1]
    # The target is the highest value: the top of the plot.
    assert drawn.target_y == "20.0"
    assert drawn.event_x == "1000.0"
    assert chart([[1, 2]], 2).target_y is None


def test_the_geometry_holds_no_colour_and_no_resource() -> None:
    drawn = chart([[3, 1, 2]], 3, target=2, event=0)
    text = " ".join([*drawn.paths, drawn.view, str(drawn.target_y)])

    assert not re.search(r"#|rgb|url\(|var\(", text)


def test_a_number_shows_as_written_or_with_its_decimal_places() -> None:
    assert [figure(72.5), figure(12), figure(7.0)] == ["72.5", "12", "7"]
    assert [figure(72.5, 0), figure(12, 1)] == ["72", "12.0"]


def test_a_shown_number_is_its_prefix_figure_and_suffix() -> None:
    assert shown_number(2.5, 1, None, " weeks") == "2.5 weeks"
    assert shown_number(40, None, "€", "k") == "€40k"
    assert shown_number(3) == "3"
