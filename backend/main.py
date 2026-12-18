"""FastAPI application factory and unified REST API for all 16 AI Video Studio workspaces."""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import sys
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analytics.metrics import summarize_channel_analytics
from backend.logging_config import close_logging_handlers, configure_logging
from backend.schemas import (
    AgentExecuteRequest,
    AgentExecutionRunOut,
    AnalyticsSnapshotCreate,
    AnalyticsSnapshotOut,
    AssetOut,
    AssetRegisterRequest,
    BacktestDatasetImportRequest,
    BacktestDatasetOut,
    BacktestRunOut,
    BacktestRunRequest,
    BacktestSyntheticCreateRequest,
    ClaimVerificationCreate,
    ClaimVerificationOut,
    CloudSyncQueueRequest,
    CloudSyncRecordOut,
    CloudSyncRestoreRequest,
    ColabBundleRequest,
    ColabImportRequest,
    EditPlanValidationRequest,
    HumanApprovalRequest,
    JobCreate,
    JobOut,
    JobUpdate,
    LocalReferenceAnalyzeRequest,
    NarrationOut,
    NarrationSynthesizeRequest,
    NicheEvaluateRequest,
    NicheOut,
    OAuthCallbackRequest,
    OAuthStartRequest,
    ProceduralAssetCreateRequest,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    PromptChainOut,
    PromptChainRunCreateRequest,
    PromptChainRunOut,
    PromptChainStageUpdateRequest,
    PromptCompareRequest,
    PromptModelExportRequest,
    PromptPreviewRequest,
    PromptTemplateCreateRequest,
    PromptTemplateOut,
    PromptTemplateUpdateRequest,
    PromptTestRequest,
    PromptUsageLogOut,
    PromptVersionOut,
    PronunciationCreate,
    PronunciationOut,
    PublishPackageCreateRequest,
    PublishPackageOut,
    ReferenceAnalysisOut,
    ReferenceInspectRequest,
    ReferenceTransferTextImportRequest,
    ResourceBudgetUpdate,
    ScriptGenerateRequest,
    ScriptOut,
    ScriptUpdateRequest,
    ShortDetectRequest,
    ShortOut,
    ShortRenderRequest,
    SourceRecordCreate,
    SourceRecordOut,
    SqliteRestoreRequest,
    ThumbnailCreateRequest,
    ThumbnailOut,
    TimelineCreateRequest,
    TimelineOut,
    TopicCreate,
    TopicOut,
    WhisperTranscribeRequest,
    YouTubeAnalyticsSyncRequest,
    YouTubeHistoricalImportRequest,
    AgentInstructionGenerateRequest,
)
from config.doctor import read_local_hardware_snapshot, run_environment_doctor
from config.oauth import (
    ensure_valid_access_token,
    exchange_oauth_code,
    get_oauth_status,
    revoke_oauth_token,
    start_oauth_flow,
)
from config.resources import (
    build_google_ai_pro_profile,
    export_colab_batch_notebook,
    import_colab_results_bundle,
)
from config.settings import Settings, get_settings
from content.scripts import generate_structured_script, score_script_quality
from database.backup import create_sqlite_backup, list_sqlite_backups, restore_sqlite_backup
from database.models import (
    AIUsageRecord,
    AgentExecutionRun,
    AssetRightsRecord,
    BacktestDataset,
    BacktestRun,
    ChannelAnalyticsSnapshot,
    ClaimVerification,
    CloudSyncRecord,
    JobStatus,
    NarrationTrack,
    NicheCandidate,
    ProcessingJob,
    Project,
    PromptChain,
    PromptChainRun,
    PromptTemplate,
    PromptUsageLog,
    PromptVersion,
    PronunciationEntry,
    PublishApproval,
    PublishPackage,
    ReferenceAnalysisRecord,
    ScriptDocument,
    ShortClip,
    SourceRecord,
    ThumbnailDesign,
    TimelineProject,
    TopicIdea,
)
from database.session import create_session_factory, init_db
from editor.renderer import (
    EXPORT_PRESETS,
    RenderCancelledError,
    render_timeline_project,
    request_job_cancellation,
)
from intelligence.backtesting import (
    generate_synthetic_benchmark_dataset,
    parse_and_validate_dataset,
    parse_csv_dataset,
    run_historical_backtest,
)
from intelligence.budget import get_budget_snapshot, get_or_create_quota_config
from intelligence.niche_discovery import VideoObservation, score_niche_opportunity
from intelligence.orchestrator import execute_agent_role, list_agent_roles
from intelligence.provider import get_ai_provider
from media.assets import generate_procedural_studio_asset, inspect_local_asset
from media.cloud_sync import (
    get_cloud_storage_status,
    queue_backup_item,
    restore_synced_item,
    run_pending_sync,
)
from media.thumbnails import render_thumbnail
from publishing.gate import PublishApprovalGate, PublishRequest
from publishing.packages import (
    build_publish_package_manifest,
    inspect_youtube_oauth_status,
    validate_publish_metadata,
)
from publishing.youtube_api import (
    YouTubeApiClient,
    import_real_youtube_historical_dataset,
    prepare_approved_youtube_upload,
    sync_authorized_youtube_analytics,
)
from prompts import (
    BUILTIN_PROMPT_CATEGORIES,
    MODEL_PROFILES,
    STANDARD_PROMPT_VARIABLES,
    advance_or_edit_chain_stage,
    compare_prompts,
    create_or_update_template,
    evaluate_prompt_quality,
    export_prompt_for_model,
    export_prompt_library_json,
    generate_agent_instructions,
    import_prompt_library_json,
    render_prompt_template,
    restore_template_version,
    seed_builtin_prompts_and_chains,
    start_chain_run,
    test_prompt_execution,
)
from prompts.library import STANDARD_DEFAULTS
from shorts.factory import detect_short_candidates, render_vertical_short, score_short_hook
from video_reference_analyzer import (
    AccessReport,
    AnalysisMode,
    SkillManifestStatus,
    ValidationReport,
    compute_file_sha256,
    get_transfer_checklist_status,
    import_transferred_resource,
    inspect_source,
    load_skill_manifest,
    run_local_reference_pipeline,
    validate_edit_plan,
)
from voice.interfaces import detect_local_tts_status
from voice.narration import (
    estimate_sentence_timestamps,
    list_local_voices,
    probe_audio_file,
    synthesize_local_narration,
)
from voice.whisper_manager import (
    download_whisper_model,
    list_whisper_models,
    request_whisper_download_cancel,
    transcribe_long_form_media,
)


def _get_db(request: Request):
    session_factory = request.app.state.session_factory
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()


def _assert_inside_data_root(candidate: Path, data_root: Path) -> Path:
    """Prevent arbitrary filesystem reads/writes outside the configured private data root."""
    resolved = candidate.resolve()
    root_resolved = data_root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Path must be located inside DATA_ROOT ({root_resolved}).",
        ) from exc
    return resolved


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or f"upload_{uuid.uuid4().hex[:8]}"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI instance bound to the given Settings."""
    app_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        storage_paths = app_settings.ensure_storage_dirs()
        logger = configure_logging(
            level=app_settings.log_level,
            log_dir=app_settings.temp_dir / "logs",
        )
        engine = init_db(app_settings.db_path)
        app_instance.state.settings = app_settings
        app_instance.state.storage_paths = storage_paths
        app_instance.state.engine = engine
        session_factory = create_session_factory(engine)
        app_instance.state.session_factory = session_factory
        with session_factory() as startup_db:
            seed_builtin_prompts_and_chains(startup_db)
        app_instance.state.logger = logger
        logger.info("AI Video Studio backend initialized (env=%s)", app_settings.app_env)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("AI Video Studio backend shutdown complete")
            close_logging_handlers()

    app_instance = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description="Modular, local-first AI-assisted YouTube production platform (EUR 0/month).",
        lifespan=lifespan,
    )

    app_instance.add_middleware(
        CORSMiddleware,
        allow_origins=[
            app_settings.frontend_origin,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------
    # Overview, Health, Doctor & Safe Media Streaming
    # ------------------------------------------------------------------

    @app_instance.get("/api/health")
    def health(request: Request, db: Session = Depends(_get_db)) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        skill_status = load_skill_manifest()
        ai_status = asdict(get_ai_provider(cfg.ai_provider, cfg.gemini_api_key).status())
        tts_status = asdict(detect_local_tts_status())

        return {
            "status": "ok",
            "app": cfg.safe_summary(),
            "runtime": {
                "python_version": sys.version.split()[0],
                "ffmpeg_available": shutil.which(cfg.ffmpeg_bin) is not None,
                "ffprobe_available": shutil.which(cfg.ffprobe_bin) is not None,
                "sqlite_connected": True,
                "project_count": db.scalar(select(func.count()).select_from(Project)) or 0,
                "job_count": db.scalar(select(func.count()).select_from(ProcessingJob)) or 0,
                "niche_count": db.scalar(select(func.count()).select_from(NicheCandidate)) or 0,
                "reference_analysis_count": db.scalar(
                    select(func.count()).select_from(ReferenceAnalysisRecord)
                )
                or 0,
            },
            "skill": skill_status.model_dump(),
            "ai_provider": ai_status,
            "voice_tts": tts_status,
            "governance": {
                "additional_monthly_budget_eur": 0,
                "require_human_publish_approval": cfg.require_human_publish_approval,
                "allow_auto_publish": cfg.allow_auto_publish,
                "independent_project": True,
            },
        }

    @app_instance.get("/api/overview")
    def overview_dashboard(request: Request, db: Session = Depends(_get_db)) -> dict[str, Any]:
        """Real database statistics powering the Overview Dashboard (zero fake numbers)."""
        cfg: Settings = request.app.state.settings
        budget = asdict(get_budget_snapshot(db))
        analytics_sum = summarize_channel_analytics(db)
        counts = {
            "projects": db.scalar(select(func.count()).select_from(Project)) or 0,
            "niches": db.scalar(select(func.count()).select_from(NicheCandidate)) or 0,
            "topics": db.scalar(select(func.count()).select_from(TopicIdea)) or 0,
            "sources": db.scalar(select(func.count()).select_from(SourceRecord)) or 0,
            "claims": db.scalar(select(func.count()).select_from(ClaimVerification)) or 0,
            "scripts": db.scalar(select(func.count()).select_from(ScriptDocument)) or 0,
            "references": db.scalar(select(func.count()).select_from(ReferenceAnalysisRecord)) or 0,
            "assets": db.scalar(select(func.count()).select_from(AssetRightsRecord)) or 0,
            "narrations": db.scalar(select(func.count()).select_from(NarrationTrack)) or 0,
            "timelines": db.scalar(select(func.count()).select_from(TimelineProject)) or 0,
            "rendered_videos": db.scalar(
                select(func.count())
                .select_from(TimelineProject)
                .where(TimelineProject.status == "rendered")
            )
            or 0,
            "shorts": db.scalar(select(func.count()).select_from(ShortClip)) or 0,
            "thumbnails": db.scalar(select(func.count()).select_from(ThumbnailDesign)) or 0,
            "publish_packages": db.scalar(select(func.count()).select_from(PublishPackage)) or 0,
            "approved_packages": db.scalar(
                select(func.count())
                .select_from(PublishPackage)
                .where(PublishPackage.upload_status == "approved_ready")
            )
            or 0,
            "backtest_runs": db.scalar(select(func.count()).select_from(BacktestRun)) or 0,
            "agent_runs": db.scalar(select(func.count()).select_from(AgentExecutionRun)) or 0,
            "jobs": db.scalar(select(func.count()).select_from(ProcessingJob)) or 0,
        }
        return {
            "counts": counts,
            "budget": budget,
            "analytics": analytics_sum,
            "hardware": read_local_hardware_snapshot(cfg.data_root),
            "export_presets": EXPORT_PRESETS,
        }

    @app_instance.get("/api/doctor")
    def doctor(request: Request) -> dict[str, Any]:
        return run_environment_doctor(request.app.state.settings)

    @app_instance.get("/api/skill/status", response_model=SkillManifestStatus)
    def skill_status() -> SkillManifestStatus:
        return load_skill_manifest()

    @app_instance.get("/api/media/stream")
    def stream_local_media(path: str = Query(..., min_length=1), request: Request = None):
        """Safely stream rendered videos, audio, contact sheets, and thumbnails from DATA_ROOT."""
        cfg: Settings = request.app.state.settings
        safe_file = _assert_inside_data_root(Path(path), cfg.data_root)
        if not safe_file.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found.")
        media_type, _ = mimetypes.guess_type(str(safe_file))
        return FileResponse(safe_file, media_type=media_type or "application/octet-stream")

    # ------------------------------------------------------------------
    # Projects & Resumable Jobs (with Cancellation)
    # ------------------------------------------------------------------

    @app_instance.get("/api/projects", response_model=list[ProjectOut])
    def list_projects(db: Session = Depends(_get_db)) -> list[Project]:
        return list(db.scalars(select(Project).order_by(Project.id.desc())).all())

    @app_instance.post("/api/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
    def create_project(payload: ProjectCreate, db: Session = Depends(_get_db)) -> Project:
        project = Project(
            name=payload.name.strip(),
            niche=payload.niche.strip() or "undecided",
            target_format=payload.target_format,
            notes=payload.notes.strip(),
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project

    @app_instance.patch("/api/projects/{project_id}", response_model=ProjectOut)
    def update_project(
        project_id: int, payload: ProjectUpdate, db: Session = Depends(_get_db)
    ) -> Project:
        project = db.get(Project, project_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        if payload.niche is not None:
            project.niche = payload.niche.strip() or project.niche
        if payload.status is not None:
            project.status = payload.status
        if payload.workflow_stage is not None:
            project.workflow_stage = payload.workflow_stage
        if payload.selected_niche_id is not None:
            project.selected_niche_id = payload.selected_niche_id
        if payload.selected_topic_id is not None:
            project.selected_topic_id = payload.selected_topic_id
        if payload.notes is not None:
            project.notes = payload.notes
        db.commit()
        db.refresh(project)
        return project

    @app_instance.get("/api/jobs", response_model=list[JobOut])
    def list_jobs(db: Session = Depends(_get_db)) -> list[ProcessingJob]:
        return list(db.scalars(select(ProcessingJob).order_by(ProcessingJob.id.desc())).all())

    @app_instance.post("/api/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
    def create_job(payload: JobCreate, db: Session = Depends(_get_db)) -> ProcessingJob:
        if payload.project_id is not None and db.get(Project, payload.project_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project {payload.project_id} not found.",
            )
        job = ProcessingJob(
            project_id=payload.project_id,
            job_type=payload.job_type.strip(),
            stage=payload.stage.strip() or "queued",
            checkpoint_json=payload.checkpoint_json,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    @app_instance.patch("/api/jobs/{job_id}", response_model=JobOut)
    def update_job(job_id: int, payload: JobUpdate, db: Session = Depends(_get_db)) -> ProcessingJob:
        job = db.get(ProcessingJob, job_id)
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
        if payload.status is not None:
            job.status = payload.status.value
        if payload.stage is not None:
            job.stage = payload.stage
        if payload.progress_pct is not None:
            job.progress_pct = payload.progress_pct
        if payload.checkpoint_json is not None:
            job.checkpoint_json = payload.checkpoint_json
        if payload.output_path is not None:
            job.output_path = payload.output_path
        if payload.error_message is not None:
            job.error_message = payload.error_message
        db.commit()
        db.refresh(job)
        return job

    @app_instance.post("/api/jobs/{job_id}/cancel", response_model=JobOut)
    def cancel_job(job_id: int, db: Session = Depends(_get_db)) -> ProcessingJob:
        job = db.get(ProcessingJob, job_id)
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
        killed = request_job_cancellation(job_id)
        job.cancel_requested = True
        if job.status in {JobStatus.PENDING.value, JobStatus.RUNNING.value, JobStatus.PAUSED.value}:
            job.status = JobStatus.CANCELLED.value
            job.stage = "cancelled_killed_proc" if killed else "cancelled"
        db.commit()
        db.refresh(job)
        return job

    # ------------------------------------------------------------------
    # Opportunity Radar, Topics & Historical Backtesting
    # ------------------------------------------------------------------

    @app_instance.get("/api/niches", response_model=list[NicheOut])
    def list_niches(db: Session = Depends(_get_db)) -> list[NicheCandidate]:
        return list(
            db.scalars(select(NicheCandidate).order_by(NicheCandidate.total_score.desc())).all()
        )

    @app_instance.post("/api/niches/evaluate", response_model=NicheOut, status_code=status.HTTP_201_CREATED)
    def evaluate_niche(payload: NicheEvaluateRequest, db: Session = Depends(_get_db)) -> NicheCandidate:
        observations = [VideoObservation(**o.model_dump()) for o in payload.observations]
        evaluation = score_niche_opportunity(
            name=payload.name,
            category=payload.category,
            observations=observations,
            estimated_competitor_saturation=payload.estimated_competitor_saturation,
            local_production_feasibility=payload.local_production_feasibility,
            originality_potential=payload.originality_potential,
        )
        existing = db.scalar(
            select(NicheCandidate).where(NicheCandidate.fingerprint == evaluation.fingerprint)
        )
        evidence_blob = json.dumps(evaluation.to_dict(), default=str)
        missing_blob = json.dumps(evaluation.missing_information)

        if existing is not None:
            existing.demand_score = evaluation.demand_score
            existing.competition_score = evaluation.competition_score
            existing.outlier_score = evaluation.outlier_score
            existing.production_fit_score = evaluation.production_fit_score
            existing.consistency_score = evaluation.consistency_score
            existing.originality_score = evaluation.originality_score
            existing.confidence_level = evaluation.confidence_level
            existing.missing_info_json = missing_blob
            existing.total_score = evaluation.total_score
            existing.evidence_json = evidence_blob
            if payload.notes.strip():
                existing.notes = payload.notes.strip()
            db.commit()
            db.refresh(existing)
            return existing

        niche = NicheCandidate(
            name=evaluation.name,
            category=evaluation.category,
            fingerprint=evaluation.fingerprint,
            demand_score=evaluation.demand_score,
            competition_score=evaluation.competition_score,
            outlier_score=evaluation.outlier_score,
            production_fit_score=evaluation.production_fit_score,
            consistency_score=evaluation.consistency_score,
            originality_score=evaluation.originality_score,
            confidence_level=evaluation.confidence_level,
            missing_info_json=missing_blob,
            total_score=evaluation.total_score,
            evidence_json=evidence_blob,
            notes=payload.notes.strip(),
        )
        db.add(niche)
        db.commit()
        db.refresh(niche)
        return niche

    @app_instance.get("/api/topics", response_model=list[TopicOut])
    def list_topics(db: Session = Depends(_get_db)) -> list[TopicIdea]:
        return list(db.scalars(select(TopicIdea).order_by(TopicIdea.outlier_ratio.desc())).all())

    @app_instance.post("/api/topics", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
    def create_topic(payload: TopicCreate, db: Session = Depends(_get_db)) -> TopicIdea:
        if payload.niche_id is not None and db.get(NicheCandidate, payload.niche_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Niche not found.")
        topic = TopicIdea(
            niche_id=payload.niche_id,
            title=payload.title.strip(),
            hook_angle=payload.hook_angle.strip(),
            outlier_ratio=payload.outlier_ratio,
            keyword_overlap_score=payload.keyword_overlap_score,
            target_format=payload.target_format,
            evidence_json=payload.evidence_json,
        )
        db.add(topic)
        db.commit()
        db.refresh(topic)
        return topic

    @app_instance.get("/api/backtests/datasets", response_model=list[BacktestDatasetOut])
    def list_backtest_datasets(db: Session = Depends(_get_db)) -> list[BacktestDataset]:
        return list(db.scalars(select(BacktestDataset).order_by(BacktestDataset.id.desc())).all())

    @app_instance.post(
        "/api/backtests/datasets/synthetic",
        response_model=BacktestDatasetOut,
        status_code=status.HTTP_201_CREATED,
    )
    def create_synthetic_backtest_dataset(
        payload: BacktestSyntheticCreateRequest, db: Session = Depends(_get_db)
    ) -> BacktestDataset:
        generated = generate_synthetic_benchmark_dataset(
            seed=payload.seed,
            n_records=payload.n_records,
        )
        ds = BacktestDataset(
            name=payload.name.strip(),
            source_type="synthetic_benchmark",
            is_synthetic=True,
            record_count=generated["total_input_records"],
            valid_record_count=generated["valid_record_count"],
            duplicate_count=generated["duplicate_count"],
            missing_field_count=generated["missing_field_count"],
            earliest_timestamp=generated["earliest_timestamp"],
            latest_timestamp=generated["latest_timestamp"],
            records_json=json.dumps(generated["records"]),
            provenance_note=generated["provenance_note"],
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)
        return ds

    @app_instance.post(
        "/api/backtests/datasets/import",
        response_model=BacktestDatasetOut,
        status_code=status.HTTP_201_CREATED,
    )
    def import_backtest_dataset(
        payload: BacktestDatasetImportRequest, db: Session = Depends(_get_db)
    ) -> BacktestDataset:
        validated = (
            parse_csv_dataset(payload.csv_text)
            if payload.format == "csv"
            else parse_and_validate_dataset(payload.records)
        )
        if validated["valid_record_count"] < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Dataset requires at least 10 valid non-leaking snapshot records "
                    f"(got {validated['valid_record_count']}; errors: {validated['validation_errors'][:5]})."
                ),
            )
        ds = BacktestDataset(
            name=payload.name.strip(),
            source_type=f"imported_{payload.format}",
            is_synthetic=payload.is_synthetic,
            record_count=validated["total_input_records"],
            valid_record_count=validated["valid_record_count"],
            duplicate_count=validated["duplicate_count"],
            missing_field_count=validated["missing_field_count"],
            earliest_timestamp=validated["earliest_timestamp"],
            latest_timestamp=validated["latest_timestamp"],
            records_json=json.dumps(validated["records"]),
            provenance_note=payload.provenance_note.strip(),
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)
        return ds

    @app_instance.get("/api/backtests/runs", response_model=list[BacktestRunOut])
    def list_backtest_runs(db: Session = Depends(_get_db)) -> list[BacktestRun]:
        return list(db.scalars(select(BacktestRun).order_by(BacktestRun.id.desc())).all())

    @app_instance.post(
        "/api/backtests/run",
        response_model=BacktestRunOut,
        status_code=status.HTTP_201_CREATED,
    )
    def execute_backtest_run(
        payload: BacktestRunRequest, db: Session = Depends(_get_db)
    ) -> BacktestRun:
        ds = db.get(BacktestDataset, payload.dataset_id)
        if ds is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
        records = json.loads(ds.records_json)
        result = run_historical_backtest(
            records,
            is_synthetic=ds.is_synthetic,
            methodology=payload.methodology,
            train_fraction=payload.train_fraction,
            n_folds=payload.n_folds,
            top_k=payload.top_k,
            outlier_threshold=payload.outlier_threshold,
        )
        run = BacktestRun(
            dataset_id=ds.id,
            name=payload.name.strip(),
            is_synthetic=ds.is_synthetic,
            methodology=payload.methodology,
            train_fraction=payload.train_fraction,
            top_k=payload.top_k,
            outlier_threshold=payload.outlier_threshold,
            leakage_checks_passed=result["leakage_checks_passed"],
            metrics_json=json.dumps(result["metrics"]),
            baselines_json=json.dumps(result["baselines"]),
            sensitivity_json=json.dumps(result["sensitivity"]),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    # ------------------------------------------------------------------
    # Research Workspace & Provenance
    # ------------------------------------------------------------------

    @app_instance.get("/api/provenance/sources", response_model=list[SourceRecordOut])
    def list_sources(db: Session = Depends(_get_db)) -> list[SourceRecord]:
        return list(db.scalars(select(SourceRecord).order_by(SourceRecord.id.desc())).all())

    @app_instance.post(
        "/api/provenance/sources",
        response_model=SourceRecordOut,
        status_code=status.HTTP_201_CREATED,
    )
    def create_source(payload: SourceRecordCreate, db: Session = Depends(_get_db)) -> SourceRecord:
        src = SourceRecord(
            project_id=payload.project_id,
            topic_id=payload.topic_id,
            title=payload.title.strip(),
            url=payload.url.strip(),
            source_type=payload.source_type,
            credibility_score=payload.credibility_score,
            summary=payload.summary.strip(),
            citation_key=payload.citation_key.strip() or f"SRC-{uuid.uuid4().hex[:6].upper()}",
            status=payload.status,
            notes=payload.notes.strip(),
        )
        db.add(src)
        db.commit()
        db.refresh(src)
        return src

    @app_instance.get("/api/provenance/claims", response_model=list[ClaimVerificationOut])
    def list_claims(db: Session = Depends(_get_db)) -> list[ClaimVerification]:
        return list(db.scalars(select(ClaimVerification).order_by(ClaimVerification.id.desc())).all())

    @app_instance.post(
        "/api/provenance/claims",
        response_model=ClaimVerificationOut,
        status_code=status.HTTP_201_CREATED,
    )
    def create_claim(
        payload: ClaimVerificationCreate, db: Session = Depends(_get_db)
    ) -> ClaimVerification:
        if payload.status == "supported":
            verified = set(
                db.scalars(
                    select(SourceRecord.id).where(
                        SourceRecord.id.in_(payload.source_ids or [-1]),
                        SourceRecord.status == "verified",
                    )
                ).all()
            )
            if not verified:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A 'supported' claim must link to at least one verified SourceRecord.",
                )
        if payload.status == "waived" and not payload.reviewer_note.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A 'waived' claim requires a non-empty reviewer_note.",
            )
        claim = ClaimVerification(
            project_id=payload.project_id,
            claim_text=payload.claim_text.strip(),
            risk_level=payload.risk_level,
            status=payload.status,
            source_ids_json=json.dumps(payload.source_ids),
            reviewer_note=payload.reviewer_note.strip(),
        )
        db.add(claim)
        db.commit()
        db.refresh(claim)
        return claim

    # ------------------------------------------------------------------
    # Script Studio
    # ------------------------------------------------------------------

    @app_instance.get("/api/scripts", response_model=list[ScriptOut])
    def list_scripts(db: Session = Depends(_get_db)) -> list[ScriptDocument]:
        return list(db.scalars(select(ScriptDocument).order_by(ScriptDocument.id.desc())).all())

    @app_instance.post("/api/scripts/generate", response_model=ScriptOut, status_code=status.HTTP_201_CREATED)
    def generate_script_endpoint(
        payload: ScriptGenerateRequest, db: Session = Depends(_get_db)
    ) -> ScriptDocument:
        verified_titles = list(
            db.scalars(
                select(SourceRecord.title).where(
                    SourceRecord.status == "verified",
                    (SourceRecord.project_id == payload.project_id)
                    if payload.project_id is not None
                    else True,
                )
            ).all()
        )
        draft = generate_structured_script(
            title=payload.title,
            topic_summary=payload.topic_summary,
            script_format=payload.script_format,
            story_structure=payload.story_structure,
            source_Lock_titles=verified_titles,
        )
        doc = ScriptDocument(
            project_id=payload.project_id,
            topic_id=payload.topic_id,
            title=draft["title"],
            concept=draft["concept"],
            script_format=draft["script_format"],
            story_structure=draft["story_structure"],
            hook_text=draft["hook_text"],
            body_markdown=draft["body_markdown"],
            cta_text=draft["cta_text"],
            scenes_json=json.dumps(draft["scenes"]),
            word_count=draft["word_count"],
            estimated_duration_sec=draft["estimated_duration_sec"],
            quality_score=draft["quality_score"],
            status="draft",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    @app_instance.patch("/api/scripts/{script_id}", response_model=ScriptOut)
    def update_script_endpoint(
        script_id: int, payload: ScriptUpdateRequest, db: Session = Depends(_get_db)
    ) -> ScriptDocument:
        doc = db.get(ScriptDocument, script_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Script not found.")
        if payload.title is not None:
            doc.title = payload.title.strip() or doc.title
        if payload.concept is not None:
            doc.concept = payload.concept
        if payload.hook_text is not None:
            doc.hook_text = payload.hook_text
        if payload.body_markdown is not None:
            doc.body_markdown = payload.body_markdown
        if payload.cta_text is not None:
            doc.cta_text = payload.cta_text
        if payload.scenes is not None:
            doc.scenes_json = json.dumps(payload.scenes)
        if payload.status is not None:
            doc.status = payload.status

        scenes_list = json.loads(doc.scenes_json or "[]")
        scored = score_script_quality(
            doc.hook_text,
            scenes_list,
            doc.cta_text,
            script_format=doc.script_format,
        )
        doc.word_count = scored["word_count"]
        doc.estimated_duration_sec = scored["estimated_duration_sec"]
        doc.quality_score = scored["quality_score"]
        db.commit()
        db.refresh(doc)
        return doc

    # ------------------------------------------------------------------
    # Video Reference Analyzer (URL Intake, File Upload & Local Pipeline)
    # ------------------------------------------------------------------

    @app_instance.post("/api/reference/inspect", response_model=AccessReport)
    def reference_inspect(payload: ReferenceInspectRequest) -> AccessReport:
        return inspect_source(payload.source, allow_local_path=False)

    @app_instance.post("/api/reference/validate-edit-plan", response_model=ValidationReport)
    def reference_validate_edit_plan(payload: EditPlanValidationRequest) -> ValidationReport:
        return validate_edit_plan(
            payload.plan,
            require_cleared_rights=payload.require_cleared_rights,
        )

    @app_instance.get("/api/references", response_model=list[ReferenceAnalysisOut])
    def list_reference_analyses(db: Session = Depends(_get_db)) -> list[ReferenceAnalysisRecord]:
        return list(
            db.scalars(
                select(ReferenceAnalysisRecord).order_by(ReferenceAnalysisRecord.id.desc())
            ).all()
        )

    @app_instance.post("/api/references/upload")
    async def upload_reference_video(
        file: UploadFile = File(...),
        request: Request = None,
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        dest_dir = cfg.media_sources_dir / "references"
        dest_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"{uuid.uuid4().hex[:8]}_{_safe_filename(file.filename or 'reference.mp4')}"
        dest_path = dest_dir / safe_name
        with dest_path.open("wb") as fout:
            while chunk := await file.read(1024 * 1024):
                fout.write(chunk)
        return {"file_path": str(dest_path.resolve()), "size_bytes": dest_path.stat().st_size}

    @app_instance.post(
        "/api/references/analyze-local",
        response_model=ReferenceAnalysisOut,
        status_code=status.HTTP_201_CREATED,
    )
    def analyze_local_reference(
        payload: LocalReferenceAnalyzeRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> ReferenceAnalysisRecord:
        cfg: Settings = request.app.state.settings
        safe_path = _assert_inside_data_root(Path(payload.file_path), cfg.data_root)
        if not safe_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Local media file not found: {safe_path}",
            )

        file_hash = compute_file_sha256(safe_path)
        if payload.use_cache:
            cached = db.scalar(
                select(ReferenceAnalysisRecord)
                .where(
                    ReferenceAnalysisRecord.source_hash == file_hash,
                    ReferenceAnalysisRecord.mode == payload.mode,
                )
                .order_by(ReferenceAnalysisRecord.id.desc())
            )
            if cached is not None:
                return cached

        job = ProcessingJob(
            project_id=payload.project_id,
            job_type="reference_analysis",
            status=JobStatus.RUNNING.value,
            stage="local_media_pipeline",
            progress_pct=15,
            checkpoint_json=json.dumps({"source_hash": file_hash, "mode": payload.mode}),
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        try:
            result = run_local_reference_pipeline(
                safe_path,
                cfg.temp_dir / "reference_runs",
                mode=AnalysisMode(payload.mode),
                enable_whisper=payload.enable_whisper,
                whisper_model_dir=cfg.whisper_model_dir,
                ffmpeg_bin=cfg.ffmpeg_bin,
                ffprobe_bin=cfg.ffprobe_bin,
            )
            record = ReferenceAnalysisRecord(
                project_id=payload.project_id,
                source=str(safe_path),
                platform="uploaded_file",
                source_hash=result.source_hash,
                mode=result.mode.value,
                access_method="local_media_tools",
                metadata_json=result.metadata.model_dump_json(),
                scenes_json=json.dumps([s.model_dump() for s in result.scenes]),
                pacing_json=json.dumps(result.pacing_observations),
                techniques_json=json.dumps(result.editing_techniques),
                transcript_text=result.transcript_text,
                contact_sheet_path=result.contact_sheet_path,
                transcript_path="",
                report_markdown=result.report_markdown,
                blueprint_json=json.dumps(result.production_blueprint),
                evidence_types_json=json.dumps(result.evidence_types),
                confidence=result.confidence,
                recipe_json=json.dumps(result.reusable_recipe),
                limitations_json=json.dumps(result.limitations),
            )
            db.add(record)
            job.status = JobStatus.COMPLETED.value
            job.stage = "completed"
            job.progress_pct = 100
            job.output_path = result.contact_sheet_path
            job.checkpoint_json = json.dumps(
                {"source_hash": result.source_hash, "scenes": len(result.scenes)}
            )
            db.commit()
            db.refresh(record)
            return record
        except Exception as exc:
            job.status = JobStatus.FAILED.value
            job.error_message = str(exc)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Local reference pipeline failed: {exc}",
            ) from exc

    # ------------------------------------------------------------------
    # Asset Library
    # ------------------------------------------------------------------

    @app_instance.get("/api/assets", response_model=list[AssetOut])
    def list_assets(db: Session = Depends(_get_db)) -> list[AssetRightsRecord]:
        return list(db.scalars(select(AssetRightsRecord).order_by(AssetRightsRecord.id.desc())).all())

    @app_instance.post("/api/assets/register", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
    def register_asset(
        payload: AssetRegisterRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> AssetRightsRecord:
        cfg: Settings = request.app.state.settings
        safe_file = _assert_inside_data_root(Path(payload.file_path), cfg.data_root)
        info = inspect_local_asset(safe_file, asset_type=payload.asset_type)
        rec = AssetRightsRecord(
            project_id=payload.project_id,
            asset_name=payload.asset_name.strip(),
            asset_type=info["asset_type"],
            file_path=str(safe_file),
            duration_seconds=info["duration_seconds"],
            width=info["width"],
            height=info["height"],
            source_type=payload.source_type,
            source_reference=payload.source_reference,
            license_terms=payload.license_terms,
            attribution_text=payload.attribution_text,
            commercial_use_allowed=payload.commercial_use_allowed,
            restrictions=payload.restrictions,
            rights_verified=payload.rights_verified,
            sha256=info["sha256"],
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    @app_instance.post("/api/assets/upload", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
    async def upload_asset(
        file: UploadFile = File(...),
        asset_name: str = Form("Uploaded Asset"),
        asset_type: str = Form(""),
        source_type: str = Form("self_owned"),
        license_terms: str = Form("Creator Owned"),
        attribution_text: str = Form(""),
        commercial_use_allowed: bool = Form(True),
        rights_verified: bool = Form(True),
        project_id: int | None = Form(None),
        request: Request = None,
        db: Session = Depends(_get_db),
    ) -> AssetRightsRecord:
        cfg: Settings = request.app.state.settings
        dest_dir = cfg.media_sources_dir / "library"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / f"{uuid.uuid4().hex[:8]}_{_safe_filename(file.filename or 'asset.bin')}"
        with dest_path.open("wb") as fout:
            while chunk := await file.read(1024 * 1024):
                fout.write(chunk)
        info = inspect_local_asset(dest_path, asset_type=asset_type)
        rec = AssetRightsRecord(
            project_id=project_id,
            asset_name=asset_name.strip() or dest_path.name,
            asset_type=info["asset_type"],
            file_path=str(dest_path.resolve()),
            duration_seconds=info["duration_seconds"],
            width=info["width"],
            height=info["height"],
            source_type=source_type,
            source_reference="local_upload",
            license_terms=license_terms,
            attribution_text=attribution_text,
            commercial_use_allowed=commercial_use_allowed,
            restrictions="",
            rights_verified=rights_verified,
            sha256=info["sha256"],
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    @app_instance.post(
        "/api/assets/generate-procedural",
        response_model=AssetOut,
        status_code=status.HTTP_201_CREATED,
    )
    def create_procedural_asset(
        payload: ProceduralAssetCreateRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> AssetRightsRecord:
        cfg: Settings = request.app.state.settings
        out_path = generate_procedural_studio_asset(
            cfg.media_sources_dir / "procedural",
            kind=payload.kind,
            name_slug=f"{payload.asset_name}_{uuid.uuid4().hex[:6]}",
            duration_sec=payload.duration_sec,
            color_hex=payload.color_hex,
            ffmpeg_bin=cfg.ffmpeg_bin,
        )
        info = inspect_local_asset(out_path, asset_type=payload.kind)
        rec = AssetRightsRecord(
            project_id=payload.project_id,
            asset_name=payload.asset_name.strip(),
            asset_type=info["asset_type"],
            file_path=str(out_path.resolve()),
            duration_seconds=info["duration_seconds"],
            width=info["width"],
            height=info["height"],
            source_type="procedural",
            source_reference="ai_video_studio_ffmpeg_generator",
            license_terms="100% Creator Owned Procedural Media (CC0/Self-Owned)",
            attribution_text="None required",
            commercial_use_allowed=True,
            restrictions="None",
            rights_verified=True,
            sha256=info["sha256"],
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    # ------------------------------------------------------------------
    # AI Narration Studio
    # ------------------------------------------------------------------

    @app_instance.get("/api/narration/voices")
    def get_narration_voices() -> list[dict[str, str]]:
        return list_local_voices()

    @app_instance.get("/api/narration/pronunciations", response_model=list[PronunciationOut])
    def list_pronunciations(db: Session = Depends(_get_db)) -> list[PronunciationEntry]:
        return list(
            db.scalars(select(PronunciationEntry).order_by(PronunciationEntry.term.asc())).all()
        )

    @app_instance.post(
        "/api/narration/pronunciations",
        response_model=PronunciationOut,
        status_code=status.HTTP_201_CREATED,
    )
    def upsert_pronunciation(
        payload: PronunciationCreate, db: Session = Depends(_get_db)
    ) -> PronunciationEntry:
        existing = db.scalar(
            select(PronunciationEntry).where(PronunciationEntry.term == payload.term.strip())
        )
        if existing is not None:
            existing.phonetic_replacement = payload.phonetic_replacement.strip()
            existing.language = payload.language
            existing.notes = payload.notes
            db.commit()
            db.refresh(existing)
            return existing
        entry = PronunciationEntry(
            term=payload.term.strip(),
            phonetic_replacement=payload.phonetic_replacement.strip(),
            language=payload.language,
            notes=payload.notes,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry

    @app_instance.get("/api/narration/tracks", response_model=list[NarrationOut])
    def list_narration_tracks(db: Session = Depends(_get_db)) -> list[NarrationTrack]:
        return list(db.scalars(select(NarrationTrack).order_by(NarrationTrack.id.desc())).all())

    @app_instance.post(
        "/api/narration/synthesize",
        response_model=NarrationOut,
        status_code=status.HTTP_201_CREATED,
    )
    def synthesize_narration_endpoint(
        payload: NarrationSynthesizeRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> NarrationTrack:
        cfg: Settings = request.app.state.settings
        lexicon = [
            (p.term, p.phonetic_replacement)
            for p in db.scalars(select(PronunciationEntry)).all()
        ]
        out_wav = cfg.renders_dir / "narration" / f"narration_{uuid.uuid4().hex[:10]}.wav"
        result = synthesize_local_narration(
            payload.text,
            out_wav,
            temp_dir=cfg.temp_dir / "tts",
            voice_name=payload.voice_name,
            rate=payload.rate,
            pronunciation_entries=lexicon,
            ffmpeg_bin=cfg.ffmpeg_bin,
            ffprobe_bin=cfg.ffprobe_bin,
        )
        track = NarrationTrack(
            project_id=payload.project_id,
            script_id=payload.script_id,
            title=payload.title.strip(),
            engine=result["engine"],
            voice_name=result["voice_name"],
            raw_text=result["raw_text"],
            processed_text=result["processed_text"],
            file_path=result["file_path"],
            duration_seconds=result["duration_seconds"],
            sample_rate=result["sample_rate"],
            sync_offset_ms=payload.sync_offset_ms,
            word_timestamps_json=json.dumps(result["segments"]),
        )
        db.add(track)
        db.commit()
        db.refresh(track)
        return track

    @app_instance.post(
        "/api/narration/upload",
        response_model=NarrationOut,
        status_code=status.HTTP_201_CREATED,
    )
    async def upload_personal_narration(
        file: UploadFile = File(...),
        title: str = Form("Imported Personal Recording"),
        transcript_text: str = Form(""),
        sync_offset_ms: int = Form(0),
        project_id: int | None = Form(None),
        script_id: int | None = Form(None),
        request: Request = None,
        db: Session = Depends(_get_db),
    ) -> NarrationTrack:
        cfg: Settings = request.app.state.settings
        rec_dir = cfg.recordings_dir
        rec_dir.mkdir(parents=True, exist_ok=True)
        dest = rec_dir / f"rec_{uuid.uuid4().hex[:8]}_{_safe_filename(file.filename or 'voice.wav')}"
        with dest.open("wb") as fout:
            while chunk := await file.read(1024 * 1024):
                fout.write(chunk)
        probe = probe_audio_file(dest, ffprobe_bin=cfg.ffprobe_bin)
        segs = (
            estimate_sentence_timestamps(
                transcript_text, probe["duration_seconds"], sync_offset_ms=sync_offset_ms
            )
            if transcript_text.strip()
            else []
        )
        track = NarrationTrack(
            project_id=project_id,
            script_id=script_id,
            title=title.strip(),
            engine="imported_recording",
            voice_name="creator_self",
            raw_text=transcript_text,
            processed_text=transcript_text,
            file_path=str(dest.resolve()),
            duration_seconds=probe["duration_seconds"],
            sample_rate=probe["sample_rate"],
            sync_offset_ms=sync_offset_ms,
            word_timestamps_json=json.dumps(segs),
        )
        db.add(track)
        db.commit()
        db.refresh(track)
        return track

    # ------------------------------------------------------------------
    # Video Production Studio (Timelines & FFmpeg Rendering)
    # ------------------------------------------------------------------

    @app_instance.get("/api/timelines", response_model=list[TimelineOut])
    def list_timelines(db: Session = Depends(_get_db)) -> list[TimelineProject]:
        return list(db.scalars(select(TimelineProject).order_by(TimelineProject.id.desc())).all())

    @app_instance.post("/api/timelines", response_model=TimelineOut, status_code=status.HTTP_201_CREATED)
    def create_timeline(payload: TimelineCreateRequest, db: Session = Depends(_get_db)) -> TimelineProject:
        preset = EXPORT_PRESETS[payload.export_preset]
        w, h = int(preset["width"]), int(preset["height"])
        if payload.aspect_ratio == "9:16" and w > h:
            w, h = h, w
        elif payload.aspect_ratio == "16:9" and h > w:
            w, h = h, w

        # Resolve and enforce asset rights on every referenced asset_id
        enriched_scenes: list[dict[str, Any]] = []
        for sc in payload.scenes:
            scene_copy = dict(sc)
            aid = scene_copy.get("asset_id")
            if aid is not None and str(aid).strip() != "":
                asset = db.get(AssetRightsRecord, int(aid))
                if asset is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Referenced asset_id {aid} not found.",
                    )
                if not asset.rights_verified:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Asset '{asset.asset_name}' (#{asset.id}) does not have verified rights.",
                    )
                scene_copy["asset_path"] = asset.file_path
                scene_copy["asset_type"] = asset.asset_type
            enriched_scenes.append(scene_copy)

        if payload.bgm_asset_id is not None:
            bgm = db.get(AssetRightsRecord, payload.bgm_asset_id)
            if bgm is None or not bgm.rights_verified:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Background music asset must exist and have verified rights.",
                )

        tl = TimelineProject(
            project_id=payload.project_id,
            script_id=payload.script_id,
            narration_id=payload.narration_id,
            name=payload.name.strip(),
            aspect_ratio=payload.aspect_ratio,
            width=w,
            height=h,
            fps=int(preset["fps"]),
            bgm_asset_id=payload.bgm_asset_id,
            bgm_volume=payload.bgm_volume,
            subtitles_enabled=payload.subtitles_enabled,
            export_preset=payload.export_preset,
            scenes_json=json.dumps(enriched_scenes),
            status="ready_to_render",
        )
        db.add(tl)
        db.commit()
        db.refresh(tl)
        return tl

    @app_instance.post("/api/timelines/{timeline_id}/render", response_model=TimelineOut)
    def render_timeline_endpoint(
        timeline_id: int,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> TimelineProject:
        cfg: Settings = request.app.state.settings
        tl = db.get(TimelineProject, timeline_id)
        if tl is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timeline not found.")

        narr_path = None
        narr_offset = 0
        if tl.narration_id is not None:
            narr = db.get(NarrationTrack, tl.narration_id)
            if narr and Path(narr.file_path).is_file():
                narr_path = narr.file_path
                narr_offset = narr.sync_offset_ms

        bgm_path = None
        if tl.bgm_asset_id is not None:
            bgm = db.get(AssetRightsRecord, tl.bgm_asset_id)
            if bgm and Path(bgm.file_path).is_file():
                bgm_path = bgm.file_path

        job = ProcessingJob(
            project_id=tl.project_id,
            job_type="timeline_render",
            status=JobStatus.RUNNING.value,
            stage="ffmpeg_rendering",
            progress_pct=20,
            checkpoint_json=json.dumps({"timeline_id": tl.id, "preset": tl.export_preset}),
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        out_mp4 = cfg.renders_dir / "videos" / f"timeline_{tl.id:04d}_{uuid.uuid4().hex[:6]}.mp4"
        try:
            result = render_timeline_project(
                scenes=json.loads(tl.scenes_json),
                output_mp4=out_mp4,
                temp_root=cfg.temp_dir / "renders",
                export_preset=tl.export_preset,
                aspect_ratio=tl.aspect_ratio,
                width=tl.width,
                height=tl.height,
                fps=tl.fps,
                narration_audio_path=narr_path,
                narration_sync_offset_ms=narr_offset,
                bgm_audio_path=bgm_path,
                bgm_volume=tl.bgm_volume,
                subtitles_enabled=tl.subtitles_enabled,
                encoder_preference=cfg.video_encoder_preference,
                job_id=job.id,
                ffmpeg_bin=cfg.ffmpeg_bin,
                ffprobe_bin=cfg.ffprobe_bin,
            )
            tl.output_video_path = result["output_video_path"]
            tl.subtitle_srt_path = result["subtitle_srt_path"]
            tl.qa_report_json = json.dumps(result["qa_report"])
            tl.status = "rendered" if result["qa_report"]["passed"] else "qa_warning"

            job.status = JobStatus.COMPLETED.value
            job.stage = "qa_verified"
            job.progress_pct = 100
            job.output_path = result["output_video_path"]
            db.commit()
            db.refresh(tl)
            return tl
        except RenderCancelledError as exc:
            tl.status = "cancelled"
            job.status = JobStatus.CANCELLED.value
            job.error_message = str(exc)
            db.commit()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        except Exception as exc:
            tl.status = "failed"
            job.status = JobStatus.FAILED.value
            job.error_message = str(exc)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Timeline render failed: {exc}",
            ) from exc

    # ------------------------------------------------------------------
    # Shorts Factory & Thumbnail Studio
    # ------------------------------------------------------------------

    @app_instance.get("/api/shorts", response_model=list[ShortOut])
    def list_shorts(db: Session = Depends(_get_db)) -> list[ShortClip]:
        return list(db.scalars(select(ShortClip).order_by(ShortClip.id.desc())).all())

    @app_instance.post("/api/shorts/detect")
    def detect_shorts_endpoint(
        payload: ShortDetectRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> list[dict[str, Any]]:
        cfg: Settings = request.app.state.settings
        safe_src = _assert_inside_data_root(Path(payload.source_video_path), cfg.data_root)
        scenes = None
        if payload.script_id is not None:
            sc_doc = db.get(ScriptDocument, payload.script_id)
            if sc_doc:
                scenes = json.loads(sc_doc.scenes_json or "[]")
        return detect_short_candidates(safe_src, scenes=scenes, ffprobe_bin=cfg.ffprobe_bin)

    @app_instance.post("/api/shorts/render", response_model=ShortOut, status_code=status.HTTP_201_CREATED)
    def render_short_endpoint(
        payload: ShortRenderRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> ShortClip:
        cfg: Settings = request.app.state.settings
        safe_src = _assert_inside_data_root(Path(payload.source_video_path), cfg.data_root)
        out_mp4 = cfg.renders_dir / "shorts" / f"short_{uuid.uuid4().hex[:8]}.mp4"
        w, h = (360, 640) if payload.fast_preview else (720, 1280)

        res = render_vertical_short(
            safe_src,
            out_mp4,
            temp_root=cfg.temp_dir / "shorts",
            start_seconds=payload.start_seconds,
            end_seconds=payload.end_seconds,
            title_overlay=payload.title,
            caption_text=payload.caption_text or payload.title,
            crop_mode=payload.crop_mode,
            width=w,
            height=h,
            ffmpeg_bin=cfg.ffmpeg_bin,
            ffprobe_bin=cfg.ffprobe_bin,
        )
        h_score, reason = score_short_hook(
            payload.caption_text or payload.title,
            res["duration_seconds"],
        )
        clip = ShortClip(
            project_id=payload.project_id,
            source_video_path=str(safe_src),
            title=payload.title.strip(),
            start_seconds=payload.start_seconds,
            end_seconds=payload.end_seconds,
            duration_seconds=res["duration_seconds"],
            hook_score=h_score,
            interest_reason=reason,
            transcript_excerpt=payload.caption_text or payload.title,
            crop_mode=payload.crop_mode,
            subtitle_srt_path=res["subtitle_srt_path"],
            output_video_path=res["output_video_path"],
            status="rendered" if res["decode_ok"] else "qa_warning",
        )
        db.add(clip)
        db.commit()
        db.refresh(clip)
        return clip

    @app_instance.get("/api/thumbnails", response_model=list[ThumbnailOut])
    def list_thumbnails(db: Session = Depends(_get_db)) -> list[ThumbnailDesign]:
        return list(db.scalars(select(ThumbnailDesign).order_by(ThumbnailDesign.id.desc())).all())

    @app_instance.post(
        "/api/thumbnails/render",
        response_model=ThumbnailOut,
        status_code=status.HTTP_201_CREATED,
    )
    def render_thumbnail_endpoint(
        payload: ThumbnailCreateRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> ThumbnailDesign:
        cfg: Settings = request.app.state.settings
        bg_path = None
        if payload.background_asset_id is not None:
            asset = db.get(AssetRightsRecord, payload.background_asset_id)
            if asset is None or not asset.rights_verified:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Background image asset must exist and have verified rights.",
                )
            bg_path = asset.file_path

        out_png = cfg.renders_dir / "thumbnails" / f"thumb_{uuid.uuid4().hex[:8]}.png"
        rendered = render_thumbnail(
            out_png,
            headline_text=payload.headline_text,
            subheadline_text=payload.subheadline_text,
            template_name=payload.template_name,
            accent_color=payload.accent_color,
            background_image_path=bg_path,
            crop_focus=payload.crop_focus,
        )
        design = ThumbnailDesign(
            project_id=payload.project_id,
            title=payload.title.strip(),
            template_name=payload.template_name,
            headline_text=payload.headline_text.strip(),
            subheadline_text=payload.subheadline_text.strip(),
            accent_color=payload.accent_color,
            background_asset_id=payload.background_asset_id,
            crop_focus=payload.crop_focus,
            output_image_path=rendered["output_image_path"],
            width=rendered["width"],
            height=rendered["height"],
        )
        db.add(design)
        db.commit()
        db.refresh(design)
        return design

    # ------------------------------------------------------------------
    # Publishing Center (Strictly Gated by Mandatory Human Approval)
    # ------------------------------------------------------------------

    @app_instance.get("/api/publishing/oauth-status")
    def publishing_oauth_status(request: Request) -> dict[str, Any]:
        return inspect_youtube_oauth_status(request.app.state.settings.data_root)

    @app_instance.get("/api/publishing/packages", response_model=list[PublishPackageOut])
    def list_publish_packages(db: Session = Depends(_get_db)) -> list[PublishPackage]:
        return list(db.scalars(select(PublishPackage).order_by(PublishPackage.id.desc())).all())

    @app_instance.post(
        "/api/publishing/packages",
        response_model=PublishPackageOut,
        status_code=status.HTTP_201_CREATED,
    )
    def create_publish_package(
        payload: PublishPackageCreateRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> PublishPackage:
        cfg: Settings = request.app.state.settings
        if db.get(Project, payload.project_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

        errors = validate_publish_metadata(
            title=payload.title,
            description=payload.description,
            tags=payload.tags,
            visibility=payload.visibility,
        )
        if errors:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="; ".join(errors))

        video_path = payload.video_path
        sub_path = payload.subtitle_path
        if payload.timeline_id is not None:
            tl = db.get(TimelineProject, payload.timeline_id)
            if tl:
                video_path = video_path or tl.output_video_path
                sub_path = sub_path or tl.subtitle_srt_path

        thumb_path = payload.thumbnail_path
        if payload.thumbnail_id is not None:
            th = db.get(ThumbnailDesign, payload.thumbnail_id)
            if th:
                thumb_path = thumb_path or th.output_image_path

        for p_str in (video_path, thumb_path, sub_path):
            if p_str:
                _assert_inside_data_root(Path(p_str), cfg.data_root)

        oauth = inspect_youtube_oauth_status(cfg.data_root)
        pkg = PublishPackage(
            project_id=payload.project_id,
            timeline_id=payload.timeline_id,
            thumbnail_id=payload.thumbnail_id,
            title=payload.title.strip(),
            description=payload.description,
            tags_json=json.dumps([t.strip() for t in payload.tags if t.strip()]),
            category_id=payload.category_id,
            visibility=payload.visibility,
            scheduled_publish_at=payload.scheduled_publish_at,
            contains_synthetic_media=payload.contains_synthetic_media,
            video_path=video_path,
            thumbnail_path=thumb_path,
            subtitle_path=sub_path,
            oauth_configured=oauth["oauth_client_secret_present"],
            upload_status="awaiting_human_approval",
        )
        db.add(pkg)
        db.commit()
        db.refresh(pkg)

        manifest_path = build_publish_package_manifest(
            cfg.renders_dir / "packages",
            package_id=pkg.id,
            project_id=pkg.project_id,
            title=pkg.title,
            description=pkg.description,
            tags=json.loads(pkg.tags_json),
            category_id=pkg.category_id,
            visibility=pkg.visibility,
            scheduled_publish_at=pkg.scheduled_publish_at,
            contains_synthetic_media=pkg.contains_synthetic_media,
            video_path=pkg.video_path,
            thumbnail_path=pkg.thumbnail_path,
            subtitle_path=pkg.subtitle_path,
            approved_by_human=False,
            approved_at=None,
        )
        pkg.package_manifest_path = manifest_path
        db.commit()
        db.refresh(pkg)
        return pkg

    @app_instance.post("/api/publishing/packages/{package_id}/approve", response_model=PublishPackageOut)
    def approve_publish_package_manually(
        package_id: int,
        payload: HumanApprovalRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> PublishPackage:
        cfg: Settings = request.app.state.settings
        pkg = db.get(PublishPackage, package_id)
        if pkg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found.")

        now = datetime.now(timezone.utc)
        approval = PublishApproval(
            project_id=pkg.project_id,
            artifact_name=Path(pkg.video_path).name if pkg.video_path else f"package_{pkg.id}.mp4",
            contains_synthetic_media=pkg.contains_synthetic_media,
            approved_by_human=True,
            approved_at=now,
            reviewer_name=payload.reviewer_name.strip(),
            notes=payload.notes.strip(),
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)

        pkg.approval_id = approval.id
        pkg.upload_status = "approved_ready"
        pkg.package_manifest_path = build_publish_package_manifest(
            cfg.renders_dir / "packages",
            package_id=pkg.id,
            project_id=pkg.project_id,
            title=pkg.title,
            description=pkg.description,
            tags=json.loads(pkg.tags_json),
            category_id=pkg.category_id,
            visibility=pkg.visibility,
            scheduled_publish_at=pkg.scheduled_publish_at,
            contains_synthetic_media=pkg.contains_synthetic_media,
            video_path=pkg.video_path,
            thumbnail_path=pkg.thumbnail_path,
            subtitle_path=pkg.subtitle_path,
            approved_by_human=True,
            approved_at=now,
            reviewer_name=approval.reviewer_name,
        )
        db.commit()
        db.refresh(pkg)
        return pkg

    @app_instance.post("/api/publishing/packages/{package_id}/dispatch")
    def verify_dispatch_gate(
        package_id: int,
        db: Session = Depends(_get_db),
    ) -> dict[str, Any]:
        """Enforces mandatory human approval gate before any upload handoff; never auto-publishes."""
        pkg = db.get(PublishPackage, package_id)
        if pkg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found.")

        approval = db.get(PublishApproval, pkg.approval_id) if pkg.approval_id else None
        gate = PublishApprovalGate()
        try:
            gate.assert_approved(
                PublishRequest(
                    project_id=pkg.project_id,
                    title=pkg.title,
                    artifact_name=Path(pkg.video_path).name if pkg.video_path else f"pkg_{pkg.id}",
                    approved_by_human=bool(approval and approval.approved_by_human),
                    approved_at=approval.approved_at if approval else None,
                )
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

        return {
            "package_id": pkg.id,
            "human_approval_verified": True,
            "manifest_path": pkg.package_manifest_path,
            "oauth_configured": pkg.oauth_configured,
            "auto_published": False,
            "next_step": (
                "Approved package ready for manual creator upload or authorized OAuth upload session."
            ),
        }

    # ------------------------------------------------------------------
    # YouTube Analytics
    # ------------------------------------------------------------------

    @app_instance.get("/api/analytics/snapshots", response_model=list[AnalyticsSnapshotOut])
    def list_analytics_snapshots(db: Session = Depends(_get_db)) -> list[ChannelAnalyticsSnapshot]:
        return list(
            db.scalars(
                select(ChannelAnalyticsSnapshot).order_by(ChannelAnalyticsSnapshot.id.desc())
            ).all()
        )

    @app_instance.post(
        "/api/analytics/snapshots",
        response_model=AnalyticsSnapshotOut,
        status_code=status.HTTP_201_CREATED,
    )
    def record_analytics_snapshot(
        payload: AnalyticsSnapshotCreate, db: Session = Depends(_get_db)
    ) -> ChannelAnalyticsSnapshot:
        snap = ChannelAnalyticsSnapshot(**payload.model_dump())
        db.add(snap)
        db.commit()
        db.refresh(snap)
        return snap

    @app_instance.get("/api/analytics/summary")
    def get_analytics_summary(db: Session = Depends(_get_db)) -> dict[str, Any]:
        return summarize_channel_analytics(db)

    # ------------------------------------------------------------------
    # Google AI Pro Resource Control, 13-Role Agents, Cloud Sync & DB Backup
    # ------------------------------------------------------------------

    @app_instance.get("/api/resources/status")
    def resource_control_status(request: Request, db: Session = Depends(_get_db)) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        budget = get_budget_snapshot(db)
        budget_dict = asdict(budget)
        pro_profile = build_google_ai_pro_profile(cfg, budget_dict)
        hardware = read_local_hardware_snapshot(cfg.data_root)
        cloud_storage = get_cloud_storage_status(db, cfg)

        recent_runs = list(
            db.scalars(
                select(AgentExecutionRun).order_by(AgentExecutionRun.id.desc()).limit(25)
            ).all()
        )
        failed_usage = list(
            db.scalars(
                select(AIUsageRecord)
                .where(AIUsageRecord.status.in_(["failed", "blocked"]))
                .order_by(AIUsageRecord.id.desc())
                .limit(15)
            ).all()
        )
        cloud_jobs = list(
            db.scalars(
                select(ProcessingJob)
                .where(ProcessingJob.job_type.like("cloud_%"))
                .order_by(ProcessingJob.id.desc())
                .limit(10)
            ).all()
        )

        return {
            "google_ai_pro": pro_profile,
            "budget": budget_dict,
            "hardware": hardware,
            "cloud_storage": cloud_storage,
            "cloud_processing_jobs": [JobOut.model_validate(j).model_dump() for j in cloud_jobs],
            "agent_roles": list_agent_roles(),
            "recent_agent_runs": [
                AgentExecutionRunOut.model_validate(r).model_dump() for r in recent_runs
            ],
            "failed_requests": [
                {
                    "id": u.id,
                    "agent_role": u.agent_role,
                    "provider": u.provider,
                    "status": u.status,
                    "error_message": u.error_message,
                    "created_at": u.created_at.isoformat(),
                }
                for u in failed_usage
            ],
        }

    @app_instance.patch("/api/resources/budget")
    def update_resource_budget(
        payload: ResourceBudgetUpdate, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        cfg = get_or_create_quota_config(db)
        if payload.monthly_unit_budget is not None:
            cfg.monthly_unit_budget = payload.monthly_unit_budget
        if payload.warning_threshold_pct is not None:
            cfg.warning_threshold_pct = payload.warning_threshold_pct
        if payload.hard_stop_at_limit is not None:
            cfg.hard_stop_at_limit = payload.hard_stop_at_limit
        if payload.cloud_gpu_enabled is not None:
            cfg.cloud_gpu_enabled = payload.cloud_gpu_enabled
        if payload.cloud_storage_enabled is not None:
            cfg.cloud_storage_enabled = payload.cloud_storage_enabled
        if payload.allow_private_recording_upload is not None:
            cfg.allow_private_recording_upload = payload.allow_private_recording_upload
        if payload.cloud_storage_provider is not None:
            cfg.cloud_storage_provider = payload.cloud_storage_provider
        if payload.cloud_storage_target is not None:
            cfg.cloud_storage_target = payload.cloud_storage_target.strip()
        db.commit()
        db.refresh(cfg)
        return asdict(get_budget_snapshot(db))

    @app_instance.post("/api/resources/colab-bundle")
    def generate_colab_bundle(
        payload: ColabBundleRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        bundle = export_colab_batch_notebook(
            cfg.renders_dir / "colab_bundles",
            task_type=payload.task_type,
            manifest_items=payload.manifest_items,
        )
        job = ProcessingJob(
            job_type=f"cloud_{payload.task_type}",
            status=JobStatus.PENDING.value,
            stage="notebook_exported_awaiting_user_run",
            progress_pct=10,
            output_path=bundle["notebook_path"],
            checkpoint_json=json.dumps(bundle),
        )
        db.add(job)
        db.commit()
        return bundle

    @app_instance.get("/api/agents/roles")
    def agents_roles() -> list[dict[str, Any]]:
        return list_agent_roles()

    @app_instance.get("/api/agents/runs", response_model=list[AgentExecutionRunOut])
    def agents_runs(db: Session = Depends(_get_db)) -> list[AgentExecutionRun]:
        return list(
            db.scalars(select(AgentExecutionRun).order_by(AgentExecutionRun.id.desc()).limit(50)).all()
        )

    @app_instance.post(
        "/api/agents/execute",
        response_model=AgentExecutionRunOut,
        status_code=status.HTTP_201_CREATED,
    )
    def agents_execute(
        payload: AgentExecuteRequest, db: Session = Depends(_get_db)
    ) -> AgentExecutionRun:
        try:
            return execute_agent_role(
                db,
                role=payload.role,
                task_summary=payload.task_summary,
                payload=payload.payload,
                project_id=payload.project_id,
                use_cache=payload.use_cache,
                requested_estimated_units=payload.requested_estimated_units,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.get("/api/cloud/status")
    def cloud_status(request: Request, db: Session = Depends(_get_db)) -> dict[str, Any]:
        return get_cloud_storage_status(db, request.app.state.settings)

    @app_instance.get("/api/cloud/sync", response_model=list[CloudSyncRecordOut])
    def cloud_sync_list(db: Session = Depends(_get_db)) -> list[CloudSyncRecord]:
        return list(
            db.scalars(select(CloudSyncRecord).order_by(CloudSyncRecord.id.desc()).limit(50)).all()
        )

    @app_instance.post(
        "/api/cloud/sync/queue",
        response_model=CloudSyncRecordOut,
        status_code=status.HTTP_201_CREATED,
    )
    def cloud_sync_queue(
        payload: CloudSyncQueueRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> CloudSyncRecord:
        cfg: Settings = request.app.state.settings
        safe_src = _assert_inside_data_root(Path(payload.local_path), cfg.data_root)
        try:
            return queue_backup_item(
                db,
                cfg,
                local_path=safe_src,
                category=payload.category,
                project_id=payload.project_id,
                user_approved=payload.user_approved,
                conflict_policy=payload.conflict_policy,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/cloud/sync/run", response_model=list[CloudSyncRecordOut])
    def cloud_sync_run(
        request: Request, db: Session = Depends(_get_db)
    ) -> list[CloudSyncRecord]:
        return run_pending_sync(db, settings=request.app.state.settings)

    @app_instance.post("/api/cloud/restore/{sync_id}")
    def cloud_sync_restore(
        sync_id: int,
        payload: CloudSyncRestoreRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        safe_dest = _assert_inside_data_root(Path(payload.destination_path), cfg.data_root)
        try:
            return restore_synced_item(
                db, sync_id=sync_id, destination_path=safe_dest, settings=cfg
            )
        except (FileNotFoundError, RuntimeError, IOError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.get("/api/system/backups")
    def system_list_backups(request: Request) -> list[dict[str, Any]]:
        cfg: Settings = request.app.state.settings
        return list_sqlite_backups(cfg.db_path.parent / "backups")

    @app_instance.post("/api/system/backups/create", status_code=status.HTTP_201_CREATED)
    def system_create_backup(request: Request) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        return create_sqlite_backup(cfg.db_path, cfg.db_path.parent / "backups")

    @app_instance.post("/api/system/backups/restore")
    def system_restore_backup(payload: SqliteRestoreRequest, request: Request) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        safe_backup = _assert_inside_data_root(Path(payload.backup_path), cfg.data_root)
        try:
            return restore_sqlite_backup(safe_backup, cfg.db_path)
        except (FileNotFoundError, RuntimeError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # v1.1 OAuth 2.0 PKCE (Google Drive & YouTube)
    # ------------------------------------------------------------------

    @app_instance.get("/api/oauth/{service}/status")
    def oauth_service_status(service: str, request: Request) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            return get_oauth_status(cfg.data_root, service)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/oauth/{service}/start")
    def oauth_service_start(
        service: str, payload: OAuthStartRequest, request: Request
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            return start_oauth_flow(
                cfg.data_root,
                service,
                redirect_uri=payload.redirect_uri,
                include_upload_scope=payload.include_upload_scope,
            )
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/oauth/{service}/callback")
    def oauth_service_callback(
        service: str, payload: OAuthCallbackRequest, request: Request
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            return exchange_oauth_code(
                cfg.data_root, service, code=payload.code, state=payload.state
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except (ValueError, FileNotFoundError, RuntimeError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/oauth/{service}/revoke")
    def oauth_service_revoke(service: str, request: Request) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            return revoke_oauth_token(cfg.data_root, service)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # v1.1 YouTube Data API v3, Analytics Sync & Real Historical Backtests
    # ------------------------------------------------------------------

    @app_instance.get("/api/youtube/channel")
    def youtube_channel_info(request: Request) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            tok = ensure_valid_access_token(cfg.data_root, "youtube")
            return YouTubeApiClient(tok).get_my_channel_info()
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/youtube/sync-analytics")
    def youtube_sync_analytics(
        payload: YouTubeAnalyticsSyncRequest,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            return sync_authorized_youtube_analytics(
                db,
                cfg.data_root,
                start_date=payload.start_date,
                end_date=payload.end_date,
                project_id=payload.project_id,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/youtube/import-historical", status_code=status.HTTP_201_CREATED)
    def youtube_import_historical(
        payload: YouTubeHistoricalImportRequest, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        try:
            return import_real_youtube_historical_dataset(
                db,
                name=payload.name,
                snapshots=payload.snapshots,
                provenance_note=payload.provenance_note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/publishing/packages/{package_id}/prepare-upload")
    def youtube_prepare_upload(
        package_id: int,
        request: Request,
        db: Session = Depends(_get_db),
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        try:
            return prepare_approved_youtube_upload(
                db, cfg.data_root, package_id=package_id, execute_remote_init=False
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # v1.1 Whisper CPU INT8 Model Manager & Long-Form Subtitles
    # ------------------------------------------------------------------

    @app_instance.get("/api/whisper/models")
    def whisper_models_list(
        request: Request, db: Session = Depends(_get_db)
    ) -> list[dict[str, Any]]:
        return list_whisper_models(db, request.app.state.settings)

    @app_instance.post("/api/whisper/models/{model_size}/download")
    def whisper_model_download(
        model_size: str, request: Request, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        try:
            return download_whisper_model(db, request.app.state.settings, model_size=model_size)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Whisper model download failed: {exc}",
            ) from exc

    @app_instance.post("/api/whisper/models/{model_size}/cancel")
    def whisper_model_cancel(model_size: str, db: Session = Depends(_get_db)) -> dict[str, Any]:
        try:
            return request_whisper_download_cancel(db, model_size)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/whisper/transcribe")
    def whisper_transcribe(
        payload: WhisperTranscribeRequest, request: Request
    ) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        safe_media = _assert_inside_data_root(Path(payload.media_path), cfg.data_root)
        try:
            return transcribe_long_form_media(
                safe_media,
                cfg,
                model_size=payload.model_size,
                language=payload.language,
                fallback_script_text=payload.fallback_script_text,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # v1.1 Colab Return-Bundle Import & Reference Resource Transfer
    # ------------------------------------------------------------------

    @app_instance.post("/api/resources/colab-import", status_code=status.HTTP_201_CREATED)
    def colab_import_results(
        payload: ColabImportRequest, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        try:
            return import_colab_results_bundle(
                db, payload.bundle, project_id=payload.project_id
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.get("/api/references/transfer-status")
    def references_transfer_status() -> dict[str, Any]:
        repo_root = Path(__file__).resolve().parents[1]
        return get_transfer_checklist_status(repo_root)

    @app_instance.post("/api/references/transfer-import", status_code=status.HTTP_201_CREATED)
    def references_transfer_import(payload: ReferenceTransferTextImportRequest) -> dict[str, Any]:
        repo_root = Path(__file__).resolve().parents[1]
        try:
            return import_transferred_resource(
                repo_root,
                filename=payload.filename,
                raw_bytes=payload.content.encode("utf-8"),
                sanitize_pii=payload.sanitize_pii,
            )
        except (ValueError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/references/transfer-upload", status_code=status.HTTP_201_CREATED)
    async def references_transfer_upload(
        file: UploadFile = File(...),
        sanitize_pii: bool = Form(True),
    ) -> dict[str, Any]:
        repo_root = Path(__file__).resolve().parents[1]
        raw = await file.read()
        try:
            return import_transferred_resource(
                repo_root,
                filename=file.filename or "",
                raw_bytes=raw,
                sanitize_pii=sanitize_pii,
            )
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # v1.1 Prompt Studio REST API
    # ------------------------------------------------------------------

    @app_instance.get("/api/prompts/metadata")
    def prompts_metadata() -> dict[str, Any]:
        return {
            "categories": BUILTIN_PROMPT_CATEGORIES,
            "standard_variables": list(STANDARD_PROMPT_VARIABLES),
            "standard_defaults": STANDARD_DEFAULTS,
            "model_profiles": list(MODEL_PROFILES.values()),
        }

    @app_instance.get("/api/prompts/templates", response_model=list[PromptTemplateOut])
    def prompts_list_templates(
        category: str | None = Query(default=None),
        search: str | None = Query(default=None),
        tag: str | None = Query(default=None),
        favourites_only: bool = Query(default=False),
        db: Session = Depends(_get_db),
    ) -> list[PromptTemplate]:
        stmt = select(PromptTemplate)
        if category:
            stmt = stmt.where(PromptTemplate.category == category)
        if favourites_only:
            stmt = stmt.where(PromptTemplate.is_favourite.is_(True))
        rows = list(
            db.scalars(
                stmt.order_by(PromptTemplate.is_favourite.desc(), PromptTemplate.category, PromptTemplate.title)
            ).all()
        )
        if search:
            q = search.strip().lower()
            rows = [
                r
                for r in rows
                if q in r.title.lower()
                or q in r.description.lower()
                or q in r.template_body.lower()
                or q in r.category.lower()
                or q in r.tags_json.lower()
            ]
        if tag:
            tq = tag.strip().lower()
            rows = [
                r
                for r in rows
                if any(tq == str(t).lower() for t in json.loads(r.tags_json or "[]"))
            ]
        return rows

    @app_instance.post(
        "/api/prompts/templates",
        response_model=PromptTemplateOut,
        status_code=status.HTTP_201_CREATED,
    )
    def prompts_create_template(
        payload: PromptTemplateCreateRequest, db: Session = Depends(_get_db)
    ) -> PromptTemplate:
        try:
            return create_or_update_template(
                db,
                title=payload.title,
                category=payload.category,
                description=payload.description,
                system_instructions=payload.system_instructions,
                template_body=payload.template_body,
                default_values=payload.default_values,
                tags=payload.tags,
                is_favourite=payload.is_favourite,
                change_note=payload.change_note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.patch("/api/prompts/templates/{template_id}", response_model=PromptTemplateOut)
    def prompts_update_template(
        template_id: int,
        payload: PromptTemplateUpdateRequest,
        db: Session = Depends(_get_db),
    ) -> PromptTemplate:
        existing = db.get(PromptTemplate, template_id)
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")
        try:
            return create_or_update_template(
                db,
                template_id=template_id,
                title=payload.title if payload.title is not None else existing.title,
                category=payload.category if payload.category is not None else existing.category,
                description=payload.description if payload.description is not None else existing.description,
                system_instructions=(
                    payload.system_instructions
                    if payload.system_instructions is not None
                    else existing.system_instructions
                ),
                template_body=(
                    payload.template_body if payload.template_body is not None else existing.template_body
                ),
                default_values=payload.default_values,
                tags=payload.tags,
                is_favourite=payload.is_favourite,
                change_note=payload.change_note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.get(
        "/api/prompts/templates/{template_id}/versions",
        response_model=list[PromptVersionOut],
    )
    def prompts_list_versions(
        template_id: int, db: Session = Depends(_get_db)
    ) -> list[PromptVersion]:
        return list(
            db.scalars(
                select(PromptVersion)
                .where(PromptVersion.template_id == template_id)
                .order_by(PromptVersion.version_number.desc())
            ).all()
        )

    @app_instance.post(
        "/api/prompts/templates/{template_id}/restore/{version_number}",
        response_model=PromptTemplateOut,
    )
    def prompts_restore_version(
        template_id: int, version_number: int, db: Session = Depends(_get_db)
    ) -> PromptTemplate:
        try:
            return restore_template_version(
                db, template_id=template_id, version_number=version_number
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app_instance.post("/api/prompts/preview")
    def prompts_preview(payload: PromptPreviewRequest) -> dict[str, Any]:
        return render_prompt_template(
            payload.template_body,
            payload.values,
            system_instructions=payload.system_instructions,
            use_standard_defaults=payload.use_standard_defaults,
        )

    @app_instance.post("/api/prompts/evaluate")
    def prompts_evaluate(payload: PromptPreviewRequest) -> dict[str, Any]:
        return evaluate_prompt_quality(
            payload.template_body, system_instructions=payload.system_instructions
        )

    @app_instance.post("/api/prompts/test")
    def prompts_test(
        payload: PromptTestRequest, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        return test_prompt_execution(
            db,
            template_body=payload.template_body,
            system_instructions=payload.system_instructions,
            values=payload.values,
            target_model=payload.target_model,
            template_id=payload.template_id,
            project_id=payload.project_id,
        )

    @app_instance.post("/api/prompts/compare")
    def prompts_compare(
        payload: PromptCompareRequest, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        res = compare_prompts(
            prompt_a_title=payload.prompt_a_title,
            prompt_a_body=payload.prompt_a_body,
            prompt_a_system=payload.prompt_a_system,
            prompt_b_title=payload.prompt_b_title,
            prompt_b_body=payload.prompt_b_body,
            prompt_b_system=payload.prompt_b_system,
            values=payload.values,
        )
        db.add(
            PromptUsageLog(
                action="compare",
                target_model="antigravity",
                variables_values_json=json.dumps(payload.values),
                rendered_prompt=f"{payload.prompt_a_title} vs {payload.prompt_b_title}",
                evaluation_score=float(
                    max(
                        res["variant_a"]["evaluation"]["total_score"],
                        res["variant_b"]["evaluation"]["total_score"],
                    )
                ),
                notes=f"Winner: {res['winner']}",
            )
        )
        db.commit()
        return res

    @app_instance.post("/api/prompts/export-model")
    def prompts_export_model(
        payload: PromptModelExportRequest, db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        res = export_prompt_for_model(
            title=payload.title,
            template_body=payload.template_body,
            system_instructions=payload.system_instructions,
            values=payload.values,
            target_model=payload.target_model,
        )
        db.add(
            PromptUsageLog(
                action="export",
                target_model=payload.target_model,
                variables_values_json=json.dumps(payload.values),
                rendered_prompt=res["exported_text"],
                evaluation_score=0.0,
                notes=f"Exported '{payload.title}' for {payload.target_model}",
            )
        )
        db.commit()
        return res

    @app_instance.post("/api/prompts/agent-instructions")
    def prompts_agent_instructions(payload: AgentInstructionGenerateRequest) -> dict[str, Any]:
        return generate_agent_instructions(
            agent_name=payload.agent_name,
            role_summary=payload.role_summary,
            primary_tasks=payload.primary_tasks,
            target_platform=payload.target_platform,
            variables=payload.variables,
        )

    @app_instance.get("/api/prompts/chains", response_model=list[PromptChainOut])
    def prompts_list_chains(db: Session = Depends(_get_db)) -> list[PromptChain]:
        return list(db.scalars(select(PromptChain).order_by(PromptChain.id.asc())).all())

    @app_instance.get("/api/prompts/chains/runs", response_model=list[PromptChainRunOut])
    def prompts_list_chain_runs(db: Session = Depends(_get_db)) -> list[PromptChainRun]:
        return list(
            db.scalars(select(PromptChainRun).order_by(PromptChainRun.id.desc()).limit(30)).all()
        )

    @app_instance.post(
        "/api/prompts/chains/runs",
        response_model=PromptChainRunOut,
        status_code=status.HTTP_201_CREATED,
    )
    def prompts_start_chain_run(
        payload: PromptChainRunCreateRequest, db: Session = Depends(_get_db)
    ) -> PromptChainRun:
        try:
            return start_chain_run(
                db,
                chain_id=payload.chain_id,
                variables=payload.variables,
                project_id=payload.project_id,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app_instance.patch(
        "/api/prompts/chains/runs/{run_id}/stages/{stage_index}",
        response_model=PromptChainRunOut,
    )
    def prompts_update_chain_stage(
        run_id: int,
        stage_index: int,
        payload: PromptChainStageUpdateRequest,
        db: Session = Depends(_get_db),
    ) -> PromptChainRun:
        try:
            return advance_or_edit_chain_stage(
                db,
                run_id=run_id,
                stage_index=stage_index,
                edited_output=payload.edited_output,
                approve_stage=payload.approve_stage,
                reviewer_name=payload.reviewer_name,
                notes=payload.notes,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.get("/api/prompts/export")
    def prompts_export_library(
        include_builtins: bool = Query(default=True), db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        return export_prompt_library_json(db, include_builtins=include_builtins)

    @app_instance.post("/api/prompts/import")
    def prompts_import_library(
        payload: dict[str, Any], db: Session = Depends(_get_db)
    ) -> dict[str, Any]:
        try:
            return import_prompt_library_json(db, payload)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.get("/api/prompts/history", response_model=list[PromptUsageLogOut])
    def prompts_usage_history(db: Session = Depends(_get_db)) -> list[PromptUsageLog]:
        return list(
            db.scalars(select(PromptUsageLog).order_by(PromptUsageLog.id.desc()).limit(60)).all()
        )

    # ------------------------------------------------------------------
    # Production Frontend Static Serving (serves built frontend/dist without Vite)
    # ------------------------------------------------------------------
    frontend_dist_dir = (Path(__file__).resolve().parents[1] / "frontend" / "dist").resolve()
    dist_index = frontend_dist_dir / "index.html"
    if dist_index.is_file():
        dist_assets = frontend_dist_dir / "assets"
        if dist_assets.is_dir():
            app_instance.mount(
                "/assets",
                StaticFiles(directory=str(dist_assets)),
                name="frontend_assets",
            )

        @app_instance.get("/", include_in_schema=False)
        def serve_spa_root() -> FileResponse:
            return FileResponse(dist_index)

        @app_instance.get("/{spa_path:path}", include_in_schema=False)
        def serve_spa_fallback(spa_path: str) -> FileResponse:
            first_seg = spa_path.split("/", 1)[0].lower()
            if first_seg in {"api", "docs", "redoc", "openapi.json"}:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
            candidate = (frontend_dist_dir / spa_path).resolve()
            try:
                candidate.relative_to(frontend_dist_dir)
                if candidate.is_file():
                    return FileResponse(candidate)
            except ValueError:
                pass
            return FileResponse(dist_index)

    return app_instance


app = create_app()
