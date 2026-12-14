"""The trend layout (#33): lines over time drawn at build time as one SVG, a value per point of
x (the ``per`` rule), every x label, a legend for several lines, an optional dashed target
and a marked event; the values themselves are a table for a screen reader. Checked on the built HTML text (ADR-012)."""

import re

import yaml
from building import OUT, build_text, sections


def _build(**fields: object) -> str:
    slide = {
        "pattern": "trend",
        "title": "Rising",
        "x": ["Jan", "Feb", "Mar"],
        "series": [{"name": "Users", "values": [10, 20, 40]}],
        **fields,
    }
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    return sections(files.writes[OUT])[0]


def _points(section: str) -> list[list[tuple[float, float]]]:
    lines = re.findall(r'<path class="trend-line[^"]*" d="([^"]*)"', section)
    pairs = [re.findall(r"([\d.]+),([\d.]+)", line) for line in lines]
    return [[(float(x), float(y)) for x, y in line] for line in pairs]


def test_a_line_has_one_point_per_x_from_the_left_edge_to_the_right() -> None:
    (line,) = _points(_build())

    assert [x for x, _ in line] == [0.0, 500.0, 1000.0]
    ys = [y for _, y in line]
    assert ys == sorted(ys, reverse=True)  # rising values climb the chart
    assert ys[-1] == 20.0  # the highest value reaches the top of the plot


def test_the_axis_starts_at_zero_unless_told_otherwise() -> None:
    (zero,) = _points(_build())
    (fitted,) = _points(_build(zero=False))

    assert zero[0][1] == 390 - 10 / 40 * 370
    assert fitted[0][1] == 390.0  # the lowest value sits on the axis


def test_target_and_event_are_drawn_and_named_with_the_value() -> None:
    section = _build(
        target={"value": 50, "label": "Goal"},
        suffix="%",
        event={"at": "Feb", "label": "Launch"},
    )

    assert 'class="trend-target"' in section
    assert ">Goal · 50%</span>" in section
    assert '<line class="trend-event" x1="500.0" x2="500.0"' in section
    assert 'style="left: 50.0%">Launch</span>' in section
    assert "<td>40%</td>" in section


def test_only_the_focal_line_is_drawn_in_the_accent_when_there_are_several() -> None:
    series = [
        {"name": "Ours", "values": [1, 2, 3], "focal": True},
        {"name": "Theirs", "values": [3, 2, 1]},
    ]
    section = _build(series=series)

    assert section.count('class="trend-line focal"') == 1
    assert '<span class="trend-key focal">' in section


def test_every_x_label_is_shown_and_a_single_line_needs_no_legend() -> None:
    section = _build()

    labels = "<span>Jan</span><span>Feb</span><span>Mar</span>"
    assert f'<p class="trend-x">{labels}</p>' in section
    assert "trend-legend" not in section


def test_decimals_set_the_places_of_every_value_shown() -> None:
    section = _build(decimals=1, prefix="€", target={"value": 45})

    assert "<td>€40.0</td>" in section
    assert ">€45.0</span>" in section
