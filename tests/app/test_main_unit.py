"""The sample server's identity (src/main.py): the name and version from the distribution
holding the package, its fallbacks, and the editable folder a distribution points to."""

import json
from importlib.metadata import PackageNotFoundError, distribution

import pytest

import src.main

pytestmark = pytest.mark.unit


class _FakeDistribution:
    """A distribution that answers direct_url.json with the text it is given."""

    def __init__(self, direct_url: str | None) -> None:
        self._direct_url = direct_url

    def read_text(self, filename: str) -> str | None:
        return self._direct_url if filename == "direct_url.json" else None


def test_identity_of_an_installed_package_comes_from_the_distribution_holding_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        src.main, "packages_distributions", lambda: {src.main._PACKAGE: ["pytest"]}
    )
    assert src.main._identity() == ("pytest", f"v{distribution('pytest').version}")


def test_identity_falls_back_to_the_package_when_no_distribution_provides_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(src.main, "packages_distributions", dict)
    monkeypatch.setattr(src.main, "distributions", list)
    name, version = src.main._identity()
    assert (name, version) == (src.main._PACKAGE, "v0.0.0")


def test_identity_fallback_when_the_lookup_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_not_found() -> None:
        raise PackageNotFoundError(src.main._PACKAGE)

    monkeypatch.setattr(src.main, "_own_distribution", raise_not_found)
    assert src.main._identity() == (src.main._PACKAGE, "v0.0.0")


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
