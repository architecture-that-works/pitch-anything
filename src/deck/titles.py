"""The title rules and the word count, written once (ADR-006): a slide title states its point
in at most ``MAX_TITLE_WORDS`` words and at most one colon. Pure: text in, problems out."""

from typing import Literal

MAX_TITLE_WORDS = 15
MAX_TITLE_COLONS = 1

TitleProblem = Literal["too-long", "colons"]


def word_count(text: str) -> int:
    """The words in ``text``: runs of characters between whitespace."""
    return len(text.split())


def title_problems(title: str) -> list[TitleProblem]:
    """What is wrong with a title (or a subtitle) as written; empty when nothing is."""
    problems: list[TitleProblem] = []
    if word_count(title) > MAX_TITLE_WORDS:
        problems.append("too-long")
    if title.count(":") > MAX_TITLE_COLONS:
        problems.append("colons")
    return problems


def same_title(title: str) -> str:
    """A title's form for spotting a repeat: case, spacing and closing punctuation ignored."""
    return " ".join(title.split()).casefold().rstrip(".!?:;")
