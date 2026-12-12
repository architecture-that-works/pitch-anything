"""Brand packs (ADR-001, ADR-009): a folder outside the repository, named by path and never
copied, holding an organisation's families in the styles.yaml shape, its marks and optionally a
PowerPoint template. A pack's families pass the one check built-in families pass; every finding
is one line starting with the pack's name. Each mark is a named slot's file, inlined as a
``data:`` URI so the built page stays one offline file (ADR-003); SVG and PNG only. Every read
goes through the reader."""

import base64
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

from src.styles.contract import (
    BUILT_IN,
    MARK_SLOTS,
    StyleError,
    StyleRegistry,
    TextReader,
)
from src.styles.registry import parse_registry, read_yaml

MANIFEST = "pack.yaml"
_REQUIRED = ("name", "families", "styles")
_KEYS = (*_REQUIRED, "marks", "pptx_template")
_PNG = b"\x89PNG\r\n\x1a\n"


class BytesReader(Protocol):
    def read_bytes(self, path: Path) -> bytes: ...

    def exists(self, path: Path) -> bool: ...


class PackReader(TextReader, BytesReader, Protocol):
    """Text for the manifest, bytes for the marks."""


def load_packs(
    reader: PackReader, folders: list[Path], builtin: StyleRegistry
) -> StyleRegistry:
    """The families of the packs in ``folders`` only, in order, each tagged with its pack;
    the page starts in the first one's light style. A family or style already named by the
    built-in registry or an earlier pack fails, naming both sources."""
    family_source = {f.name: f.source for f in builtin.families}
    style_source = {s: BUILT_IN for s in builtin.styles}
    families, styles = [], {}
    for folder in folders:
        pack = load_pack(reader, folder)
        for family in pack.families:
            if family.name in family_source:
                other = family_source[family.name]
                raise StyleError(
                    f"{family.source}: family {family.name} clashes with {other}"
                )
            family_source[family.name] = family.source
            for name in (family.light, family.dark):
                if name in style_source:
                    other = style_source[name]
                    raise StyleError(
                        f"{family.source}: style {name} clashes with {other}"
                    )
                style_source[name] = family.source
        families.extend(pack.families)
        styles.update(pack.styles)
    return StyleRegistry(tuple(families), styles, families[0].light)


def load_pack(reader: PackReader, folder: Path) -> StyleRegistry:
    """One pack's checked registry, or StyleError whose every line names the pack."""
    if not reader.exists(folder):
        raise StyleError(f"{folder}: brand pack folder not found")
    manifest = folder / MANIFEST
    if not reader.exists(manifest):
        raise StyleError(f"{folder}: has no {MANIFEST}")
    try:
        data = read_yaml(reader, manifest)
    except StyleError as err:
        raise StyleError(f"{folder}: {err}") from err
    name = data.get("name") if isinstance(data, dict) else None
    if not isinstance(name, str) or not name.strip() or "\n" in name:
        raise StyleError(f"{folder}: {MANIFEST}: name is required, one line of text")
    try:
        registry = _parse(reader, folder, data)
    except StyleError as err:
        lines = str(err).splitlines()
        raise StyleError("\n".join(f"{name}: {line}" for line in lines)) from err
    return replace(
        registry,
        families=tuple(replace(f, source=name) for f in registry.families),
    )


def _parse(reader: PackReader, folder: Path, data: dict[Any, Any]) -> StyleRegistry:
    unknown = sorted(str(k) for k in data if k not in _KEYS)
    if unknown:
        raise StyleError(f"{MANIFEST}: unknown key {unknown[0]}")
    for key in _REQUIRED:
        if data.get(key) in (None, ""):
            raise StyleError(f"{MANIFEST}: {key} is required")
    registry = parse_registry(data["families"], data["styles"], by_variant=True)
    marks = load_marks(reader, folder, data.get("marks"))
    template = data.get("pptx_template")
    if template is not None:
        # Only checked to exist; the PowerPoint export that builds on it is a later issue.
        if not isinstance(template, str) or not template:
            raise StyleError("pptx_template: must name a file in the pack")
        if not reader.exists(in_pack(folder, template, "pptx_template")):
            raise StyleError(f"pptx_template: {template}: not found")
    return replace(
        registry, families=tuple(replace(f, marks=marks) for f in registry.families)
    )


def load_marks(reader: BytesReader, folder: Path, marks: Any) -> dict[str, str]:
    """Slot -> data URI for the ``marks`` mapping of a pack in ``folder`` (absent: none)."""
    if marks is None:
        return {}
    if not isinstance(marks, dict):
        raise StyleError("marks must be a mapping of slot to file")
    uris = {}
    for slot, name in marks.items():
        if slot not in MARK_SLOTS:
            raise StyleError(
                f"marks: unknown slot {slot}; slots: {', '.join(MARK_SLOTS)}"
            )
        where = f"marks.{slot}"
        if not isinstance(name, str) or not name:
            raise StyleError(f"{where}: must name a file in the pack")
        path = in_pack(folder, name, where)
        if not reader.exists(path):
            raise StyleError(f"{where}: {name}: not found")
        uris[slot] = _data_uri(reader.read_bytes(path), path.suffix.lower(), where)
    return uris


def in_pack(folder: Path, name: str, where: str) -> Path:
    """``folder / name``, refused when it resolves outside the pack folder (an absolute
    name or ``..``), so a pack can never inline a file from elsewhere on disk."""
    path = folder / name
    if not path.resolve().is_relative_to(folder.resolve()):
        raise StyleError(f"{where}: {name}: is outside the pack folder")
    return path


def _data_uri(data: bytes, suffix: str, where: str) -> str:
    if suffix == ".svg" and b"<svg" in data:
        kind = "image/svg+xml"
    elif suffix == ".png" and data.startswith(_PNG):
        kind = "image/png"
    elif suffix in (".svg", ".png"):
        raise StyleError(f"{where}: is not a {suffix[1:].upper()} file")
    else:
        raise StyleError(f"{where}: unsupported format ({suffix or 'no suffix'})")
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}"
