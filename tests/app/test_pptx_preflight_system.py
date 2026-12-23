"""The preflight on real files: a missing file exits 1, and the command leaves the file's
bytes and time unchanged."""

from pathlib import Path

import pytest
from test_pptx_preflight import CLEAN, LONG_TITLE, slide, words

from src.cli import main
from src.config import Settings
from src.files import FileSystem
from tests.app.pptx_factory import (
    deck,
)

pytestmark = pytest.mark.system


def test_a_missing_file_exits_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    path = str(tmp_path / "gone.pptx")
    assert main(["preflight", path], FileSystem(), Settings()) == 1
    assert "no such file" in capsys.readouterr().out


def test_the_command_leaves_the_file_s_bytes_and_time_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "harbour.pptx"
    path.write_bytes(deck(slide(LONG_TITLE, words(10)), *CLEAN))
    before = (path.read_bytes(), path.stat().st_mtime_ns)
    assert main(["preflight", str(path)], FileSystem(), Settings()) == 1
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["harbour.pptx"]
    capsys.readouterr()
