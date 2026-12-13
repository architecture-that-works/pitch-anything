"""The shape of the repository's application code, kept by test: everything directly under src/
is on the Module Map (CONTEXT.md), every layout folder holds what a layout needs and nothing
else, and CONTEXT.md repeats no row of the template's map. Light guardrails: they name no
module, layout or style."""

import re
from pathlib import Path

from src.deck.layouts import LAYOUTS_DIR
from src.deck.loader import read_deck
from src.files import FileSystem

ROOT = Path(__file__).parents[2]
CACHE = "__pycache__"


def test_everything_directly_under_src_has_a_module_map_row() -> None:
    context = (ROOT / "CONTEXT.md").read_text(encoding="utf-8")
    start = context.index("## Module Map")
    module_map = context[start : context.index("\n## ", start + 1)]
    found = [p for p in (ROOT / "src").iterdir() if p.name != CACHE]
    paths = [f"`src/{p.name}/`" if p.is_dir() else f"`src/{p.name}`" for p in found]

    assert [path for path in paths if path not in module_map] == []


def test_every_layout_folder_holds_its_template_example_and_recorded_slide_only() -> (
    None
):
    for folder in (p for p in LAYOUTS_DIR.iterdir() if p.name != CACHE):
        if folder.is_file():
            # A file beside the layout folders is a partial that layouts include.
            assert folder.name.startswith("_") and folder.suffix == ".html", folder
            continue
        name = folder.name
        held = {p.name for p in folder.iterdir()} - {CACHE}
        needed = {f"{name}.html", "example.yaml", "expected.html"}
        own = needed | {"tests.yaml", f"test_{name}.py"}
        # Besides its own files a folder holds only what its example names: a poster, a clip.
        (slide,) = read_deck(FileSystem(), folder / "example.yaml")["slides"]
        named = {value for value in slide.values() if isinstance(value, str)}

        assert needed <= held, f"{name}: missing {sorted(needed - held)}"
        assert held <= own | named, f"{name}: unexpected {sorted(held - own - named)}"


def _row_keys(text: str) -> set[tuple[str, str]]:
    """Each table row of a context document as (heading, first cell), header rows left out."""
    lines = text.splitlines()
    rule = re.compile(r"^\|[\s:|-]+$")
    keys: set[tuple[str, str]] = set()
    heading = ""
    for line, following in zip(lines, [*lines[1:], ""], strict=True):
        if line.startswith("## "):
            heading = line[3:].strip()
        elif (
            line.startswith("|") and not rule.match(line) and not rule.match(following)
        ):
            keys.add((heading, line.split("|")[1].strip()))
    return keys


def test_the_project_map_repeats_no_row_of_the_template_map() -> None:
    """The template-update command (.github/orchestrator/update.ps1) reads a CONTEXT.md row
    with the heading and first cell of a TEMPLATE.md row as a template row to remove. A
    glossary term of the project therefore takes a name the template's glossary lacks."""
    own = _row_keys((ROOT / "CONTEXT.md").read_text(encoding="utf-8"))
    template = _row_keys((ROOT / "TEMPLATE.md").read_text(encoding="utf-8"))

    assert sorted(own & template) == []
