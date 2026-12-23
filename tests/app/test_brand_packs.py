"""Brand packs (src/styles/packs.py, ADR-001, ADR-009) through ``pitch build`` over packs held in
memory: a pack's families take the built-in ones' place in the page beside the plain family
(``--packs-only`` leaves it out), or it dresses a built-in family with its marks and signature
line; its marks show on the openers, the cover and the closing; its font files are inlined; a
failing pack stops the build naming the pack. Why each pack fails is in
``test_brand_packs_unit.py``; a pack read from a real folder outside the source tree is in
``test_brand_packs_system.py``."""

import base64
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml
from building import (
    BRAND_FONT,
    DARK,
    DECK,
    LIGHT,
    LINE,
    OUT,
    WOFF2,
    FakeFiles,
    dressing_files,
    example,
    pack_files,
    sections,
)

from src.cli import main
from src.config import Settings

pytestmark = pytest.mark.integration

COVER = """\
meta:
  title: Pack pitch
slides:
  - pattern: cover
    title: Our look
"""
MARK = '<span class="mark mark-primary" aria-hidden="true"></span>'
# The cover's mark zooms in as the cover enters.
COVER_MARK = (
    '<span class="mark mark-primary" data-entrance="zoom" aria-hidden="true"></span>'
)
NEUTRAL = {
    "name": "neutral",
    "label": "Neutral",
    "light": "neutral-light",
    "dark": "neutral-dark",
}
Held = Mapping[Path, str | bytes]


def folder_of(pack: Held) -> str:
    return str(next(iter(pack)).parent)


def build(
    *packs: Held,
    deck_text: str = COVER,
    flags: tuple[str, ...] = (),
    config: Settings | None = None,
) -> tuple[int, FakeFiles]:
    """``pitch build`` of ``deck_text`` with each pack in memory named by ``--brand-pack``; the
    Fernhollow Studio pack is held for a setting to name."""
    held = {k: v for p in (pack_files(), *packs) for k, v in p.items()}
    files = FakeFiles({DECK: deck_text, **held})
    args = ["build", str(DECK), "-o", str(OUT), *flags]
    for pack in packs:
        args += ["--brand-pack", folder_of(pack)]
    return main(args, files, config or Settings()), files


def page(*packs: Held, deck_text: str = COVER, **options: Any) -> str:
    code, files = build(*packs, deck_text=deck_text, **options)
    assert code == 0
    return files.writes[OUT]


def styles_in(text: str) -> list[str]:
    return sorted(set(re.findall(r':root\[data-style="([a-z0-9-]+)"\] \{', text)))


def switch_families(text: str) -> list[dict[str, str]]:
    data = re.search(r'id="deck-styles">(.*?)</script>', text)
    assert data is not None
    return json.loads(data.group(1))["families"]


def block_of(text: str, style: str) -> str:
    block = re.search(rf':root\[data-style="{style}"\] \{{([^}}]*)\}}', text)
    assert block is not None
    return block.group(1)


def test_packs_only_leaves_the_plain_family_out() -> None:
    text = page(pack_files(), flags=("--packs-only",))

    assert styles_in(text) == ["fernhollow-dark", "fernhollow-light"]
    assert [f["name"] for f in switch_families(text)] == ["fernhollow"]


def test_a_pack_that_sets_no_backdrop_token_draws_no_backdrop_layer() -> None:
    """The backdrop tokens are optional (#78): a pack that sets none keeps its flat slide
    background and paints every backdrop layer fully transparent, whatever a layout names."""
    text = page(pack_files())

    assert 'data-pattern="cover" data-backdrop="glow"' in text
    for style, tokens in (("fernhollow-light", LIGHT), ("fernhollow-dark", DARK)):
        block = block_of(text, style)
        bg = tokens["--bg"]
        assert f"--bg-gradient: linear-gradient(180deg, {bg}, {bg});" in block
        for layer in ("--grid-line", "--glow", "--deep", "--vignette", "--grain"):
            colour = re.search(rf"{layer}: ([^;]+);", block)
            assert colour is not None and colour.group(1).endswith(" / 0)"), layer
            assert f"{layer}-opacity: 0;" in block


PACK = Settings(brand_packs=[Path(folder_of(pack_files()))])
# The settings without --brand-pack, and the style the page starts in.
NAMED = {
    "the setting names a pack": (PACK, "fernhollow-light"),
    "the start_style setting may name a style beside the pack": (
        Settings(brand_packs=PACK.brand_packs, start_style="neutral-dark"),
        "neutral-dark",
    ),
}


@pytest.mark.parametrize(("config", "start"), NAMED.values(), ids=NAMED)
def test_the_setting_names_the_packs_and_the_style_the_page_starts_in(
    config: Settings, start: str
) -> None:
    text = page(config=config)

    assert styles_in(text)[0] == "fernhollow-dark"
    assert f'<html lang="en" data-style="{start}">' in text


def test_the_option_replaces_the_setting_and_a_broken_pack_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, files = build(pack_files(Path("/other"), no_dark=True), config=PACK)

    assert code == 1
    assert files.writes == {}
    assert capsys.readouterr().err.splitlines() == [
        "fernhollow-studio: fernhollow/dark: missing variant"
    ]


def test_a_png_mark_is_inlined_as_a_png_data_uri() -> None:
    assert 'url("data:image/png;base64,' in page(pack_files(mark="mark.png"))


# The openers whose visual area is the pack's primary mark, and nothing without one.
OPENERS = """\
meta:
  title: Pack openers
slides:
  - pattern: cover
    title: Our look
  - pattern: hook
    variant: full-bleed
    headline: One line
  - pattern: profile
    name: Alex Doe
    role: Engineer
"""


def test_the_cover_hook_and_profile_show_the_primary_mark_only_with_a_pack() -> None:
    cover, hook, profile = sections(page(pack_files(), deck_text=OPENERS))
    bare = page(deck_text=OPENERS)

    assert COVER_MARK in cover
    assert hook.count(MARK) == 1 and profile.count(MARK) == 1
    assert 'class="profile profile-marked"' in profile
    assert "fernhollow" not in bare and "atw-deep-water" in bare
    assert '<span class="mark' not in bare and "--mark-primary:" not in bare
    assert 'class="profile"' in bare and "One line" in bare


# Dressing a built-in family (#91): Brightwater Notes gives the neutral family its own marks
# and signature line and keeps neutral's label and colours.


def test_a_pack_that_dresses_a_built_in_family_keeps_its_colours_and_shows_once() -> (
    None
):
    text = page(dressing_files(marks={"primary": "logo-light.svg"}))
    plain = page()

    assert switch_families(text) == [NEUTRAL]
    assert '<html lang="en" data-style="neutral-light">' in text
    for style in ("neutral-light", "neutral-dark"):
        tokens = block_of(text, style).split(" --mark-")[0]
        assert tokens.strip() == block_of(plain, style).strip()
        assert '--mark-primary: url("data:image/svg+xml;base64,' in block_of(
            text, style
        )


def test_a_dressed_plain_family_takes_its_packs_place_and_is_not_repeated() -> None:
    text = page(dressing_files(), pack_files())

    assert [f["name"] for f in switch_families(text)] == ["neutral", "fernhollow"]


def test_a_mark_with_a_light_and_a_dark_file_changes_with_the_mode() -> None:
    text = page(dressing_files())

    light, dark = (
        re.search(r'--mark-primary: url\("([^"]+)"\)', block_of(text, style))
        for style in ("neutral-light", "neutral-dark")
    )
    assert light is not None and dark is not None
    assert light.group(1) != dark.group(1)
    emblem = re.findall(r'--mark-emblem: url\("([^"]+)"\)', text)
    assert len(emblem) == 2 and emblem[0] == emblem[1]


def ends() -> str:
    """The cover and the closing examples, each again with ``mark: false``."""
    slides = [example(name)["slides"][0] for name in ("cover", "closing")]
    hidden = [{**slide, "mark": False} for slide in slides]
    return yaml.safe_dump({"meta": {"title": "Ends"}, "slides": [*slides, *hidden]})


# The emblem replaces the small logo on the cover and the closing; a pack without one keeps
# the cover's logo and closes without a mark.
@pytest.mark.parametrize(
    "pack", [dressing_files, pack_files], ids=["emblem", "no emblem"]
)
def test_the_cover_and_closing_show_the_emblem_and_mark_false_hides_it(
    pack: Any,
) -> None:
    cover, closing, cover_hidden, closing_hidden = sections(
        page(pack(), deck_text=ends())
    )

    if pack is dressing_files:
        for slide in (cover, closing):
            assert slide.count('<span class="mark mark-emblem"') == 1
            assert "mark-primary" not in slide
    else:
        assert COVER_MARK in cover and "mark-emblem" not in cover
        assert '<span class="mark' not in closing
    assert '<span class="mark' not in cover_hidden + closing_hidden


SIGNED = """\
meta:
  title: Signed pitch
{meta}slides:
  - pattern: cover
    title: Our look
  - pattern: hook
    variant: full-bleed
    headline: One line
  - pattern: statement
    text: Small steps beat one big leap.
  - pattern: statement
    text: This one is quiet.
    footer: false
  - pattern: closing
    title: Over to you
"""
DRESSED = f'<p class="signature" data-family="neutral">{LINE}</p>'
OWN = '<p class="signature">Our own line</p>'
# The pack, meta.footer and the line the third slide is signed with: no other slide is.
SIGNATURES = {
    "the pack's line": (True, "", DRESSED),
    "meta.footer replaces the pack's line": (True, "  footer: Our own line\n", OWN),
    "meta.footer false hides the pack's line": (True, "  footer: false\n", None),
    "meta.footer without a pack": (False, "  footer: Our own line\n", OWN),
    "no pack and no footer": (False, "", None),
}


@pytest.mark.parametrize(
    ("dressed", "meta", "line"), SIGNATURES.values(), ids=SIGNATURES
)
def test_content_slides_are_signed_with_the_pack_s_line_or_meta_footer(
    dressed: bool, meta: str, line: str | None
) -> None:
    packs = (dressing_files(),) if dressed else ()
    text = page(*packs, deck_text=SIGNED.format(meta=meta))
    cover, hook, content, quiet, closing = sections(text)

    assert content.count(line) == 1 if line else "signature" not in content
    for slide in (cover, hook, quiet, closing):
        assert "signature" not in slide
    if line == DRESSED:
        assert (
            ':root[data-style="neutral-light"] .signature[data-family="neutral"], '
            ':root[data-style="neutral-dark"] .signature[data-family="neutral"] '
            "{ display: block; }"
        ) in text


# Fonts (src/styles/faces.py): a pack's family names a WOFF2 file per font token, inlined into
# the page as an @font-face rule (ADR-003).


def font_faces(text: str) -> list[str]:
    return re.findall(r"@font-face \{[^}]*\}", text)


@pytest.mark.parametrize("weight", [700, "400 600"])
def test_a_pack_font_file_is_inlined_as_one_font_face_and_nothing_is_linked(
    weight: Any,
) -> None:
    fonts = {"--font-display": {"file": "display.woff2", "weight": weight}}
    text = page(pack_files(fonts=fonts, display=BRAND_FONT))

    assert font_faces(text) == [
        '@font-face { font-family: "Fernhollow Sans"; src: url("data:font/woff2;base64,'
        + base64.b64encode(WOFF2).decode("ascii")
        + f'") format("woff2"); font-weight: {weight}; font-style: normal; }}'
    ]
    assert "http://" not in text and "https://" not in text


def test_a_pack_without_fonts_carries_no_font_face_and_the_built_in_styles_three() -> (
    None
):
    assert font_faces(page(pack_files())) == []
    assert len(font_faces(page())) == 3
