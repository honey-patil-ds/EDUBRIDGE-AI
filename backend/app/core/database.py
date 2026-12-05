from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgres://")
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    return database_url


class Base(DeclarativeBase):
    pass


database_url = normalize_database_url(settings.database_url)
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def assert_schema_is_current() -> None:
    from alembic.config import Config
    from alembic.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import inspect

    backend_dir = Path(__file__).resolve().parents[2]
    migration_config = Config(str(backend_dir / "alembic.ini"))
    script = ScriptDirectory.from_config(migration_config)
    with engine.connect() as connection:
        if not inspect(connection).has_table("alembic_version"):
            raise RuntimeError("Database migrations are missing; run `alembic upgrade head` before startup.")
        current_heads = set(MigrationContext.configure(connection).get_current_heads())
    expected_heads = set(script.get_heads())
    if current_heads != expected_heads:
        raise RuntimeError(
            "Database schema is not at the current migration head; "
            "run `alembic upgrade head` before startup."
        )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
