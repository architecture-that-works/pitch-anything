"""Brand packs (src/styles/packs.py, ADR-001, ADR-009): a folder outside the repository, named by
the build option or the setting, whose families pass the built-in check and replace the
built-in ones in the page; a failing pack stops the build naming the pack."""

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


def write_pack(root: Path, **switches: Any) -> Path:
    """The Fernhollow Studio pack in ``root/fernhollow``; returns the folder. Switches:
    ``weak_accent``, ``no_dark``, ``unknown_key`` (bool), ``mark`` (the primary mark's file),
    ``template`` (the template file the manifest names) and ``family`` (the family id)."""
    weak_accent = switches.get("weak_accent", False)
    no_dark = switches.get("no_dark", False)
    mark = switches.get("mark", "mark.svg")
    template = switches.get("template", "template.pptx")
    family = switches.get("family", "fernhollow")
    folder = root / "fernhollow"
    folder.mkdir(parents=True)
    light = {**LIGHT, "--accent-text": WEAK_ACCENT_TEXT} if weak_accent else LIGHT
    variants = {"light": f"{family}-light", "dark": f"{family}-dark"}
    if no_dark:
        del variants["dark"]
    manifest: dict = {
        "name": "fernhollow-studio",
        "families": {family: {"label": "Fernhollow Studio", **variants}},
        "styles": {f"{family}-light": light}
        | ({} if no_dark else {f"{family}-dark": DARK}),
        "marks": {"primary": mark},
    }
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
    return sorted(re.findall(r':root\[data-style="([a-z0-9-]+)"\]', page))


def test_a_deck_builds_in_the_packs_light_and_dark_style_from_outside_the_tree(
    tmp_path: Path,
) -> None:
    pack = write_pack(tmp_path / "packs")

    code, files, out = build(tmp_path, "--brand-pack", str(pack))

    assert code == 0
    assert files.writes == [out]
    page = out.read_text(encoding="utf-8")
    assert styles_in(page) == ["fernhollow-dark", "fernhollow-light"]
    assert '<html lang="en" data-style="fernhollow-light">' in page
    assert '--mark-primary: url("data:image/svg+xml;base64,' in page
    assert COVER_MARK in page
    data = re.search(r'id="deck-styles">(.*?)</script>', page)
    assert data is not None
    assert json.loads(data.group(1))["families"] == [
        {
            "name": "fernhollow",
            "label": "Fernhollow Studio",
            "light": "fernhollow-light",
            "dark": "fernhollow-dark",
        }
    ]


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


def test_the_setting_names_a_pack_and_the_option_replaces_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pack = write_pack(tmp_path / "packs")
    monkeypatch.setenv("BRAND_PACKS", json.dumps([str(pack)]))

    code, _, out = build(tmp_path, config=Settings())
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
    assert "fernhollow" not in page and "atw-night" in page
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

    assert uris["primary"].startswith("data:image/svg+xml;base64,")
    assert uris["secondary"].startswith("data:image/png;base64,")
    assert load_marks(files, Path("/pack"), None) == {}


def test_a_template_outside_the_pack_folder_fails_naming_the_pack(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "secret.pptx").write_bytes(b"PK")
    pack = write_pack(tmp_path, template="../secret.pptx")

    assert _failure(tmp_path, capsys, pack) == [
        "fernhollow-studio: pptx_template: ../secret.pptx: is outside the pack folder"
    ]
