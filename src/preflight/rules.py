"""The preflight rules: what in a .pptx would embarrass its sender, as findings, and what is
only shown (media, hidden slides, fonts, the storyline). ``SEVERITY`` is the one table of which
rule is an error and which a warning; the command reads it for its exit code and the guide
links to it. The title rules, the word count and the purpose budgets are the deck's own
(src/deck/titles.py, ``WORD_BUDGETS`` in src/deck/structure.py). Pure: facts in, lines out."""

from collections import Counter
from dataclasses import dataclass
from typing import Literal

from src.deck.structure import WORD_BUDGETS, Purpose
from src.deck.titles import MAX_TITLE_WORDS, same_title, title_problems, word_count
from src.preflight.reading import Presentation, SlideInfo

Rule = Literal[
    "file-too-large",
    "file-locked",
    "title-missing",
    "title-repeated",
    "title-too-long",
    "title-colons",
    "words-over-budget",
    "master-label-differs",
    "picture-no-alt",
]
Severity = Literal["error", "warning"]

# Errors make the command exit 1; warnings are printed and the command exits 0.
SEVERITY: dict[Rule, Severity] = {
    "file-too-large": "warning",
    "file-locked": "error",
    "title-missing": "error",
    "title-repeated": "warning",
    "title-too-long": "error",
    "title-colons": "warning",
    "words-over-budget": "error",
    "master-label-differs": "error",
    "picture-no-alt": "warning",
}

MB = 1024 * 1024


@dataclass(frozen=True)
class PreflightFinding:
    """One thing to fix: the slide (None for the file), the rule and what is wrong."""

    slide: int | None
    rule: Rule
    message: str

    @property
    def severity(self) -> Severity:
        return SEVERITY[self.rule]

    def line(self) -> str:
        where = "file" if self.slide is None else f"slide {self.slide}"
        return f"{where}: {self.severity} {self.rule}: {self.message}"


def preflight(
    pres: Presentation, size: int, limit_mb: float, lock: str | None, purpose: Purpose
) -> list[PreflightFinding]:
    """Every finding: the file's first, then each slide's in presentation order. ``size`` is
    the file's size in bytes; ``lock`` names the lock file beside it, None when there is none."""
    findings: list[PreflightFinding] = []
    if size > limit_mb * MB:
        message = f"the file is {_mb(size)}, over the limit of {limit_mb:g} MB"
        findings.append(PreflightFinding(None, "file-too-large", message))
    if lock is not None:
        message = f"{lock} is beside it: the file is open in PowerPoint, maybe unsaved"
        findings.append(PreflightFinding(None, "file-locked", message))
    reference = _reference_label(pres.slides)
    seen: dict[str, int] = {}
    for slide in pres.slides:
        findings += _titles(slide, seen)
        findings += _words(slide, purpose)
        if slide.label != reference:
            message = (
                f"its master's footer label is {_quoted(slide.label)}; "
                f"most slides carry {_quoted(reference)}"
            )
            findings.append(
                PreflightFinding(slide.number, "master-label-differs", message)
            )
        findings += [
            PreflightFinding(
                slide.number, "picture-no-alt", f"picture {p.name!r} has no alt text"
            )
            for p in slide.pictures
            if not p.alt
        ]
    return findings


def _titles(slide: SlideInfo, seen: dict[str, int]) -> list[PreflightFinding]:
    """The title rules on the title, and the length and colon rules on the subtitle, which
    also run when the slide has no title."""
    found: list[PreflightFinding] = []
    if slide.title is None:
        message = "the slide has no title"
        found.append(PreflightFinding(slide.number, "title-missing", message))
    else:
        key = same_title(slide.title)
        if key in seen:
            message = f"the title repeats slide {seen[key]}: {slide.title!r}"
            found.append(PreflightFinding(slide.number, "title-repeated", message))
        seen.setdefault(key, slide.number)
    for which, text in (("title", slide.title), ("subtitle", slide.subtitle)):
        for problem in title_problems(text or ""):
            if problem == "too-long":
                message = (
                    f"the {which} has {word_count(text or '')} words, "
                    f"more than {MAX_TITLE_WORDS}: {text!r}"
                )
                found.append(PreflightFinding(slide.number, "title-too-long", message))
            else:
                message = f"the {which} has more than one colon: {text!r}"
                found.append(PreflightFinding(slide.number, "title-colons", message))
    return found


def _words(slide: SlideInfo, purpose: Purpose) -> list[PreflightFinding]:
    """A shown slide over its purpose's word budget; a hidden slide is not counted."""
    budget = WORD_BUDGETS[purpose]
    if slide.hidden or slide.words <= budget:
        return []
    message = f"{slide.words} words, over the {purpose} budget of {budget}"
    return [PreflightFinding(slide.number, "words-over-budget", message)]


def _reference_label(slides: tuple[SlideInfo, ...]) -> str:
    """The footer label most slides carry; a tie goes to the label of slide 1."""
    counts = Counter(slide.label for slide in slides)
    if not counts:
        return ""
    top = max(counts.values())
    first = slides[0].label
    return first if counts[first] == top else counts.most_common(1)[0][0]


def info(pres: Presentation) -> list[str]:
    """The sections that are shown and never findings: the embedded media with their sizes,
    the hidden slides, the fonts that are not theme fonts and the storyline, each title with
    its subtitle indented beneath."""
    theme = {pres.theme.major, pres.theme.minor}
    fonts = [
        f for f in pres.fonts if f not in theme and not f.startswith(("+mj", "+mn"))
    ]
    hidden = [str(s.number) for s in pres.slides if s.hidden]
    lines = ["media:" if pres.media else "media: none"]
    lines += [f"  {name}  {_size(size)}" for name, size in pres.media]
    lines.append(f"hidden: {', '.join(hidden) or 'none'}")
    lines.append(f"fonts: {', '.join(fonts) or 'none'}")
    lines.append("storyline:")
    for slide in pres.slides:
        lines.append(f"  {slide.title or '(no title)'}")
        if slide.subtitle:
            lines.append(f"    {slide.subtitle}")
    return lines


def _mb(size: int) -> str:
    return f"{size / MB:.2f} MB"


def _size(size: int) -> str:
    return _mb(size) if size >= MB else f"{size} bytes"


def _quoted(label: str) -> str:
    return repr(label) if label else "none"
