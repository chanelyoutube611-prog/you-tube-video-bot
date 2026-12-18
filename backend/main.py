"""FastAPI application factory and core endpoints for AI Video Studio."""

from __future__ import annotations

import json
import shutil
import sys
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.logging_config import configure_logging
from backend.schemas import (
    AgentExecuteRequest,
    AgentExecutionRunOut,
    ClaimVerificationCreate,
    ClaimVerificationOut,
    CloudSyncQueueRequest,
    CloudSyncRecordOut,
    CloudSyncRestoreRequest,
    EditPlanValidationRequest,
    JobCreate,
    JobOut,
    JobUpdate,
    LocalReferenceAnalyzeRequest,
    NicheEvaluateRequest,
    NicheOut,
    ProjectCreate,
    ProjectOut,
    ReferenceAnalysisOut,
    ReferenceInspectRequest,
    ResourceBudgetUpdate,
    SourceRecordCreate,
    SourceRecordOut,
    TopicCreate,
    TopicOut,
)
from config.doctor import read_local_hardware_snapshot, run_environment_doctor
from config.resources import build_google_ai_pro_profile
from config.settings import Settings, get_settings
from database.models import (
    AIUsageRecord,
    AgentExecutionRun,
    ClaimVerification,
    CloudSyncRecord,
    JobStatus,
    NicheCandidate,
    ProcessingJob,
    Project,
    ReferenceAnalysisRecord,
    SourceRecord,
    TopicIdea,
)
from database.session import create_session_factory, init_db
from intelligence.budget import get_budget_snapshot, get_or_create_quota_config
from intelligence.niche_discovery import VideoObservation, score_niche_opportunity
from intelligence.orchestrator import execute_agent_role, list_agent_roles
from intelligence.provider import get_ai_provider
from media.cloud_sync import (
    get_cloud_storage_status,
    queue_backup_item,
    restore_synced_item,
    run_pending_sync,
)
from video_reference_analyzer import (
    AccessReport,
    AnalysisMode,
    SkillManifestStatus,
    ValidationReport,
    compute_file_sha256,
    inspect_source,
    load_skill_manifest,
    run_local_reference_pipeline,
    validate_edit_plan,
)
from voice.interfaces import detect_local_tts_status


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
        app_instance.state.session_factory = create_session_factory(engine)
        app_instance.state.logger = logger
        logger.info("AI Video Studio backend initialized (env=%s)", app_settings.app_env)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("AI Video Studio backend shutdown complete")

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
    # Health, Environment Doctor & Skill Status
    # ------------------------------------------------------------------

    @app_instance.get("/api/health")
    def health(request: Request, db: Session = Depends(_get_db)) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        project_count = db.scalar(select(func.count()).select_from(Project)) or 0
        job_count = db.scalar(select(func.count()).select_from(ProcessingJob)) or 0
        niche_count = db.scalar(select(func.count()).select_from(NicheCandidate)) or 0
        ref_count = db.scalar(select(func.count()).select_from(ReferenceAnalysisRecord)) or 0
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
                "project_count": project_count,
                "job_count": job_count,
                "niche_count": niche_count,
                "reference_analysis_count": ref_count,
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

    @app_instance.get("/api/doctor")
    def doctor(request: Request) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        return run_environment_doctor(cfg)

    @app_instance.get("/api/skill/status", response_model=SkillManifestStatus)
    def skill_status() -> SkillManifestStatus:
        return load_skill_manifest()

    # ------------------------------------------------------------------
    # Video Reference Analyzer (URL Intake, Local Pipeline, EDL Validation)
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
                contact_sheet_path=result.contact_sheet_path,
                transcript_path="",
                evidence_types_json=json.dumps(result.evidence_types),
                confidence=result.confidence,
                recipe_json=json.dumps(result.editing_metrics),
                limitations_json=json.dumps(result.limitations),
            )
            db.add(record)
            job.status = JobStatus.COMPLETED.value
            job.stage = "completed"
            job.progress_pct = 100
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
    # Projects & Resumable Jobs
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
        if payload.error_message is not None:
            job.error_message = payload.error_message
        db.commit()
        db.refresh(job)
        return job

    # ------------------------------------------------------------------
    # Milestone 1: Evidence-Based Niche Discovery, Topics & Provenance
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
        )
        existing = db.scalar(
            select(NicheCandidate).where(NicheCandidate.fingerprint == evaluation.fingerprint)
        )
        evidence_blob = json.dumps(evaluation.to_dict(), default=str)

        if existing is not None:
            existing.demand_score = evaluation.demand_score
            existing.competition_score = evaluation.competition_score
            existing.outlier_score = evaluation.outlier_score
            existing.production_fit_score = evaluation.production_fit_score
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
            title=payload.title.strip(),
            url=payload.url.strip(),
            source_type=payload.source_type,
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
    # Google AI Pro Resource Control, Multi-Agent & Cloud Sync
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
                select(AgentExecutionRun).order_by(AgentExecutionRun.id.desc()).limit(20)
            ).all()
        )
        failed_usage = list(
            db.scalars(
                select(AIUsageRecord)
                .where(AIUsageRecord.status.in_(["failed", "blocked"]))
                .order_by(AIUsageRecord.id.desc())
                .limit(10)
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
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @app_instance.post("/api/cloud/sync/run", response_model=list[CloudSyncRecordOut])
    def cloud_sync_run(db: Session = Depends(_get_db)) -> list[CloudSyncRecord]:
        return run_pending_sync(db)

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
            return restore_synced_item(db, sync_id=sync_id, destination_path=safe_dest)
        except (FileNotFoundError, RuntimeError, IOError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return app_instance


app = create_app()
