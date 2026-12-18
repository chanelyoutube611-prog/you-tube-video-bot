"""Typed data contracts for the Video Reference Analyzer integration boundary."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class SourcePlatform(StrEnum):
    """Supported reference video source platforms."""

    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    UPLOADED_FILE = "uploaded_file"
    UNKNOWN = "unknown"


class AnalysisMode(StrEnum):
    """Analysis depth modes supported by the video-reference-analyzer skill."""

    QUICK = "quick"
    DETAILED = "detailed"
    BOTH = "both"


class AccessReport(BaseModel):
    """Outcome of Step 1 (Intake and access assessment) without bypassing controls."""

    source: str
    platform: SourcePlatform
    is_valid: bool
    access_method: str
    local_media_available: bool = False
    limitations: list[str] = Field(default_factory=list)
    recommended_action: str = ""


class MediaMetadata(BaseModel):
    """Technical metadata extracted via local ffprobe."""

    file_path: str
    format_name: str = ""
    duration_seconds: float = 0.0
    size_bytes: int = 0
    bit_rate: int | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    has_audio: bool = False
    aspect_ratio: str | None = None


class FrameSet(BaseModel):
    """Frames sampled from a local media file via FFmpeg."""

    source_file: str
    output_dir: str
    interval_seconds: float
    frame_paths: list[str] = Field(default_factory=list)
    sampling_note: str = ""


class TranscriptSegment(BaseModel):
    """Single timestamped transcript segment."""

    start: float
    end: float
    text: str


class Transcript(BaseModel):
    """Speech transcription output (local faster-whisper or caption source)."""

    source_file: str
    language: str | None = None
    provider: str
    segments: list[TranscriptSegment] = Field(default_factory=list)
    full_text: str = ""
    note: str = ""


class ValidationReport(BaseModel):
    """Validation result for a structured JSON Edit Decision List (EDL)."""

    valid: bool
    schema_path: str
    errors: list[str] = Field(default_factory=list)


class SkillManifestStatus(BaseModel):
    """Verification status of the video-reference-analyzer Antigravity skill."""

    skill_dir: str
    installed: bool
    present_files: list[str] = Field(default_factory=list)
    missing_files: list[str] = Field(default_factory=list)
