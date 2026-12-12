"""The layouts a deck can name. Each is one folder under src/layouts/: ``<name>/<name>.html``
holds the contract header, the markup and the layout's own CSS in one ``<style>`` block. A file
``_<name>.html`` directly in src/layouts/ is a partial that layouts include, not a layout."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from src.deck.contract import layout_model, split_contract
from src.deck.structure import SlideBase
from src.files import FileSystem, Reader

LAYOUTS_DIR = Path(__file__).parents[1] / "layouts"
_STYLE = re.compile(r"\n?<style>\n(?P<css>.*?)</style>\n?", re.DOTALL)


@dataclass(frozen=True)
class Template:
    """A template body and the CSS its file carries in one ``<style>`` block, which the
    build collects into the page head instead of the slide."""

    body: str
    css: str


@dataclass(frozen=True)
class Layout(Template):
    """One layout: its template and the model a slide of it is checked against."""

    model: type[SlideBase]


def split_style(text: str) -> Template:
    """The template without its ``<style>`` block, and the CSS that block held."""
    match = _STYLE.search(text)
    if match is None:
        return Template(body=text, css="")
    return Template(body=text[: match.start()] + text[match.end() :], css=match["css"])


def load_layouts(reader: Reader, folder: Path = LAYOUTS_DIR) -> dict[str, Layout]:
    """Every layout in ``folder``, by name: each folder holding its own ``<name>.html``,
    contract first. A folder without that file is not a layout and is passed over. From the
    real file system a folder is read once per process: its layouts do not change while a
    command runs, and reading them is most of what a build costs."""
    if type(reader) is FileSystem:
        return dict(_layouts_on_disk(folder))
    return _read_layouts(reader, folder)


@cache
def _layouts_on_disk(folder: Path) -> dict[str, Layout]:
    return _read_layouts(FileSystem(), folder)


def _read_layouts(reader: Reader, folder: Path) -> dict[str, Layout]:
    layouts: dict[str, Layout] = {}
    for name in reader.list_folders(folder):
        path = folder / name / f"{name}.html"
        if not reader.exists(path):
            continue
        declared, rest = split_contract(name, reader.read_text(path))
        template = split_style(rest)
        model = layout_model(name, declared.fields, declared.budget)
        layouts[name] = Layout(body=template.body, css=template.css, model=model)
    return layouts


def load_partials(reader: Reader, folder: Path = LAYOUTS_DIR) -> dict[str, Template]:
    """The partials in ``folder`` (``_<name>.html``): shared markup layouts include."""
    return {
        name: split_style(reader.read_text(folder / f"{name}.html"))
        for name in reader.list_names(folder, ".html")
        if name.startswith("_")
    }


def models(layouts: Mapping[str, Layout]) -> dict[str, type[SlideBase]]:
    """The model of each layout, by name."""
    return {name: layout.model for name, layout in layouts.items()}
