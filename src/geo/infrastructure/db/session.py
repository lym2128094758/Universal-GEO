"""连接配置与连接池。"""

import os

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine, make_url


def database_url() -> URL:
    value = os.environ.get("GEO_DATABASE_URL")
    if not value:
        raise ValueError("GEO_DATABASE_URL is required")
    url = make_url(value)
    if url.drivername != "postgresql+psycopg":
        raise ValueError("GEO_DATABASE_URL requires postgresql+psycopg")
    return url


def create_db_engine(url: URL) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"},
    )
