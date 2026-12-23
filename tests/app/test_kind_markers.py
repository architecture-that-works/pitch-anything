"""The kind guard of the application's tests (tests/app/conftest.py): a test under tests/app/
with no kind, or with more than one, is named with the kinds it carries; a test outside the
folder is not looked at. Decided on stand-in items held in memory. Beside it, the run's YAML
memo hands out a fresh copy of a text parsed once, and its compile memo compiles a template
once per source and environment settings."""

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path

import jinja2
import pytest

pytestmark = pytest.mark.unit

# The app conftest by its path: ``import conftest`` would find tests/conftest.py first.
_SPEC = importlib.util.spec_from_file_location(
    "app_conftest", Path(__file__).with_name("conftest.py")
)
assert _SPEC is not None and _SPEC.loader is not None
conftest = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(conftest)
ROOT = Path("/repo/tests/app")


@dataclass(frozen=True)
class Mark:
    name: str


@dataclass
class Item:
    path: Path
    nodeid: str
    marks: list[str] = field(default_factory=list)

    def iter_markers(self, name: str | None = None) -> list[Mark]:
        return [Mark(mark) for mark in self.marks if name in (None, mark)]


@pytest.mark.parametrize(
    ("item", "lines"),
    [
        (
            Item(ROOT / "test_a.py", "tests/app/test_a.py::test_x", ["parametrize"]),
            ["tests/app/test_a.py::test_x: none"],
        ),
        (
            Item(ROOT / "test_a.py", "tests/app/test_a.py::test_y", ["unit", "system"]),
            ["tests/app/test_a.py::test_y: system, unit"],
        ),
        (Item(ROOT / "test_a.py", "tests/app/test_a.py::test_z", ["integration"]), []),
        (
            Item(
                ROOT.parent / "repository" / "test_r.py",
                "tests/repository/test_r.py::t",
            ),
            [],
        ),
    ],
    ids=["no kind", "two kinds", "one kind", "outside the folder"],
)
def test_a_test_without_exactly_one_kind_is_named_with_its_kinds(
    item: Item, lines: list[str]
) -> None:
    assert conftest.unkinded([item], ROOT) == lines


def test_a_remembered_yaml_text_is_parsed_once_and_handed_out_as_a_fresh_copy() -> None:
    """The run's YAML memo (conftest): one parse per text and loader, and each caller may
    change what it gets without changing what the next one gets."""
    calls: list[object] = []

    def load(stream: object, Loader: type) -> dict[str, list[int]]:
        calls.append(stream)
        return {"a": [1]}

    load_once = conftest.remembered_load(load)
    first = load_once("a: [1]", Loader=dict)
    first["a"].append(2)
    assert load_once("a: [1]", Loader=dict) == {"a": [1]}
    assert calls == ["a: [1]"]


def test_a_template_is_compiled_once_per_source_and_environment_settings() -> None:
    """The run's compile memo (conftest): two environments that differ only in `autoescape`
    compile the same source to different code; the same settings compile it once."""
    calls: list[object] = []
    real = jinja2.Environment.compile

    def counted(self: jinja2.Environment, source: object, *args: object) -> object:
        calls.append(source)
        return real(self, source, *args)  # type: ignore[arg-type]

    compile_once = conftest.compiled_once(counted)
    source = "{{ x }} memo row of test_kind_markers"
    plain = compile_once(jinja2.Environment(autoescape=False), source, raw=True)
    escaped = compile_once(jinja2.Environment(autoescape=True), source, raw=True)
    again = compile_once(jinja2.Environment(autoescape=False), source, raw=True)

    assert plain != escaped
    assert again is plain
    assert calls == [source, source]


@pytest.mark.parametrize("stream", [b"a: 1", None], ids=["bytes", "a stream"])
def test_what_is_not_text_is_parsed_every_time(stream: object) -> None:
    calls: list[object] = []
    load_once = conftest.remembered_load(lambda s, Loader: calls.append(s))
    load_once(stream, Loader=dict)
    load_once(stream, Loader=dict)
    assert calls == [stream, stream]
