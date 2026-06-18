"""Alembic environment. URL comes from DATABASE_URL via hustler config."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool, text

from hustler.config import get_settings
from hustler.db.base import Base

# Import models so their tables register on Base.metadata.
import hustler.db.models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

_settings = get_settings()
config.set_main_option("sqlalchemy.url", _settings.database_url)
_SCHEMA = _settings.db_schema or None

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        version_table_schema=_SCHEMA,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        if _SCHEMA:
            # Create the dedicated schema and resolve unqualified names there, so Hustler
            # tables + alembic_version live in <schema>, never in Airflow's public.
            connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{_SCHEMA}"'))
            connection.execute(text(f'SET search_path TO "{_SCHEMA}", public'))
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            version_table_schema=_SCHEMA,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
