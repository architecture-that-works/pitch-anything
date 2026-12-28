"""The strict deck check (src/deck/check.py, ADR-006): one structure definition read by the
check, the build and the JSON Schema, by what `pitch check` and `pitch schema` do with a deck.
The layout contract that definition is built from is tested in test_contract.py."""

from pathlib import Path
from typing import Any, get_args

import pytest
import yaml
from building import DECK, FakeFiles, pack_files
from jsonschema import Draft202012Validator

from src.cli import main
from src.config import Settings
from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck
from src.deck.schema import build_deck_schema
from src.deck.structure import DeckError, Status
from src.deck.titles import MAX_TITLE_WORDS
from src.deck.uses import resolve_uses
from src.files import FileSystem
from src.styles.packs import load_registry
from src.styles.registry import load_styles
from src.styles.retired import RETIRED_STYLES

pytestmark = pytest.mark.unit

ROOT = Path(__file__).parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "check"
LAYOUTS = models(load_layouts(FileSystem()))
LIBRARY = load_library(FileSystem())
SCHEMA = Draft202012Validator(build_deck_schema(LAYOUTS, LIBRARY))
INVALID = {
    "unknown_field": (1, "subtitel", "unknown-field"),
    "bad_type": (1, "owner", "bad-type"),
    "bad_value": (1, "status", "bad-value"),
    "missing_field": (0, "title", "missing-field"),
    "unknown_key": (1, "source", "unknown-key"),
    "unknown_deck_key": (0, "appendix", "unknown-field"),
    "unknown_pattern": (2, "pattern", "unknown-pattern"),
}


def fixture(name: str) -> Any:
    return read_deck(FileSystem(), FIXTURES / f"{name}.yaml")


def test_the_valid_fixture_passes_the_check_and_the_schema() -> None:
    deck = fixture("valid")

    assert check_deck(deck, LAYOUTS) == []
    assert list(SCHEMA.iter_errors(deck)) == []


def test_the_generated_schema_is_a_valid_draft_2020_12_schema() -> None:
    """Over the unit budget (1.5 s of its own): the schema is about 270 KB, and checking it
    against the Draft 2020-12 meta-schema takes most of that time, however it is run."""
    Draft202012Validator.check_schema(SCHEMA.schema)


@pytest.mark.parametrize("name", sorted(INVALID))
def test_each_invalid_fixture_fails_naming_the_slide_and_field(name: str) -> None:
    findings = check_deck(fixture(name), LAYOUTS)

    assert [(f.slide, f.field, f.code) for f in findings] == [INVALID[name]]


@pytest.mark.parametrize("name", sorted(INVALID))
def test_the_generated_schema_rejects_each_invalid_fixture(name: str) -> None:
    assert not SCHEMA.is_valid(fixture(name))


def test_a_value_outside_the_allowed_list_names_the_allowed_values() -> None:
    (finding,) = check_deck(fixture("bad_value"), LAYOUTS)

    assert finding.expected == "one of " + ", ".join(get_args(Status))
    assert finding.message == (
        f"slide 1 (cover): 'status' must be one of {', '.join(get_args(Status))}"
    )


COVER = {"pattern": "cover", "title": "A"}
KNOWN = f"known patterns: {', '.join(sorted(LAYOUTS))}"


def _deck(meta: Any = None, slides: Any = None, **extra: Any) -> dict[str, Any]:
    """A deck of one cover titled T, with ``meta`` and ``slides`` in place of its own."""
    return {"meta": meta or {"title": "T"}, "slides": slides or [COVER], **extra}


# One row per class of finding on the shape of a deck: missing, wrong type, unknown field and
# unknown pattern, at the deck, its meta and a slide. The command's refusal of such a deck is
# test_build.py's test_a_deck_without_meta_title_fails_and_writes_nothing.
@pytest.mark.parametrize(
    ("deck", "code", "field", "message"),
    [
        ([1], "bad-type", "deck", "deck: 'deck' must be map"),
        ({"slides": [COVER]}, "missing-field", "meta", "deck: 'meta' is required"),
        ({"meta": {"title": "T"}}, "missing-field", "slides", "deck: 'slides' is required"),
        (_deck() | {"slides": []}, "missing-field", "slides", "deck: 'slides' is required"),
        (_deck(extra=1), "unknown-field", "extra", "deck: unknown field 'extra'"),
        (_deck(slides="cover"), "bad-type", "slides", "deck: 'slides' must be list"),
        (_deck() | {"meta": "T"}, "bad-type", "meta", "deck: 'meta' must be map"),
        (_deck({"title": "T", "foo": "nl"}), "unknown-field", "foo", "meta: unknown field 'foo'"),
        (_deck({"title": "T", "style": ["x"]}), "bad-type", "style", "meta: 'style' must be string"),
        (_deck(slides=["cover"]), "bad-type", "slide", "slide 1: 'slide' must be map"),
        (
            _deck(slides=[{"title": "A"}]),
            "unknown-pattern",
            "pattern",
            f"slide 1: 'pattern' is required; {KNOWN}",
        ),
        (
            _deck(slides=[{"pattern": "gallery", "title": "A"}]),
            "unknown-pattern",
            "pattern",
            f"slide 1: unknown pattern 'gallery'; {KNOWN}",
        ),
        (
            _deck(slides=[{"pattern": ["cover"], "title": "A"}]),
            "unknown-pattern",
            "pattern",
            f"slide 1: unknown pattern ['cover']; {KNOWN}",
        ),
        (
            _deck(slides=[{**COVER, "source": {"text": "R", "page": 4, "chapter": 2}}]),
            "unknown-key",
            "source",
            "slide 1 (cover): unknown key 'page', 'chapter' in 'source'",
        ),
    ],
    ids=[
        "the deck is a list",
        "no meta",
        "no slides",
        "an empty slide list",
        "an unknown top-level key",
        "slides is text",
        "meta is text",
        "an unknown meta key",
        "a meta style that is a list",
        "a slide is text",
        "a slide names no layout",
        "a slide names an unknown layout",
        "a layout name that is not text",
        "two unknown keys in a map",
    ],
)  # fmt: skip
def test_a_malformed_deck_is_a_finding_not_a_crash(
    deck: Any, code: str, field: str, message: str
) -> None:
    findings = check_deck(deck, LAYOUTS)

    assert (code, field, message) in [(f.code, f.field, f.message) for f in findings]
    assert not SCHEMA.is_valid(deck)


# Reading a deck: the file that cannot be read, is not UTF-8 or not YAML is named with the cause.


class _Unreadable:
    """A reader whose one deck raises ``error`` instead of giving its text."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def read_text(self, path: Path) -> str:
        raise self.error


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (
            _Unreadable(FileNotFoundError(2, "No such file or directory")),
            "deck.yaml: cannot be read (No such file or directory)",
        ),
        (
            _Unreadable(UnicodeDecodeError("utf-8", b"\xe9", 0, 1, "invalid")),
            "deck.yaml: is not UTF-8 text",
        ),
        (FakeFiles({DECK: "meta: [unclosed\n"}), "deck.yaml: not valid YAML ("),
    ],
    ids=["cannot be read", "not UTF-8", "not YAML"],
)
def test_a_deck_that_cannot_be_read_is_one_error_naming_the_file_and_the_cause(
    source: Any, message: str
) -> None:
    with pytest.raises(DeckError) as raised:
        read_deck(source, DECK)

    assert str(raised.value).startswith(message)


STYLES = load_styles(FileSystem())
STYLE_NAMES = ", ".join(STYLES.names())
PACK_FILES = pack_files()
PACK = str(next(iter(PACK_FILES)).parent)
PACK_ONLY = load_registry(FakeFiles(PACK_FILES), [Path(PACK)], packs_only=True)
UNKNOWN = "deck.yaml: meta.style {!r} is unknown; known styles: {}"
# What a plain build refuses, as ``pitch check`` reports it: (meta.style, the start_style
# setting, flags) -> (stdout, stderr); a pass prints nothing.
REFUSALS = {
    "a clean deck under the default settings": ((None, None, ()), ("", "")),
    "an unknown meta.style": (("x", None, ()), (UNKNOWN.format("x", STYLE_NAMES), "")),
    "an unknown start_style setting": (
        ("neutral-dark", "nope", ()),
        ("", f"start_style 'nope' is unknown; known styles: {STYLE_NAMES}"),
    ),
    "a pack style without its pack": (
        ("fernhollow-dark", None, ()),
        (UNKNOWN.format("fernhollow-dark", STYLE_NAMES), ""),
    ),
    "a pack style with its pack": (
        ("fernhollow-dark", None, ("--brand-pack", PACK)),
        ("", ""),
    ),
    "a plain style with --packs-only": (
        ("neutral-dark", None, ("--brand-pack", PACK, "--packs-only")),
        (UNKNOWN.format("neutral-dark", ", ".join(PACK_ONLY.names())), ""),
    ),
}


@pytest.mark.parametrize(("given", "printed"), REFUSALS.values(), ids=REFUSALS)
def test_check_refuses_a_style_as_a_plain_build_does(
    capsys: pytest.CaptureFixture[str],
    given: tuple[str | None, str | None, tuple[str, ...]],
    printed: tuple[str, str],
) -> None:
    style, setting, flags = given
    meta = {"title": "T"} if style is None else {"title": "T", "style": style}
    files = FakeFiles({DECK: yaml.safe_dump(_deck(meta)), **PACK_FILES})

    code = main(["check", str(DECK), *flags], files, Settings(start_style=setting))

    out, err = capsys.readouterr()
    assert (out.rstrip("\n"), err.rstrip("\n")) == printed
    assert code == (1 if any(printed) else 0)


@pytest.mark.parametrize(
    ("title", "code"),
    [
        (None, "missing-field"),
        ("", "missing-field"),
        (True, "bad-type"),
        ([1], "bad-type"),
    ],
    ids=["absent", "empty", "a boolean", "a list"],
)
def test_a_required_text_field_rejects_empty_and_non_text_values(
    title: Any, code: str
) -> None:
    deck = {"meta": {"title": "T"}, "slides": [{"pattern": "cover", "title": title}]}

    (finding,) = check_deck(deck, LAYOUTS)

    assert (finding.slide, finding.field, finding.code) == (1, "title", code)
    assert not SCHEMA.is_valid(deck)


STATEMENT = {"pattern": "statement", "text": "A"}


# Which value a field takes, by its type and its place: a number is text; the footer is text or
# false in meta and only false on a slide; the mark is a field of the cover (and the closing),
# not of a statement. ``field`` is the one finding's field, None when the deck passes.
@pytest.mark.parametrize(
    ("meta", "slide", "field"),
    [
        ({"title": 2026}, {"pattern": "cover", "title": 3.5}, None),
        ({"title": "T", "footer": "Our line"}, STATEMENT, None),
        ({"title": "T", "footer": False}, {**STATEMENT, "footer": False}, None),
        ({"title": "T", "footer": True}, STATEMENT, "footer"),
        ({"title": "T"}, {**STATEMENT, "footer": True}, "footer"),
        ({"title": "T"}, {**STATEMENT, "footer": "Our line"}, "footer"),
        ({"title": "T"}, {**COVER, "mark": False}, None),
        ({"title": "T"}, {**STATEMENT, "mark": False}, "mark"),
    ],
    ids=[
        "a number as text",
        "footer text in meta",
        "footer false in both",
        "footer true in meta",
        "footer true on a slide",
        "footer text on a slide",
        "mark on a cover",
        "mark on a statement",
    ],
)
def test_a_field_takes_the_values_its_type_and_place_allow(
    meta: dict[str, Any], slide: dict[str, Any], field: str | None
) -> None:
    deck = {"meta": meta, "slides": [slide]}

    findings = check_deck(deck, LAYOUTS)

    assert [f.field for f in findings] == ([] if field is None else [field])
    assert SCHEMA.is_valid(deck) is (field is None)


# A retired style name (src/styles/retired.py, RETIRED_STYLES) is a finding naming its
# replacement; the old names are written only there.
@pytest.mark.parametrize(
    ("style", "replacement"),
    [*RETIRED_STYLES.items(), ("atw-deep-water", None), ("atw-chart-room", None)],
    ids=[*(f"retired {old}" for old in RETIRED_STYLES), "deep water", "chart room"],
)
def test_a_retired_style_in_meta_is_a_finding_naming_its_replacement(
    style: str, replacement: str | None
) -> None:
    deck = {
        "meta": {"title": "T", "style": style},
        "slides": [{"pattern": "cover", "title": "A"}],
    }

    findings = check_deck(deck, LAYOUTS)

    assert [(f.slide, f.field, f.code, f.message) for f in findings] == (
        []
        if replacement is None
        else [
            (
                0,
                "style",
                "renamed-style",
                f"meta: 'style' {style} was renamed; use {replacement}",
            )
        ]
    )


def test_the_retired_styles_name_the_design_system_s_themes() -> None:
    assert sorted(RETIRED_STYLES.values()) == ["atw-chart-room", "atw-deep-water"]


# A number that cannot fit its layout (the contract's `fit`): a finding, never a broken slide.

TOO_LONG = FIXTURES / "bignum_too_long.yaml"
BIGNUM = ROOT / "src" / "layouts" / "bignum"


@pytest.mark.parametrize(
    ("deck", "messages"),
    [
        (lambda: read_deck(FileSystem(), BIGNUM / "example.yaml"), []),
        (
            lambda: resolve_uses(
                {"meta": {"title": "T"}, "slides": [{"use": "metrics/one-big-number"}]},
                LIBRARY,
            )[0],
            [],
        ),
        (
            lambda: read_deck(FileSystem(), TOO_LONG),
            [
                (
                    "slide 1 (bignum): 'value' shows 20 characters; at most "
                    f"{LAYOUTS['bignum'].number_fit['value']}"
                )
            ],
        ),
    ],
    ids=["the example", "the default slide", "a value too long to fit"],
)
def test_a_bignum_value_fits_or_is_one_finding_naming_slide_and_field(
    deck: Any, messages: list[str]
) -> None:
    assert [f.message for f in check_deck(deck(), LAYOUTS)] == messages


# A title (or a cover subtitle) over the shared limit the preflight also reads (MAX_TITLE_WORDS,
# src/deck/titles.py): one finding, so `pitch check` catches it before the exported file.

EXECSUMMARY = read_deck(FileSystem(), ROOT / "src/layouts/execsummary/example.yaml")[
    "slides"
][0]


def _words(n: int) -> str:
    return " ".join(f"w{i}" for i in range(n))


@pytest.mark.parametrize(
    ("slide", "messages"),
    [
        (
            EXECSUMMARY | {"title": _words(18)},
            [f"slide 1 (execsummary): 'title' has 18 words; at most {MAX_TITLE_WORDS}"],
        ),
        (EXECSUMMARY | {"title": _words(MAX_TITLE_WORDS)}, []),
        (
            COVER | {"subtitle": _words(MAX_TITLE_WORDS + 1)},
            [
                (
                    f"slide 1 (cover): 'subtitle' has {MAX_TITLE_WORDS + 1} words; "
                    f"at most {MAX_TITLE_WORDS}"
                )
            ],
        ),
    ],
    ids=[
        "the #160 Run 1 execsummary title",
        "a title at the limit",
        "a cover subtitle",
    ],
)
def test_a_title_over_the_shared_limit_is_one_finding_naming_slide_and_field(
    slide: dict[str, Any], messages: list[str]
) -> None:
    deck = _deck(slides=[slide])

    findings = check_deck(deck, LAYOUTS)

    assert [f.message for f in findings] == messages
    assert {f.code for f in findings} <= {"title-too-long"}


# A slide naming a default slide of the library (`use:`): resolved before the strict check,
# its table in test_library_unit.py; the schema knows the entries.


def test_the_schema_accepts_use_slides_and_their_layout_s_fields() -> None:
    assert list(SCHEMA.iter_errors(read_deck(FileSystem(), DEFAULT_DECK))) == []
    fixture_deck = read_deck(
        FileSystem(), FIXTURES.parent / "library" / "use_three.yaml"
    )
    assert list(SCHEMA.iter_errors(fixture_deck)) == []


@pytest.mark.parametrize(
    "slide",
    [
        {"use": "hook/nowhere"},
        {"use": "quote/peer-words", "subtitle": "Not a quote field"},
        {"use": "quote/peer-words", "pattern": "cover", "title": "T"},
    ],
    ids=["an unknown use", "a field the entry's layout lacks", "pattern and use"],
)
def test_the_schema_rejects_a_use_slide_the_check_would_reject(
    slide: dict[str, Any],
) -> None:
    assert not SCHEMA.is_valid({"meta": {"title": "T"}, "slides": [slide]})
