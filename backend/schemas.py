"""Pydantic request and response schemas for the complete AI Video Studio FastAPI backend."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from database.models import JobStatus


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    niche: str = Field(default="undecided", max_length=200)
    target_format: str = Field(default="both", pattern="^(long_form|shorts|both)$")
    notes: str = Field(default="", max_length=4000)


class ProjectUpdate(BaseModel):
    niche: str | None = Field(default=None, max_length=200)
    status: str | None = Field(default=None, max_length=32)
    workflow_stage: str | None = Field(default=None, max_length=64)
    selected_niche_id: int | None = None
    selected_topic_id: int | None = None
    notes: str | None = Field(default=None, max_length=4000)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    niche: str
    target_format: str
    status: str
    workflow_stage: str
    selected_niche_id: int | None
    selected_topic_id: int | None
    notes: str
    created_at: datetime
    updated_at: datetime


class JobCreate(BaseModel):
    project_id: int | None = None
    job_type: str = Field(min_length=1, max_length=64)
    stage: str = Field(default="queued", max_length=64)
    checkpoint_json: str = Field(default="{}")


class JobUpdate(BaseModel):
    status: JobStatus | None = None
    stage: str | None = Field(default=None, max_length=64)
    progress_pct: int | None = Field(default=None, ge=0, le=100)
    checkpoint_json: str | None = None
    output_path: str | None = None
    error_message: str | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    job_type: str
    status: str
    stage: str
    progress_pct: int
    checkpoint_json: str
    output_path: str
    cancel_requested: bool
    error_message: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Reference Analyzer & Opportunity Radar
# ---------------------------------------------------------------------------


class ReferenceInspectRequest(BaseModel):
    source: str = Field(min_length=1, max_length=2048)


class LocalReferenceAnalyzeRequest(BaseModel):
    file_path: str = Field(min_length=1, max_length=1024)
    project_id: int | None = None
    mode: str = Field(default="both", pattern="^(quick|detailed|both)$")
    enable_whisper: bool = False
    use_cache: bool = True


class ReferenceAnalysisOut(BaseModel):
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
    pacing_json: str
    techniques_json: str
    transcript_text: str
    contact_sheet_path: str
    transcript_path: str
    report_markdown: str
    blueprint_json: str
    evidence_types_json: str
    confidence: str
    recipe_json: str
    limitations_json: str
    created_at: datetime


class EditPlanValidationRequest(BaseModel):
    plan: dict[str, Any]
    require_cleared_rights: bool = True


class VideoObservationIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    views: int = Field(ge=0)
    channel_median_views: int = Field(ge=1)
    published_days_ago: int = Field(default=30, ge=1)
    video_format: str = Field(default="long_form", pattern="^(long_form|shorts)$")
    source_url: str = Field(default="", max_length=1024)
    channel_id: str = Field(default="", max_length=120)
    channel_subscribers: int | None = Field(default=None, ge=0)


class NicheEvaluateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(default="general", max_length=120)
    observations: list[VideoObservationIn] = Field(min_length=1)
    estimated_competitor_saturation: float | None = Field(default=50.0, ge=0.0, le=100.0)
    local_production_feasibility: float | None = Field(default=75.0, ge=0.0, le=100.0)
    originality_potential: float | None = Field(default=70.0, ge=0.0, le=100.0)
    notes: str = Field(default="", max_length=4000)


class NicheOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    fingerprint: str
    demand_score: float
    competition_score: float
    outlier_score: float
    production_fit_score: float
    consistency_score: float
    originality_score: float
    confidence_level: str
    missing_info_json: str
    total_score: float
    status: str
    evidence_json: str
    notes: str
    created_at: datetime
    updated_at: datetime


class TopicCreate(BaseModel):
    niche_id: int | None = None
    title: str = Field(min_length=1, max_length=240)
    hook_angle: str = Field(default="", max_length=2000)
    outlier_ratio: float = Field(default=0.0, ge=0.0)
    keyword_overlap_score: float = Field(default=0.0, ge=0.0, le=100.0)
    target_format: str = Field(default="both", pattern="^(long_form|shorts|both)$")
    evidence_json: str = Field(default="{}")


class TopicOut(BaseModel):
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


# ---------------------------------------------------------------------------
# Historical Backtesting Schemas
# ---------------------------------------------------------------------------


class BacktestSyntheticCreateRequest(BaseModel):
    name: str = Field(default="Synthetic Walk-Forward Benchmark (120 Snapshots)", max_length=200)
    seed: int = 42
    n_records: int = Field(default=120, ge=20, le=2000)


class BacktestDatasetImportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    format: str = Field(default="json", pattern="^(json|csv)$")
    records: list[dict[str, Any]] = Field(default_factory=list)
    csv_text: str = ""
    is_synthetic: bool = False
    provenance_note: str = Field(default="User-imported dataset", max_length=2000)


class BacktestDatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source_type: str
    is_synthetic: bool
    record_count: int
    valid_record_count: int
    duplicate_count: int
    missing_field_count: int
    earliest_timestamp: str
    latest_timestamp: str
    provenance_note: str
    created_at: datetime


class BacktestRunRequest(BaseModel):
    dataset_id: int
    name: str = Field(default="Opportunity Radar Walk-Forward Evaluation", max_length=200)
    methodology: str = Field(default="walk_forward", pattern="^(walk_forward|time_split)$")
    train_fraction: float = Field(default=0.6, ge=0.3, le=0.85)
    n_folds: int = Field(default=4, ge=2, le=10)
    top_k: int = Field(default=5, ge=1, le=50)
    outlier_threshold: float = Field(default=2.5, ge=1.2, le=10.0)


class BacktestRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int
    name: str
    is_synthetic: bool
    methodology: str
    train_fraction: float
    top_k: int
    outlier_threshold: float
    leakage_checks_passed: bool
    metrics_json: str
    baselines_json: str
    sensitivity_json: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Research Workspace & Provenance Schemas
# ---------------------------------------------------------------------------


class SourceRecordCreate(BaseModel):
    project_id: int | None = None
    topic_id: int | None = None
    title: str = Field(min_length=1, max_length=255)
    url: str = Field(default="", max_length=1024)
    source_type: str = Field(default="article", pattern="^(article|video|dataset|official|asset|other)$")
    credibility_score: int = Field(default=80, ge=0, le=100)
    summary: str = Field(default="", max_length=4000)
    citation_key: str = Field(default="", max_length=64)
    status: str = Field(default="pending", pattern="^(pending|verified|rejected)$")
    notes: str = Field(default="", max_length=2000)


class SourceRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    topic_id: int | None
    title: str
    url: str
    source_type: str
    credibility_score: int
    summary: str
    citation_key: str
    status: str
    notes: str
    created_at: datetime


class ClaimVerificationCreate(BaseModel):
    project_id: int | None = None
    claim_text: str = Field(min_length=1, max_length=2000)
    risk_level: str = Field(default="standard", pattern="^(standard|high)$")
    status: str = Field(default="pending", pattern="^(pending|supported|unsupported|waived)$")
    source_ids: list[int] = Field(default_factory=list)
    reviewer_note: str = Field(default="", max_length=2000)


class ClaimVerificationOut(BaseModel):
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
# Script Studio, Narration, Assets, Timeline, Shorts, Thumbnails, Publishing, Analytics
# ---------------------------------------------------------------------------


class ScriptGenerateRequest(BaseModel):
    project_id: int | None = None
    topic_id: int | None = None
    title: str = Field(min_length=1, max_length=240)
    topic_summary: str = Field(default="", max_length=4000)
    script_format: str = Field(default="long_form", pattern="^(long_form|shorts)$")
    story_structure: str = Field(
        default="problem_solution",
        pattern="^(problem_solution|mystery_reveal|case_study|listicle|chronological)$",
    )


class ScriptUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=240)
    concept: str | None = None
    hook_text: str | None = None
    body_markdown: str | None = None
    cta_text: str | None = None
    scenes: list[dict[str, Any]] | None = None
    status: str | None = None


class ScriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    topic_id: int | None
    title: str
    concept: str
    script_format: str
    story_structure: str
    hook_text: str
    body_markdown: str
    cta_text: str
    scenes_json: str
    word_count: int
    estimated_duration_sec: float
    quality_score: float
    status: str
    created_at: datetime
    updated_at: datetime


class PronunciationCreate(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    phonetic_replacement: str = Field(min_length=1, max_length=200)
    language: str = Field(default="en", max_length=16)
    notes: str = Field(default="", max_length=500)


class PronunciationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term: str
    phonetic_replacement: str
    language: str
    notes: str
    created_at: datetime


class NarrationSynthesizeRequest(BaseModel):
    project_id: int | None = None
    script_id: int | None = None
    title: str = Field(default="Narration Take 1", max_length=200)
    text: str = Field(min_length=1, max_length=20000)
    voice_name: str = Field(default="", max_length=120)
    rate: int = Field(default=0, ge=-5, le=5)
    sync_offset_ms: int = Field(default=0, ge=-5000, le=5000)


class NarrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    script_id: int | None
    title: str
    engine: str
    voice_name: str
    raw_text: str
    processed_text: str
    file_path: str
    duration_seconds: float
    sample_rate: int
    sync_offset_ms: int
    word_timestamps_json: str
    created_at: datetime


class AssetRegisterRequest(BaseModel):
    project_id: int | None = None
    asset_name: str = Field(min_length=1, max_length=255)
    asset_type: str = Field(default="video", pattern="^(video|image|audio|music)$")
    file_path: str = Field(min_length=1, max_length=1024)
    source_type: str = Field(default="self_owned", max_length=64)
    source_reference: str = Field(default="", max_length=1024)
    license_terms: str = Field(default="Creator Original / All Rights Owned", max_length=255)
    attribution_text: str = Field(default="", max_length=1000)
    commercial_use_allowed: bool = True
    restrictions: str = Field(default="", max_length=1000)
    rights_verified: bool = True


class ProceduralAssetCreateRequest(BaseModel):
    project_id: int | None = None
    asset_name: str = Field(min_length=1, max_length=200)
    kind: str = Field(default="video", pattern="^(video|music)$")
    duration_sec: float = Field(default=4.0, ge=1.0, le=60.0)
    color_hex: str = Field(default="1e293b", max_length=8)


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    asset_name: str
    asset_type: str
    file_path: str
    duration_seconds: float
    width: int | None
    height: int | None
    source_type: str
    source_reference: str
    license_terms: str
    attribution_text: str
    commercial_use_allowed: bool
    restrictions: str
    rights_verified: bool
    sha256: str
    created_at: datetime


class TimelineCreateRequest(BaseModel):
    project_id: int | None = None
    script_id: int | None = None
    narration_id: int | None = None
    name: str = Field(min_length=1, max_length=200)
    aspect_ratio: str = Field(default="16:9", pattern="^(16:9|9:16)$")
    export_preset: str = Field(
        default="youtube_720p_fast",
        pattern="^(youtube_1080p|youtube_720p_fast|shorts_1080x1920|draft_preview|shorts_draft)$",
    )
    bgm_asset_id: int | None = None
    bgm_volume: float = Field(default=0.14, ge=0.0, le=1.0)
    subtitles_enabled: bool = True
    scenes: list[dict[str, Any]] = Field(min_length=1)


class TimelineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    script_id: int | None
    narration_id: int | None
    name: str
    aspect_ratio: str
    width: int
    height: int
    fps: int
    bgm_asset_id: int | None
    bgm_volume: float
    subtitles_enabled: bool
    subtitle_srt_path: str
    export_preset: str
    scenes_json: str
    output_video_path: str
    qa_report_json: str
    status: str
    created_at: datetime
    updated_at: datetime


class ShortDetectRequest(BaseModel):
    project_id: int | None = None
    source_video_path: str = Field(min_length=1, max_length=1024)
    script_id: int | None = None


class ShortRenderRequest(BaseModel):
    project_id: int | None = None
    source_video_path: str = Field(min_length=1, max_length=1024)
    title: str = Field(min_length=1, max_length=200)
    start_seconds: float = Field(default=0.0, ge=0.0)
    end_seconds: float = Field(default=10.0, gt=0.5)
    caption_text: str = Field(default="", max_length=500)
    crop_mode: str = Field(default="center", pattern="^(center|blur_pad|top_focus)$")
    fast_preview: bool = False


class ShortOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    source_video_path: str
    title: str
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    hook_score: float
    interest_reason: str
    transcript_excerpt: str
    crop_mode: str
    subtitle_srt_path: str
    output_video_path: str
    status: str
    created_at: datetime


class ThumbnailCreateRequest(BaseModel):
    project_id: int | None = None
    title: str = Field(default="Episode Thumbnail", max_length=200)
    template_name: str = Field(
        default="high_contrast_split",
        pattern="^(high_contrast_split|bold_headline|cinematic_badge|minimal_focus)$",
    )
    headline_text: str = Field(min_length=1, max_length=120)
    subheadline_text: str = Field(default="", max_length=160)
    accent_color: str = Field(default="#38bdf8", max_length=16)
    background_asset_id: int | None = None
    crop_focus: str = Field(default="center", pattern="^(center|left|right)$")


class ThumbnailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    title: str
    template_name: str
    headline_text: str
    subheadline_text: str
    accent_color: str
    background_asset_id: int | None
    crop_focus: str
    output_image_path: str
    width: int
    height: int
    created_at: datetime


class PublishPackageCreateRequest(BaseModel):
    project_id: int
    timeline_id: int | None = None
    thumbnail_id: int | None = None
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list)
    category_id: str = Field(default="27", max_length=16)
    visibility: str = Field(default="private", pattern="^(private|unlisted|public)$")
    scheduled_publish_at: str = Field(default="", max_length=64)
    contains_synthetic_media: bool = False
    video_path: str = Field(default="", max_length=1024)
    thumbnail_path: str = Field(default="", max_length=1024)
    subtitle_path: str = Field(default="", max_length=1024)


class HumanApprovalRequest(BaseModel):
    reviewer_name: str = Field(min_length=1, max_length=120)
    notes: str = Field(default="Reviewed QA, rights provenance, and metadata.", max_length=2000)


class PublishPackageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    timeline_id: int | None
    thumbnail_id: int | None
    approval_id: int | None
    title: str
    description: str
    tags_json: str
    category_id: str
    visibility: str
    scheduled_publish_at: str
    contains_synthetic_media: bool
    video_path: str
    thumbnail_path: str
    subtitle_path: str
    package_manifest_path: str
    oauth_configured: bool
    upload_status: str
    youtube_video_id: str
    created_at: datetime
    updated_at: datetime


class AnalyticsSnapshotCreate(BaseModel):
    project_id: int | None = None
    youtube_video_id: str = Field(min_length=1, max_length=64)
    video_title: str = Field(min_length=1, max_length=240)
    video_format: str = Field(default="long_form", pattern="^(long_form|shorts)$")
    topic_label: str = Field(default="general", max_length=120)
    views: int = Field(default=0, ge=0)
    watch_time_hours: float = Field(default=0.0, ge=0.0)
    avg_view_duration_sec: float = Field(default=0.0, ge=0.0)
    avg_percentage_viewed: float | None = Field(default=None, ge=0.0, le=200.0)
    subscribers_gained: int = 0
    likes: int = Field(default=0, ge=0)
    comments: int = Field(default=0, ge=0)
    ctr_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    source: str = Field(default="manual_entry", max_length=32)


class AnalyticsSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    youtube_video_id: str
    video_title: str
    video_format: str
    topic_label: str
    views: int
    watch_time_hours: float
    avg_view_duration_sec: float
    avg_percentage_viewed: float | None
    subscribers_gained: int
    likes: int
    comments: int
    ctr_pct: float | None
    source: str
    captured_at: datetime


# ---------------------------------------------------------------------------
# Resource Control, Multi-Agent, Cloud Sync & System Backups
# ---------------------------------------------------------------------------


class ResourceBudgetUpdate(BaseModel):
    monthly_unit_budget: float | None = Field(default=None, ge=0.0, le=10000.0)
    warning_threshold_pct: int | None = Field(default=None, ge=10, le=100)
    hard_stop_at_limit: bool | None = None
    cloud_gpu_enabled: bool | None = None
    cloud_storage_enabled: bool | None = None
    allow_private_recording_upload: bool | None = None
    cloud_storage_provider: str | None = Field(default=None, pattern="^(none|local_mirror|google_drive)$")
    cloud_storage_target: str | None = Field(default=None, max_length=1024)


class ColabBundleRequest(BaseModel):
    task_type: str = Field(default="whisper_batch_transcription", max_length=64)
    manifest_items: list[str] = Field(default_factory=list)


class AgentExecuteRequest(BaseModel):
    role: str = Field(min_length=1, max_length=64)
    task_summary: str = Field(min_length=1, max_length=255)
    payload: dict[str, Any] = Field(default_factory=dict)
    project_id: int | None = None
    use_cache: bool = True
    requested_estimated_units: float | None = Field(default=None, ge=0.0)


class AgentExecutionRunOut(BaseModel):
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
    local_path: str = Field(min_length=1, max_length=1024)
    category: str = Field(
        pattern="^(original_media|research_assets|generated_videos|thumbnails|project_backups|publishing_packages)$"
    )
    project_id: int | None = None
    user_approved: bool = False
    conflict_policy: str = Field(
        default="keep_both",
        pattern="^(skip|keep_both|overwrite_remote|prefer_newer)$",
    )


class CloudSyncRestoreRequest(BaseModel):
    destination_path: str = Field(min_length=1, max_length=1024)


class CloudSyncRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    category: str
    local_path: str
    remote_path: str
    remote_file_id: str = ""
    conflict_policy: str = "keep_both"
    conflict_resolution: str = "none"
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


class SqliteRestoreRequest(BaseModel):
    backup_path: str = Field(min_length=1, max_length=1024)


# ---------------------------------------------------------------------------
# v1.1 Schemas: OAuth, YouTube Data API, Whisper Manager, Colab Import, Transfer & Prompt Studio
# ---------------------------------------------------------------------------


class OAuthStartRequest(BaseModel):
    redirect_uri: str = Field(default="http://127.0.0.1:8765/callback", max_length=512)
    include_upload_scope: bool = False


class OAuthCallbackRequest(BaseModel):
    code: str = Field(min_length=1, max_length=2048)
    state: str = Field(min_length=1, max_length=512)


class YouTubeAnalyticsSyncRequest(BaseModel):
    project_id: int | None = None
    start_date: str = Field(default="2026-01-01", max_length=16)
    end_date: str = Field(default="2026-12-31", max_length=16)


class YouTubeHistoricalImportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    snapshots: list[dict[str, Any]] = Field(min_length=1)
    provenance_note: str = Field(
        default="Real timestamped YouTube historical snapshots", max_length=2000
    )


class WhisperTranscribeRequest(BaseModel):
    media_path: str = Field(min_length=1, max_length=1024)
    model_size: str = Field(default="base", pattern="^(tiny|base|small|medium)$")
    language: str | None = Field(default=None, max_length=16)
    fallback_script_text: str = Field(default="", max_length=30000)


class ColabImportRequest(BaseModel):
    project_id: int | None = None
    bundle: dict[str, Any]


class ReferenceTransferTextImportRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=2_000_000)
    sanitize_pii: bool = True


class PromptTemplateCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    system_instructions: str = Field(default="", max_length=10000)
    template_body: str = Field(min_length=1, max_length=25000)
    default_values: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    is_favourite: bool = False
    change_note: str = Field(default="Created template", max_length=255)


class PromptTemplateUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    system_instructions: str | None = Field(default=None, max_length=10000)
    template_body: str | None = Field(default=None, max_length=25000)
    default_values: dict[str, Any] | None = None
    tags: list[str] | None = None
    is_favourite: bool | None = None
    change_note: str = Field(default="Manual update", max_length=255)


class PromptTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    category: str
    description: str
    system_instructions: str
    template_body: str
    variables_json: str
    default_values_json: str
    tags_json: str
    target_models_json: str
    is_favourite: bool
    is_builtin: bool
    current_version: int
    quality_score: float
    usage_count: int
    created_at: datetime
    updated_at: datetime


class PromptVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    version_number: int
    system_instructions: str
    template_body: str
    variables_json: str
    change_note: str
    created_at: datetime


class PromptPreviewRequest(BaseModel):
    template_body: str = Field(min_length=1, max_length=25000)
    system_instructions: str = Field(default="", max_length=10000)
    values: dict[str, Any] = Field(default_factory=dict)
    use_standard_defaults: bool = True


class PromptTestRequest(BaseModel):
    template_id: int | None = None
    project_id: int | None = None
    template_body: str = Field(min_length=1, max_length=25000)
    system_instructions: str = Field(default="", max_length=10000)
    values: dict[str, Any] = Field(default_factory=dict)
    target_model: str = Field(
        default="antigravity", pattern="^(antigravity|claude|codex|gemini|local)$"
    )


class PromptCompareRequest(BaseModel):
    prompt_a_title: str = Field(default="Variant A", max_length=200)
    prompt_a_body: str = Field(min_length=1, max_length=25000)
    prompt_a_system: str = Field(default="", max_length=10000)
    prompt_b_title: str = Field(default="Variant B", max_length=200)
    prompt_b_body: str = Field(min_length=1, max_length=25000)
    prompt_b_system: str = Field(default="", max_length=10000)
    values: dict[str, Any] = Field(default_factory=dict)


class PromptModelExportRequest(BaseModel):
    title: str = Field(default="Studio Prompt", max_length=200)
    template_body: str = Field(min_length=1, max_length=25000)
    system_instructions: str = Field(default="", max_length=10000)
    values: dict[str, Any] = Field(default_factory=dict)
    target_model: str = Field(
        default="antigravity", pattern="^(antigravity|claude|codex|gemini|local)$"
    )


class AgentInstructionGenerateRequest(BaseModel):
    agent_name: str = Field(min_length=1, max_length=120)
    role_summary: str = Field(min_length=1, max_length=500)
    primary_tasks: list[str] = Field(default_factory=list)
    target_platform: str = Field(
        default="antigravity", pattern="^(antigravity|claude|codex|gemini|local)$"
    )
    variables: dict[str, Any] = Field(default_factory=dict)


class PromptChainOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: str
    stages_json: str
    variables_json: str
    require_stage_approval: bool
    is_builtin: bool
    created_at: datetime
    updated_at: datetime


class PromptChainRunCreateRequest(BaseModel):
    chain_id: int
    project_id: int | None = None
    variables: dict[str, Any] = Field(default_factory=dict)


class PromptChainStageUpdateRequest(BaseModel):
    edited_output: str | None = Field(default=None, max_length=30000)
    approve_stage: bool = False
    reviewer_name: str = Field(default="", max_length=120)
    notes: str = Field(default="", max_length=2000)


class PromptChainRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chain_id: int
    project_id: int | None
    status: str
    current_stage_index: int
    variables_values_json: str
    stage_outputs_json: str
    approved_by_human: bool
    reviewer_name: str
    created_at: datetime
    updated_at: datetime


class PromptUsageLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int | None
    chain_id: int | None
    project_id: int | None
    action: str
    target_model: str
    variables_values_json: str
    rendered_prompt: str
    evaluation_score: float
    notes: str
    created_at: datetime
