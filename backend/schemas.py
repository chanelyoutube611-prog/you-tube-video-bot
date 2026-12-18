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


class EditPlanValidationRequest(BaseModel):
    """Request to validate a structured JSON Edit Decision List."""

    plan: dict[str, Any]
    require_cleared_rights: bool = True
