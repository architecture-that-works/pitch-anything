"""What the deck page carries of the registry: one scoped CSS block per style and the switch
data the page script reads. Both are read from the one registry. Pure."""

import json

from src.styles.colour import rgb_alpha
from src.styles.contract import SCRIM, Gradient, StyleRegistry
from src.styles.tokens import ResolvedTokens, resolve_tokens

# A translucent surface is emitted with its opacity folded in, ready to paint.
_OPACITY_OF = {"--card": "--card-opacity", "--inset": "--inset-opacity"}


def style_css(registry: StyleRegistry) -> str:
    """One ``:root[data-style="<name>"]`` block per style, setting every resolved token and,
    as ``--mark-<slot>``, each mark its family carries (so a mark follows the live switch),
    after one ``:root`` block setting the engine scrim."""
    scrim = rgb_alpha(SCRIM.backing, SCRIM.alpha)
    blocks = [f":root {{ --scrim: {scrim}; --scrim-mark: {SCRIM.mark}; }}"]
    for style in registry.styles.values():
        resolved = resolve_tokens(style)
        marks = registry.family_of(style.name)[0].marks
        body = " ".join(
            [f"{token}: {_css_value(resolved, token)};" for token in resolved.values]
            + [f'--mark-{slot}: url("{uri}");' for slot, uri in marks.items()]
        )
        blocks.append(f':root[data-style="{style.name}"] {{ {body} }}')
    return "\n".join(blocks)


def _css_value(resolved: ResolvedTokens, token: str) -> str:
    value = resolved.values[token]
    if isinstance(value, Gradient):
        return f"linear-gradient({value.angle:g}deg, {', '.join(value.stops)})"
    if not isinstance(value, str):
        return f"{value:g}"
    if token in _OPACITY_OF:
        return rgb_alpha(value, resolved.opacity(_OPACITY_OF[token]))
    return value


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
