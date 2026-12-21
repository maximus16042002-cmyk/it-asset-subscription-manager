"""Application settings, read from environment variables (or a .env file).

Nothing secret is hard-coded here: DATABASE_URL and JWT_SECRET must come
from the environment. See .env.example in the repository root.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    # e.g. postgresql+psycopg://itam:<password>@localhost:5432/itam
    database_url: str
    # Comma-separated list of frontend origins allowed to call the API.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # All "today" calculations (renewals, warranty) use this time zone.
    app_timezone: str = "Asia/Kolkata"
    # Key used to sign login tokens. Required, at least 32 characters, and
    # must stay secret (anyone who has it can create valid tokens).
    # Generate one with:  python -c "import secrets; print(secrets.token_urlsafe(48))"
    jwt_secret: str = Field(min_length=32)
    # How long a login lasts before the user has to sign in again.
    jwt_expire_minutes: int = Field(default=480, ge=5, le=60 * 24 * 7)

    # Read .env from the repository root (or backend/.env), found relative to
    # this file, so it works no matter which folder uvicorn is started from.
    # Real environment variables always win over the file.
    model_config = SettingsConfigDict(env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"), extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
