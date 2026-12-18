"""SQLAlchemy ORM models for the complete AI Video Studio platform."""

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
    """A standalone YouTube production project across the 16-stage workflow."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    niche: Mapped[str] = mapped_column(String(200), default="undecided", nullable=False)
    target_format: Mapped[str] = mapped_column(String(32), default="both", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    workflow_stage: Mapped[str] = mapped_column(String(64), default="research", nullable=False)
    selected_niche_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selected_topic_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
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
    """Resumable unit of work with cancellation, progress, and output path tracking."""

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
    output_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project: Mapped[Project | None] = relationship(back_populates="jobs")


class AssetRightsRecord(Base):
    """Asset Library & copyright provenance ledger required before rendering."""

    __tablename__ = "asset_rights_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    asset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(32), default="video", nullable=False)
    file_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, default="", nullable=False)
    license_terms: Mapped[str] = mapped_column(String(255), nullable=False)
    attribution_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    commercial_use_allowed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    restrictions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rights_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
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
    reviewer_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped[Project] = relationship(back_populates="approvals")


# ---------------------------------------------------------------------------
# Opportunity Radar, Research Workspace & Video Reference Analyzer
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
    consistency_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    originality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    missing_info_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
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
    pacing_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    techniques_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    transcript_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    contact_sheet_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    transcript_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    report_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    blueprint_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    evidence_types_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    recipe_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    limitations_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SourceRecord(Base):
    """Recorded research source with credibility, summary, and citation tracking."""

    __tablename__ = "source_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="article", nullable=False)
    credibility_score: Mapped[int] = mapped_column(Integer, default=75, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    citation_key: Mapped[str] = mapped_column(String(64), default="", nullable=False)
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
# Production Pipeline: Scripts, Narration, Timelines, Shorts, Thumbnails, Publishing
# ---------------------------------------------------------------------------


class ScriptDocument(Base):
    """Original long-form or Shorts script with hooks, scenes, B-roll cues, and CTA."""

    __tablename__ = "script_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    concept: Mapped[str] = mapped_column(Text, default="", nullable=False)
    script_format: Mapped[str] = mapped_column(String(32), default="long_form", nullable=False)
    story_structure: Mapped[str] = mapped_column(String(64), default="problem_solution", nullable=False)
    hook_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cta_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scenes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class PronunciationEntry(Base):
    """Spoken pronunciation dictionary applied prior to TTS or recording prompts."""

    __tablename__ = "pronunciation_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    term: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    phonetic_replacement: Mapped[str] = mapped_column(String(200), nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class NarrationTrack(Base):
    """Synthesized local TTS or user-recorded narration track with timing & sync metadata."""

    __tablename__ = "narration_tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    script_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    engine: Mapped[str] = mapped_column(String(64), default="windows_sapi", nullable=False)
    voice_name: Mapped[str] = mapped_column(String(120), default="default", nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    processed_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sample_rate: Mapped[int] = mapped_column(Integer, default=22050, nullable=False)
    sync_offset_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    word_timestamps_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class TimelineProject(Base):
    """Practical FFmpeg timeline assembly supporting 16:9 long-form and 9:16 Shorts."""

    __tablename__ = "timeline_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    script_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    narration_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="16:9", nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=720, nullable=False)
    fps: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    bgm_asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bgm_volume: Mapped[float] = mapped_column(Float, default=0.15, nullable=False)
    subtitles_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    subtitle_srt_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    export_preset: Mapped[str] = mapped_column(String(64), default="youtube_720p_fast", nullable=False)
    scenes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    output_video_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    qa_report_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class ShortClip(Base):
    """Derived 9:16 YouTube Short with hook score, reframing, and burned/SRT captions."""

    __tablename__ = "short_clips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    source_video_path: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    hook_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    interest_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    transcript_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    crop_mode: Mapped[str] = mapped_column(String(32), default="center", nullable=False)
    subtitle_srt_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    output_video_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="candidate", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ThumbnailDesign(Base):
    """Original Pillow-rendered YouTube thumbnail with template, typography, and brand styling."""

    __tablename__ = "thumbnail_designs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    template_name: Mapped[str] = mapped_column(String(64), default="high_contrast_split", nullable=False)
    headline_text: Mapped[str] = mapped_column(String(120), nullable=False)
    subheadline_text: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(16), default="#38bdf8", nullable=False)
    background_asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    crop_focus: Mapped[str] = mapped_column(String(32), default="center", nullable=False)
    output_image_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=720, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PublishPackage(Base):
    """Prepared YouTube release bundle strictly gated by mandatory human approval."""

    __tablename__ = "publish_packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    timeline_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    thumbnail_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approval_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    category_id: Mapped[str] = mapped_column(String(16), default="27", nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="private", nullable=False)
    scheduled_publish_at: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    contains_synthetic_media: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    video_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    thumbnail_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    subtitle_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    package_manifest_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    oauth_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    upload_status: Mapped[str] = mapped_column(
        String(32), default="awaiting_human_approval", nullable=False
    )
    youtube_video_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class ChannelAnalyticsSnapshot(Base):
    """Recorded or API-synced YouTube video performance metrics."""

    __tablename__ = "channel_analytics_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    youtube_video_id: Mapped[str] = mapped_column(String(64), nullable=False)
    video_title: Mapped[str] = mapped_column(String(240), nullable=False)
    video_format: Mapped[str] = mapped_column(String(32), default="long_form", nullable=False)
    topic_label: Mapped[str] = mapped_column(String(120), default="general", nullable=False)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    watch_time_hours: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_view_duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_percentage_viewed: Mapped[float | None] = mapped_column(Float, nullable=True)
    subscribers_gained: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ctr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="manual_entry", nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Historical Backtesting Engine (YouTube Content Opportunity Evaluation)
# ---------------------------------------------------------------------------


class BacktestDataset(Base):
    """Historical or clearly-labeled synthetic YouTube snapshot dataset."""

    __tablename__ = "backtest_datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_field_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    earliest_timestamp: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    latest_timestamp: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    records_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    provenance_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class BacktestRun(Base):
    """Leakage-checked time-split or walk-forward evaluation of Opportunity Radar."""

    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("backtest_datasets.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    methodology: Mapped[str] = mapped_column(String(32), default="walk_forward", nullable=False)
    train_fraction: Mapped[float] = mapped_column(Float, default=0.6, nullable=False)
    top_k: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    outlier_threshold: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    leakage_checks_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    baselines_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    sensitivity_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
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
    remote_file_id: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    conflict_policy: Mapped[str] = mapped_column(String(32), default="keep_both", nullable=False)
    conflict_resolution: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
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


# ---------------------------------------------------------------------------
# Whisper Local Model Manager & Prompt Studio Tables (v1.1 Additive Expansion)
# ---------------------------------------------------------------------------


class WhisperModelRecord(Base):
    """Local CPU INT8 faster-whisper model download, progress, and cancellation state."""

    __tablename__ = "whisper_model_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_size: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    repo_id: Mapped[str] = mapped_column(String(120), nullable=False)
    local_dir: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="not_downloaded", nullable=False)
    bytes_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bytes_downloaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    compute_type: Mapped[str] = mapped_column(String(16), default="int8", nullable=False)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class PromptTemplate(Base):
    """Reusable parameterized prompt template with versioning, tags, favourites, and rubric score."""

    __tablename__ = "prompt_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    system_instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    template_body: Mapped[str] = mapped_column(Text, nullable=False)
    variables_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    default_values_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    tags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    target_models_json: Mapped[str] = mapped_column(
        Text, default='["antigravity","claude","codex","gemini","local"]', nullable=False
    )
    is_favourite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    versions: Mapped[list[PromptVersion]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class PromptVersion(Base):
    """Immutable version history snapshot of a PromptTemplate supporting one-click restore."""

    __tablename__ = "prompt_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(
        ForeignKey("prompt_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    system_instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    template_body: Mapped[str] = mapped_column(Text, nullable=False)
    variables_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    change_note: Mapped[str] = mapped_column(String(255), default="Initial version", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    template: Mapped[PromptTemplate] = relationship(back_populates="versions")


class PromptChain(Base):
    """Editable multi-stage production prompt chain with manual editing and approval gates."""

    __tablename__ = "prompt_chains"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stages_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    variables_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    require_stage_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class PromptChainRun(Base):
    """Stateful execution of a PromptChain storing manual edits and human sign-off per stage."""

    __tablename__ = "prompt_chain_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chain_id: Mapped[int] = mapped_column(
        ForeignKey("prompt_chains.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)
    current_stage_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    variables_values_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    stage_outputs_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    approved_by_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class PromptUsageLog(Base):
    """Audit and usage history for prompt previews, tests, comparisons, exports, and chain steps."""

    __tablename__ = "prompt_usage_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("prompt_templates.id", ondelete="SET NULL"), nullable=True
    )
    chain_id: Mapped[int | None] = mapped_column(
        ForeignKey("prompt_chains.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    target_model: Mapped[str] = mapped_column(String(64), default="antigravity", nullable=False)
    variables_values_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    rendered_prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evaluation_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
