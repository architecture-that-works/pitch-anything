"""The pictures and clips of a deck's slides, resolved for one HTML file (ADR-003): a slide's
picture (a demo's poster, a split's image visual) is always inlined; a local clip up to ``EMBED_LIMIT`` is inlined, a larger one is linked
relative to the HTML, and an http(s) URL is linked as written. Reads go through the Reader.

Every picture or local clip that cannot be read is collected into one DeckError, one line
each, so ``pitch build`` and ``pitch check`` list the same files in the same words."""

import base64
import mimetypes
import os
import re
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


def resolve_media(
    files: Reader, deck_path: Path, out_path: Path, deck: Deck
) -> dict[int, SlideMedia]:
    """The media of every slide with a picture, keyed by slide number (from 1). Every picture
    or local clip that cannot be read is collected, in slide order, and raised as one
    DeckError with one line each, naming the deck, slide and field."""
    media = {}
    unreadable = []
    for n, slide in enumerate(deck.slides, start=1):
        field, picture = _picture(slide)
        if field is None or not picture:
            continue
        label = f"slide {n} ({slide.pattern})"
        inlined = clip = None
        # Each file in its own try, so a picture that cannot be read never hides the clip.
        try:
            inlined = _inline(
                files, deck_path.parent / picture, f"{deck_path.name}: {label}", field
            )
        except DeckError as err:
            unreadable.append(str(err))
        try:
            clip = _clip(
                files, deck_path, out_path, getattr(slide, "clip", None), label
            )
        except DeckError as err:
            unreadable.append(str(err))
        if inlined is not None and clip is not None:
            media[n] = SlideMedia(inlined, *clip)
    if unreadable:
        raise DeckError("\n".join(unreadable))
    return media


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
