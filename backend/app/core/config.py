from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables (and an optional .env file)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "PulseMonitor"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api"

    database_url: str = "postgresql+psycopg://pulse:pulse@localhost:5432/pulsemonitor"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    password_reset_token_expire_minutes: int = 30

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    frontend_url: str = "http://localhost:5173"

    rate_limit_enabled: bool = True
    auth_rate_limit_per_minute: int = 10
    manual_check_rate_limit_per_minute: int = 6
    public_rate_limit_per_minute: int = 60
    public_status_cache_seconds: int = 30

    # Only for hosts without Celery (e.g. Vercel): a scheduled call to
    # /api/internal/run-due-checks must send "Authorization: Bearer <CRON_SECRET>".
    cron_secret: str | None = Field(default=None, min_length=16)
    # Set automatically by Vercel at runtime ("1"). There the client address is taken from
    # X-Forwarded-For, which Vercel's edge overwrites with the real client IP.
    vercel: bool = False

    scheduler_tick_seconds: int = 15
    scheduler_batch_size: int = 200
    min_check_interval_seconds: int = 30
    max_check_interval_seconds: int = 86_400
    max_timeout_seconds: int = 30
    max_redirects: int = 5
    max_services_per_user: int = 50
    check_retention_days: int = 90
    monitor_user_agent: str = "PulseMonitor/1.0 (+uptime-check)"

    @field_validator("database_url", mode="after")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Hosted PostgreSQL providers hand out ``postgres://`` or ``postgresql://`` URLs; this
        project's SQLAlchemy engine needs the psycopg 3 driver, so the scheme is normalised."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            # A trailing slash never matches the browser's Origin header, so it is dropped.
            return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
