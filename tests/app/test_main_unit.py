"""The sample server's identity (src/main.py): the name and version from the distribution
holding the package, its fallbacks, and the editable folder a distribution points to."""

import json
from importlib.metadata import PackageNotFoundError, distribution
from typing import Any

import pytest

import src.main

pytestmark = pytest.mark.unit


class _FakeDistribution:
    """A distribution that answers direct_url.json with the text it is given."""

    def __init__(self, direct_url: str | None) -> None:
        self._direct_url = direct_url

    def read_text(self, filename: str) -> str | None:
        return self._direct_url if filename == "direct_url.json" else None


def _not_found() -> None:
    raise PackageNotFoundError(src.main._PACKAGE)


# Where the name and version come from: the distribution holding the package, else the package
# itself at v0.0.0, whether no distribution provides it or the lookup raises.
@pytest.mark.parametrize(
    ("lookups", "identity"),
    [
        (
            {"packages_distributions": lambda: {src.main._PACKAGE: ["pytest"]}},
            lambda: ("pytest", f"v{distribution('pytest').version}"),
        ),
        (
            {"packages_distributions": dict, "distributions": list},
            lambda: (src.main._PACKAGE, "v0.0.0"),
        ),
        ({"_own_distribution": _not_found}, lambda: (src.main._PACKAGE, "v0.0.0")),
    ],
    ids=["an installed distribution", "no distribution", "the lookup raises"],
)
def test_the_identity_comes_from_the_distribution_holding_the_package(
    lookups: dict[str, Any], identity: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in lookups.items():
        monkeypatch.setattr(src.main, name, value)

    assert src.main._identity() == identity()


@pytest.mark.parametrize(
    "direct_url",
    [
        None,
        json.dumps({"url": "file:///somewhere", "dir_info": {}}),
        json.dumps({"url": "https://example.com/x.whl", "archive_info": {}}),
    ],
    ids=["no direct_url", "not editable", "not a folder"],
)
def test_a_distribution_that_is_no_editable_folder_points_nowhere(
    direct_url: str | None,
) -> None:
    assert src.main._editable_from(_FakeDistribution(direct_url)) is None  # type: ignore[arg-type]
