"""Application configuration settings."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "ias_sentinel.db"


class Settings(BaseSettings):
    """Runtime settings for the IAS Sentinel Nepal API."""

    app_name: str = "IAS Sentinel Nepal API"
    app_version: str = "0.2.0"
    api_v1_prefix: str = "/api/v1"
    data_dir: str = DEFAULT_DATA_DIR.as_posix()
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    current_phase: int = 5
    environment: str = "development"
    expert_review_token: str = "IAS-EXPERT-REVIEW-2026"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="IAS_",
        extra="ignore",
    )


settings = Settings()
