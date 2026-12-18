"""Brand packs (ADR-001, ADR-009): a folder outside the repository, named by path and never
copied, holding an organisation's families in the styles.yaml shape, or the one built-in family
it dresses (``dresses``), its marks, its signature line (``footer``) and optionally a PowerPoint
template. A pack's families pass the one check built-in families pass; a dressed family keeps
its built-in label and colours. Every finding is one line starting with the pack's name. Each
mark is a named slot's file, or one file per mode, inlined as a ``data:`` URI so the built page
stays one offline file (ADR-003); SVG and PNG only. Every read goes through the reader."""

import base64
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Protocol

from src.styles.contract import (
    BUILT_IN,
    MARK_SLOTS,
    MODES,
    Family,
    Mode,
    Style,
    StyleError,
    StyleRegistry,
    TextReader,
)
from src.styles.registry import load_styles, parse_registry, read_yaml

MANIFEST = "pack.yaml"
_KEYS = ("name", "families", "styles", "dresses", "marks", "footer", "pptx_template")
_PNG = b"\x89PNG\r\n\x1a\n"

Marks = dict[str, dict[Mode, str]]


class BytesReader(Protocol):
    def read_bytes(self, path: Path) -> bytes: ...

    def exists(self, path: Path) -> bool: ...


class PackReader(TextReader, BytesReader, Protocol):
    """Text for the manifest, bytes for the marks."""


@dataclass(frozen=True)
class Pack:
    """One checked pack: its own families (each carrying the pack's name as its source, its
    marks and its signature line) and their styles, and the built-in family it dresses."""

    name: str
    families: tuple[Family, ...]
    styles: Mapping[str, Style]
    dresses: str | None
    marks: Marks
    footer: str | None


def load_registry(
    reader: PackReader, folders: list[Path], packs_only: bool = False
) -> StyleRegistry:
    """The one registry every command loads: the built-in registry, or with brand packs named
    their families in pack order and then the built-in plain family, which ``packs_only``
    leaves out (a deck handed to a client). A relative pack path is read from the working
    directory."""
    builtin = load_styles(reader)
    if not folders:
        return builtin
    return load_packs(reader, [Path.cwd() / f for f in folders], builtin, packs_only)


def load_packs(
    reader: PackReader,
    folders: list[Path],
    builtin: StyleRegistry,
    packs_only: bool = False,
) -> StyleRegistry:
    """The families of the packs in ``folders``, in order, each tagged with its pack, a dressed
    built-in family in its pack's place; then the built-in plain family, unless a pack dresses
    it or ``packs_only``. Every family shows once. The page starts in the first one's light
    style. A family or style already named by the built-in registry or an earlier pack fails,
    naming both sources, as does a family two packs dress."""
    family_source = {f.name: f.source for f in builtin.families}
    style_source = {s: BUILT_IN for s in builtin.styles}
    built_in = {f.name: f for f in builtin.families}
    dressed: dict[str, str] = {}
    families: list[Family] = []
    styles: dict[str, Style] = {}
    for folder in folders:
        pack = load_pack(reader, folder)
        if pack.dresses is not None:
            family = _dress(pack, built_in, dressed)
            families.append(family)
            styles.update({n: builtin.get(n) for n in (family.light, family.dark)})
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
    plain = builtin.plain
    if plain is not None and plain not in dressed and not packs_only:
        family = built_in[plain]
        families.append(family)
        styles.update({n: builtin.get(n) for n in (family.light, family.dark)})
    shown = plain if any(f.name == plain for f in families) else None
    return StyleRegistry(tuple(families), styles, families[0].light, shown)


def _dress(pack: Pack, built_in: dict[str, Family], dressed: dict[str, str]) -> Family:
    """The built-in family ``pack`` dresses, with the pack's marks and signature line."""
    name = str(pack.dresses)
    if name not in built_in:
        known = ", ".join(built_in)
        raise StyleError(
            f"{pack.name}: dresses {name}, which is not a built-in family; "
            f"built-in families: {known}"
        )
    if name in dressed:
        raise StyleError(
            f"{pack.name}: dresses {name}, which {dressed[name]} dresses too"
        )
    dressed[name] = pack.name
    return replace(
        built_in[name], source=pack.name, marks=pack.marks, footer=pack.footer
    )


def load_pack(reader: PackReader, folder: Path) -> Pack:
    """One pack, checked, or StyleError whose every line names the pack."""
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
    if not _one_line(name):
        raise StyleError(f"{folder}: {MANIFEST}: name is required, one line of text")
    try:
        return _parse(reader, folder, data, str(name))
    except StyleError as err:
        lines = str(err).splitlines()
        raise StyleError("\n".join(f"{name}: {line}" for line in lines)) from err


def _parse(reader: PackReader, folder: Path, data: dict[Any, Any], name: str) -> Pack:
    unknown = sorted(str(k) for k in data if k not in _KEYS)
    if unknown:
        raise StyleError(f"{MANIFEST}: unknown key {unknown[0]}")
    dresses = data.get("dresses")
    if dresses is not None and (not isinstance(dresses, str) or not dresses):
        raise StyleError("dresses: must name one built-in family")
    families, styles = _own(data, dresses)
    marks = load_marks(reader, folder, data.get("marks"))
    footer = data.get("footer")
    if footer is not None and not _one_line(footer):
        raise StyleError("footer: must be one line of text")
    template = data.get("pptx_template")
    if template is not None:
        # Only checked to exist: nothing reads the template yet.
        if not isinstance(template, str) or not template:
            raise StyleError("pptx_template: must name a file in the pack")
        if not reader.exists(in_pack(folder, template, "pptx_template")):
            raise StyleError(f"pptx_template: {template}: not found")
    return Pack(
        name,
        tuple(replace(f, source=name, marks=marks, footer=footer) for f in families),
        styles,
        dresses,
        marks,
        footer,
    )


def _own(
    data: dict[Any, Any], dresses: str | None
) -> tuple[tuple[Family, ...], Mapping[str, Style]]:
    """The families and styles a pack defines itself, checked; none when it only dresses."""
    has = {key: data.get(key) not in (None, "") for key in ("families", "styles")}
    if not has["families"] and dresses is None:
        raise StyleError(f"{MANIFEST}: families or dresses is required")
    if has["families"] != has["styles"]:
        missing = "styles" if has["families"] else "families"
        raise StyleError(f"{MANIFEST}: {missing} is required")
    if not has["families"]:
        return (), {}
    registry = parse_registry(data["families"], data["styles"], by_variant=True)
    if any(f.name == dresses for f in registry.families):
        raise StyleError(
            f"family {dresses}: is the family the pack dresses; dress it or define it"
        )
    return registry.families, registry.styles


def _one_line(text: Any) -> bool:
    return isinstance(text, str) and bool(text.strip()) and "\n" not in text


def load_marks(reader: BytesReader, folder: Path, marks: Any) -> Marks:
    """Slot -> mode -> data URI for the ``marks`` mapping of a pack in ``folder`` (absent:
    none). A slot names one file for both modes, or exactly a ``light`` and a ``dark`` file."""
    if marks is None:
        return {}
    if not isinstance(marks, dict):
        raise StyleError("marks must be a mapping of slot to file")
    uris: Marks = {}
    for slot, files in marks.items():
        if slot not in MARK_SLOTS:
            raise StyleError(
                f"marks: unknown slot {slot}; slots: {', '.join(MARK_SLOTS)}"
            )
        where = f"marks.{slot}"
        if not isinstance(files, dict):
            uri = _mark(reader, folder, files, where)
            uris[slot] = {mode: uri for mode in MODES}
            continue
        if set(files) != set(MODES):
            raise StyleError(
                f"{where}: must name one file, or exactly a light and a dark file"
            )
        uris[slot] = {
            mode: _mark(reader, folder, files[mode], f"{where}.{mode}")
            for mode in MODES
        }
    return uris


def _mark(reader: BytesReader, folder: Path, name: Any, where: str) -> str:
    """The mark file ``name`` in the pack, as a data URI."""
    if not isinstance(name, str) or not name:
        raise StyleError(f"{where}: must name a file in the pack")
    path = in_pack(folder, name, where)
    if not reader.exists(path):
        raise StyleError(f"{where}: {name}: not found")
    return _data_uri(reader.read_bytes(path), path.suffix.lower(), where)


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
