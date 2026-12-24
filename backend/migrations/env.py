"""Alembic setup: reads the database address from the app's settings."""

from alembic import context

from ai_safety_checker.db import Base, make_engine
from ai_safety_checker.settings import Settings

with make_engine(Settings().database_url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
