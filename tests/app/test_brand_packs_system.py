"""A brand pack written at test time into a real folder outside the source tree (an invented
brand, ADR-009) builds a deck in its own light and dark style with its mark, beside the plain
family; a relative pack path is read from the working directory."""

from pathlib import Path

import pytest
from building import write_pack
from test_brand_packs import COVER, COVER_MARK, NEUTRAL, styles_in, switch_families

from src.cli import main
from src.config import Settings
from src.files import FileSystem

pytestmark = pytest.mark.system


class RecordingFiles(FileSystem):
    """The real filesystem, every write recorded."""

    def __init__(self) -> None:
        self.writes: list[Path] = []

    def write_text(self, path: Path, text: str) -> None:
        self.writes.append(path)
        super().write_text(path, text)


def build(tmp_path: Path, pack: str) -> tuple[int, RecordingFiles, Path]:
    deck = tmp_path / "talk" / "deck.yaml"
    deck.parent.mkdir(exist_ok=True)
    deck.write_text(COVER, encoding="utf-8")
    out = tmp_path / "out.html"
    files = RecordingFiles()
    args = ["build", str(deck), "-o", str(out), "--brand-pack", pack]
    return main(args, files, Settings()), files, out


def test_a_deck_builds_in_the_packs_light_and_dark_style_from_outside_the_tree(
    tmp_path: Path,
) -> None:
    pack = write_pack(tmp_path / "packs")

    code, files, out = build(tmp_path, str(pack))

    assert code == 0
    assert files.writes == [out]
    page = out.read_text(encoding="utf-8")
    assert styles_in(page) == [
        "fernhollow-dark",
        "fernhollow-light",
        "neutral-dark",
        "neutral-light",
    ]
    assert '<html lang="en" data-style="fernhollow-light">' in page
    assert '--mark-primary: url("data:image/svg+xml;base64,' in page
    assert COVER_MARK in page
    # The plain family travels after the pack's, so S reaches it; its styles hide the mark.
    assert switch_families(page) == [
        {
            "name": "fernhollow",
            "label": "Fernhollow Studio",
            "light": "fernhollow-light",
            "dark": "fernhollow-dark",
        },
        NEUTRAL,
    ]
    assert (
        ':root[data-style="neutral-light"] :is(.mark-primary) { display: none; }'
        in page
    )


def test_a_relative_pack_path_is_read_from_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_pack(tmp_path / "packs")
    monkeypatch.chdir(tmp_path / "packs")

    assert build(tmp_path, "fernhollow")[0] == 0
