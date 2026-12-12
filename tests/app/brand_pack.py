"""An invented brand pack, written at test time into a folder outside the source tree (ADR-009:
nothing of a real organisation is stored here). Switches break it one way at a time."""

from pathlib import Path
from typing import Any

import yaml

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
