"""Brand packs (src/styles/packs.py, ADR-001, ADR-009): a folder outside the repository, named by
the build option or the setting, whose families pass the built-in check and take the built-in
ones' place in the page beside the plain family, or which dresses a built-in family with its
marks and signature line; a failing pack stops the build naming the pack."""

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from src.cli import main
from src.config import Settings
from src.files import FileSystem
from src.styles.contract import StyleError
from src.styles.packs import load_marks

COVER = """\
meta:
  title: Pack pitch
slides:
  - pattern: cover
    title: Our look
"""
# The openers whose visual area is the pack's primary mark, and nothing without one.
OPENERS = """\
meta:
  title: Pack openers
slides:
  - pattern: hook
    variant: full-bleed
    headline: One line
  - pattern: profile
    name: Alex Doe
    role: Engineer
"""
MARK = '<span class="mark mark-primary" aria-hidden="true"></span>'
# The cover's mark zooms in as the cover enters.
COVER_MARK = (
    '<span class="mark mark-primary" data-entrance="zoom" aria-hidden="true"></span>'
)


# An invented brand pack, written at test time into a folder outside the source tree (ADR-009: nothing of a real organisation is stored here).
# Switches break it one way at a time.
FONT = "ui-sans-serif, system-ui, sans-serif"
MONO = "ui-monospace, Menlo, Consolas, monospace"
LIGHT = {
    "--bg": "#FFFFFF",
    "--surface": "#F4F6F2",
    "--text": "#13201A",
    "--muted": "#3F5248",
    "--accent": "#337D5A",
    "--accent-text": "#2A5F46",
    "--track": "#D9DED9",
    "--font-display": FONT,
    "--font-body": FONT,
    "--font-mono": MONO,
}
DARK = {
    **LIGHT,
    "--bg": "#10201A",
    "--surface": "#0A1712",
    "--text": "#F1F5F2",
    "--muted": "#C3D0C8",
    "--accent": "#5FC49A",
    "--accent-text": "#8FDAB8",
    "--track": "#24372E",
}
# A mid-blue that passes as a rule but not as small text on white.
WEAK_ACCENT_TEXT = "#4A90D9"
SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle r="4"/></svg>'
)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
# Two more invented marks, each a different file: a dark logo and a square emblem.
SVG_DARK = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle r="2"/></svg>'
)
EMBLEM = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect/></svg>'

# Invented font files: only the WOFF2 signature makes a file a font to the check.
WOFF2 = b"wOF2" + b"\x00" * 12
FONT_FILES = {
    "display.woff2": WOFF2,
    "display.woff": b"wOFF" + b"\x00" * 12,
    "display.ttf": WOFF2,
    "huge.woff2": b"wOF2" + b"\x00" * (128 * 1024),
}
BRAND_FONT = '"Fernhollow Sans", ui-sans-serif, system-ui, sans-serif'


def write_pack(root: Path, **switches: Any) -> Path:
    """The Fernhollow Studio pack in ``root/fernhollow``; returns the folder. Switches:
    ``weak_accent``, ``no_dark``, ``unknown_key`` (bool), ``mark`` (the primary mark's file),
    ``template`` (the template file the manifest names), ``family`` (the family id),
    ``fonts`` (the family's fonts mapping), ``display`` (both styles' display stack) and
    ``dark_display`` (the dark style's display stack)."""
    weak_accent = switches.get("weak_accent", False)
    no_dark = switches.get("no_dark", False)
    mark = switches.get("mark", "mark.svg")
    template = switches.get("template", "template.pptx")
    family = switches.get("family", "fernhollow")
    display = switches.get("display", FONT)
    folder = root / "fernhollow"
    folder.mkdir(parents=True)
    light = {**LIGHT, "--accent-text": WEAK_ACCENT_TEXT} if weak_accent else LIGHT
    light = {**light, "--font-display": display}
    dark = {**DARK, "--font-display": switches.get("dark_display", display)}
    variants = {"light": f"{family}-light", "dark": f"{family}-dark"}
    if no_dark:
        del variants["dark"]
    fonts = {"fonts": switches["fonts"]} if "fonts" in switches else {}
    manifest: dict = {
        "name": "fernhollow-studio",
        "families": {family: {"label": "Fernhollow Studio", **variants, **fonts}},
        "styles": {f"{family}-light": light}
        | ({} if no_dark else {f"{family}-dark": dark}),
        "marks": {"primary": mark},
    }
    for name, data in FONT_FILES.items():
        (folder / name).write_bytes(data)
    manifest["pptx_template"] = template
    (folder / "template.pptx").write_bytes(b"PK\x03\x04 placeholder")
    if switches.get("unknown_key", False):
        manifest["colours"] = {}
    (folder / "mark.svg").write_bytes(SVG)
    (folder / "mark.png").write_bytes(PNG)
    (folder / "mark.gif").write_bytes(b"GIF89a")
    (folder / "pack.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return folder


class RecordingFiles(FileSystem):
    """The real filesystem, every write recorded."""

    def __init__(self) -> None:
        self.writes: list[Path] = []

    def write_text(self, path: Path, text: str) -> None:
        self.writes.append(path)
        super().write_text(path, text)


def build(
    tmp_path: Path,
    *options: str,
    config: Settings | None = None,
    deck_text: str = COVER,
) -> tuple[int, RecordingFiles, Path]:
    deck = tmp_path / "talk" / "deck.yaml"
    deck.parent.mkdir(exist_ok=True)
    deck.write_text(deck_text, encoding="utf-8")
    out = tmp_path / "out.html"
    files = RecordingFiles()
    code = main(
        ["build", str(deck), "-o", str(out), *options], files, config or Settings()
    )
    return code, files, out


def styles_in(page: str) -> list[str]:
    return sorted(set(re.findall(r':root\[data-style="([a-z0-9-]+)"\] \{', page)))


def switch_families(page: str) -> list[dict[str, str]]:
    data = re.search(r'id="deck-styles">(.*?)</script>', page)
    assert data is not None
    return json.loads(data.group(1))["families"]


NEUTRAL = {
    "name": "neutral",
    "label": "Neutral",
    "light": "neutral-light",
    "dark": "neutral-dark",
}


def test_a_deck_builds_in_the_packs_light_and_dark_style_from_outside_the_tree(
    tmp_path: Path,
) -> None:
    pack = write_pack(tmp_path / "packs")

    code, files, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    assert files.writes == [out]
    page = out.read_text(encoding="utf-8")
    assert styles_in(page) == [
        "fernhollow-dark",
        "fernhollow-light",
        "neutral-dark",
        "neutral-light",
    ]
    assert '<html lang="en" data-style="fernhollow-light">' in page
    assert '--mark-primary: url("data:image/svg+xml;base64,' in page
    assert COVER_MARK in page
    # The plain family travels after the pack's, so S reaches it; its styles hide the mark.
    assert switch_families(page) == [
        {
            "name": "fernhollow",
            "label": "Fernhollow Studio",
            "light": "fernhollow-light",
            "dark": "fernhollow-dark",
        },
        NEUTRAL,
    ]
    assert (
        ':root[data-style="neutral-light"] :is(.mark-primary) { display: none; }'
        in (page)
    )


def test_packs_only_leaves_the_plain_family_out(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "packs")

    code, _, out = build(tmp_path, "--brand-pack", str(pack), "--packs-only")

    assert code == 0
    page = out.read_text(encoding="utf-8")
    assert styles_in(page) == ["fernhollow-dark", "fernhollow-light"]
    assert [f["name"] for f in switch_families(page)] == ["fernhollow"]


def test_a_pack_that_sets_no_backdrop_token_draws_no_backdrop_layer(
    tmp_path: Path,
) -> None:
    """The backdrop tokens are optional (#78): a pack that sets none keeps its flat slide
    background and paints every backdrop layer fully transparent, whatever a layout names."""
    pack = write_pack(tmp_path / "packs")

    code, _, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    page = out.read_text(encoding="utf-8")
    assert 'data-pattern="cover" data-backdrop="glow"' in page
    for style, tokens in (("fernhollow-light", LIGHT), ("fernhollow-dark", DARK)):
        block = re.search(rf':root\[data-style="{style}"\] \{{([^}}]*)\}}', page)
        assert block is not None
        bg = tokens["--bg"]
        assert f"--bg-gradient: linear-gradient(180deg, {bg}, {bg});" in block.group(1)
        for layer in ("--grid-line", "--glow", "--deep", "--vignette", "--grain"):
            colour = re.search(rf"{layer}: ([^;]+);", block.group(1))
            assert colour is not None and colour.group(1).endswith(" / 0)"), layer
            assert f"{layer}-opacity: 0;" in block.group(1)


def test_the_setting_names_a_pack_and_the_option_replaces_it(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "packs")

    code, _, out = build(tmp_path, config=Settings(brand_packs=[pack]))
    assert code == 0
    assert styles_in(out.read_text(encoding="utf-8"))[0] == "fernhollow-dark"

    missing = tmp_path / "nowhere"
    assert build(tmp_path, "--brand-pack", str(missing), config=Settings())[0] == 1


def test_a_relative_pack_path_is_read_from_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_pack(tmp_path / "packs")
    monkeypatch.chdir(tmp_path / "packs")

    assert build(tmp_path, "--brand-pack", "fernhollow")[0] == 0


def test_a_png_mark_is_inlined_as_a_png_data_uri(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "packs", mark="mark.png")

    code, _, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    assert 'url("data:image/png;base64,' in out.read_text(encoding="utf-8")


def test_without_a_pack_the_built_in_styles_show_no_mark(tmp_path: Path) -> None:
    code, _, out = build(tmp_path)

    assert code == 0
    page = out.read_text(encoding="utf-8")
    assert "fernhollow" not in page and "atw-deep-water" in page
    assert '<span class="mark' not in page and "--mark-primary:" not in page


def opener_sections(page: str) -> list[str]:
    return [s.split("</section>")[0] for s in page.split('<section class="slide"')[1:]]


def test_the_full_bleed_hook_and_the_profile_show_the_packs_primary_mark(
    tmp_path: Path,
) -> None:
    pack = write_pack(tmp_path / "packs")

    code, _, out = build(tmp_path, "--brand-pack", str(pack), deck_text=OPENERS)

    assert code == 0
    hook, profile = opener_sections(out.read_text(encoding="utf-8"))
    assert hook.count(MARK) == 1 and profile.count(MARK) == 1
    assert 'class="profile profile-marked"' in profile


def test_without_a_pack_the_openers_draw_nothing_in_place_of_the_mark(
    tmp_path: Path,
) -> None:
    code, _, out = build(tmp_path, deck_text=OPENERS)

    assert code == 0
    hook, profile = opener_sections(out.read_text(encoding="utf-8"))
    assert '<span class="mark' not in hook + profile
    assert 'class="profile"' in profile and "One line" in hook


def _failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], pack: Path
) -> list[str]:
    code, files, _ = build(tmp_path, "--brand-pack", str(pack))
    assert code == 1
    assert files.writes == []
    return capsys.readouterr().err.splitlines()


def test_a_pack_whose_accent_text_is_too_weak_fails_naming_pack_style_and_pair(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = _failure(tmp_path, capsys, write_pack(tmp_path / "p", weak_accent=True))

    assert lines[0].startswith(
        "fernhollow-studio: fernhollow/light: --accent-text on --bg is 3."
    )
    assert lines[0].endswith(", needs 4.5:1")
    assert all(
        line.startswith("fernhollow-studio: fernhollow/light: ") for line in lines
    )


@pytest.mark.parametrize(
    ("switches", "message"),
    [
        ({"no_dark": True}, "fernhollow-studio: fernhollow/dark: missing variant"),
        ({"unknown_key": True}, "fernhollow-studio: pack.yaml: unknown key colours"),
        (
            {"mark": "mark.gif"},
            "fernhollow-studio: marks.primary: unsupported format (.gif)",
        ),
        (
            {"mark": "logo.svg"},
            "fernhollow-studio: marks.primary: logo.svg: not found",
        ),
        (
            {"template": "missing.pptx"},
            "fernhollow-studio: pptx_template: missing.pptx: not found",
        ),
        (
            {"family": "neutral"},
            "fernhollow-studio: family neutral clashes with built-in",
        ),
    ],
    ids=["no dark", "unknown key", "gif mark", "missing mark", "template", "clash"],
)
def test_a_broken_pack_fails_with_one_line_naming_the_pack(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], switches: dict, message: str
) -> None:
    assert _failure(tmp_path, capsys, write_pack(tmp_path / "p", **switches)) == [
        message
    ]


def test_two_packs_with_the_same_family_fail_naming_both(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = write_pack(tmp_path / "a")
    second = write_pack(tmp_path / "b")
    code, _, _ = build(
        tmp_path, "--brand-pack", str(first), "--brand-pack", str(second)
    )

    assert code == 1
    assert capsys.readouterr().err == (
        "fernhollow-studio: family fernhollow clashes with fernhollow-studio\n"
    )


def test_a_missing_folder_or_manifest_fails_naming_the_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "nowhere"
    assert _failure(tmp_path, capsys, missing) == [
        f"{missing}: brand pack folder not found"
    ]
    empty = tmp_path / "empty"
    empty.mkdir()
    assert _failure(tmp_path, capsys, empty) == [f"{empty}: has no pack.yaml"]


class FakeMarks:
    """Mark files in memory."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = {Path("/pack") / name: data for name, data in files.items()}

    def read_bytes(self, path: Path) -> bytes:
        return self.files[path]

    def exists(self, path: Path) -> bool:
        return path in self.files


@pytest.mark.parametrize(
    ("marks", "files", "message"),
    [
        ({"tertiary": "a.svg"}, {}, "marks: unknown slot tertiary"),
        (
            {"primary": "a.svg"},
            {"a.svg": b"<html>"},
            "marks.primary: is not a SVG file",
        ),
        ({"secondary": "a.png"}, {"a.png": b"GIF89a"}, "marks.secondary: is not a PNG"),
        ({"primary": ""}, {}, "marks.primary: must name a file in the pack"),
        (["a.svg"], {}, "marks must be a mapping of slot to file"),
        (
            {"emblem": {"light": "a.svg"}},
            {"a.svg": SVG},
            "marks.emblem: must name one file, or exactly a light and a dark file",
        ),
        (
            {"primary": {"light": "a.svg", "dark": "b.svg"}},
            {"a.svg": SVG},
            "marks.primary.dark: b.svg: not found",
        ),
        (
            {"primary": "../home/me/sign.png"},
            {},
            "marks.primary: ../home/me/sign.png: is outside the pack folder",
        ),
        (
            {"primary": "/etc/sign.svg"},
            {},
            "marks.primary: /etc/sign.svg: is outside the pack folder",
        ),
    ],
    ids=[
        "unknown slot",
        "not svg",
        "not png",
        "empty name",
        "not a mapping",
        "light only",
        "missing dark file",
        "parent path",
        "absolute path",
    ],
)
def test_a_bad_mark_fails_naming_the_slot(marks, files, message: str) -> None:
    with pytest.raises(StyleError) as caught:
        load_marks(FakeMarks(files), Path("/pack"), marks)

    assert str(caught.value).startswith(message)


def test_both_slots_are_inlined_and_an_absent_mapping_gives_none() -> None:
    files = FakeMarks({"a.svg": SVG, "b.png": PNG})

    uris = load_marks(files, Path("/pack"), {"primary": "a.svg", "secondary": "b.png"})

    assert uris["primary"]["light"].startswith("data:image/svg+xml;base64,")
    assert uris["secondary"]["dark"].startswith("data:image/png;base64,")
    # One file serves both modes.
    assert uris["primary"]["light"] == uris["primary"]["dark"]
    assert load_marks(files, Path("/pack"), None) == {}


def test_a_slot_may_name_a_light_and_a_dark_file() -> None:
    files = FakeMarks({"a.svg": SVG, "b.svg": SVG_DARK, "e.png": PNG})

    uris = load_marks(
        files,
        Path("/pack"),
        {"primary": {"light": "a.svg", "dark": "b.svg"}, "emblem": "e.png"},
    )

    assert uris["primary"]["light"] != uris["primary"]["dark"]
    assert uris["emblem"]["light"].startswith("data:image/png;base64,")


def test_a_template_outside_the_pack_folder_fails_naming_the_pack(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "secret.pptx").write_bytes(b"PK")
    pack = write_pack(tmp_path, template="../secret.pptx")

    assert _failure(tmp_path, capsys, pack) == [
        "fernhollow-studio: pptx_template: ../secret.pptx: is outside the pack folder"
    ]


# Dressing a built-in family (#91): an invented pack, Brightwater Notes, gives the neutral family
# its own marks and signature line and keeps neutral's label and colours.
LINE = "Brightwater Notes · invented for tests"


def write_dressing(root: Path, **manifest: Any) -> Path:
    """The Brightwater Notes pack in ``root/brightwater``: it dresses ``neutral`` with a light
    and a dark logo, an emblem and a signature line. A keyword replaces a manifest key; ``None``
    leaves it out."""
    folder = root / "brightwater"
    folder.mkdir(parents=True)
    for name, data in (
        ("logo-light.svg", SVG),
        ("logo-dark.svg", SVG_DARK),
        ("emblem.svg", EMBLEM),
    ):
        (folder / name).write_bytes(data)
    data = {
        "name": "brightwater-notes",
        "dresses": "neutral",
        "marks": {
            "primary": {"light": "logo-light.svg", "dark": "logo-dark.svg"},
            "emblem": "emblem.svg",
        },
        "footer": LINE,
        **manifest,
    }
    text = yaml.safe_dump({k: v for k, v in data.items() if v is not None})
    (folder / "pack.yaml").write_text(text, encoding="utf-8")
    return folder


def block_of(page: str, style: str) -> str:
    block = re.search(rf':root\[data-style="{style}"\] \{{([^}}]*)\}}', page)
    assert block is not None
    return block.group(1)


def test_a_pack_that_dresses_a_built_in_family_keeps_its_colours_and_shows_once(
    tmp_path: Path,
) -> None:
    pack = write_dressing(tmp_path / "packs", marks={"primary": "logo-light.svg"})
    plain = build(tmp_path)[2].read_text(encoding="utf-8")

    code, _, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    page = out.read_text(encoding="utf-8")
    assert switch_families(page) == [NEUTRAL]
    assert '<html lang="en" data-style="neutral-light">' in page
    for style in ("neutral-light", "neutral-dark"):
        tokens = block_of(page, style).split(" --mark-")[0]
        assert tokens.strip() == block_of(plain, style).strip()
        assert '--mark-primary: url("data:image/svg+xml;base64,' in block_of(
            page, style
        )


def test_a_dressed_plain_family_takes_its_packs_place_and_is_not_repeated(
    tmp_path: Path,
) -> None:
    fernhollow = write_pack(tmp_path / "a")
    dressing = write_dressing(tmp_path / "b")

    code, _, out = build(
        tmp_path, "--brand-pack", str(dressing), "--brand-pack", str(fernhollow)
    )

    assert code == 0
    page = out.read_text(encoding="utf-8")
    assert [f["name"] for f in switch_families(page)] == ["neutral", "fernhollow"]


def test_a_mark_with_a_light_and_a_dark_file_changes_with_the_mode(
    tmp_path: Path,
) -> None:
    pack = write_dressing(tmp_path / "packs")

    code, _, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    page = out.read_text(encoding="utf-8")
    light = re.search(
        r'--mark-primary: url\("([^"]+)"\)', block_of(page, "neutral-light")
    )
    dark = re.search(
        r'--mark-primary: url\("([^"]+)"\)', block_of(page, "neutral-dark")
    )
    assert light is not None and dark is not None
    assert light.group(1) != dark.group(1)
    emblem = re.findall(r'--mark-emblem: url\("([^"]+)"\)', page)
    assert len(emblem) == 2 and emblem[0] == emblem[1]


EXAMPLES = Path(__file__).parents[2] / "src" / "layouts"


def built_example(tmp_path: Path, name: str, pack: Path, **fields: Any) -> str:
    """The one slide of layout ``name``'s example, built with ``pack``, ``fields`` set on it."""
    deck = yaml.safe_load((EXAMPLES / name / "example.yaml").read_text("utf-8"))
    deck["slides"][0].update(fields)
    code, _, out = build(
        tmp_path, "--brand-pack", str(pack), deck_text=yaml.safe_dump(deck)
    )
    assert code == 0
    (section,) = opener_sections(out.read_text(encoding="utf-8"))
    return section


@pytest.mark.parametrize("name", ["cover", "closing"])
def test_the_cover_and_closing_show_the_emblem_and_mark_false_hides_it(
    tmp_path: Path, name: str
) -> None:
    pack = write_dressing(tmp_path / "packs")

    section = built_example(tmp_path, name, pack)
    hidden = built_example(tmp_path, name, pack, mark=False)

    assert section.count('<span class="mark mark-emblem"') == 1
    # The emblem replaces the small logo: one mark on the slide.
    assert "mark-primary" not in section
    assert '<span class="mark' not in hidden


def test_a_pack_without_an_emblem_keeps_the_covers_logo_and_closes_without_a_mark(
    tmp_path: Path,
) -> None:
    pack = write_pack(tmp_path / "packs")

    cover = built_example(tmp_path, "cover", pack)
    closing = built_example(tmp_path, "closing", pack)

    assert COVER_MARK in cover and "mark-emblem" not in cover
    assert '<span class="mark' not in closing
    assert '<span class="mark' not in built_example(tmp_path, "cover", pack, mark=False)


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


def signed(tmp_path: Path, *options: str, meta: str = "") -> tuple[str, list[str]]:
    """The page of the SIGNED deck and its slides."""
    code, _, out = build(tmp_path, *options, deck_text=SIGNED.format(meta=meta))
    assert code == 0
    page = out.read_text(encoding="utf-8")
    return page, opener_sections(page)


def test_content_slides_show_the_packs_signature_line_in_its_own_styles(
    tmp_path: Path,
) -> None:
    pack = write_dressing(tmp_path / "packs")

    page, (cover, hook, content, quiet, closing) = signed(
        tmp_path, "--brand-pack", str(pack)
    )

    line = f'<p class="signature" data-family="neutral">{LINE}</p>'
    assert content.count(line) == 1
    for slide in (cover, hook, quiet, closing):
        assert "signature" not in slide
    assert (
        ':root[data-style="neutral-light"] .signature[data-family="neutral"], '
        ':root[data-style="neutral-dark"] .signature[data-family="neutral"] '
        "{ display: block; }"
    ) in page


def test_meta_footer_replaces_the_packs_line_and_false_hides_it(
    tmp_path: Path,
) -> None:
    pack = write_dressing(tmp_path / "packs")

    _, slides = signed(
        tmp_path, "--brand-pack", str(pack), meta="  footer: Our own line\n"
    )
    assert slides[2].count('<p class="signature">Our own line</p>') == 1
    assert LINE not in "".join(slides)

    _, slides = signed(tmp_path, "--brand-pack", str(pack), meta="  footer: false\n")
    assert "signature" not in "".join(slides)


def test_meta_footer_shows_without_a_pack_and_without_one_no_slide_is_signed(
    tmp_path: Path,
) -> None:
    _, slides = signed(tmp_path, meta="  footer: Our own line\n")
    assert slides[2].count('<p class="signature">Our own line</p>') == 1
    assert "signature" not in slides[3]

    _, slides = signed(tmp_path)
    assert "signature" not in "".join(slides)


def test_the_start_style_setting_may_name_a_packs_style(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "packs")
    config = Settings(brand_packs=[pack], start_style="neutral-dark")

    code, _, out = build(tmp_path, config=config)

    assert code == 0
    assert '<html lang="en" data-style="neutral-dark">' in out.read_text("utf-8")


@pytest.mark.parametrize(
    ("manifest", "message"),
    [
        (
            {"dresses": "sepia"},
            (
                "brightwater-notes: dresses sepia, which is not a built-in family; "
                "built-in families: atw, neutral"
            ),
        ),
        (
            {"dresses": None, "marks": None},
            "brightwater-notes: pack.yaml: families or dresses is required",
        ),
        (
            {"families": {"neutral": {"label": "N", "light": "a", "dark": "b"}}},
            "brightwater-notes: pack.yaml: styles is required",
        ),
        (
            {"footer": "One\nTwo"},
            "brightwater-notes: footer: must be one line of text",
        ),
        (
            {"dresses": ["neutral"]},
            "brightwater-notes: dresses: must name one built-in family",
        ),
    ],
    ids=["not built-in", "neither", "no styles", "two lines", "not a name"],
)
def test_a_broken_dressing_pack_fails_with_one_line_naming_the_pack(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    manifest: dict[str, Any],
    message: str,
) -> None:
    pack = write_dressing(tmp_path / "p", **manifest)

    assert _failure(tmp_path, capsys, pack) == [message]


def test_a_pack_may_not_define_the_family_it_dresses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = write_dressing(
        tmp_path / "p",
        families={"neutral": {"label": "N", "light": "n-light", "dark": "n-dark"}},
        styles={"n-light": LIGHT, "n-dark": DARK},
    )

    assert _failure(tmp_path, capsys, pack) == [
        (
            "brightwater-notes: family neutral: is the family the pack dresses; "
            "dress it or define it"
        )
    ]


def test_two_packs_dressing_one_family_fail_naming_both(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = write_dressing(tmp_path / "a")
    second = write_dressing(tmp_path / "b", name="harbour-lane")

    code, files, _ = build(
        tmp_path, "--brand-pack", str(first), "--brand-pack", str(second)
    )

    assert code == 1
    assert files.writes == []
    assert capsys.readouterr().err == (
        "harbour-lane: dresses neutral, which brightwater-notes dresses too\n"
    )


# Fonts (src/styles/faces.py): a pack's family names a WOFF2 file per font token, inlined into
# the page as an @font-face rule (ADR-003); every problem is one line naming the pack.


def font_faces(page: str) -> list[str]:
    return re.findall(r"@font-face \{[^}]*\}", page)


def _display(file: str = "display.woff2", weight: Any = 700) -> dict:
    return {"--font-display": {"file": file, "weight": weight}}


def test_a_pack_font_file_is_inlined_as_one_font_face_and_nothing_is_linked(
    tmp_path: Path,
) -> None:
    pack = write_pack(tmp_path / "p", fonts=_display(), display=BRAND_FONT)

    code, _, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    page = out.read_text(encoding="utf-8")
    assert font_faces(page) == [
        '@font-face { font-family: "Fernhollow Sans"; src: url("data:font/woff2;base64,'
        + base64.b64encode(WOFF2).decode("ascii")
        + '") format("woff2"); font-weight: 700; font-style: normal; }'
    ]
    assert "http://" not in page and "https://" not in page


def test_a_weight_range_is_written_as_the_faces_weight_range(tmp_path: Path) -> None:
    pack = write_pack(
        tmp_path / "p", fonts=_display(weight="400 600"), display=BRAND_FONT
    )

    code, _, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    [face] = font_faces(out.read_text(encoding="utf-8"))
    assert "font-weight: 400 600;" in face


def test_a_pack_without_fonts_carries_no_font_face_and_the_built_in_styles_three(
    tmp_path: Path,
) -> None:
    code, _, out = build(tmp_path, "--brand-pack", str(write_pack(tmp_path / "p")))
    assert code == 0 and font_faces(out.read_text(encoding="utf-8")) == []

    code, _, out = build(tmp_path)
    assert code == 0 and len(font_faces(out.read_text(encoding="utf-8"))) == 3


@pytest.mark.parametrize(
    ("switches", "message"),
    [
        (
            {"fonts": _display("missing.woff2")},
            "fernhollow-studio: fonts.--font-display: missing.woff2: not found",
        ),
        (
            {"fonts": _display("display.woff")},
            "fernhollow-studio: fonts.--font-display: display.woff: is not a WOFF2 file",
        ),
        (
            {"fonts": _display("display.ttf")},
            "fernhollow-studio: fonts.--font-display: display.ttf: is not a WOFF2 file",
        ),
        (
            {"fonts": _display("huge.woff2")},
            (
                "fernhollow-studio: fonts.--font-display: huge.woff2: is 129 KB, over the"
                " 128 KB limit"
            ),
        ),
        (
            {"fonts": _display("../secret.woff2")},
            (
                "fernhollow-studio: fonts.--font-display: ../secret.woff2: is outside the"
                " pack folder"
            ),
        ),
        (
            {
                "fonts": _display(),
                "display": BRAND_FONT,
                "dark_display": "Other, sans-serif",
            },
            (
                "fernhollow-studio: fonts.--font-display: the light and dark styles start"
                " the stack with different names"
            ),
        ),
        (
            {"fonts": {"--font-display": {"file": "display.woff2", "style": "italic"}}},
            (
                "fernhollow-studio: fonts.--font-display: must be a mapping of exactly file"
                " and weight"
            ),
        ),
        (
            {"fonts": {"--font-serif": {"file": "display.woff2", "weight": 400}}},
            (
                "fernhollow-studio: fonts: unknown token --font-serif; tokens:"
                " --font-display, --font-body, --font-mono"
            ),
        ),
        (
            {"fonts": _display(weight="bold")},
            (
                "fernhollow-studio: fonts.--font-display: weight must be one from 1 to 1000"
                " or \"<low> <high>\", got 'bold'"
            ),
        ),
        (
            {"fonts": _display(weight="600 400")},
            (
                "fernhollow-studio: fonts.--font-display: weight must be one from 1 to 1000"
                " or \"<low> <high>\", got '600 400'"
            ),
        ),
    ],
    ids=[
        "missing",
        "woff",
        "suffix",
        "too big",
        "outside",
        "names differ",
        "face key",
        "token",
        "weight word",
        "weight order",
    ],
)
def test_a_bad_pack_font_fails_with_one_line_naming_the_pack(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], switches: dict, message: str
) -> None:
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "secret.woff2").write_bytes(WOFF2)

    assert _failure(tmp_path, capsys, write_pack(tmp_path / "p", **switches)) == [
        message
    ]


def test_two_font_problems_are_two_lines_each_naming_the_pack(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fonts = {
        "--font-display": {"file": "missing.woff2", "weight": 700},
        "--font-mono": {"file": "display.woff", "weight": 400},
    }

    assert _failure(tmp_path, capsys, write_pack(tmp_path / "p", fonts=fonts)) == [
        "fernhollow-studio: fonts.--font-display: missing.woff2: not found",
        "fernhollow-studio: fonts.--font-mono: display.woff: is not a WOFF2 file",
    ]
