"""The sample HTTP server (src/main.py), by what it answers."""

import threading
from http.server import HTTPServer
from importlib.metadata import distributions
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

import src.main
from src.main import HelloHandler

pytestmark = pytest.mark.system


@pytest.fixture(scope="module")
def live_server():
    server = HTTPServer(("127.0.0.1", 0), HelloHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield server, port
    server.shutdown()


def test_root_shows_the_installed_projects_name_and_version(
    live_server: tuple[HTTPServer, int],
) -> None:
    _, port = live_server
    with urlopen(f"http://127.0.0.1:{port}/") as resp:
        assert resp.status == 200
        body = resp.read().decode()
    # The project as uv sync installs it: the distribution whose editable install is
    # the folder that holds src/ — the template's in the template, a project's in it.
    project = Path(src.main.__file__).resolve().parent.parent
    own = [d for d in distributions() if src.main._editable_from(d) == project]
    assert len(own) == 1
    meta = own[0].metadata
    assert f"{meta['Name']} v{meta['Version']}" in body


@pytest.mark.parametrize(
    ("path", "status", "body"),
    [("/healthz", 200, "ok"), ("/unknown", 404, None)],
    ids=["healthz", "an unknown path"],
)
def test_a_route_answers_with_its_status(
    live_server: tuple[HTTPServer, int], path: str, status: int, body: str | None
) -> None:
    _, port = live_server
    try:
        with urlopen(f"http://127.0.0.1:{port}{path}") as resp:
            answered, text = resp.status, resp.read().decode()
    except HTTPError as err:
        answered, text = err.code, None

    assert (answered, text) == (status, body)
