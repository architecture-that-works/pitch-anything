"""Slide motion (issue #34, ADR-005): one shared entry, count-up numbers, build steps and a
final state under reduced motion and print. Motion lives in the page and the layouts, never
in a style. Checked on the built HTML, CSS and script text (ADR-012)."""

import re
from pathlib import Path

from test_layouts import FIRST_LAYOUTS, example

from src.cli import main
from src.deck.layouts import LAYOUTS_DIR
from src.files import FileSystem
from src.styles.contract import OPTIONAL_TOKENS, TOKENS
from src.styles.registry import load_styles

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"
LAYOUT_FILES = sorted(LAYOUTS_DIR.glob("**/*.html"), key=lambda p: p.name)
# The layouts the first talks were written with: which of them move is pinned below. A later
# layout declares its own motion in its own folder.
FIRST_FILES = [p for p in LAYOUT_FILES if p.stem in FIRST_LAYOUTS]

MOTION = """\
meta:
  title: Moving pitch
  style: {style}
slides:
  - pattern: stats
    title: What we measured
    profile: {profile}
    stats:
      - {{value: 40, suffix: "%", label: faster builds}}
      - {{value: 2.5, prefix: "~", suffix: s, label: to build a deck}}
  - pattern: timeline
    title: How we got here
    events:
      - {{when: "2024", title: First draft}}
      - {{when: "2025", title: Prototype}}
      - {{when: "2026", title: Rebuild}}
"""


def build(
    tmp_path: Path, style: str = "atw-deep-water", profile: str = "stage-keynote"
) -> str:
    source = tmp_path / "deck.yaml"
    source.write_text(MOTION.format(style=style, profile=profile), encoding="utf-8")
    out = tmp_path / f"{style}-{profile}.html"
    assert main(["build", str(source), "-o", str(out)]) == 0
    return out.read_text(encoding="utf-8")


def section(page: str, n: int) -> str:
    return page.split(f'id="slide-{n}"')[1].split("</section>")[0]


def script(page: str) -> str:
    return page.split("<script>")[1].split("</script>")[0]


def final_state_block(page: str) -> str:
    match = re.search(
        r"@media \(prefers-reduced-motion: reduce\), print \{(.*?)\n\}", page, re.DOTALL
    )
    assert match is not None
    return match.group(1)


def motion_names() -> set[str]:
    root = re.search(r":root \{([^}]*)\}", PAGE_CSS.read_text(encoding="utf-8"))
    assert root is not None
    return set(re.findall(r"(--motion-[\w-]+):", root.group(1)))


# The marks: counters, entry sequence and build steps, in the deck's order.


def test_the_stats_numbers_are_marked_to_count_up_and_show_their_final_value(
    tmp_path: Path,
) -> None:
    stats = section(build(tmp_path), 1)

    assert '<p class="stat-num" data-count="40" data-suffix="%">40%</p>' in stats
    assert (
        '<p class="stat-num" data-count="2.5" data-prefix="~" data-suffix="s">~2.5s</p>'
    ) in stats
    assert 'data-profile="stage-keynote"' in stats
    assert re.findall(r'class="stat" data-enter="(\d)"', stats) == ["0", "1"]


def test_the_count_up_gate_follows_the_slide_profile_then_the_deck_profile(
    tmp_path: Path,
) -> None:
    brief = section(build(tmp_path, profile="exec-brief"), 1)
    inherited = MOTION.format(style="atw-deep-water", profile="stage-keynote")
    inherited = inherited.replace("    profile: stage-keynote\n", "").replace(
        "  style: atw-deep-water\n",
        "  style: atw-deep-water\n  profile: stage-keynote\n",
    )
    bare = MOTION.format(style="atw-deep-water", profile="x").replace(
        "    profile: x\n", ""
    )
    pages = []
    for name, text in (("inherited", inherited), ("bare", bare)):
        (tmp_path / f"{name}.yaml").write_text(text, encoding="utf-8")
        out = tmp_path / f"{name}.html"
        assert main(["build", str(tmp_path / f"{name}.yaml"), "-o", str(out)]) == 0
        pages.append(section(out.read_text(encoding="utf-8"), 1))

    assert 'data-count="40"' in brief and 'data-profile="exec-brief"' in brief
    assert 'data-profile="stage-keynote"' in pages[0]
    assert 'data-count="40"' in pages[1] and "data-profile" not in pages[1]


OPENERS = """\
meta:
  title: Opening numbers
slides:
  - pattern: bignum
    profile: stage-keynote
    value: 3
    decimals: 1
    prefix: "~"
    suffix: x
    label: faster to the first user
  - pattern: bignum
    value: 2.5
    label: weeks to ship
  - pattern: profile
    profile: stage-keynote
    name: Alex Doe
    role: Engineer
    proof:
      - {value: 120, suffix: "+", label: services moved}
"""


def test_the_opener_numbers_count_up_like_the_stats_and_show_their_final_value(
    tmp_path: Path,
) -> None:
    source = tmp_path / "deck.yaml"
    source.write_text(OPENERS, encoding="utf-8")
    out = tmp_path / "openers.html"
    assert main(["build", str(source), "-o", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    shaped, plain, profile = (section(page, n) for n in (1, 2, 3))

    assert (
        '<p class="bignum-num" style="--chars: 5" data-count="3.0" '
        'data-prefix="~" data-suffix="x">~3.0x</p>'
    ) in shaped
    assert 'data-profile="stage-keynote"' in shaped
    assert (
        '<p class="bignum-num" style="--chars: 3" data-count="2.5">2.5</p>'
    ) in plain
    assert "data-profile" not in plain
    assert '<b data-count="120" data-suffix="+">120+</b>' in profile
    assert 'data-profile="stage-keynote"' in profile


def test_the_timeline_events_are_three_build_steps_in_the_deck_order(
    tmp_path: Path,
) -> None:
    timeline = section(build(tmp_path), 2)

    assert timeline.count("data-step") == 3
    titles = re.findall(r"<li data-step>.*?<h3>(.*?)</h3>", timeline, re.DOTALL)
    assert titles == ["First draft", "Prototype", "Rebuild"]


def example_section(name: str, tmp_path: Path) -> str:
    """The one slide of layout ``name``'s example, built."""
    out = tmp_path / f"{name}.html"
    assert (
        main(["build", str(LAYOUTS_DIR / name / "example.yaml"), "-o", str(out)]) == 0
    )
    return section(out.read_text(encoding="utf-8"), 1)


def test_the_pipeline_stages_are_build_steps_in_the_deck_order(tmp_path: Path) -> None:
    pipeline = example_section("pipeline", tmp_path)
    stages = example("pipeline")["slides"][0]["stages"]

    names = re.findall(
        r'<li class="pipeline-stage[^"]*" data-step>.*?<p class="pipeline-name">(.*?)</p>',
        pipeline,
        re.DOTALL,
    )
    assert names == [stage["name"] for stage in stages]
    assert pipeline.count("data-step") == len(stages)


def test_objection_answers_and_the_recommended_badge_enter_as_build_steps(
    tmp_path: Path,
) -> None:
    objections = example_section("objections", tmp_path)
    options = example_section("options", tmp_path)

    answers = re.findall(
        r'<div class="objections-a" data-step>(.*?)</div>', objections, re.DOTALL
    )
    assert len(answers) == objections.count("data-step") == 2
    assert all("<p>" in a and "<small>" in a for a in answers)  # answer and evidence
    assert '<em class="options-badge" data-step>Recommended</em>' in options
    assert options.count("data-step") == 1


def test_the_checklist_shows_each_check_as_a_step_and_its_meter_full_as_built(
    tmp_path: Path,
) -> None:
    checklist = example_section("checklist", tmp_path)
    checks = re.findall(r'<li class="checklist-item" data-step>', checklist)

    assert len(checks) == checklist.count("data-step") == 4
    assert '<div class="checklist-meter" data-meter>' in checklist
    # The built text is the final state: the meter full, as without the script or in print.
    assert "<span data-meter-count>4 of 4</span>" in checklist
    assert "<i data-meter-fill></i>" in checklist


def test_the_checklist_meter_fills_and_empties_with_the_steps(tmp_path: Path) -> None:
    page = build(tmp_path)
    js = script(page)
    set_steps = js.split("function setSteps(n) {")[1].split("\n  }")[0]

    # Every path that changes steps (next, prev, a jump, reduced motion) runs setSteps.
    assert "meter(slides[current], n);" in set_steps
    assert "const done = Math.min(n, total);" in js
    assert "fill.style.width = `${(done / total) * 100}%`;" in js
    assert "count.textContent = `${done} of ${total}`;" in js
    # Print shows every step, so every meter is filled before it and the live one restored after.
    assert (
        "addEventListener('beforeprint', () => slides.forEach((s) => meter(s, Infinity)));"
        in js
    )
    assert "addEventListener('afterprint', () => meter(slides[current], shown));" in js
    assert "innerHTML" not in js
    fill = re.search(r"\[data-meter-fill\] \{([^}]*)\}", PAGE_CSS.read_text("utf-8"))
    assert fill is not None
    assert "transition: width var(--motion-step) var(--motion-ease);" in fill[1]


def test_of_the_first_layouts_only_timeline_and_compare_declare_build_steps() -> None:
    stepped = [p.stem for p in FIRST_FILES if "data-step" in p.read_text("utf-8")]

    assert stepped == ["compare", "timeline"]


def test_of_the_first_layouts_only_stats_agenda_and_cards_enter_in_sequence() -> None:
    sequenced = [p.stem for p in FIRST_FILES if "data-enter" in p.read_text("utf-8")]

    assert sequenced == ["agenda", "cards", "stats"]


# Entrances (issue #92): the cover, statement and closing main line sharpens from a blur, the
# cover's and the quote's mark zoom in, and a terminal's commands are typed in turn.

ENTRANCES = """\
meta:
  title: Entrances
slides:
  - pattern: cover
    title: Opening
  - pattern: statement
    text: One line.
  - pattern: quote
    text: Their words.
  - pattern: closing
    title: The last word
  - pattern: chapter
    title: A part
  - pattern: stats
    title: Numbers
    stats:
      - {value: 1, label: one}
"""


def entrances(section: str) -> list[str]:
    return re.findall(r'data-entrance="(\w+)"', section)


def test_the_opening_and_closing_main_lines_blur_in_and_the_marks_zoom(
    tmp_path: Path,
) -> None:
    source = tmp_path / "deck.yaml"
    source.write_text(ENTRANCES, encoding="utf-8")
    out = tmp_path / "entrances.html"
    assert main(["build", str(source), "-o", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    cover, statement, quote, closing, chapter, stats = (
        section(page, n) for n in range(1, 7)
    )

    assert '<h1 data-entrance="blur">Opening</h1>' in cover
    assert '<p class="statement-text" data-entrance="blur">One line.</p>' in statement
    assert '<span class="quote-mark" data-entrance="zoom"' in quote
    assert "<blockquote>Their words.</blockquote>" in quote
    assert '<h2 data-entrance="blur">The last word</h2>' in closing
    assert entrances(quote) == ["zoom"]
    assert entrances(chapter) == entrances(stats) == []


def test_a_terminal_types_its_commands_in_turn_and_shows_each_output_after_its_command(
    tmp_path: Path,
) -> None:
    terminal = example_section("terminal", tmp_path)

    marks = re.findall(
        r'class="term-line term-(cmd|out)" data-entrance="(\w+)" data-type="(\d)"',
        terminal,
    )
    assert marks == [
        ("cmd", "type", "0"),
        ("out", "after", "0"),
        ("cmd", "type", "1"),
        ("out", "after", "1"),
        ("cmd", "type", "2"),
        ("out", "after", "2"),
    ]
    js = script(build(tmp_path))
    assert "el.style.setProperty('--type-index', el.dataset.type)" in js


def test_each_entrance_kind_is_defined_once_in_the_page_sheet_from_the_timing_names() -> (
    None
):
    css = PAGE_CSS.read_text(encoding="utf-8")

    for kind, frames in (
        ("blur", "deck-blur"),
        ("zoom", "deck-zoom"),
        ("type", "deck-type"),
        ("after", "deck-enter"),
    ):
        assert css.count(f'[data-entrance="{kind}"]') == 1, kind
        rule = re.search(rf'\[data-entrance="{kind}"\] \{{([^}}]*)\}}', css)
        assert rule is not None
        assert f"animation: {frames} var(--motion-" in rule[1]
    for frames in ("deck-blur", "deck-zoom", "deck-type"):
        assert css.count(f"@keyframes {frames} ") == 1
    # The final state of each kind is the element's own style: its rule only animates.
    for rule in re.findall(r'\[data-entrance="\w+"\] \{([^}]*)\}', css):
        assert re.findall(r"^\s*([\w-]+):", rule, re.MULTILINE) in (
            ["animation"],
            ["animation", "animation-delay"],
        ), rule


# The page script: steps before slides, jumps fully built, count-up on stage slides only.


def test_the_next_key_reveals_a_step_before_the_next_slide(tmp_path: Path) -> None:
    js = script(build(tmp_path))

    assert "el.classList.toggle('is-revealed', j < n)" in js
    assert "if (shown < steps(slides[current]).length)" in js
    assert "activate(current + 1, false)" in js
    for key in (
        "ArrowRight: next",
        "ArrowDown: next",
        "PageDown: next",
        "[SPACE]: next",
    ):
        assert key in js


def test_the_previous_key_hides_this_visits_steps_then_enters_fully_built(
    tmp_path: Path,
) -> None:
    js = script(build(tmp_path))

    assert "if (revealed > 0)" in js
    assert "activate(current - 1, true)" in js
    for key in ("ArrowLeft: prev", "ArrowUp: prev", "PageUp: prev"):
        assert key in js


def test_home_end_and_the_slide_hash_show_their_slide_fully_built(
    tmp_path: Path,
) -> None:
    js = script(build(tmp_path))

    assert "Home: () => activate(0, true)" in js
    assert "End: () => activate(slides.length - 1, true)" in js
    assert r"/^#slide-(\d+)$/.exec(location.hash)" in js
    assert "activate(Number(jump[1]) - 1, true)" in js


def test_a_slide_radio_gives_the_arrow_keys_back_to_the_slides(tmp_path: Path) -> None:
    js = script(build(tmp_path))
    keydown = js.split("addEventListener('keydown'")[1]

    # A tab or a cycle node is a radio inside a slide: a change blurs it.
    assert "target.type === 'radio' && !!target.closest('.slide')" in js
    assert "if (slideRadio(e.target)) e.target.blur();" in js
    assert js.index("addEventListener('change'") < js.index(
        "addEventListener('keydown'"
    )
    # The four arrows on it skip the typing guard and run the one moves table.
    assert "slideRadio(e.target) && e.key.startsWith('Arrow') && e.key in moves" in js
    guard = keydown.index("if (!slideArrow(e) && typing(e.target)) return;")
    assert guard < keydown.index("const move = moves[e.key];")
    assert keydown.index("e.preventDefault();\n    move();") > guard
    arrows = re.findall(r"^\s+(\w+): (?:next|prev),$", js, re.MULTILINE)
    assert sorted(k for k in arrows if k.startswith("Arrow")) == [
        "ArrowDown", "ArrowLeft", "ArrowRight", "ArrowUp",
    ]  # fmt: skip
    # Every other input keeps the typing guard.
    assert "['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)" in js


def test_numbers_count_up_only_on_stage_slides_and_never_under_reduced_motion(
    tmp_path: Path,
) -> None:
    js = script(build(tmp_path))

    assert "matchMedia('(prefers-reduced-motion: reduce)')" in js
    assert "reduced.matches" in js
    assert '[data-profile="stage-keynote"]' in js
    assert "getPropertyValue('--motion-count')" in js
    assert "el.textContent = finals.get(el)" in js
    assert "400" not in js  # the duration is read from the sheet, never repeated
    assert "innerHTML" not in js


# The final state: reduced motion and print show every slide whole, with nothing moving.


def test_under_reduced_motion_and_print_nothing_animates_and_all_is_shown(
    tmp_path: Path,
) -> None:
    block = final_state_block(build(tmp_path))

    assert re.search(
        r"\*, \*::before, \*::after \{ animation: none !important; "
        r"transition: none !important; \}",
        block,
    )
    assert re.search(
        r"\[data-step\], \[data-enter\], \[data-entrance\] \{ opacity: 1 !important; "
        r"visibility: visible !important; \}",
        block,
    )


# One definition: the timing names live once in the page stylesheet; no style or layout sets one.


def test_every_timing_name_is_defined_once_in_the_page_sheet() -> None:
    names = motion_names()
    css = PAGE_CSS.read_text(encoding="utf-8")

    assert names == {
        "--motion-enter",
        "--motion-stagger",
        "--motion-stagger-max",
        "--motion-step",
        "--motion-count",
        "--motion-ease",
        "--motion-blur",
        "--motion-zoom",
        "--motion-type",
        "--motion-type-gap",
        "--motion-type-ease",
    }
    for name in names:
        assert css.count(f"{name}:") == 1
        for layout in LAYOUT_FILES:
            assert f"{name}:" not in layout.read_text(encoding="utf-8")


def test_every_page_animation_and_transition_reads_the_timing_names() -> None:
    css = PAGE_CSS.read_text(encoding="utf-8")
    rules = re.findall(r"(?:animation|transition)(?:-delay)?: ([^;]+);", css)

    assert rules
    for value in rules:
        if value.startswith("none"):
            continue
        assert "var(--motion-" in value, value
        assert (
            re.search(r"\d(?:ms|s)\b|cubic-bezier|(?<![\w-])ease\b", value) is None
        ), value


def test_no_layout_sets_its_own_duration_easing_or_effect() -> None:
    motion = re.compile(
        r"\b(?:animation|transition)[\w-]*\s*:|@keyframes|cubic-bezier|\d(?:ms|s)\b"
    )
    for layout in LAYOUT_FILES:
        css = layout.read_text(encoding="utf-8").split("<style>")[-1]
        assert motion.search(css) is None, layout.name


def test_no_style_token_sets_a_duration_easing_or_effect(tmp_path: Path) -> None:
    page = build(tmp_path)
    blocks = re.findall(r':root\[data-style="[a-z-]+"\] \{([^}]*)\}', page)
    word = re.compile(r"motion|transition|animation|duration|ease")

    assert blocks
    for token in (*TOKENS, *OPTIONAL_TOKENS):
        assert word.search(token) is None, token
    for body in blocks:
        assert word.search(body) is None


def test_the_page_is_identical_apart_from_the_style_whichever_style_starts_it(
    tmp_path: Path,
) -> None:
    def masked(style: str) -> str:
        page = build(tmp_path, style=style)
        page = page.replace(f'<html lang="en" data-style="{style}">', "<html>", 1)
        return re.sub(r'"start": \{[^}]*\}', '"start": {}', page)

    styles = list(load_styles(FileSystem()).styles)
    pages = {masked(s) for s in styles}

    assert len(styles) >= 4
    assert len(pages) == 1
