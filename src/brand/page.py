"""What the deck page carries of the registry: one scoped CSS block per style and the switch
data the page script reads. Both are read from the one registry. Pure."""

import json

from src.brand.contract import SCRIM, StyleRegistry


def style_css(registry: StyleRegistry) -> str:
    """One ``:root[data-style="<name>"]`` block per style, setting every contract token, after
    one ``:root`` block setting the engine scrim."""
    alpha = f"{SCRIM.alpha:g}"
    r, g, b = (int(SCRIM.backing[i : i + 2], 16) for i in (1, 3, 5))
    blocks = [
        f":root {{ --scrim: rgb({r} {g} {b} / {alpha}); --scrim-mark: {SCRIM.mark}; }}"
    ]
    for style in registry.styles.values():
        body = " ".join(f"{token}: {value};" for token, value in style.tokens.items())
        blocks.append(f':root[data-style="{style.name}"] {{ {body} }}')
    return "\n".join(blocks)


def switch_data(registry: StyleRegistry, start_style: str) -> str:
    """The families and the starting family and mode, as JSON safe inside a script block."""
    family, mode = registry.family_of(start_style)
    data = {
        "families": [
            {"name": f.name, "label": f.label, "light": f.light, "dark": f.dark}
            for f in registry.families
        ],
        "start": {"family": family.name, "mode": mode},
    }
    return json.dumps(data).replace("<", "\\u003c")
