"""The import report: per slide the pattern it landed on, whether that is the fallback and what
could not be placed; for the file its theme colours and fonts. Printed as plain text."""

from dataclasses import dataclass

from src.ingest.powerpoint import Theme


@dataclass(frozen=True)
class NotPlaced:
    """A shape, or a picture, the deck does not show: its name, kind, the text it carried and
    the picture files written for it."""

    name: str
    kind: str
    text: tuple[str, ...] = ()
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class SlideReport:
    number: int
    title: str
    pattern: str
    fallback: bool
    slides: int
    not_placed: tuple[NotPlaced, ...]


@dataclass(frozen=True)
class ImportReport:
    slides: tuple[SlideReport, ...]
    theme: Theme

    def render(self) -> str:
        lines: list[str] = []
        for s in self.slides:
            line = f'slide {s.number} "{s.title}": {s.pattern}, fallback: '
            line += "yes" if s.fallback else "no"
            if s.slides > 1:
                line += f", continued over {s.slides} slides"
            lines.append(line)
            lines += [f"  not placed: {_item(item)}" for item in s.not_placed]
        colours = ", ".join(f"{k} {v}" for k, v in self.theme.colours.items())
        lines.append(f"theme colours: {colours or 'none'}")
        major, minor = self.theme.major or "none", self.theme.minor or "none"
        lines.append(f"theme fonts: major {major}, minor {minor}")
        return "\n".join(lines)


def _item(item: NotPlaced) -> str:
    text = " / ".join(item.text)
    out = f"{item.name} ({item.kind})" + (f' "{text}"' if text else "")
    return out + (f", written as {', '.join(item.files)}" if item.files else "")
