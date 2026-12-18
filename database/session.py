"""SQLite engine and session lifecycle helpers."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from database.models import Base


def get_engine(db_path: Path | str) -> Engine:
    """Create a SQLite SQLAlchemy engine with WAL journaling and foreign keys enabled."""
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{Path(path_str).as_posix()}"
    else:
        url = "sqlite:///:memory:"

    engine = create_engine(
        url,
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        if path_str != ":memory:":
            cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.close()

    return engine


def init_db(db_path: Path | str) -> Engine:
    """Initialize SQLite schema and return the configured engine."""
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Build a session factory bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
