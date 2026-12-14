"""The drawings of the layouts built round one message: question, bignum, hook, profile,
decision and execsummary. Each names the field its title placeholder holds: ``question``,
``label``, ``headline``, ``name``, ``ask``, or ``title`` for an executive summary."""

from typing import Any

from src.powerpoint.canvas import Box
from src.powerpoint.drawings.frame import (
    CONTENT,
    GAP,
    KICKER,
    LOW,
    MUTED,
    TEXT,
    TITLE,
    card,
    columns,
    field_text,
    inset,
    label,
    text,
    title,
    value,
    window,
)
from src.powerpoint.drawings.items import stat_value
from src.powerpoint.paint import Field, Painter, Text, field_of

# The words a status shows beside its colour, as the page shows them (execsummary).
SIGNAL = {"positive": "On track", "warning": "At risk", "danger": "Blocked"}


def question(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, key="question", role="display"),
            field_text(slide, "sub", "lede", MUTED),
        ],
        LOW,
        GAP,
    )


def bignum(slide: Any, p: Painter) -> None:
    """The number, large, beside what it means and why it matters."""
    number, words = columns(Box(CONTENT.x, LOW.y, CONTENT.w, LOW.h), 2, GAP * 2)
    decimals = value(slide, "decimals")
    shown = (
        f"{slide.value:.{decimals}f}" if decimals is not None else f"{slide.value:.15g}"
    )
    figure = f"{value(slide, 'prefix') or ''}{shown}{value(slide, 'suffix') or ''}"
    p.stack([text(field_of("value"), figure, "number", KICKER)], number, 0)
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, key="label"),
            field_text(slide, "context", "lede", MUTED),
        ],
        words,
        GAP,
    )


def hook(slide: Any, p: Painter) -> None:
    """The thesis: alone (``full-bleed``), beside its tension number (``split``, the default)
    or above a short terminal session (``artifact``)."""
    variant = value(slide, "variant") or "split"
    words = [
        field_text(slide, "kicker", "kicker", KICKER),
        title(slide, key="headline", role="display"),
        field_text(slide, "sub", "lede", MUTED),
        field_text(slide, "byline", "body", TEXT),
    ]
    metric = value(slide, "metric")
    if variant == "artifact" and value(slide, "artifact") is not None:
        used = p.stack(words, Box(CONTENT.x, CONTENT.y, LOW.w, CONTENT.h // 2), GAP)
        top = CONTENT.y + used + GAP * 2
        term = Box(CONTENT.x, top, CONTENT.w * 2 // 3, CONTENT.bottom - top)
        window(p, slide.artifact, field_of("artifact"), term)
    elif variant == "split" and metric is not None:
        wide = (CONTENT.w - GAP * 2) * 3 // 5
        top = CONTENT.y + CONTENT.h // 6
        side = Box(CONTENT.x, top, wide, CONTENT.bottom - top)
        figure = Box(side.right + GAP * 2, LOW.y, CONTENT.right - side.right - GAP * 2,
                     LOW.h * 3 // 4)  # fmt: skip
        p.stack(words, side, GAP)
        p.shape(field_of("metric").name, figure, "--card", "--accent", "rounded")
        p.stack(
            [_sub("metric", metric, key, role, colour) for key, role, colour in (
                ("value", "number", KICKER),
                ("label", "lede", TEXT),
                ("compare", "body", MUTED),
            )],
            inset(figure, GAP),
            GAP // 2,
        )  # fmt: skip
    else:
        p.stack(words, LOW, GAP)


def _sub(key: str, item: Any, sub: str, role: str, colour: str) -> Text | None:
    """The text of ``sub`` of the map field ``key``."""
    return text(field_of(key, sub=sub), value(item, sub), role, colour)


def profile(slide: Any, p: Painter) -> None:
    """Who is talking, their role and line, and up to three numbers that earn it."""
    top = Box(CONTENT.x, CONTENT.y + CONTENT.h // 6, LOW.w, CONTENT.h // 2)
    used = p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, key="name", role="display"),
            field_text(slide, "role", "lede", TEXT),
            field_text(slide, "line", "body", MUTED),
        ],
        top,
        GAP // 2,
    )
    proofs = value(slide, "proof") or []
    if not proofs:
        return
    y = top.y + used + GAP * 2
    row = Box(CONTENT.x, y, LOW.w, CONTENT.bottom - y)
    for n, (proof, box) in enumerate(zip(proofs, columns(row, 3)), 1):
        p.stack(
            [
                text(field_of("proof", n, "value"), stat_value(proof), "title", KICKER),
                text(
                    field_of("proof", n, "label"), value(proof, "label"), "body", MUTED
                ),
            ],
            box,
            GAP // 4,
        )


def decision(slide: Any, p: Painter) -> None:
    """The ask, who decides and by when; the options as cards, the recommended one edged in
    the accent; then what happens if the answer is yes and if it is no."""
    used = p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, key="ask"),
            _said(slide, "decider", "Decision from"),
            _said(slide, "by", "Needed by"),
        ],
        Box(CONTENT.x, CONTENT.y, LOW.w, CONTENT.h // 2),
        GAP // 2,
    )
    outcomes = [k for k in ("if_yes", "if_no") if value(slide, k)]
    y = CONTENT.y + used + GAP * 2
    foot = CONTENT.h // 5 if outcomes else 0
    options = value(slide, "options") or []
    if options:
        row = Box(CONTENT.x, y, CONTENT.w, CONTENT.bottom - y - foot - GAP * (foot > 0))
        for n, (option, box) in enumerate(zip(options, columns(row, len(options))), 1):
            chosen = bool(value(option, "recommended"))
            where = field_of("options", n)
            card(
                p,
                where,
                box,
                [
                    label(where, "Recommended", KICKER) if chosen else None,
                    text(field_of("options", n, "name"), option.name, "heading", TITLE),
                    text(
                        field_of("options", n, "detail"),
                        value(option, "detail"),
                        "body",
                        MUTED,
                    ),
                ],
                "--accent" if chosen else "--card-border",
            )
    words = {"if_yes": ("If yes", "--positive"), "if_no": ("If no", "--danger")}
    foot_box = Box(CONTENT.x, CONTENT.bottom - foot, CONTENT.w, foot)
    for key, box in zip(outcomes, columns(foot_box, max(len(outcomes), 1))):
        said, colour = words[key]
        where = field_of(key)
        p.stack(
            [label(where, said, colour), field_text(slide, key, "body", TEXT)],
            box,
            GAP // 4,
        )


def _said(slide: Any, key: str, words: str) -> Text | None:
    """A field after the words the page prints before it (``Needed by``)."""
    content = value(slide, key)
    if content is None:
        return None
    return Text(field_of(key), f"{words}: {content}", "body", MUTED)


def execsummary(slide: Any, p: Painter) -> None:
    """The governing thought; the situation and the complication; a card per proof with its
    status; and the decision asked for, in a box edged in the accent."""
    used = p.stack([title(slide)], Box(CONTENT.x, CONTENT.y, LOW.w, CONTENT.h // 4), 0)
    y = CONTENT.y + used + GAP
    context = [k for k in ("situation", "complication") if value(slide, k)]
    if context:
        row = Box(CONTENT.x, y, CONTENT.w, CONTENT.h // 7)
        for key, box in zip(context, columns(row, len(context))):
            colour = "--warning" if key == "complication" else MUTED
            p.stack(
                [label(field_of(key), key.capitalize(), colour), _plain(slide, key)],
                box,
                GAP // 4,
            )
        y = row.bottom + GAP
    ask = CONTENT.h // 5
    row = Box(CONTENT.x, y, CONTENT.w, CONTENT.bottom - y - ask - GAP)
    for n, (proof, box) in enumerate(
        zip(slide.proofs, columns(row, len(slide.proofs))), 1
    ):
        signal = value(proof, "signal")
        where = field_of("proofs", n)
        card(
            p,
            where,
            box,
            [
                text(field_of("proofs", n, "label"), proof.label, "label", KICKER),
                None if signal is None else Text(
                    Field(f"{where.name} signal", f"{where.path}.signal"),
                    SIGNAL[signal], "label", f"--{signal}",
                ),
                text(field_of("proofs", n, "value"), value(proof, "value"), "title", TITLE),
                text(field_of("proofs", n, "text"), proof.text, "body", TEXT),
            ],
        )  # fmt: skip
    box = Box(CONTENT.x, CONTENT.bottom - ask, CONTENT.w, ask)
    where = field_of("ask")
    p.shape(where.name + " box", box, "--inset", "--accent", "rounded")
    meta = " · ".join(
        part
        for part in (value(slide, "decider"), value(slide, "by") and f"by {slide.by}")
        if part
    )
    p.stack(
        [
            label(where, "Decision", KICKER),
            Text(where, str(slide.ask), "heading", TITLE),
            text(Field("Decider", "decider"), meta, "label", MUTED),
        ],
        inset(box),
        GAP // 4,
    )


def _plain(slide: Any, key: str) -> Text | None:
    return field_text(slide, key, "body", TEXT)
