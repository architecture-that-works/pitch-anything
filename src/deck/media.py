"""The pictures and clips of a deck's demo slides, resolved for one HTML file (ADR-003): the
poster is always inlined; a local clip up to ``EMBED_LIMIT`` is inlined, a larger one is linked
relative to the HTML, and an http(s) URL is linked as written. Reads go through the Reader."""

import base64
import mimetypes
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from src.deck.files import Reader
from src.deck.structure import Deck, DeckError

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
    """What a demo slide's frame shows and plays. ``clip`` is a data URI, a link or None;
    ``notice`` names what must be present when the deck is shown, for a linked clip."""

    poster: str
    clip: str | None = None
    kind: ClipKind | None = None
    notice: str | None = None


def resolve_media(
    files: Reader, deck_path: Path, out_path: Path, deck: Deck
) -> dict[int, SlideMedia]:
    """The media of every slide with a ``poster``, keyed by slide number (from 1). A poster
    or local clip that cannot be read raises DeckError naming the deck, slide and field."""
    media = {}
    for n, slide in enumerate(deck.slides, start=1):
        poster = getattr(slide, "poster", None)
        if poster is None:
            continue
        label = f"slide {n} ({slide.pattern})"
        where = f"{deck_path.name}: {label}"
        clip = getattr(slide, "clip", None)
        inlined = _inline(files, deck_path.parent / poster, where, "poster")
        media[n] = SlideMedia(inlined, *_clip(files, deck_path, out_path, clip, label))
    return media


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
    notice = f"{slide}: clip linked; keep {rel} next to the HTML"
    return rel, "video", notice


def _inline(files: Reader, path: Path, where: str, field: str) -> str:
    """The file at ``path`` as a data URI, its type guessed from its name."""
    try:
        data = files.read_bytes(path)
    except OSError as err:
        raise DeckError(f"{where}: '{field}' cannot be read ({err.strerror})") from err
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}"
