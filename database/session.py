"""SQLite engine, WAL/FK configuration, and safe additive schema migrations."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from database.models import Base

_ADDITIVE_MIGRATIONS: dict[str, list[tuple[str, str]]] = {
    "projects": [
        ("workflow_stage", "VARCHAR(64) NOT NULL DEFAULT 'research'"),
        ("selected_niche_id", "INTEGER"),
        ("selected_topic_id", "INTEGER"),
    ],
    "processing_jobs": [
        ("output_path", "TEXT NOT NULL DEFAULT ''"),
        ("cancel_requested", "BOOLEAN NOT NULL DEFAULT 0"),
    ],
    "asset_rights_records": [
        ("asset_type", "VARCHAR(32) NOT NULL DEFAULT 'video'"),
        ("file_path", "TEXT NOT NULL DEFAULT ''"),
        ("duration_seconds", "FLOAT NOT NULL DEFAULT 0.0"),
        ("width", "INTEGER"),
        ("height", "INTEGER"),
        ("attribution_text", "TEXT NOT NULL DEFAULT ''"),
        ("commercial_use_allowed", "BOOLEAN NOT NULL DEFAULT 1"),
        ("restrictions", "TEXT NOT NULL DEFAULT ''"),
        ("sha256", "VARCHAR(64) NOT NULL DEFAULT ''"),
    ],
    "publish_approvals": [
        ("contains_synthetic_media", "BOOLEAN NOT NULL DEFAULT 0"),
        ("reviewer_name", "VARCHAR(120) NOT NULL DEFAULT ''"),
    ],
    "niche_candidates": [
        ("consistency_score", "FLOAT NOT NULL DEFAULT 0.0"),
        ("originality_score", "FLOAT NOT NULL DEFAULT 0.0"),
        ("confidence_level", "VARCHAR(16) NOT NULL DEFAULT 'medium'"),
        ("missing_info_json", "TEXT NOT NULL DEFAULT '[]'"),
    ],
    "reference_analyses": [
        ("pacing_json", "TEXT NOT NULL DEFAULT '{}'"),
        ("techniques_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("transcript_text", "TEXT NOT NULL DEFAULT ''"),
        ("report_markdown", "TEXT NOT NULL DEFAULT ''"),
        ("blueprint_json", "TEXT NOT NULL DEFAULT '{}'"),
    ],
    "source_records": [
        ("topic_id", "INTEGER"),
        ("credibility_score", "INTEGER NOT NULL DEFAULT 75"),
        ("summary", "TEXT NOT NULL DEFAULT ''"),
        ("citation_key", "VARCHAR(64) NOT NULL DEFAULT ''"),
    ],
    "cloud_sync_records": [
        ("remote_file_id", "VARCHAR(128) NOT NULL DEFAULT ''"),
        ("conflict_policy", "VARCHAR(32) NOT NULL DEFAULT 'keep_both'"),
        ("conflict_resolution", "VARCHAR(64) NOT NULL DEFAULT 'none'"),
    ],
}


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
        for table_name, columns in _ADDITIVE_MIGRATIONS.items():
            existing = {
                row[1]
                for row in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            }
            if not existing:
                continue
            for col_name, col_ddl in columns:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))


def init_db(db_path: Path | str) -> Engine:
    """Initialize SQLite schema safely and return the configured engine."""
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)
    _ensure_additive_columns(engine)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Build a session factory bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
