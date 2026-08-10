from functools import lru_cache

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from marketing_agent.infrastructure.config.settings import get_settings


class Base(DeclarativeBase):
    pass


def create_database_engine(database_url: str) -> Engine:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)


@lru_cache
def get_engine() -> Engine:
    return create_database_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def init_database() -> None:
    from marketing_agent.infrastructure.persistence import models  # noqa: F401

    Base.metadata.create_all(get_engine())
    _add_missing_user_columns()


def _add_missing_user_columns() -> None:
    """Apply the small additive migration required by pre-authentication databases."""
    engine = get_engine()
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("users")}
    timestamp_type = "TIMESTAMP" if engine.dialect.name == "postgresql" else "DATETIME"
    additions = {
        "password_hash": "VARCHAR(500)",
        "organization": "VARCHAR(200) NOT NULL DEFAULT ''",
        "job_title": "VARCHAR(160) NOT NULL DEFAULT ''",
        "bio": "TEXT NOT NULL DEFAULT ''",
        "avatar_color": "VARCHAR(20) NOT NULL DEFAULT '#56CBB3'",
        "updated_at": f"{timestamp_type}",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE users ADD COLUMN {name} {definition}"))
        connection.execute(
            text("UPDATE users SET updated_at = created_at WHERE updated_at IS NULL")
        )
