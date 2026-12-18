"""SQLite engine and session lifecycle helpers with safe additive schema upgrades."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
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


def _ensure_additive_columns(engine: Engine) -> None:
    """Safely add newly introduced columns to pre-existing local SQLite databases."""
    with engine.begin() as conn:
        cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(publish_approvals)")).fetchall()
        }
        if cols and "contains_synthetic_media" not in cols:
            conn.execute(
                text(
                    "ALTER TABLE publish_approvals "
                    "ADD COLUMN contains_synthetic_media BOOLEAN NOT NULL DEFAULT 0"
                )
            )


def init_db(db_path: Path | str) -> Engine:
    """Initialize SQLite schema safely and return the configured engine."""
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)
    _ensure_additive_columns(engine)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Build a session factory bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
