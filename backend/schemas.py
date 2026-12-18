"""Pydantic request and response schemas for the FastAPI backend."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from database.models import JobStatus


class ProjectCreate(BaseModel):
    """Create a new standalone YouTube production project."""

    name: str = Field(min_length=1, max_length=200)
    niche: str = Field(default="undecided", max_length=200)
    target_format: str = Field(default="both", pattern="^(long_form|shorts|both)$")
    notes: str = Field(default="", max_length=4000)


class ProjectOut(BaseModel):
    """Serialized project record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    niche: str
    target_format: str
    status: str
    notes: str
    created_at: datetime
    updated_at: datetime


class JobCreate(BaseModel):
    """Queue a new resumable processing job."""

    project_id: int | None = None
    job_type: str = Field(min_length=1, max_length=64)
    stage: str = Field(default="queued", max_length=64)
    checkpoint_json: str = Field(default="{}")


class JobUpdate(BaseModel):
    """Update job status, progress, stage, or resumable checkpoint."""

    status: JobStatus | None = None
    stage: str | None = Field(default=None, max_length=64)
    progress_pct: int | None = Field(default=None, ge=0, le=100)
    checkpoint_json: str | None = None
    error_message: str | None = None


class JobOut(BaseModel):
    """Serialized resumable processing job."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    job_type: str
    status: str
    stage: str
    progress_pct: int
    checkpoint_json: str
    error_message: str
    created_at: datetime
    updated_at: datetime


class ReferenceInspectRequest(BaseModel):
    """Request to assess platform access for a video reference URL."""

    source: str = Field(min_length=1, max_length=2048)


class LocalReferenceAnalyzeRequest(BaseModel):
    """Request to analyze an authorized local video stored under data_root."""

    file_path: str = Field(min_length=1, max_length=1024)
    project_id: int | None = None
    mode: str = Field(default="both", pattern="^(quick|detailed|both)$")
    enable_whisper: bool = False
    use_cache: bool = True


class ReferenceAnalysisOut(BaseModel):
    """Serialized reference analysis record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    source: str
    platform: str
    source_hash: str
    mode: str
    access_method: str
    metadata_json: str
    scenes_json: str
    contact_sheet_path: str
    transcript_path: str
    evidence_types_json: str
    confidence: str
    recipe_json: str
    limitations_json: str
    created_at: datetime


class EditPlanValidationRequest(BaseModel):
    """Request to validate a structured JSON Edit Decision List."""

    plan: dict[str, Any]
    require_cleared_rights: bool = True


# ---------------------------------------------------------------------------
# Milestone 1: Niche Discovery, Topics & Provenance Schemas
# ---------------------------------------------------------------------------


class VideoObservationIn(BaseModel):
    """Single observed competitor/reference video data point."""

    title: str = Field(min_length=1, max_length=240)
    views: int = Field(ge=0)
    channel_median_views: int = Field(ge=1)
    published_days_ago: int = Field(default=30, ge=1)
    video_format: str = Field(default="long_form", pattern="^(long_form|shorts)$")
    source_url: str = Field(default="", max_length=1024)


class NicheEvaluateRequest(BaseModel):
    """Score a candidate YouTube niche using recorded observations."""

    name: str = Field(min_length=1, max_length=200)
    category: str = Field(default="general", max_length=120)
    observations: list[VideoObservationIn] = Field(min_length=1)
    estimated_competitor_saturation: float = Field(default=50.0, ge=0.0, le=100.0)
    local_production_feasibility: float = Field(default=75.0, ge=0.0, le=100.0)
    notes: str = Field(default="", max_length=4000)


class NicheOut(BaseModel):
    """Serialized niche candidate record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    fingerprint: str
    demand_score: float
    competition_score: float
    outlier_score: float
    production_fit_score: float
    total_score: float
    status: str
    evidence_json: str
    notes: str
    created_at: datetime
    updated_at: datetime


class TopicCreate(BaseModel):
    """Record a topic idea linked to an evaluated niche."""

    niche_id: int | None = None
    title: str = Field(min_length=1, max_length=240)
    hook_angle: str = Field(default="", max_length=2000)
    outlier_ratio: float = Field(default=0.0, ge=0.0)
    keyword_overlap_score: float = Field(default=0.0, ge=0.0, le=100.0)
    target_format: str = Field(default="both", pattern="^(long_form|shorts|both)$")
    evidence_json: str = Field(default="{}")


class TopicOut(BaseModel):
    """Serialized topic idea."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    niche_id: int | None
    title: str
    hook_angle: str
    outlier_ratio: float
    keyword_overlap_score: float
    target_format: str
    status: str
    evidence_json: str
    created_at: datetime


class SourceRecordCreate(BaseModel):
    """Record a research source for claim verification."""

    project_id: int | None = None
    title: str = Field(min_length=1, max_length=255)
    url: str = Field(default="", max_length=1024)
    source_type: str = Field(default="article", pattern="^(article|video|dataset|official|asset|other)$")
    status: str = Field(default="pending", pattern="^(pending|verified|rejected)$")
    notes: str = Field(default="", max_length=2000)


class SourceRecordOut(BaseModel):
    """Serialized research source."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    title: str
    url: str
    source_type: str
    status: str
    notes: str
    created_at: datetime


class ClaimVerificationCreate(BaseModel):
    """Record a factual claim linked to verified source IDs."""

    project_id: int | None = None
    claim_text: str = Field(min_length=1, max_length=2000)
    risk_level: str = Field(default="standard", pattern="^(standard|high)$")
    status: str = Field(default="pending", pattern="^(pending|supported|unsupported|waived)$")
    source_ids: list[int] = Field(default_factory=list)
    reviewer_note: str = Field(default="", max_length=2000)


class ClaimVerificationOut(BaseModel):
    """Serialized factual claim verification record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    claim_text: str
    risk_level: str
    status: str
    source_ids_json: str
    reviewer_note: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Resource Control, Multi-Agent & Cloud Sync Schemas
# ---------------------------------------------------------------------------


class ResourceBudgetUpdate(BaseModel):
    """User-configurable monthly AI unit limits and cloud toggles."""

    monthly_unit_budget: float | None = Field(default=None, ge=0.0, le=10000.0)
    warning_threshold_pct: int | None = Field(default=None, ge=10, le=100)
    hard_stop_at_limit: bool | None = None
    cloud_gpu_enabled: bool | None = None
    cloud_storage_enabled: bool | None = None
    allow_private_recording_upload: bool | None = None
    cloud_storage_provider: str | None = Field(default=None, pattern="^(none|local_mirror|google_drive)$")
    cloud_storage_target: str | None = Field(default=None, max_length=1024)


class AgentExecuteRequest(BaseModel):
    """Invoke one of the 13 logical specialist agent roles."""

    role: str = Field(min_length=1, max_length=64)
    task_summary: str = Field(min_length=1, max_length=255)
    payload: dict[str, Any] = Field(default_factory=dict)
    project_id: int | None = None
    use_cache: bool = True
    requested_estimated_units: float | None = Field(default=None, ge=0.0)


class AgentExecutionRunOut(BaseModel):
    """Serialized specialist agent execution audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    agent_role: str
    execution_tier: str
    task_summary: str
    request_hash: str
    status: str
    cache_hit: bool
    duration_ms: int
    output_json: str
    error_message: str
    created_at: datetime


class CloudSyncQueueRequest(BaseModel):
    """Queue a user-approved archival backup item."""

    local_path: str = Field(min_length=1, max_length=1024)
    category: str = Field(
        pattern="^(original_media|research_assets|generated_videos|thumbnails|project_backups|publishing_packages)$"
    )
    project_id: int | None = None
    user_approved: bool = False


class CloudSyncRestoreRequest(BaseModel):
    """Restore a synced backup file to a verified local destination inside data_root."""

    destination_path: str = Field(min_length=1, max_length=1024)


class CloudSyncRecordOut(BaseModel):
    """Serialized cloud backup/sync record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    category: str
    local_path: str
    remote_path: str
    sha256: str
    bytes_total: int
    bytes_transferred: int
    progress_pct: int
    retry_count: int
    status: str
    user_approved: bool
    error_message: str
    created_at: datetime
    updated_at: datetime
