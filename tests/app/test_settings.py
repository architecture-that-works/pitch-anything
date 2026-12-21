"""The settings (src/config.py): pitch-anything's own settings come from the committed pitch.yaml
and, over it, the user's git-ignored pitch.local.yaml; the environment and .env hold only
environment variables and secrets."""

from pathlib import Path

import pytest

from src.config import CONFIG_FILES, Settings

ROOT = Path(__file__).parents[2]


def test_the_committed_config_ships_no_brand_pack_and_no_start_style() -> None:
    config = Settings()

    assert config.brand_packs == []
    assert config.start_style is None
    assert config.pptx_size_limit_mb == 20


def test_the_local_file_replaces_a_key_of_the_committed_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shipped = tmp_path / "pitch.yaml"
    local = tmp_path / "pitch.local.yaml"
    shipped.write_text("start_style: null\npptx_size_limit_mb: 20\n", encoding="utf-8")
    local.write_text("start_style: neutral-light\n", encoding="utf-8")
    monkeypatch.setitem(Settings.model_config, "yaml_file", (shipped, local))

    config = Settings()

    assert config.start_style == "neutral-light"
    assert config.pptx_size_limit_mb == 20


def test_a_key_the_config_holds_is_not_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("START_STYLE", "atw-deep-water")
    monkeypatch.setenv("BRAND_PACKS", '["/somewhere"]')
    monkeypatch.setenv("PORT", "9000")

    config = Settings()

    assert config.start_style is None and config.brand_packs == []
    assert config.port == 9000


def test_the_local_file_sits_beside_the_committed_one_and_is_git_ignored() -> None:
    assert CONFIG_FILES == (ROOT / "pitch.yaml", ROOT / "pitch.local.yaml")
    assert "pitch.local.yaml" in (ROOT / ".gitignore").read_text("utf-8").splitlines()
