"""Posters and clips (src/html/media.py, src/layouts/demo/demo.html, ADR-002, ADR-003): a slide
showing a recorded demo builds into one HTML file with its poster inlined; a small clip is
inlined, a large or online clip is linked and named by the build, and a slide without a clip
shows where the clip lives. A picture or clip that cannot be read fails the build. The clip
limit decided without a build is in test_media_unit.py; the demo's contract rules are rows of
``RULES`` (test_layout_rules.py). All checked on the built HTML text, no browser (ADR-012)."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from building import DECK, OUT, FakeFiles, changed, example

from src.cli import main
from src.html.media import EMBED_LIMIT

pytestmark = pytest.mark.integration

POSTER = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
POINTS = [{"label": f"Point {i}", "line": f"Watch step {i}."} for i in range(1, 5)]


def demo(**fields: Any) -> dict[str, Any]:
    return {"pattern": "demo", "title": "See it run", "poster": "poster.svg", **fields}


def _split() -> dict[str, Any]:
    return example("split")["slides"][0]


def build(
    *slides: dict[str, Any], media: dict[Path, bytes] | None = None
) -> tuple[int, FakeFiles, str]:
    deck = yaml.safe_dump({"meta": {"title": "T"}, "slides": list(slides)})
    files = FakeFiles({DECK: deck, DECK.parent / "poster.svg": POSTER, **(media or {})})
    code = main(["build", str(DECK)], files)
    return code, files, files.writes.get(OUT, "")


def frame(page: str) -> str:
    return page.split('<figure class="demo-frame')[1].split("</figure>")[0]


def test_a_demo_without_a_clip_shows_the_inlined_poster_and_where_the_clip_lives(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, _, page = build(
        demo(duration="1:42", clip_location="Team drive", points=POINTS)
    )

    assert code == 0
    shown = frame(page)
    assert shown.startswith(' is-missing"') and "data-clip" not in shown
    assert 'src="data:image/svg+xml;base64,' in shown
    # The play sign is drawn, not the character office programs show as an emoji (#180).
    assert '<span class="demo-play" role="img" aria-label="Play"><svg ' in shown
    assert "▶" not in shown and ">1:42<" in shown
    # The circle's grid centres the sign; an offset of its own would move it off (#180).
    sign = re.search(r"\.demo-play svg \{([^}]*)\}", page)
    assert sign and not re.search(r"position|top|margin|transform", sign[1])
    assert '<figcaption class="demo-note">Team drive</figcaption>' in shown
    for point in POINTS:
        assert point["label"] in page and point["line"] in page
    assert capsys.readouterr().out.count("\n") == 1


@pytest.mark.parametrize("written", ["1:42", "0:30", "12:05", "1:02:03"])
def test_a_duration_written_without_quotes_is_shown_as_written(written: str) -> None:
    deck = (
        "meta:\n  title: T\nslides:\n  - pattern: demo\n    title: See it run\n"
        f"    poster: poster.svg\n    duration: {written}\n"
    )
    files = FakeFiles({DECK: deck, DECK.parent / "poster.svg": POSTER})

    assert main(["build", str(DECK)], files) == 0
    assert f">{written}<" in frame(files.writes[OUT])


def test_without_a_location_the_note_says_the_clip_is_not_in_the_file() -> None:
    _, _, page = build(demo())

    assert '<figcaption class="demo-note">Clip not in this file</figcaption>' in page


def test_a_clip_up_to_the_limit_is_inlined_and_plays_in_the_frame() -> None:
    clip = DECK.parent / "run.mp4"

    code, _, page = build(demo(clip="run.mp4"), media={clip: b"\x00video"})

    assert code == 0
    shown = frame(page)
    assert 'data-clip="data:video/mp4;base64,AHZpZGVv"' in shown
    assert 'data-kind="video"' in shown and 'tabindex="0"' in shown
    assert "is-missing" not in shown and "demo-note" not in shown


def test_a_clip_over_the_limit_is_linked_beside_the_html_and_named(
    capsys: pytest.CaptureFixture[str],
) -> None:
    clip = DECK.parent / "build" / "long.mp4"
    deck = yaml.safe_dump(
        {"meta": {"title": "T"}, "slides": [demo(clip="build/long.mp4")]}
    )
    files = FakeFiles({DECK: deck, DECK.parent / "poster.svg": POSTER})
    files.sizes[clip] = EMBED_LIMIT + 1

    code = main(["build", str(DECK)], files)

    assert code == 0
    assert 'data-clip="long.mp4"' in frame(files.writes[OUT])
    assert clip not in files.read
    out = capsys.readouterr().out.splitlines()
    assert out[1:] == [
        "slide 1 (demo): clip linked as long.mp4; keep it where the HTML can reach it"
    ]


def test_a_large_clip_on_another_drive_is_linked_by_an_absolute_file_url(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    clip = DECK.parent / "long.mp4"
    deck = yaml.safe_dump({"meta": {"title": "T"}, "slides": [demo(clip="long.mp4")]})
    files = FakeFiles({DECK: deck, DECK.parent / "poster.svg": POSTER})
    files.sizes[clip] = EMBED_LIMIT + 1

    def other_drive(path: object, start: object = None) -> str:
        raise ValueError("path is on mount 'D:', start on mount 'C:'")

    # On Windows, relpath raises when the clip and the output sit on different drives.
    monkeypatch.setattr("src.html.media.os.path.relpath", other_drive)
    code = main(["build", str(DECK)], files)

    assert code == 0
    url = clip.resolve().as_uri()
    assert f'data-clip="{url}"' in frame(files.writes[OUT])
    out = capsys.readouterr().out.splitlines()
    assert out[1:] == [
        f"slide 1 (demo): clip linked as {url}; keep it where the HTML can reach it"
    ]


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ?t=3",
        "https://youtube.com/shorts/dQw4w9WgXcQ",
        "http://www.youtube.com/watch?v=dQw4w9WgXcQ",
    ],
)
def test_a_youtube_clip_plays_through_the_embed_and_needs_a_network(
    url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, page = build(demo(clip=url))

    assert code == 0
    shown = frame(page)
    assert 'data-clip="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"' in shown
    assert 'data-kind="youtube"' in shown
    assert capsys.readouterr().out.splitlines()[1:] == [
        "slide 1 (demo): clip is online; showing it needs a network connection"
    ]


def test_another_online_clip_is_linked_as_written() -> None:
    _, _, page = build(demo(clip="https://example.org/run.mp4?a=1&b=2"))

    shown = frame(page)
    assert 'data-clip="https://example.org/run.mp4?a=1&amp;b=2"' in shown
    assert 'data-kind="video"' in shown


@pytest.mark.parametrize(
    ("slide", "message"),
    [
        (
            demo(poster="missing.png"),
            "deck.yaml: slide 1 (demo): 'poster' cannot be read (No such file or directory)",
        ),
        (
            demo(clip="javascript:alert(1)"),
            "deck.yaml: slide 1 (demo): 'clip' cannot be read (No such file or directory)",
        ),
        (
            changed(_split(), "visual", {"kind": "image", "caption": "A picture"}),
            "deck.yaml: slide 1 (split): 'visual.src' is required",
        ),
    ],
    ids=[
        "missing poster",
        "script clip",
        "image without a picture",
    ],
)
def test_a_demo_that_cannot_build_fails_in_one_line_and_writes_nothing(
    slide: dict[str, Any], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, files, _ = build(slide)

    assert (code, files.writes) == (1, {})
    assert capsys.readouterr().err == message + "\n"


def test_deck_text_and_paths_in_a_demo_are_escaped() -> None:
    _, _, missing = build(
        demo(clip_location="<b>drive</b>", points=[{"label": "<i>", "line": "&"}])
    )
    _, _, linked = build(demo(clip='https://example.org/"><script>.mp4'))

    assert "<b>" not in missing and "&lt;b&gt;drive&lt;/b&gt;" in missing
    assert "<strong>&lt;i&gt;</strong> <span>&amp;</span>" in missing
    assert 'data-clip="https://example.org/&#34;&gt;&lt;script&gt;.mp4"' in linked


def test_enter_plays_the_clip_and_is_not_a_navigation_key() -> None:
    _, _, page = build(demo())
    script = page.split("<script>")[1]

    assert "const PLAY = 'Enter'" in script
    moves = script.split("const moves = {")[1].split("};")[0]
    assert "Enter" not in moves
    assert re.search(r"addEventListener\('click', \(\) => play\(", script)
