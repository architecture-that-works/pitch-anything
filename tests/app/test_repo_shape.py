"""The shape of the repository's application code, kept by test: everything directly under src/
is on the Module Map (CONTEXT.md), and every layout folder holds what a layout needs and nothing
else. Light guardrails: they name no module, layout or style."""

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


def test_every_layout_folder_holds_its_template_and_example_and_nothing_else() -> None:
    for folder in (p for p in LAYOUTS_DIR.iterdir() if p.name != CACHE):
        if folder.is_file():
            # A file beside the layout folders is a partial that layouts include.
            assert folder.name.startswith("_") and folder.suffix == ".html", folder
            continue
        name = folder.name
        held = {p.name for p in folder.iterdir()} - {CACHE}
        needed = {f"{name}.html", "example.yaml"}
        own = needed | {"tests.yaml", f"test_{name}.py"}
        # Besides its own files a folder holds only what its example names: a poster, a clip.
        (slide,) = read_deck(FileSystem(), folder / "example.yaml")["slides"]
        named = {value for value in slide.values() if isinstance(value, str)}

        assert needed <= held, f"{name}: missing {sorted(needed - held)}"
        assert held <= own | named, f"{name}: unexpected {sorted(held - own - named)}"
