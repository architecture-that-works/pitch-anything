"""The chart geometry a template calls (src/html/charts.py): a line's values become SVG path
data in one fixed viewBox, pure and deterministic, so the same slide always builds the same
markup in every style (ADR-005) and the chart is in the page text (ADR-012)."""

import math
import re
from collections.abc import Sequence
from itertools import pairwise

from src.deck.numbers import figure, shown_number
from src.html.charts import BOTTOM, END_GAP, HEIGHT, TOP, VIEWBOX, chart, trend_chart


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


# A trend's value axis and end labels (#94): round ticks that widen the scale, one end label
# per line at its last point.


def lines(*values: Sequence[float], name: str = "Line") -> list[dict[str, object]]:
    return [{"name": f"{name} {n}", "values": v} for n, v in enumerate(values, 1)]


def test_a_value_axis_has_three_to_five_round_ticks_spanning_the_plot() -> None:
    example = trend_chart(lines([12, 72.5], [88, 27.5]), 2, zero=True, target=80)

    assert [v for v, _ in example.ticks] == [0, 25, 50, 75, 100]
    assert (
        example.ticks[0][1] == f"{BOTTOM:.1f}" and example.ticks[-1][1] == f"{TOP:.1f}"
    )
    for values, zero, target in [
        ([3, 7], False, None),
        ([-4, 9], False, 11),
        ([0.012, 0.031], True, None),
        ([1200, 4800], True, 5000),
        ([5, 5], False, None),
    ]:
        ticks = [v for v, _ in trend_chart(lines(values), 2, zero, target).ticks]
        assert 3 <= len(ticks) <= 5
        held = [*values, *([target] if target is not None else []), *([0] * zero)]
        assert ticks[0] <= min(held) and ticks[-1] >= max(held)
        step = ticks[1] - ticks[0]
        mantissa = step / 10 ** math.floor(math.log10(step))
        assert round(mantissa, 6) in {1, 2, 2.5, 5}
        assert all(math.isclose(b - a, step) for a, b in pairwise(ticks))


def test_lines_target_and_ticks_share_the_widened_scale() -> None:
    drawn = trend_chart(lines([10, 30]), 2, zero=True, target=35)

    # 0 to 40 in steps of 10: the target and the line's end sit below the top.
    assert [v for v, _ in drawn.ticks] == [0, 10, 20, 30, 40]
    assert drawn.target_y == f"{BOTTOM - 35 / 40 * (BOTTOM - TOP):.1f}"
    assert points(drawn.paths[0])[1][1] == BOTTOM - 30 / 40 * (BOTTOM - TOP)


def test_each_line_gets_an_end_label_at_its_last_point_moved_apart() -> None:
    apart = trend_chart(lines([0, 10], [0, 90]), 2, zero=True)
    close = trend_chart(lines([0, 50], [0, 50], [0, 51]), 2, zero=True)

    assert apart.ends == (f"{points(apart.paths[0])[-1][1]:.1f}",
                          f"{points(apart.paths[1])[-1][1]:.1f}")  # fmt: skip
    assert apart.ends_fit
    ys = sorted(float(y) for y in close.ends)
    assert all(b - a >= END_GAP - 0.1 for a, b in pairwise(ys))
    assert close.ends_fit and all(0 <= y <= HEIGHT for y in ys)


def test_end_labels_do_not_fit_when_crowded_or_named_past_the_limit() -> None:
    crowded = [[0, 0]] * 4
    many = trend_chart(lines(*crowded), 2, zero=False)
    long = trend_chart(lines([1, 2], name="A name far past the limit"), 2)

    assert not long.ends_fit
    assert trend_chart(lines([1, 2], name="N" * 22), 2).ends_fit  # "N…N 1" is 24
    # Four lines at the bottom of the plot moved up from 400 still fit; the scale holds them.
    assert many.ends_fit
    assert not trend_chart(lines(*([[0, 0]] * 16)), 2).ends_fit


def test_a_sparkline_has_no_value_axis() -> None:
    drawn = chart([[1, 3, 2]], 3)

    assert (drawn.ticks, drawn.ends, drawn.ends_fit) == ((), (), False)


def test_a_number_shows_as_written_or_with_its_decimal_places() -> None:
    assert [figure(72.5), figure(12), figure(7.0)] == ["72.5", "12", "7"]
    assert [figure(72.5, 0), figure(12, 1)] == ["72", "12.0"]


def test_a_shown_number_is_its_prefix_figure_and_suffix() -> None:
    assert shown_number(2.5, 1, None, " weeks") == "2.5 weeks"
    assert shown_number(40, None, "€", "k") == "€40k"
    assert shown_number(3) == "3"
