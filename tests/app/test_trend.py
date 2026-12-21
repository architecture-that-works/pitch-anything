"""The trend layout (#33, #94): lines over time drawn at build time as one SVG, a value per point
of x (the ``per`` rule), every x label, a value axis of round ticks with light grid lines, each
line's name and last value at its end (a legend only when those do not fit), an optional dashed
target and a marked event; the values themselves are a table for a screen reader. Checked on
the built HTML text (ADR-012)."""

import re
from pathlib import Path

import yaml
from building import OUT, build_text, sections

from src.files import FileSystem
from src.styles.contract import CONTRAST_PAIRS
from src.styles.contrast import check_contrast
from src.styles.registry import load_styles

TREND = Path(__file__).resolve().parents[2] / "src" / "layouts" / "trend"
EXAMPLE = TREND / "example.yaml"
TEMPLATE = TREND / "trend.html"
BUILT_IN = {"atw-deep-water", "atw-chart-room", "neutral-dark", "neutral-light"}


def _build(**fields: object) -> str:
    slide = {
        "pattern": "trend",
        "title": "Rising",
        "x": ["Jan", "Feb", "Mar"],
        "series": [{"name": "Users", "values": [10, 20, 40]}],
        **fields,
    }
    return _built({"meta": {"title": "T"}, "slides": [slide]})


def _built(deck: object) -> str:
    code, files = build_text(yaml.safe_dump(deck))
    assert code == 0
    return sections(files.writes[OUT])[0]


def _points(section: str) -> list[list[tuple[float, float]]]:
    lines = re.findall(r'<path class="trend-line[^"]*" d="([^"]*)"', section)
    pairs = [re.findall(r"([\d.]+),([\d.]+)", line) for line in lines]
    return [[(float(x), float(y)) for x, y in line] for line in pairs]


def _ticks(section: str) -> list[str]:
    return re.findall(r'<span class="trend-tick"[^>]*>([^<]*)</span>', section)


def _ends(section: str) -> list[tuple[str, str]]:
    return re.findall(r'<span class="trend-end( focal)?"[^>]*>([^<]*)</span>', section)


def test_a_line_has_one_point_per_x_from_the_left_edge_to_the_right() -> None:
    (line,) = _points(_build())

    assert [x for x, _ in line] == [0.0, 500.0, 1000.0]
    ys = [y for _, y in line]
    assert ys == sorted(ys, reverse=True)  # rising values climb the chart


def test_the_scale_widens_to_round_ticks_the_axis_at_zero_unless_told_otherwise() -> (
    None
):
    zero = _build(series=[{"name": "Users", "values": [10, 20, 45]}])
    fitted = _build(series=[{"name": "Users", "values": [12, 20, 38]}], zero=False)

    # 0 to 45 widens to 0 · 20 · 40 · 60: the highest value no longer reaches the top.
    assert _ticks(zero) == ["0", "20", "40", "60"]
    assert _points(zero)[0][-1][1] == round(390 - 45 / 60 * 370, 1)
    assert _ticks(fitted) == ["10", "20", "30", "40"]
    assert _points(fitted)[0][0][1] == round(390 - 2 / 30 * 370, 1)


# Requirement 1: a value axis of three to five labelled ticks and light grid lines.


def test_the_example_shows_its_lowest_and_highest_tick_and_a_grid_line_each() -> None:
    section = _built(yaml.safe_load(EXAMPLE.read_text(encoding="utf-8")))

    ticks = _ticks(section)
    assert ticks == ["0.0%", "25.0%", "50.0%", "75.0%", "100.0%"]
    grid = re.findall(
        r'<line class="trend-grid" x1="0" x2="1000" y1="([\d.]+)"', section
    )
    assert grid == ["390.0", "297.5", "205.0", "112.5", "20.0"]
    # Each tick label sits on its grid line: top as a share of the 400-high viewBox.
    tops = re.findall(r'class="trend-tick" style="top: ([\d.]+)%"', section)
    assert tops == [f"{float(y) / 4:.1f}" for y in grid]


def test_tick_labels_use_the_prefix_and_decimals_of_the_slide() -> None:
    section = _build(prefix="€", decimals=1)

    assert _ticks(section) == ["€0.0", "€10.0", "€20.0", "€30.0", "€40.0"]


# Requirement 2: each line carries its name and last value; the legend goes when they fit.


def test_the_example_names_each_line_at_its_end_without_a_legend() -> None:
    section = _built(yaml.safe_load(EXAMPLE.read_text(encoding="utf-8")))

    assert _ends(section) == [
        (" focal", "Self-service requests · 72.5%"),
        ("", "Manual tickets · 27.5%"),
    ]
    assert '<p class="trend-legend">' not in section
    assert ">Target · 80.0%</span>" in section
    assert ">Portal live</span>" in section


def test_a_single_line_gets_its_end_label_and_no_legend() -> None:
    section = _build()

    assert _ends(section) == [(" focal", "Users · 40")]
    assert '<p class="trend-legend">' not in section


def test_a_name_past_the_limit_brings_the_legend_back_without_end_labels() -> None:
    series = [
        {"name": "Ours", "values": [1, 2, 3], "focal": True},
        {"name": "Theirs, counted across every region", "values": [3, 2, 1]},
    ]
    section = _build(series=series)

    assert _ends(section) == []
    assert '<p class="trend-legend">' in section
    assert '<span class="trend-key focal">' in section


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
    assert _ends(section) == [(" focal", "Ours · 3"), ("", "Theirs · 1")]


def test_every_x_label_is_shown() -> None:
    section = _build()

    labels = "<span>Jan</span><span>Feb</span><span>Mar</span>"
    assert f'<p class="trend-x">{labels}</p>' in section


def test_decimals_set_the_places_of_every_value_shown() -> None:
    section = _build(decimals=1, prefix="€", target={"value": 45})

    assert "<td>€40.0</td>" in section
    assert ">€45.0</span>" in section
    assert _ends(section) == [(" focal", "Users · €40.0")]


# Requirement 4: every colour a style token, every text pair passing in each built-in style.


def _colours() -> dict[str, str]:
    css = TEMPLATE.read_text(encoding="utf-8").split("<style>")[1]
    rules = re.findall(r"([^{}]+)\{([^}]*)\}", css)
    return {
        selector.strip().split("\n")[-1].strip(): declaration
        for selector, declaration in rules
    }


def test_axis_grid_and_end_labels_take_their_colour_from_a_token() -> None:
    rules = _colours()

    text = {
        ".trend-tick": "--muted",
        ".trend-end": "--muted",
        ".trend-end.focal": "--accent-text",
    }
    for selector, token in text.items():
        assert re.search(rf"(?<!-)color: var\({token}\)", rules[selector]), selector
        assert (token, "--bg", 4.5) in CONTRAST_PAIRS
    assert "stroke: var(--track)" in rules[".trend-grid"]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb", "".join(rules.values()))
    styles = load_styles(FileSystem())
    assert BUILT_IN <= set(styles.names())
    for name in BUILT_IN:
        assert check_contrast(styles.get(name)) == []
