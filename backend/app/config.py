"""Application settings, read from environment variables (or a .env file).

Nothing secret is hard-coded here: DATABASE_URL and JWT_SECRET must come
from the environment. See .env.example in the repository root.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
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

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, v: str) -> str:
        # Hosting providers hand out postgres:// or postgresql:// URLs; SQLAlchemy
        # needs to be told to use the psycopg 3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        # A bare host name (as some hosts provide) is treated as https://host.
        origins = [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]
        return [o if "://" in o else f"https://{o}" for o in origins]


@lru_cache
def get_settings() -> Settings:
    return Settings()
