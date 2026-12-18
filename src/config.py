from pathlib import Path

from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

ROOT = Path(__file__).parents[1]
# The one config file of pitch-anything's own settings, committed with the shipped defaults, and
# the git-ignored file beside it where a user sets their own (a brand pack, a start style): a
# key the local file sets replaces the committed value. Only true environment variables and
# secrets are read from the environment and .env.
CONFIG_FILES: tuple[Path, ...] = (ROOT / "pitch.yaml", ROOT / "pitch.local.yaml")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        yaml_file=CONFIG_FILES,
        yaml_file_encoding="utf-8",
    )

    # An environment variable (the Dockerfile sets it): the sample server's port.
    port: int = 8000

    # Logging (pitch.yaml)
    log_profile: str = "TEST"  # PRD | TEST | DEBUG
    log_separator_width: int = 80
    log_line_width: int = 120
    log_dir: Path = Path("logs")

    # Brand pack folders, outside this repository (ADR-001, ADR-009), set in pitch.local.yaml.
    # The build's --brand-pack option replaces it.
    brand_packs: list[Path] = []

    # The style a deck starts in when it sets no `meta.style`: a built-in style or a style of
    # a loaded brand pack; unset, the registry's default (src/deck/loader.py, start_style).
    start_style: str | None = None

    # The largest .pptx `pitch preflight` passes without a warning, in MB: one limit, set to
    # the limit of the channel the file is sent through (mail, a share); no option overrides it.
    pptx_size_limit_mb: float = 20

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # The config files come before the environment, so a key pitch.yaml holds has one
        # source; the environment fills only what the files leave out (PORT, secrets).
        return (
            init_settings,
            YamlConfigSettingsSource(settings_cls),
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )


settings = Settings()
