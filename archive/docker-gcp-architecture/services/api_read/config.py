"""
Configuration for Read API service.
"""

from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read API configuration settings."""

    # Environment
    environment: str = "development"

    # Logging
    log_level: str = "INFO"
    json_logs: bool = True

    # Database (Materialize)
    materialize_dsn: str = "postgresql://materialize@localhost:6875/materialize"
    materialize_pool_min: int = 5
    materialize_pool_max: int = 20
    query_timeout_seconds: int = 30

    # Caching
    cache_enabled: bool = True
    cache_ttl_seconds: int = 30
    redis_url: str | None = None  # Optional Redis for distributed cache

    # CORS
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:3002"]

    # Authorization
    jwt_algorithm: str = "HS256"

    # Pagination
    default_page_size: int = 50
    max_page_size: int = 1000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse comma-separated CORS origins from environment variable."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


settings = Settings()
