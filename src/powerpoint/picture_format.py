"""How a native picture is written, through python-pptx: what of it is cut off, how much shows
through and its alternative text, and a picture as a slide's background. It holds the one test of
which bytes a slide can hold as a picture."""

import io
from dataclasses import dataclass
from typing import Any

from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.parts.image import Image
from pptx.slide import Slide


@dataclass(frozen=True)
class Crop:
    """The share of a picture's width or height cut off at each edge."""

    left: float = 0
    top: float = 0
    right: float = 0
    bottom: float = 0


@dataclass(frozen=True)
class Raster:
    """A raster picture: the shape's name, its alternative text, the bytes, and how much of it
    is cut off and shows through."""

    name: str
    alt: str
    data: bytes
    crop: Crop
    opacity: float


def is_picture(data: bytes) -> bool:
    """Whether ``data`` is a raster picture a slide can hold."""
    try:
        Image.from_blob(data).ext  # noqa: B018 - decoding the header is the check
    except OSError, SyntaxError, ValueError:
        return False
    return True


def set_background_picture(slide: Slide, data: bytes) -> None:
    """Fill the slide's background with the raster picture ``data``, stretched over it."""
    _, held = slide.part.get_or_add_image_part(io.BytesIO(data))
    # python-pptx writes no picture fill: its default background, the fill replaced.
    properties = slide.background._cSld.get_or_add_bgPr()
    fill = parse_xml(
        f'<a:blipFill {nsdecls("a", "r")} rotWithShape="1"><a:blip r:embed="{held}"/>'
        "<a:stretch><a:fillRect/></a:stretch></a:blipFill>"
    )
    properties.replace(properties[0], fill)


def set_raster(picture: Any, raster: Raster) -> None:
    """Give a picture the crop, the alternative text and the opacity of ``raster``."""
    crop = raster.crop
    picture.crop_left, picture.crop_top = crop.left, crop.top
    picture.crop_right, picture.crop_bottom = crop.right, crop.bottom
    element = picture.element
    element.nvPicPr.cNvPr.set("descr", raster.alt)
    if raster.opacity < 1:
        amount = str(round(100_000 * raster.opacity))
        blip = element.blipFill.find(qn("a:blip"))
        blip.append(blip.makeelement(qn("a:alphaModFix"), {"amt": amount}))
