"""FastAPI application factory and core endpoints for AI Video Studio."""

from __future__ import annotations

import shutil
import sys
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.logging_config import configure_logging
from backend.schemas import (
    EditPlanValidationRequest,
    JobCreate,
    JobOut,
    JobUpdate,
    ProjectCreate,
    ProjectOut,
    ReferenceInspectRequest,
)
from config.settings import Settings, get_settings
from database.models import ProcessingJob, Project
from database.session import create_session_factory, init_db
from intelligence.provider import get_ai_provider
from video_reference_analyzer import (
    AccessReport,
    SkillManifestStatus,
    ValidationReport,
    inspect_source,
    load_skill_manifest,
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

    @app_instance.get("/api/health")
    def health(request: Request, db: Session = Depends(_get_db)) -> dict[str, Any]:
        cfg: Settings = request.app.state.settings
        project_count = db.scalar(select(func.count()).select_from(Project)) or 0
        job_count = db.scalar(select(func.count()).select_from(ProcessingJob)) or 0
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

    @app_instance.get("/api/skill/status", response_model=SkillManifestStatus)
    def skill_status() -> SkillManifestStatus:
        return load_skill_manifest()

    @app_instance.post("/api/reference/inspect", response_model=AccessReport)
    def reference_inspect(payload: ReferenceInspectRequest) -> AccessReport:
        # Never allow arbitrary local filesystem probing from HTTP URL inputs.
        return inspect_source(payload.source, allow_local_path=False)

    @app_instance.post("/api/reference/validate-edit-plan", response_model=ValidationReport)
    def reference_validate_edit_plan(payload: EditPlanValidationRequest) -> ValidationReport:
        return validate_edit_plan(
            payload.plan,
            require_cleared_rights=payload.require_cleared_rights,
        )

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
        if payload.project_id is not None:
            exists = db.get(Project, payload.project_id)
            if exists is None:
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

    return app_instance


app = create_app()
