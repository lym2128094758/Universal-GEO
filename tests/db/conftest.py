import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine


@pytest.fixture
def migrated_db(db: Engine) -> Engine:
    command.upgrade(Config("alembic.ini"), "0004_wp03_acceptance")
    return db
