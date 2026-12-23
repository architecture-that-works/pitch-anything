"""``python -m src.ingest`` (src/ingest/__main__.py) over files in memory: a file that cannot be
read or imported, one over a cap, a missing file, a target that cannot be written, an existing
deck.yaml and a picture of a name the target holds each print one line, write nothing and exit
1; an imported webp picture is embedded in the page its deck builds. Where each slide lands is
in ``test_ingest_pptx_unit.py``; one import on real files that builds and exports back is in
``test_ingest_pptx_system.py``."""

from pathlib import Path

import pytest
import yaml
from building import DECK, OUT, FakeFiles
from pptx_factory import (
    as_webp,
    bullets,
    damaged,
    deck,
    picture,
    replaced,
    webp,
    zipped,
)
from test_ingest_pptx_unit import FIVE, SOURCE, TARGET

from src.cli import main as pitch
from src.ingest import powerpoint
from src.ingest.__main__ import main

pytestmark = pytest.mark.integration


class _Unwritable(FakeFiles):
    """A target folder the file system refuses to write into (a row holding its
    ``unwritable`` marker)."""

    def create_bytes(self, path: Path, data: bytes) -> None:
        raise PermissionError(13, "Permission denied", str(path))


ONE = deck(bullets("A", "b"))
DTD = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e "boom">]><x>&e;</x>'
HARBOUR = deck(*FIVE)
PIER = deck(picture("Pier", "At dusk"))
# Each refusal: the files the import is given, a cap lowered to 3, and the one line's start.
REFUSALS = {
    "not a zip": ({SOURCE: b"just some text"}, None, "draft.pptx: not a PowerPoint file"),
    "a zip of something else": (
        {SOURCE: zipped({"readme.txt": b"hello"})}, None, "draft.pptx: not a PowerPoint file",
    ),
    "a DOCTYPE in a part": (
        {SOURCE: replaced(ONE, "ppt/presentation.xml", DTD)}, None,
        "draft.pptx: declares a DTD or entity",
    ),
    "a malformed theme": (
        {SOURCE: replaced(ONE, "ppt/theme/theme1.xml", b"<a:theme")}, None,
        "draft.pptx: has a part that cannot be read",
    ),
    "a damaged slide part": (
        {SOURCE: damaged(ONE, "ppt/slides/slide1.xml")}, None,
        "draft.pptx: not a PowerPoint file (damaged archive)",
    ),
    "a damaged picture part": (
        {SOURCE: damaged(PIER, "ppt/media/image1.png")}, None, "draft.pptx: not a PowerPoint file",
    ),
    "too many parts": ({SOURCE: ONE}, "MAX_PARTS", "draft.pptx: too large"),
    "too large unpacked": ({SOURCE: ONE}, "MAX_UNCOMPRESSED", "draft.pptx: too large"),
    "a missing file": ({}, None, "draft.pptx: cannot be read"),
    "a target that cannot be written": (
        {SOURCE: HARBOUR, TARGET / "unwritable": b""}, None,
        f"{TARGET}: cannot be written (Permission denied)",
    ),
    "an existing deck": (
        {SOURCE: HARBOUR, TARGET / "deck.yaml": "meta: {title: Mine}\n"}, None,
        f"{TARGET / 'deck.yaml'}: already exists; nothing written",
    ),
    "a picture of a name the target holds": (
        {SOURCE: HARBOUR, TARGET / "slide03-1.png": b"my own picture"}, None,
        f"{TARGET / 'slide03-1.png'}: already exists; nothing written",
    ),
}  # fmt: skip


@pytest.mark.parametrize(("held", "cap", "start"), REFUSALS.values(), ids=REFUSALS)
def test_a_refused_import_writes_nothing_and_says_why_on_one_line(
    held: dict[Path, bytes | str],
    cap: str | None,
    start: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if cap is not None:
        monkeypatch.setattr(powerpoint, cap, 3)
    unwritable = TARGET / "unwritable" in held
    files = (_Unwritable if unwritable else FakeFiles)(held)

    assert main([str(SOURCE), str(TARGET)], files) == 1

    out, err = capsys.readouterr()
    assert out == "" and err.count("\n") == 1 and err.startswith(start)
    assert (files.writes, files.binary) == ({}, {})


def test_an_imported_webp_picture_is_embedded_in_the_page_its_deck_builds() -> None:
    image = webp()
    data = as_webp(deck(picture("The north pier", "The pier at low tide")), image)
    files = FakeFiles({SOURCE: data})
    assert main([str(SOURCE), str(TARGET)], files) == 0
    written = yaml.safe_load(files.writes[TARGET / "deck.yaml"])

    built = FakeFiles(
        {DECK: yaml.safe_dump(written), DECK.parent / "slide01-1.webp": image}
    )

    assert pitch(["build", str(DECK)], built) == 0
    assert 'src="data:image/webp;base64,' in built.writes[OUT]
