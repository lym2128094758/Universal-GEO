"""Use the same PostgreSQL URL as the single application."""

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from geo.infrastructure.db.session import database_url

url = database_url()

if context.is_offline_mode():
    context.configure(url=url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(
        url, poolclass=NullPool, connect_args={"options": "-c timezone=UTC"}
    )
    try:
        with engine.connect() as connection:
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
