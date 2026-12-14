from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    port: int = 8000

    # Logging
    log_profile: str = "TEST"  # PRD | TEST | DEBUG
    log_separator_width: int = 80
    log_line_width: int = 120
    log_dir: Path = Path("logs")

    # Brand pack folders, outside this repository (ADR-001, ADR-009); JSON in the environment,
    # e.g. BRAND_PACKS='["/path/to/pack"]'. The build's --brand-pack option replaces it.
    brand_packs: list[Path] = []

    # The largest .pptx `pitch preflight` passes without a warning, in MB: one limit, set to
    # the limit of the channel the file is sent through (mail, a share); no option overrides it.
    pptx_size_limit_mb: float = 20


settings = Settings()
