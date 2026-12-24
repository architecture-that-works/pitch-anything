"""The clip limit decided without a build (src/html/media.py, ``resolve_media``): a local clip
of exactly ``EMBED_LIMIT`` bytes is inlined into the page as a data URI, and one byte more is
linked from the HTML by its relative path, with the notice that it must travel with the file,
and its bytes are never read. The clip's size comes from the file interface, so no clip is written.

Every unreadable file in one refusal: ``resolve_media`` raises one DeckError with one line per
missing image picture or local clip, in slide order, and a missing picture never hides its
slide's clip. A single missing poster or clip and an online clip are rows of test_media.py; the
clip over the limit, never read, is the test above."""

from typing import Any

import pytest
from building import DECK, OUT, FakeFiles, example

from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.deck.structure import DeckError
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


NO_FILE = "cannot be read (No such file or directory)"


def _split_image() -> dict[str, Any]:
    """The split example showing an image visual whose file is missing."""
    deck: dict[str, Any] = example("split")
    deck["slides"][0]["visual"] = {"kind": "image", "src": "pic.png"}
    return deck


def _demo_clip(poster: bool) -> dict[str, Any]:
    """The demo example with a missing local clip, and its poster held when ``poster``."""
    deck: dict[str, Any] = example("demo")
    deck["slides"][0]["clip"] = CLIP.name
    if not poster:
        deck["slides"][0]["poster"] = "missing.svg"
    return deck


def _picture_and_clip() -> dict[str, Any]:
    """A missing image picture on slide 1 and a missing clip on slide 2."""
    deck = _split_image()
    deck["slides"].extend(_demo_clip(poster=True)["slides"])
    return deck


@pytest.mark.parametrize(
    ("deck", "lines"),
    [
        pytest.param(
            _split_image(),
            [f"deck.yaml: slide 1 (split): 'visual.src' {NO_FILE}"],
            id="missing picture",
        ),
        pytest.param(
            _picture_and_clip(),
            [
                f"deck.yaml: slide 1 (split): 'visual.src' {NO_FILE}",
                f"deck.yaml: slide 2 (demo): 'clip' {NO_FILE}",
            ],
            id="missing picture and clip",
        ),
        pytest.param(
            _demo_clip(poster=False),
            [
                f"deck.yaml: slide 1 (demo): 'poster' {NO_FILE}",
                f"deck.yaml: slide 1 (demo): 'clip' {NO_FILE}",
            ],
            id="missing poster and clip",
        ),
    ],
)
def test_every_unreadable_file_is_one_line_of_one_refusal(
    deck: dict[str, Any], lines: list[str]
) -> None:
    files = FakeFiles({DECK.parent / "poster.svg": b"<svg/>"})

    with pytest.raises(DeckError) as refused:
        resolve_media(files, DECK, OUT, to_deck(deck, LAYOUTS))

    assert str(refused.value).splitlines() == lines
