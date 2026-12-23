"""The PowerPoint export's file interface on the real file system: it creates bytes, tells
whether a path exists and never overwrites a file."""

from pathlib import Path

import pytest
from test_powerpoint import FILES

pytestmark = pytest.mark.system


def test_files_create_bytes_and_tell_whether_a_path_exists(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "out.pptx"
    assert not FILES.exists(path)

    FILES.create_bytes(path, b"PK")

    assert FILES.exists(path) and FILES.read_bytes(path) == b"PK"
    with pytest.raises(FileExistsError):
        FILES.create_bytes(path, b"other")
    assert FILES.read_bytes(path) == b"PK"
