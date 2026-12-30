"""One page served to one browser on this machine: on 127.0.0.1 only, on a free port and behind
a random path, until the page posts one result back, the time is up or the browser has
ended."""

import secrets
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Protocol, Self

LIMIT = 30.0  # seconds a result is waited for
# Bytes a result may have: it holds the page's images, a PNG of a large one some megabytes.
_LARGEST = 256 * 1024 * 1024
_IDLE = 10.0  # seconds a connection may say nothing
_POLL = 0.05  # seconds between two questions whether the browser has ended


class Service(Protocol):
    """A page served at ``address`` for as long as the context lasts, or until ``result``
    returns: the one result posted, or None after ``limit`` seconds or once ``ended`` says that
    no more can come."""

    @property
    def address(self) -> str: ...
    def __enter__(self) -> Self: ...
    def __exit__(self, *_: object) -> None: ...
    def result(self, limit: float, ended: Callable[[], bool]) -> bytes | None: ...


class PageService:
    """The service, listening from its creation until ``result`` returns or the context ends."""

    def __init__(self, page: str) -> None:
        self._result: bytes | None = None
        self._lock = threading.Lock()
        self._answered = threading.Event()
        self._path = f"/{secrets.token_urlsafe(32)}"
        self._server = _Server(("127.0.0.1", 0), _handler(self, page.encode()))
        self.address = f"http://127.0.0.1:{self._server.server_port}{self._path}"
        # A short poll, because stopping waits for the next one.
        self._thread = threading.Thread(
            target=self._server.serve_forever, args=(0.05,), daemon=True
        )
        self._thread.start()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._stop()

    def result(
        self, limit: float = LIMIT, ended: Callable[[], bool] = lambda: False
    ) -> bytes | None:
        """The one result posted, or None when there is none after ``limit`` seconds or once
        ``ended`` says no more can come; the service has stopped either way. A result
        accepted by then is returned."""
        deadline = time.monotonic() + limit
        while not ended():
            remaining = deadline - time.monotonic()
            if remaining <= 0 or self._answered.wait(min(remaining, _POLL)):
                break
        self._stop()
        with self._lock:
            return self._result

    def holds(self, path: str) -> bool:
        return secrets.compare_digest(path.encode(), self._path.encode())

    def accept(self, body: bytes) -> bool:
        """Keep ``body`` as the result; False when there is one already."""
        with self._lock:
            if self._result is not None:
                return False
            self._result = body
            return True

    def finish(self) -> None:
        """End the wait of ``result``."""
        self._answered.set()

    def _stop(self) -> None:
        if self._thread.is_alive():
            self._server.shutdown()
            self._thread.join()
        self._server.server_close()


class _Server(ThreadingHTTPServer):
    def handle_error(self, request: Any, client_address: Any) -> None:
        """Nothing: a browser that hangs up is no error, and stderr is the command's."""


def _length(header: str | None) -> int | None:
    """The body length a request states, or None when it states none that is taken."""
    if header is None or not (header.isascii() and header.isdigit()):
        return None
    return int(header) if len(header) < 12 and int(header) <= _LARGEST else None


def _handler(service: PageService, page: bytes) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        timeout = _IDLE

        def do_GET(self) -> None:
            if service.holds(self.path):
                self._respond(200, page)
            else:
                self._respond(404)

        def do_POST(self) -> None:
            length = _length(self.headers.get("Content-Length"))
            if length is None:
                self._respond(413)
                return
            # Read before any answer: closing with unread data would cut the answer off.
            body = self.rfile.read(length)
            if not service.holds(self.path):
                self._respond(404)
            elif len(body) == length and service.accept(body):
                # The browser has its answer before the service stops.
                try:
                    self._respond(204)
                finally:
                    service.finish()
            else:
                self._respond(409)

        def _respond(self, status: int, body: bytes = b"") -> None:
            self.send_response(status)
            if status != 204:
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            """Nothing: stderr is the command's."""

    return Handler
