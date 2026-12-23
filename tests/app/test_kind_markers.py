"""The kind guard of the application's tests (tests/app/conftest.py): a test under tests/app/
with no kind, or with more than one, is named with the kinds it carries; a test outside the
folder is not looked at. Decided on stand-in items held in memory."""

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path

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
