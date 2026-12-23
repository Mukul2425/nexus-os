"""Use the application database URL without requiring a model API key."""
import os

from alembic import context
from dotenv import dotenv_values
from sqlalchemy import create_engine, pool

from app.database.base import Base
import app.models  # register all mapped tables


def migrate():
    url = os.getenv("DATABASE_URL") or dotenv_values(".env").get("DATABASE_URL")
    engine = create_engine(url or "sqlite:///./nexus.db", poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata,
                          render_as_batch=engine.dialect.name == "sqlite")
        with context.begin_transaction():
            context.run_migrations()


migrate()
