"""Layout folders on disk: a folder without its own template is not a layout, and a layout
file that changes is read again in the same process."""

from pathlib import Path

import pytest

from src.deck.layouts import load_layouts
from src.files import FileSystem

pytestmark = pytest.mark.system


def test_a_folder_without_its_own_template_is_not_a_layout(tmp_path: Path) -> None:
    (tmp_path / "note").mkdir()
    (tmp_path / "note" / "note.html").write_text(
        '<!-- contract\nbackdrop: plain\nfields:\n  - {name: line, type: str, use: "the line"}\n-->\n<p></p>\n',
        encoding="utf-8",
    )
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "stray").mkdir()
    (tmp_path / "stray" / "other.html").write_text("<p></p>\n", encoding="utf-8")

    assert list(load_layouts(FileSystem(), tmp_path)) == ["note"]


def test_a_layout_file_that_changes_is_read_again_in_the_same_process(
    tmp_path: Path,
) -> None:
    """A layout is worked out once per text of its file (src/deck/layouts.py), never once per
    name: a file that changed gives the changed layout."""
    template = tmp_path / "note" / "note.html"
    template.parent.mkdir()
    contract = '<!-- contract\nbackdrop: grid\nfields:\n  - {name: %s, type: str, use: "the line"}\n-->\n<p></p>\n'
    template.write_text(contract % "line", encoding="utf-8")
    before = load_layouts(FileSystem(), tmp_path)["note"].model

    template.write_text(contract % "remark", encoding="utf-8")
    after = load_layouts(FileSystem(), tmp_path)["note"].model

    assert "line" in before.model_fields
    assert "remark" in after.model_fields
    assert "line" not in after.model_fields
