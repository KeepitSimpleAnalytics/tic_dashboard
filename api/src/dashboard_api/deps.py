"""Dependency injection for FastAPI routes."""

from functools import lru_cache
from typing import Annotated

import clickhouse_connect
from clickhouse_connect.driver import Client
from fastapi import Depends

from .config import Settings, get_settings


@lru_cache
def get_clickhouse_client() -> Client:
    """Create and cache ClickHouse client singleton."""
    settings = get_settings()
    return clickhouse_connect.get_client(
        host=settings.clickhouse_host,
        port=settings.clickhouse_http_port,
        database=settings.clickhouse_db,
        username=settings.clickhouse_user,
        password=settings.clickhouse_password,
    )


# Type aliases for dependency injection
SettingsDep = Annotated[Settings, Depends(get_settings)]
ClickHouseDep = Annotated[Client, Depends(get_clickhouse_client)]
