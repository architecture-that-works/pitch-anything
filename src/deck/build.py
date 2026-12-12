"""The build command under its first name: ``python -m src.deck.build <deck.yaml> [options]`` is
``pitch build <deck.yaml> [options]`` (src/cli.py), kept so talks written against it keep
building."""

import sys

from src import cli
from src.config import Settings
from src.files import Files


def main(
    argv: list[str] | None = None,
    files: Files | None = None,
    config: Settings | None = None,
) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    return cli.main(["build", *arguments], files, config)


if __name__ == "__main__":
    raise SystemExit(main())
