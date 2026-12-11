"""The journey of a talk (ADR-002, ADR-006): the stations named once in ``meta.journey``, the
``journey`` overview and its mirrored close, and the tracker the engine draws on every slide
with a ``station``. All checked on the built HTML text (ADR-012)."""

import copy
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator

from src.deck import commands
from src.deck.build import main
from src.deck.contract import PATTERNS_DIR, load_patterns, models
from src.deck.files import FileSystem
from src.deck.loader import read_deck
from src.deck.schema import build_deck_schema

FIXTURES = Path(__file__).parent / "fixtures" / "journey"
ENGINE_CSS = PATTERNS_DIR.parent / "engine" / "deck.css"
STATIONS = ["Market", "Sector", "Team", "Listener"]
TRACKER = re.compile(
    r'<span class="tracker__station tracker__station--(\w+)" '
    r'data-station="([^"]*)" data-state="(\w+)"'
)


def four_stations() -> dict[str, Any]:
    return read_deck(FileSystem(), FIXTURES / "four_stations.yaml")


def build(tmp_path: Path, deck: dict[str, Any]) -> tuple[int, str]:
    source = tmp_path / "deck.yaml"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    out = tmp_path / "deck.html"
    code = main([str(source), "-o", str(out)])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def sections(page: str) -> list[str]:
    return [s.split("</section>")[0] for s in page.split('<section class="slide"')[1:]]


def tracker(section: str) -> list[tuple[str, str]]:
    """Each tracker element of a slide: its station and its state, read from the markup."""
    found = TRACKER.findall(section)
    assert all(cls == state for cls, _, state in found)
    return [(station, state) for _, station, state in found]


def test_four_stations_build_into_an_overview_a_tracker_per_station_and_a_mirrored_close(
    tmp_path: Path,
) -> None:
    code, page = build(tmp_path, four_stations())

    assert code == 0
    overview, *_, close = sections(page)
    assert re.findall(r'class="journey-station" data-station="(\w+)"', overview) == (
        STATIONS
    )
    for name in STATIONS:
        assert f"<h3>{name}</h3>" in overview
    assert "The widest context" in overview
    lessons = re.findall(r'<p class="journey-lesson">([^<]*)</p>', close)
    assert lessons == [
        "Start with one change on Monday.",
        "Small crews turn quickest.",
        "Rivals teach faster than reports.",
        "Watch the tide before the waves.",
    ]
    assert "journey--mirror" in close


def test_each_station_slide_lights_its_own_station_with_earlier_passed_and_later_upcoming(
    tmp_path: Path,
) -> None:
    _, page = build(tmp_path, four_stations())
    with_station = [s for s in sections(page) if 'data-tracker="journey"' in s]

    assert len(with_station) == 4
    for at, section in enumerate(with_station):
        states = ["passed"] * at + ["current"] + ["upcoming"] * (3 - at)
        assert tracker(section) == list(zip(STATIONS, states, strict=True))
        assert section.count('aria-current="step"') == 1
        assert section.count('<nav class="tracker tracker--nested"') == 1


def test_a_slide_without_a_station_carries_no_tracker(tmp_path: Path) -> None:
    _, page = build(tmp_path, four_stations())
    side_note = sections(page)[3]

    assert "A side note" in side_note
    for mark in ("data-tracker", "tracker__station", "tracker"):
        assert mark not in side_note


def _rule(css: str, selector: str) -> dict[str, str]:
    body = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert body is not None, selector
    pairs = (d.split(":", 1) for d in body[1].split(";") if d.strip())
    return {k.strip(): v.strip() for k, v in pairs}


def test_the_three_tracker_states_differ_by_fill_and_by_outline_not_colour_alone(
    tmp_path: Path,
) -> None:
    _, page = build(tmp_path, four_stations())
    rules = {
        state: _rule(page, f".tracker__station--{state}")
        for state in ("passed", "current", "upcoming")
    }

    filled = {state: "background" in rule for state, rule in rules.items()}
    assert filled == {"passed": True, "current": True, "upcoming": False}
    outlines = {
        state: " ".join(w for w in rule["border"].split() if not w.startswith("var("))
        for state, rule in rules.items()
    }
    assert len(set(outlines.values())) == 3, outlines
    for rule in rules.values():
        for value in rule.values():
            assert "var(--tracker-" in value or "var(" not in value


def test_the_tracker_reads_its_colours_from_five_tracker_tokens_set_from_style_tokens() -> (
    None
):
    css = ENGINE_CSS.read_text(encoding="utf-8")
    tokens = dict(re.findall(r"^\s*(--tracker-[\w-]+):\s*([^;]+);", css, re.MULTILINE))

    assert sorted(tokens) == [
        "--tracker-current-fill",
        "--tracker-current-outline",
        "--tracker-label",
        "--tracker-passed-fill",
        "--tracker-upcoming-outline",
    ]
    assert all(v.startswith("var(--") for v in tokens.values())
    tracker_rules = re.findall(r"\.tracker[^{]*\{([^}]*)\}", css)
    colours = re.findall(
        r"(?:color|background|border)[^:]*:\s*([^;]+);", "".join(tracker_rules)
    )
    assert colours and all("var(--tracker-" in c or "var(" not in c for c in colours)


def test_a_slide_at_an_unknown_station_fails_the_check_naming_the_known_stations(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = commands.main(["check", str(FIXTURES / "unknown_station.yaml")])

    assert code == 1
    assert capsys.readouterr().out == (
        "slide 3 (cover): unknown station 'nowhere'; "
        "known stations: Market, Sector, Team, Listener\n"
    )


def test_a_deck_with_an_unknown_station_builds_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    deck = read_deck(FileSystem(), FIXTURES / "unknown_station.yaml")

    assert build(tmp_path, deck) == (1, "")
    assert "unknown station 'nowhere'" in capsys.readouterr().err


def _broken(path: str, value: Any) -> dict[str, Any]:
    """The four-station deck with ``value`` set at ``path`` (``slides.6.lessons.Team``);
    ``None`` removes the key."""
    deck = copy.deepcopy(four_stations())
    *parents, last = path.split(".")
    target: Any = deck
    for part in parents:
        target = target[int(part) if part.isdigit() else part]
    key: Any = int(last) if last.isdigit() else last
    if value is None:
        del target[key]
    else:
        target[key] = value
    return deck


def _no_journey() -> dict[str, Any]:
    deck = _broken("meta.journey", None)
    deck["slides"] = deck["slides"][1:2]
    return deck


def _journey_without_meta() -> dict[str, Any]:
    deck = _broken("meta.journey", None)
    deck["slides"] = deck["slides"][:1]
    return deck


STATION = {"name": "Extra"}


@pytest.mark.parametrize(
    ("deck", "message"),
    [
        (
            _no_journey(),
            "slide 1 (cover): unknown station 'Market'; no journey in meta",
        ),
        (
            _journey_without_meta(),
            "slide 1 (journey): the 'journey' layout needs 'journey' in meta",
        ),
        (
            _broken("slides.6.lessons.Team", None),
            "slide 7 (journey): 'lessons' needs a lesson for station 'Team'",
        ),
        (
            _broken("slides.6.lessons.Moon", "Too far"),
            (
                "slide 7 (journey): unknown station 'Moon' in 'lessons'; "
                "known stations: Market, Sector, Team, Listener"
            ),
        ),
        (
            _broken("slides.6.lessons.Team", ["a", "b"]),
            "slide 7 (journey): 'lessons.Team' must be string",
        ),
        (
            _broken("meta.journey.stations", [{"name": "A"}, {"name": "B"}]),
            "meta: 'journey.stations' must have 3 to 6 items",
        ),
        (
            _broken("meta.journey.stations", [{"name": str(n)} for n in range(7)]),
            "meta: 'journey.stations' must have 3 to 6 items",
        ),
        (
            _broken("meta.journey.stations.3.name", "Team"),
            "meta: 'journey.stations' must be unique by name",
        ),
        (
            _broken("meta.journey.stations.3.name", ""),
            "meta: 'journey.stations[4].name' is required",
        ),
        (
            _broken("meta.journey.picture", "spiral"),
            "meta: 'journey.picture' must be one of nested, line",
        ),
        (
            _broken("meta.journey.colour", "red"),
            "meta: unknown key 'colour' in 'journey'",
        ),
        (
            _broken("meta.journey.stations.0.icon", "globe"),
            "meta: unknown key 'icon' in 'journey.stations[1]'",
        ),
    ],
    ids=[
        "station without a journey",
        "journey slide without a journey",
        "missing lesson",
        "lesson for an unknown station",
        "lesson that is not text",
        "two stations",
        "seven stations",
        "duplicate name",
        "empty name",
        "unknown picture",
        "unknown journey key",
        "unknown station key",
    ],
)
def test_a_broken_journey_fails_the_build_naming_it(
    deck: dict[str, Any],
    message: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert build(tmp_path, deck) == (1, "")
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert err == f"deck.yaml: {message}\n"


def test_an_overview_needs_no_lessons(tmp_path: Path) -> None:
    deck = _broken("slides.6.mirror", False)
    deck["slides"][6]["lessons"] = {"Team": "Only one"}

    code, page = build(tmp_path, deck)

    assert code == 0
    assert '<p class="journey-lesson"' not in page
    assert "Only one" not in page


def test_station_names_and_lessons_are_html_escaped(tmp_path: Path) -> None:
    deck = _broken("meta.journey.stations.2.name", '<b>"Team"</b>')
    deck["slides"][4]["station"] = '<b>"Team"</b>'
    deck["slides"][6]["lessons"] = {
        **{k: v for k, v in deck["slides"][6]["lessons"].items() if k != "Team"},
        '<b>"Team"</b>': "<i>small</i> & quick",
    }

    code, page = build(tmp_path, deck)

    assert code == 0
    assert "<b>" not in page and "<i>small" not in page
    assert 'data-station="&lt;b&gt;&#34;Team&#34;&lt;/b&gt;"' in page
    assert "&lt;i&gt;small&lt;/i&gt; &amp; quick" in page


def test_a_line_journey_draws_one_row_with_the_middle_station_lit(
    tmp_path: Path,
) -> None:
    deck = {
        "meta": {
            "title": "T",
            "journey": {
                "picture": "line",
                "stations": [{"name": "Start"}, {"name": "Middle"}, {"name": "End"}],
            },
        },
        "slides": [
            {"pattern": "cover", "title": "Here", "station": "Middle"},
            {"pattern": "cover", "title": "Elsewhere"},
        ],
    }

    code, page = build(tmp_path, deck)

    assert code == 0
    first, second = sections(page)
    assert '<nav class="tracker tracker--line" data-tracker="journey"' in first
    assert tracker(first) == [
        ("Start", "passed"),
        ("Middle", "current"),
        ("End", "upcoming"),
    ]
    assert "tracker" not in second


@pytest.mark.parametrize("key", [int, str], ids=["bare-year-keys", "quoted-year-keys"])
def test_a_timeline_of_years_gets_its_lessons_in_reverse(
    tmp_path: Path, key: type
) -> None:
    years = [2020, 2023, 2026]
    deck = {
        "meta": {
            "title": "T",
            "journey": {"picture": "line", "stations": [{"name": y} for y in years]},
        },
        "slides": [
            {"pattern": "cover", "title": "Now", "station": 2026},
            {
                "pattern": "journey",
                "mirror": True,
                "lessons": {key(y): f"Lesson of {y}" for y in years},
            },
        ],
    }

    code, page = build(tmp_path, deck)

    assert code == 0
    now, close = sections(page)
    assert tracker(now)[-1] == ("2026", "current")
    assert re.findall(r'<p class="journey-lesson">([^<]*)</p>', close) == [
        "Lesson of 2026",
        "Lesson of 2023",
        "Lesson of 2020",
    ]


def test_the_journey_deck_passes_the_generated_schema() -> None:
    schema = build_deck_schema(models(load_patterns(FileSystem())))

    assert list(Draft202012Validator(schema).iter_errors(four_stations())) == []
    first = schema["properties"]["slides"]["items"]["allOf"][0]["then"]
    assert first["properties"]["station"]["anyOf"][0]["type"] == ["string", "number"]
