"""Isolated, real PostgreSQL fixtures for WP03."""

import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from sqlalchemy.engine import Engine, make_url

from geo.infrastructure.db.session import create_db_engine


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    test_url = os.getenv("GEO_TEST_ADMIN_DATABASE_URL")
    if not test_url:
        pytest.skip(
            "GEO_TEST_ADMIN_DATABASE_URL is required for PostgreSQL integration"
        )
    admin = create_db_engine(make_url(test_url))
    name = f"geo_test_{uuid4().hex}"
    try:
        with admin.connect().execution_options(
            isolation_level="AUTOCOMMIT"
        ) as connection:
            connection.exec_driver_sql(f"CREATE DATABASE {name}")
        url = make_url(test_url).set(database=name)
        monkeypatch.setenv(
            "GEO_DATABASE_URL", url.render_as_string(hide_password=False)
        )
        engine = create_db_engine(url)
        try:
            yield engine
        finally:
            engine.dispose()
            with admin.connect().execution_options(
                isolation_level="AUTOCOMMIT"
            ) as connection:
                connection.exec_driver_sql(f"DROP DATABASE {name}")
    finally:
        admin.dispose()
