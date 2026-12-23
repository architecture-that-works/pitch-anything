"""Drafting a deck.yaml from a PowerPoint file (``python -m src.ingest``: src/ingest/), end to end
through the command: an invented .pptx in (tests/app/pptx_factory.py, ADR-009), a deck.yaml, its
pictures and the report out, then the deck checked and built. All checked on files and the
built HTML text (ADR-012)."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from building import sections
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx_factory import (
    COLOURS,
    MAJOR_FONT,
    MINOR_FONT,
    PICTURE,
    as_linked,
    as_webp,
    bullets,
    chart,
    crowded,
    damaged,
    deck,
    picture,
    replaced,
    title_slide,
    two_columns,
    webp,
    zipped,
)

from src import cli
from src.deck.check import visible_words
from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.ingest import powerpoint
from src.ingest.__main__ import main

pytestmark = pytest.mark.system

FIVE = (
    title_slide("Field notes from Lakeview", "A tour of an invented harbour"),
    bullets(
        "What we found",
        "Three piers, one ferry",
        "Gulls outnumber visitors",
        notes="Pause after the gulls.",
    ),
    picture("The north pier", "The pier at low tide"),
    two_columns(
        "Then and now",
        ["Then", "Wooden boards", "One lamp"],
        ["Now", "Stone slabs", "Ten lamps"],
    ),
    title_slide("Questions?", "Thank you for listening"),
)


def run(
    tmp_path: Path, data: bytes, capsys: pytest.CaptureFixture[str]
) -> tuple[int, Path, str, str]:
    """The import of ``data`` as ``draft.pptx`` into ``tmp_path / 'out'``: exit code, target
    folder, stdout and stderr."""
    source = tmp_path / "draft.pptx"
    source.write_bytes(data)
    target = tmp_path / "out"
    code = main([str(source), str(target)], FileSystem())
    captured = capsys.readouterr()
    return code, target, captured.out, captured.err


def written(target: Path) -> dict[str, Any]:
    return yaml.safe_load((target / "deck.yaml").read_text(encoding="utf-8"))


def built(target: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """The checked and built page of the written deck."""
    deck_file, out = target / "deck.yaml", target / "deck.html"
    assert cli.main(["check", str(deck_file)]) == 0
    assert cli.main(["build", str(deck_file), "-o", str(out)]) == 0
    capsys.readouterr()
    return out.read_text(encoding="utf-8")


def test_a_bullets_slide_becomes_a_split_slide_that_builds_with_its_note(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = deck(
        bullets("Harbour hours", "Open at dawn", "Closed at dusk", notes="Smile.")
    )

    code, target, out, err = run(tmp_path, data, capsys)

    assert (code, err) == (0, "")
    slide = written(target)["slides"][0]
    assert slide == {
        "pattern": "split",
        "title": "Harbour hours",
        "bullets": ["Open at dawn", "Closed at dusk"],
        "notes": "Smile.",
    }
    page = built(target, capsys)
    for text in ("Harbour hours", "Open at dawn", "Closed at dusk"):
        assert text in page
    assert 'slide 1 "Harbour hours": split, fallback: no' in out
    for slot, value in COLOURS.items():
        assert f"{slot} #{value}" in out
    assert f"major {MAJOR_FONT}" in out and f"minor {MINOR_FONT}" in out


def test_five_slides_land_on_their_closest_layouts_and_build_with_every_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, target, out, _ = run(tmp_path, deck(*FIVE), capsys)

    assert code == 0
    data = written(target)
    assert data["meta"] == {"title": "Field notes from Lakeview"}
    assert [s["pattern"] for s in data["slides"]] == [
        "cover",
        "split",
        "split",
        "compare",
        "closing",
    ]
    assert data["slides"][2]["visual"] == {
        "kind": "image",
        "src": "slide03-1.png",
        "caption": "The pier at low tide",
    }
    assert data["slides"][3]["rows"] == [
        {"left": "Wooden boards", "right": "Stone slabs"},
        {"left": "One lamp", "right": "Ten lamps"},
    ]
    assert (target / "slide03-1.png").read_bytes() == PICTURE
    page = built(target, capsys)
    texts = [
        "Field notes from Lakeview", "A tour of an invented harbour", "What we found",
        "Three piers, one ferry", "Gulls outnumber visitors", "The north pier",
        "The pier at low tide", "Then and now", "Then", "Now", "Wooden boards",
        "Stone slabs", "One lamp", "Ten lamps", "Questions?", "Thank you for listening",
    ]  # fmt: skip
    for text in texts:
        assert text in page
    assert 'src="data:image/png;base64,' in page
    assert "http://" not in page and "https://" not in page
    assert "fallback: yes" not in out


def test_speaker_notes_land_in_notes_and_are_not_visible_words(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, target, _, _ = run(tmp_path, deck(*FIVE), capsys)

    data = written(target)
    assert data["slides"][1]["notes"] == "Pause after the gulls."
    assert all("notes" not in s for i, s in enumerate(data["slides"]) if i != 1)
    layouts = models(load_layouts(FileSystem()))
    slide = to_deck(data, layouts).slides[1]
    assert visible_words(slide) == visible_words(
        slide.model_copy(update={"notes": None})
    )
    assert "Pause after the gulls." not in sections(built(target, capsys))[1]


def test_a_slide_with_a_chart_is_named_in_the_report_and_still_appears(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = deck(chart("Visits so far", "Visits per week", "Steady growth"))

    code, target, out, _ = run(tmp_path, data, capsys)

    assert code == 0
    assert written(target)["slides"] == [
        {
            "pattern": "split",
            "title": "Visits so far",
            "bullets": ["Steady growth", "Visits per week"],
        }
    ]
    assert 'slide 1 "Visits so far": split, fallback: yes' in out
    assert 'not placed: Visits chart (chart) "Visits per week"' in out
    page = built(target, capsys)
    assert "Visits so far" in page and "Visits per week" in page


def test_tables_groups_and_extra_pictures_are_reported_and_every_picture_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = deck(crowded("Harbour lamps", ["Old lamp", "New lamp"], "Since 1920"))

    code, target, out, _ = run(tmp_path, data, capsys)

    assert code == 0
    assert written(target)["slides"] == [
        {
            "pattern": "split",
            "title": "Harbour lamps",
            "bullets": ["Old lamp", "New lamp", "Since 1920"],
            "visual": {"kind": "image", "src": "slide01-1.png"},
        }
    ]
    assert 'slide 1 "Harbour lamps": split, fallback: yes' in out
    assert 'not placed: Lamp table (table) "Old lamp / New lamp"' in out
    assert "(picture), written as slide01-2.png" in out
    assert 'not placed: Badge (group) "Since 1920", written as slide01-3.png' in out
    assert (target / "slide01-2.png").read_bytes() == PICTURE
    assert (target / "slide01-3.png").exists()
    page = built(target, capsys)
    assert all(text in page for text in ("Old lamp", "New lamp", "Since 1920"))


def test_a_webp_picture_is_kept_as_written_and_embedded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    image = webp()
    data = as_webp(deck(picture("The north pier", "The pier at low tide")), image)

    code, target, _, err = run(tmp_path, data, capsys)

    assert (code, err) == (0, "")
    assert written(target)["slides"][0]["visual"] == {
        "kind": "image",
        "src": "slide01-1.webp",
        "caption": "The pier at low tide",
    }
    assert (target / "slide01-1.webp").read_bytes() == image
    assert 'src="data:image/webp;base64,' in built(target, capsys)


def test_a_linked_picture_is_reported_and_its_slide_still_imported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pier = picture("The north pier", "The pier at low tide")
    data = as_linked(deck(pier, bullets("Next stop", "The ferry")))

    code, target, out, err = run(tmp_path, data, capsys)

    assert (code, err) == (0, "")
    assert written(target)["slides"][:1] == [
        {
            "pattern": "split",
            "title": "The north pier",
            "bullets": ["The pier at low tide"],
        }
    ]
    assert "(other)" in out and "not placed:" in out
    assert sorted(p.name for p in target.iterdir()) == ["deck.yaml"]
    assert "The pier at low tide" in built(target, capsys)


def test_text_longer_than_a_layout_holds_continues_on_the_next_slide(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = [f"Point number {i}" for i in range(1, 8)]

    code, target, out, _ = run(tmp_path, deck(bullets("Many points", *lines)), capsys)

    assert code == 0
    slides = written(target)["slides"]
    assert [s["bullets"] for s in slides] == [lines[:5], lines[5:]]
    assert [s["title"] for s in slides] == ["Many points", "Many points"]
    assert 'slide 1 "Many points": split, fallback: no, continued over 2 slides' in out
    page = built(target, capsys)
    assert all(line in page for line in lines)


def test_meta_title_is_the_core_title_when_the_file_has_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = deck(bullets("Harbour hours", "Open at dawn"), core_title="Harbour guide")

    run(tmp_path, data, capsys)

    assert written(tmp_path / "out")["meta"] == {"title": "Harbour guide"}


@pytest.mark.parametrize(
    ("case", "data", "reason"),
    [
        ("not a zip", b"just some text", "not a PowerPoint file"),
        (
            "a zip of something else",
            zipped({"readme.txt": b"hello"}),
            "not a PowerPoint file",
        ),
        (
            "a DOCTYPE in a part",
            replaced(
                deck(bullets("A", "b")),
                "ppt/presentation.xml",
                b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e "boom">]><x>&e;</x>',
            ),
            "declares a DTD or entity",
        ),
        (
            "a malformed theme",
            replaced(deck(bullets("A", "b")), "ppt/theme/theme1.xml", b"<a:theme"),
            "has a part that cannot be read",
        ),
        (
            "a damaged slide part",
            damaged(deck(bullets("A", "b")), "ppt/slides/slide1.xml"),
            "not a PowerPoint file (damaged archive)",
        ),
        (
            "a damaged picture part",
            damaged(deck(picture("Pier", "At dusk")), "ppt/media/image1.png"),
            "not a PowerPoint file",
        ),
    ],
)
def test_an_unreadable_file_fails_on_one_line_and_writes_nothing(
    case: str,
    data: bytes,
    reason: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, target, out, err = run(tmp_path, data, capsys)

    assert (code, out) == (1, "")
    assert err.count("\n") == 1 and err.startswith(f"draft.pptx: {reason}")
    assert not target.exists()


@pytest.mark.parametrize("cap", ["MAX_PARTS", "MAX_UNCOMPRESSED"])
def test_a_file_over_a_cap_fails_on_one_line_and_writes_nothing(
    cap: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(powerpoint, cap, 3)

    code, target, _, err = run(tmp_path, deck(bullets("A", "b")), capsys)

    assert code == 1
    assert err.count("\n") == 1 and err.startswith("draft.pptx: too large")
    assert not target.exists()


def test_a_missing_file_fails_on_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([str(tmp_path / "gone.pptx"), str(tmp_path / "out")], FileSystem())

    err = capsys.readouterr().err
    assert code == 1
    assert err.count("\n") == 1 and err.startswith("gone.pptx: cannot be read")


def test_a_target_that_cannot_be_written_is_named_on_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "out").write_text("not a folder", encoding="utf-8")

    code, target, out, err = run(tmp_path, deck(*FIVE), capsys)

    assert (code, out) == (1, "")
    assert err.count("\n") == 1 and err.startswith(f"{target}: cannot be written")
    assert "draft.pptx" not in err


def test_an_existing_deck_is_never_overwritten(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    existing = tmp_path / "out" / "deck.yaml"
    existing.parent.mkdir()
    existing.write_text("meta: {title: Mine}\n", encoding="utf-8")

    code, _, out, err = run(tmp_path, deck(*FIVE), capsys)

    assert (code, out) == (1, "")
    assert err.count("\n") == 1 and "already exists" in err
    assert existing.read_text(encoding="utf-8") == "meta: {title: Mine}\n"
    assert sorted(p.name for p in existing.parent.iterdir()) == ["deck.yaml"]


def test_a_picture_never_replaces_a_file_already_in_the_target(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mine = tmp_path / "out" / "slide03-1.png"
    mine.parent.mkdir()
    mine.write_bytes(b"my own picture")

    code, _, out, err = run(tmp_path, deck(*FIVE), capsys)

    assert (code, out) == (1, "")
    assert err == f"{mine}: already exists; nothing written\n"
    assert mine.read_bytes() == b"my own picture"
    assert sorted(p.name for p in mine.parent.iterdir()) == ["slide03-1.png"]


def test_the_imported_deck_exports_back_with_its_picture_and_caption(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, target, _, _ = run(tmp_path, deck(*FIVE), capsys)
    out = target / "deck.pptx"

    args = ["pptx", str(target / "deck.yaml"), "--style", "neutral-light"]
    assert cli.main([*args, "-o", str(out)]) == 0

    slide = Presentation(str(out)).slides[2]
    shapes: list[Any] = list(slide.shapes)
    assert [s.name for s in shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE] == [
        "Visual src"
    ]
    words = " ".join(s.text_frame.text for s in shapes if s.has_text_frame)
    assert "The north pier" in words and "The pier at low tide" in words
