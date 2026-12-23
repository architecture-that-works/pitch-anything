"""The settings files on disk: the local file replaces a key of the committed one."""

from pathlib import Path

import pytest

from src.config import Settings

pytestmark = pytest.mark.system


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
