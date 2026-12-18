"""SQLAlchemy ORM models for AI Video Studio (Foundation + Milestone 1 + Resource Control)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for all AI Video Studio tables."""


class JobStatus(StrEnum):
    """Lifecycle states for resumable processing jobs."""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Project(Base):
    """A standalone YouTube production project (long-form, Shorts, or both)."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    niche: Mapped[str] = mapped_column(String(200), default="undecided", nullable=False)
    target_format: Mapped[str] = mapped_column(String(32), default="both", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    jobs: Mapped[list[ProcessingJob]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    assets: Mapped[list[AssetRightsRecord]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    approvals: Mapped[list[PublishApproval]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProcessingJob(Base):
    """Resumable unit of work (reference analysis, niche scoring, transcription, render)."""

    __tablename__ = "processing_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=JobStatus.PENDING.value, nullable=False)
    stage: Mapped[str] = mapped_column(String(64), default="queued", nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checkpoint_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project: Mapped[Project | None] = relationship(back_populates="jobs")


class AssetRightsRecord(Base):
    """Copyright and provenance ledger required before any asset enters a render."""

    __tablename__ = "asset_rights_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    asset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, default="", nullable=False)
    license_terms: Mapped[str] = mapped_column(String(255), nullable=False)
    rights_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped[Project | None] = relationship(back_populates="assets")


class PublishApproval(Base):
    """Explicit human sign-off ledger — no video may be published without a record here."""

    __tablename__ = "publish_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    artifact_name: Mapped[str] = mapped_column(String(255), nullable=False)
    contains_synthetic_media: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped[Project] = relationship(back_populates="approvals")


# ---------------------------------------------------------------------------
# Milestone 1: Evidence-Based Niche Discovery, Reference Pipeline & Provenance
# ---------------------------------------------------------------------------


class NicheCandidate(Base):
    """Evaluated YouTube niche backed by recorded outlier and demand evidence."""

    __tablename__ = "niche_candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(120), default="general", nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    demand_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    competition_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    outlier_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    production_fit_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="candidate", nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    topics: Mapped[list[TopicIdea]] = relationship(
        back_populates="niche", cascade="all, delete-orphan"
    )


class TopicIdea(Base):
    """Concrete video topic tied to a scored niche and outlier/overlap evidence."""

    __tablename__ = "topic_ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    niche_id: Mapped[int | None] = mapped_column(
        ForeignKey("niche_candidates.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    hook_angle: Mapped[str] = mapped_column(Text, default="", nullable=False)
    outlier_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    keyword_overlap_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    target_format: Mapped[str] = mapped_column(String(32), default="both", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="researched", nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    niche: Mapped[NicheCandidate | None] = relationship(back_populates="topics")


class ReferenceAnalysisRecord(Base):
    """Persisted evidence-based video reference analysis (cached by source_hash)."""

    __tablename__ = "reference_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    source_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="both", nullable=False)
    access_method: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    scenes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    contact_sheet_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    transcript_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence_types_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    recipe_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    limitations_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SourceRecord(Base):
    """Recorded research source used to verify factual claims."""

    __tablename__ = "source_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="article", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ClaimVerification(Base):
    """Factual claim verification linked to verified SourceRecord IDs."""

    __tablename__ = "claim_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), default="standard", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    source_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    reviewer_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Google AI Pro Resource Control, Multi-Agent Orchestration & Cloud Sync
# ---------------------------------------------------------------------------


class ResourceQuotaConfig(Base):
    """User-configurable monthly AI unit budget and cloud integration controls."""

    __tablename__ = "resource_quota_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    monthly_unit_budget: Mapped[float] = mapped_column(Float, default=200.0, nullable=False)
    warning_threshold_pct: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    hard_stop_at_limit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    cloud_gpu_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cloud_storage_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_private_recording_upload: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cloud_storage_provider: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    cloud_storage_target: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class AIUsageRecord(Base):
    """Tracks estimated and actual AI unit consumption separately with cache deduplication."""

    __tablename__ = "ai_usage_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    agent_role: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="deterministic", nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    estimated_units: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    actual_units: Mapped[float | None] = mapped_column(Float, nullable=True)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AgentExecutionRun(Base):
    """Execution audit log for the 13 logical specialist agent roles."""

    __tablename__ = "agent_execution_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    agent_role: Mapped[str] = mapped_column(String(64), nullable=False)
    execution_tier: Mapped[str] = mapped_column(String(32), default="deterministic", nullable=False)
    task_summary: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CloudSyncRecord(Base):
    """User-controlled archival backup/sync status, progress, dedup, and recovery ledger."""

    __tablename__ = "cloud_sync_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    local_path: Mapped[str] = mapped_column(Text, nullable=False)
    remote_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    bytes_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bytes_transferred: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    user_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
