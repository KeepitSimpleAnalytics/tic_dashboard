"""Application configuration from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment."""

    # ClickHouse
    clickhouse_host: str = "localhost"
    clickhouse_http_port: int = 8123
    clickhouse_db: str = "tic"
    clickhouse_user: str = "default"
    clickhouse_password: str = ""

    # API
    api_debug: bool = False
    api_cors_origins: str = "http://localhost:3050,http://localhost:5173"

    @property
    def cors_origins(self) -> list[str]:
        """Parse CORS origins from comma-separated string."""
        return [origin.strip() for origin in self.api_cors_origins.split(",")]

    @property
    def clickhouse_url(self) -> str:
        """Build ClickHouse HTTP URL."""
        return f"http://{self.clickhouse_host}:{self.clickhouse_http_port}"

    model_config = {"env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
