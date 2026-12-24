"""The clip limit decided without a build (src/html/media.py, ``resolve_media``): a local clip
of exactly ``EMBED_LIMIT`` bytes is inlined into the page as a data URI, and one byte more is
linked from the HTML by its relative path, with the notice that it must travel with the file,
and its bytes are never read. The clip's size comes from the file interface, so no clip is written.

The readability pass for ``pitch check`` (``unreadable_media``) on the same walk: one line per
missing poster, image picture or local clip, every one in a deck, in the build's words; an
online clip and a clip over the limit are linked, so neither is a line."""

from pathlib import Path
from typing import Any

import pytest
from building import DECK, OUT, FakeFiles, example

from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.html.media import EMBED_LIMIT, SlideMedia, resolve_media, unreadable_media

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))
CLIP = DECK.parent / "run.mp4"


def _media(size: int) -> tuple[SlideMedia, FakeFiles]:
    """The demo example with a clip of ``size`` bytes, resolved for the page at ``OUT``."""
    deck: dict[str, Any] = example("demo")
    deck["slides"][0]["clip"] = CLIP.name
    files = FakeFiles({DECK.parent / "poster.svg": b"<svg/>", CLIP: b"\x00video"})
    files.sizes[CLIP] = size

    media = resolve_media(files, DECK, OUT, to_deck(deck, LAYOUTS))

    return media[1], files


def test_a_clip_of_exactly_the_limit_is_inlined_as_a_data_uri() -> None:
    media, files = _media(EMBED_LIMIT)

    assert (media.clip, media.kind, media.notice) == (
        "data:video/mp4;base64,AHZpZGVv",
        "video",
        None,
    )
    assert CLIP in files.read


def test_a_clip_one_byte_over_the_limit_is_linked_by_its_path_with_its_notice() -> None:
    media, files = _media(EMBED_LIMIT + 1)

    assert (media.clip, media.kind) == ("../run.mp4", "video")
    assert media.notice == (
        "slide 1 (demo): clip linked as ../run.mp4; keep it where the HTML can reach it"
    )
    assert CLIP not in files.read


POSTER = DECK.parent / "poster.svg"
NO_FILE = "cannot be read (No such file or directory)"


def _demo(clip: str | None, *held: Path) -> tuple[dict[str, Any], FakeFiles]:
    """The demo example with ``clip`` (if any), only the ``held`` files present."""
    deck: dict[str, Any] = example("demo")
    if clip is not None:
        deck["slides"][0]["clip"] = clip
    return deck, FakeFiles({path: b"\x00data" for path in held})


def _over_limit() -> tuple[dict[str, Any], FakeFiles]:
    """The demo with its poster and a local clip one byte over the limit."""
    deck, files = _demo(CLIP.name, POSTER)
    files.sizes[CLIP] = EMBED_LIMIT + 1
    return deck, files


def _split_image() -> tuple[dict[str, Any], FakeFiles]:
    """The split example showing an image visual whose file is missing."""
    deck: dict[str, Any] = example("split")
    deck["slides"][0]["visual"] = {"kind": "image", "src": "pic.png"}
    return deck, FakeFiles({})


@pytest.mark.parametrize(
    ("given", "lines"),
    [
        pytest.param(
            _demo(None),
            [f"deck.yaml: slide 1 (demo): 'poster' {NO_FILE}"],
            id="missing poster",
        ),
        pytest.param(
            _split_image(),
            [f"deck.yaml: slide 1 (split): 'visual.src' {NO_FILE}"],
            id="missing picture",
        ),
        pytest.param(
            _demo(CLIP.name, POSTER),
            [f"deck.yaml: slide 1 (demo): 'clip' {NO_FILE}"],
            id="missing local clip",
        ),
        pytest.param(
            _demo(CLIP.name),
            [
                f"deck.yaml: slide 1 (demo): 'poster' {NO_FILE}",
                f"deck.yaml: slide 1 (demo): 'clip' {NO_FILE}",
            ],
            id="two missing files",
        ),
        pytest.param(
            _demo("https://example.com/run.mp4", POSTER), [], id="online clip"
        ),
        pytest.param(_over_limit(), [], id="clip over the limit"),
    ],
)
def test_the_readability_pass_names_every_unreadable_file(
    given: tuple[dict[str, Any], FakeFiles], lines: list[str]
) -> None:
    deck, files = given

    assert unreadable_media(files, DECK, OUT, to_deck(deck, LAYOUTS)) == lines
    if not lines:  # a linked clip (online or over the limit) is never read
        assert CLIP not in files.read
