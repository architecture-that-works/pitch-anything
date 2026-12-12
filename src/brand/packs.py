"""Brand packs (ADR-001, ADR-009): a folder outside the repository, named by path and never
copied, holding an organisation's families in the styles.yaml shape, its marks and optionally a
PowerPoint template. A pack's families pass the one check built-in families pass; every finding
is one line starting with the pack's name. Every read goes through the reader."""

from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

from src.brand.contract import BUILT_IN, Reader, StyleError, StyleRegistry
from src.brand.marks import in_pack, load_marks
from src.brand.registry import parse_registry, read_yaml

MANIFEST = "pack.yaml"
_REQUIRED = ("name", "families", "styles")
_KEYS = (*_REQUIRED, "marks", "pptx_template")


class PackReader(Reader, Protocol):
    def read_bytes(self, path: Path) -> bytes: ...

    def exists(self, path: Path) -> bool: ...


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
