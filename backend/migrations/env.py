from __future__ import annotations

from logging.config import fileConfig

from alembic import context

from veriforge.config import Settings
from veriforge.persistence.db import make_engine
from veriforge.persistence.models import Base

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logging", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    database_path = Settings.from_env().database_path
    url = f"sqlite:///{database_path.as_posix()}"
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    configured_path = config.attributes.get("database_path")
    if configured_path is not None:
        engine = make_engine(configured_path)
    else:
        database_path = Settings.from_env().database_path
        engine = make_engine(database_path)

    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
