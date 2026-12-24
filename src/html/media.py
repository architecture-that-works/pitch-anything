"""The pictures and clips of a deck's slides, resolved for one HTML file (ADR-003): a slide's
picture (a demo's poster, a split's image visual) is always inlined; a local clip up to ``EMBED_LIMIT`` is inlined, a larger one is linked
relative to the HTML, and an http(s) URL is linked as written. Reads go through the Reader.

``unreadable_media`` is the same walk and the same read, size and online rules for
``pitch check``: it collects every picture or local clip that cannot be read, worded exactly
as the build's refusal, instead of stopping at the first."""

import base64
import mimetypes
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from src.deck.structure import Deck, DeckError, SlideBase
from src.files import Reader

# The largest local clip inlined into the HTML; a larger one is linked beside it.
EMBED_LIMIT = 25 * 1024 * 1024
_ONLINE = ("http://", "https://")
_YOUTUBE = re.compile(
    r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/)"
    r"|youtu\.be/)(?P<id>[A-Za-z0-9_-]{11})(?:[?&#].*)?$"
)

ClipKind = Literal["video", "youtube"]


@dataclass(frozen=True)
class SlideMedia:
    """What a slide shows and plays: its picture as a data URI and, for a demo, ``clip``, a
    data URI, a link or None; ``notice`` names what must be present when the deck is shown,
    for a linked clip."""

    picture: str
    clip: str | None
    kind: ClipKind | None
    notice: str | None


@dataclass(frozen=True)
class _Walked:
    """One slide with a picture: its number, its label, the deck-prefixed label, the field
    naming the picture, the picture's path beside the deck and its clip, if any."""

    n: int
    label: str
    where: str
    field: str
    picture: Path
    clip: str | None


def _walk(deck_path: Path, deck: Deck) -> Iterator[_Walked]:
    """Every slide that shows a picture, in slide order; the build and the check share it."""
    for n, slide in enumerate(deck.slides, start=1):
        field, picture = _picture(slide)
        if field is None or not picture:
            continue
        label = f"slide {n} ({slide.pattern})"
        where = f"{deck_path.name}: {label}"
        clip = getattr(slide, "clip", None)
        yield _Walked(n, label, where, field, deck_path.parent / picture, clip)


def resolve_media(
    files: Reader, deck_path: Path, out_path: Path, deck: Deck
) -> dict[int, SlideMedia]:
    """The media of every slide with a picture, keyed by slide number (from 1). A picture or
    local clip that cannot be read raises DeckError naming the deck, slide and field."""
    media = {}
    for item in _walk(deck_path, deck):
        inlined = _inline(files, item.picture, item.where, item.field)
        clip = _clip(files, deck_path, out_path, item.clip, item.label)
        media[item.n] = SlideMedia(inlined, *clip)
    return media


def unreadable_media(
    files: Reader, deck_path: Path, out_path: Path, deck: Deck
) -> list[str]:
    """One line per picture or local clip that cannot be read, in slide order and in the
    build's own words; it never stops at the first. An online clip is never touched and a
    clip over ``EMBED_LIMIT`` is only sized, so neither is a line."""
    lines = []
    for item in _walk(deck_path, deck):
        try:
            _inline(files, item.picture, item.where, item.field)
        except DeckError as err:
            lines.append(str(err))
        try:
            _clip(files, deck_path, out_path, item.clip, item.label)
        except DeckError as err:
            lines.append(str(err))
    return lines


def _picture(slide: SlideBase) -> tuple[str | None, str | None]:
    """The field naming the slide's picture and its path: a demo's ``poster`` or the ``src``
    of an image visual; no field when the slide shows no picture."""
    poster = getattr(slide, "poster", None)
    if poster is not None:
        return "poster", poster
    visual = getattr(slide, "visual", None)
    if getattr(visual, "kind", None) == "image":
        return "visual.src", getattr(visual, "src", None)
    return None, None


def _clip(
    files: Reader, deck_path: Path, out_path: Path, clip: str | None, slide: str
) -> tuple[str | None, ClipKind | None, str | None]:
    """The clip as the frame plays it, its kind and the notice a linked clip needs."""
    if not clip:
        return None, None, None
    where = f"{deck_path.name}: {slide}"
    if clip.startswith(_ONLINE):
        youtube = _YOUTUBE.match(clip)
        notice = f"{slide}: clip is online; showing it needs a network connection"
        if youtube:
            embed = f"https://www.youtube-nocookie.com/embed/{youtube['id']}"
            return embed, "youtube", notice
        return clip, "video", notice
    # Any other scheme (javascript:, file:) is a local path, so it fails to read.
    path = deck_path.parent / clip
    try:
        size = files.size(path)
    except OSError as err:
        raise DeckError(f"{where}: 'clip' cannot be read ({err.strerror})") from err
    if size <= EMBED_LIMIT:
        return _inline(files, path, where, "clip"), "video", None
    try:
        rel = Path(os.path.relpath(path, out_path.parent)).as_posix()
    except ValueError:  # another drive (Windows): no relative path exists
        rel = path.resolve().as_uri()
    notice = f"{slide}: clip linked as {rel}; keep it where the HTML can reach it"
    return rel, "video", notice


def _inline(files: Reader, path: Path, where: str, field: str) -> str:
    """The file at ``path`` as a data URI, its type guessed from its name."""
    try:
        data = files.read_bytes(path)
    except OSError as err:
        raise DeckError(f"{where}: '{field}' cannot be read ({err.strerror})") from err
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}"
