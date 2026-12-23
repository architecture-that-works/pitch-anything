"""The clip limit decided without a build (src/html/media.py, ``resolve_media``): a local clip
of exactly ``EMBED_LIMIT`` bytes is inlined into the page as a data URI, and one byte more is
linked from the HTML by its relative path, with the notice that it must travel with the file,
and its bytes are never read. The clip's size comes from the file interface, so no clip is written."""

from typing import Any

import pytest
from building import DECK, OUT, FakeFiles, example

from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.html.media import EMBED_LIMIT, SlideMedia, resolve_media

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
