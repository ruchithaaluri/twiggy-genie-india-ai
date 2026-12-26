import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_DIR = ROOT_DIR / "dataset" / "twiggy_genie_v1"


def normalize_database_url(url: str) -> str:
    """Normalize postgres:// or postgresql:// URLs (e.g., Neon/Render) to SQLAlchemy psycopg3."""
    trimmed = (url or "").strip()
    if trimmed.startswith("postgres://"):
        return "postgresql+psycopg://" + trimmed[len("postgres://") :]
    if trimmed.startswith("postgresql://"):
        return "postgresql+psycopg://" + trimmed[len("postgresql://") :]
    return trimmed


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Twiggy + Genie"
    secret_key: str = "dev-insecure-secret-key-change-in-production-32chars"
    require_strong_secret: bool = False
    access_token_expire_minutes: int = 1440

    database_url: str = f"sqlite:///{(ROOT_DIR / 'backend' / 'twiggy_genie.db').as_posix()}"

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    rate_limit_per_minute: int = 120
    confirmation_ttl_seconds: int = 300
    enforce_operating_hours: bool = False
    order_simulator_step_seconds: int = 12

    llm_provider: str = "auto"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""

    mcp_server_url: str = "http://127.0.0.1:8000/mcp"
    dataset_dir: str = str(DEFAULT_DATASET_DIR)

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def resolved_mcp_server_url(self) -> str:
        port = os.getenv("PORT", "").strip()
        if port and self.mcp_server_url.rstrip("/") == "http://127.0.0.1:8000/mcp":
            return f"http://127.0.0.1:{port}/mcp"
        return self.mcp_server_url.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
