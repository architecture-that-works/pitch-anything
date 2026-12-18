import pytest

from src.utils import m_log


@pytest.fixture(autouse=True)
def reset_logging():
    """Reset logging state between every test to prevent handler accumulation."""
    import logging

    m_log._is_configured = False
    m_log._logger.handlers.clear()
    logging.root.handlers.clear()
    yield
    m_log._is_configured = False
    m_log._logger.handlers.clear()
    logging.root.handlers.clear()


@pytest.fixture(autouse=True)
def shipped_config(monkeypatch):
    """Every test reads the committed pitch.yaml only: a user's own pitch.local.yaml (their
    brand pack, their start style) never changes what a test builds."""
    from src import config

    monkeypatch.setitem(
        config.Settings.model_config, "yaml_file", config.CONFIG_FILES[0]
    )
    monkeypatch.setattr(config, "settings", config.Settings())


@pytest.fixture
def mock_settings(monkeypatch):
    """Override settings for tests — prevents reading .env from disk."""
    monkeypatch.setattr("src.config.settings.log_profile", "TEST")
    monkeypatch.setattr("src.config.settings.google_api_key", "test-key")
