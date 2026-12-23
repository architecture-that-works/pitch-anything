"""The settings (src/config.py): pitch-anything's own settings come from the committed pitch.yaml
and, over it, the user's git-ignored pitch.local.yaml; the environment and .env hold only
environment variables and secrets."""

from pathlib import Path

import pytest

from src.config import CONFIG_FILES, Settings

pytestmark = pytest.mark.unit

ROOT = Path(__file__).parents[2]


# The committed values, and the same values whatever the environment says of a key the config
# holds; the environment still sets an environment variable (PORT).
@pytest.mark.parametrize(
    ("environment", "port"),
    [
        ({}, None),
        ({"START_STYLE": "atw-deep-water", "BRAND_PACKS": '["/somewhere"]', "PORT": "9000"}, 9000),
    ],
    ids=["the committed config", "a config key set in the environment"],
)  # fmt: skip
def test_the_config_s_keys_come_from_the_committed_file_never_the_environment(
    environment: dict[str, str], port: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in environment.items():
        monkeypatch.setenv(name, value)

    config = Settings()

    assert (config.brand_packs, config.start_style) == ([], None)
    assert config.pptx_size_limit_mb == 20
    assert port is None or config.port == port


def test_the_local_file_sits_beside_the_committed_one_and_is_git_ignored() -> None:
    assert CONFIG_FILES == (ROOT / "pitch.yaml", ROOT / "pitch.local.yaml")
    assert "pitch.local.yaml" in (ROOT / ".gitignore").read_text("utf-8").splitlines()
