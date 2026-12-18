"""Core reusable interface for the Video Reference Analyzer module.

Implements the narrow integration boundary defined in
`.agents/skills/video-reference-analyzer/references/architecture.md`:
- inspect_source(source) -> AccessReport
- extract_metadata(media_path) -> MediaMetadata
- sample_frames(media_path, output_dir, ...) -> FrameSet
- transcribe(media_path, ...) -> Transcript
- validate_edit_plan(plan, schema_path) -> ValidationReport
- load_skill_manifest(skill_dir) -> SkillManifestStatus
"""

from __future__ import annotations

import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from jsonschema import Draft202012Validator

from video_reference_analyzer.models import (
    AccessReport,
    FrameSet,
    MediaMetadata,
    SkillManifestStatus,
    SourcePlatform,
    Transcript,
    TranscriptSegment,
    ValidationReport,
)

DEFAULT_SKILL_FILES = (
    "SKILL.md",
    "README-INSTALL.md",
    "references/architecture.md",
    "references/analysis-report-template.md",
    "references/edit-plan.schema.json",
    "examples/example-request.md",
)

_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
}
_INSTAGRAM_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "m.instagram.com",
}
_FACEBOOK_HOSTS = {
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "fb.watch",
    "web.facebook.com",
}


def default_workspace_skill_dir() -> Path:
    """Resolve the repository's `.agents/skills/video-reference-analyzer` folder."""
    repo_root = Path(__file__).resolve().parents[3]
    return repo_root / ".agents" / "skills" / "video-reference-analyzer"


def load_skill_manifest(skill_dir: Path | str | None = None) -> SkillManifestStatus:
    """Verify all expected skill files exist and are non-empty."""
    target = Path(skill_dir) if skill_dir is not None else default_workspace_skill_dir()
    present: list[str] = []
    missing: list[str] = []
    for rel_path in DEFAULT_SKILL_FILES:
        candidate = target / rel_path
        if candidate.is_file() and candidate.stat().st_size > 0:
            present.append(rel_path)
        else:
            missing.append(rel_path)
    return SkillManifestStatus(
        skill_dir=str(target),
        installed=len(missing) == 0,
        present_files=present,
        missing_files=missing,
    )


def inspect_source(source: str, *, allow_local_path: bool = False) -> AccessReport:
    """Classify a reference URL or uploaded file and report honest access boundaries.

    Never bypasses platform login walls, DRM, private accounts, or rate limits.
    Local file paths are only checked when `allow_local_path=True`.
    """
    cleaned = source.strip()
    if not cleaned:
        return AccessReport(
            source=source,
            platform=SourcePlatform.UNKNOWN,
            is_valid=False,
            access_method="none",
            limitations=["Empty source input."],
            recommended_action="Supply a YouTube, Instagram, or Facebook URL, or upload a local video file.",
        )

    parsed = urlparse(cleaned)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        host = parsed.netloc.lower().split(":")[0]
        if host in _YOUTUBE_HOSTS:
            return AccessReport(
                source=cleaned,
                platform=SourcePlatform.YOUTUBE,
                is_valid=True,
                access_method="official_api_or_public_metadata",
                local_media_available=False,
                limitations=[
                    "Public URL does not guarantee downloadable media or full visual frame inspection.",
                    "Use official YouTube metadata/captions where authorized, or upload a permitted export for frame-level analysis.",
                ],
                recommended_action="Inspect available metadata/transcript or provide an authorized local video file for detailed visual pacing analysis.",
            )
        if host in _INSTAGRAM_HOSTS:
            return AccessReport(
                source=cleaned,
                platform=SourcePlatform.INSTAGRAM,
                is_valid=True,
                access_method="authorized_connector_or_user_export",
                local_media_available=False,
                limitations=[
                    "Instagram links are frequently login-gated or region/privacy restricted.",
                    "Do not bypass login walls, cookies, or anti-bot controls.",
                ],
                recommended_action="Provide an authorized local video export or public embed metadata for analysis.",
            )
        if host in _FACEBOOK_HOSTS:
            return AccessReport(
                source=cleaned,
                platform=SourcePlatform.FACEBOOK,
                is_valid=True,
                access_method="authorized_connector_or_user_export",
                local_media_available=False,
                limitations=[
                    "Facebook videos may require login or restrict automated access depending on audience settings.",
                    "Do not bypass platform access controls.",
                ],
                recommended_action="Provide an authorized local video export or permitted metadata for analysis.",
            )
        return AccessReport(
            source=cleaned,
            platform=SourcePlatform.UNKNOWN,
            is_valid=False,
            access_method="unsupported_url",
            limitations=[f"Unsupported URL host '{host}'."],
            recommended_action="Use a YouTube, Instagram, or Facebook URL, or upload a local video file.",
        )

    if allow_local_path:
        candidate = Path(cleaned)
        if candidate.is_file():
            return AccessReport(
                source=str(candidate),
                platform=SourcePlatform.UPLOADED_FILE,
                is_valid=True,
                access_method="local_media_tools",
                local_media_available=True,
                limitations=[],
                recommended_action="Run ffprobe metadata extraction, frame sampling, scene detection, and optional CPU transcription.",
            )
        return AccessReport(
            source=cleaned,
            platform=SourcePlatform.UPLOADED_FILE,
            is_valid=False,
            access_method="local_media_tools",
            local_media_available=False,
            limitations=["Local video file does not exist or is not accessible."],
            recommended_action="Verify the uploaded media file path inside your private media-sources directory.",
        )

    return AccessReport(
        source=cleaned,
        platform=SourcePlatform.UNKNOWN,
        is_valid=False,
        access_method="rejected",
        limitations=["Input is neither a valid http(s) URL nor an explicitly permitted local upload."],
        recommended_action="Provide a valid http(s) URL or upload a file through the local media intake flow.",
    )


def _parse_fps(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in {"0/0", "N/A"}:
        return None
    try:
        return round(float(Fraction(rate_str)), 3)
    except (ValueError, ZeroDivisionError):
        return None


def _compute_aspect_ratio(width: int | None, height: int | None) -> str | None:
    if not width or not height:
        return None
    divisor = math.gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def extract_metadata(media_path: Path | str, *, ffprobe_bin: str = "ffprobe") -> MediaMetadata:
    """Extract media metadata from a local file using ffprobe."""
    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Media file not found: {target}")

    cmd = [
        ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(target),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed (exit {result.returncode}): {result.stderr.strip()}")

    payload = json.loads(result.stdout)
    fmt = payload.get("format", {})
    streams = payload.get("streams", [])

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(video_stream["width"]) if video_stream and video_stream.get("width") else None
    height = int(video_stream["height"]) if video_stream and video_stream.get("height") else None
    fps = _parse_fps(
        video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
        if video_stream
        else None
    )

    duration = float(fmt.get("duration") or 0.0)
    size_bytes = int(fmt.get("size") or target.stat().st_size)
    bit_rate = int(fmt["bit_rate"]) if fmt.get("bit_rate") else None

    return MediaMetadata(
        file_path=str(target),
        format_name=str(fmt.get("format_name") or ""),
        duration_seconds=round(duration, 3),
        size_bytes=size_bytes,
        bit_rate=bit_rate,
        width=width,
        height=height,
        fps=fps,
        video_codec=video_stream.get("codec_name") if video_stream else None,
        audio_codec=audio_stream.get("codec_name") if audio_stream else None,
        has_audio=audio_stream is not None,
        aspect_ratio=_compute_aspect_ratio(width, height),
    )


def sample_frames(
    media_path: Path | str,
    output_dir: Path | str,
    *,
    interval_seconds: float = 1.0,
    max_frames: int = 12,
    ffmpeg_bin: str = "ffmpeg",
) -> FrameSet:
    """Extract sampled JPEG frames at a fixed interval into output_dir using FFmpeg."""
    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Media file not found: {target}")
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    if max_frames <= 0:
        raise ValueError("max_frames must be positive")

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    pattern = str(out_path / "frame_%04d.jpg")

    fps_expr = f"fps=1/{interval_seconds:g}"
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(target),
        "-vf",
        fps_expr,
        "-frames:v",
        str(max_frames),
        pattern,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg frame extraction failed (exit {result.returncode}): {result.stderr.strip()}")

    frames = sorted(str(p) for p in out_path.glob("frame_*.jpg"))
    return FrameSet(
        source_file=str(target),
        output_dir=str(out_path),
        interval_seconds=interval_seconds,
        frame_paths=frames,
        sampling_note=f"Fixed-interval sampling every {interval_seconds:g}s (max {max_frames} frames).",
    )


def transcribe(
    media_path: Path | str,
    *,
    model_size: str = "base",
    device: str = "cpu",
    compute_type: str = "int8",
    download_root: Path | str | None = None,
) -> Transcript:
    """Transcribe a local audio/video file using faster-whisper on CPU INT8."""
    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Media file not found: {target}")

    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        return Transcript(
            source_file=str(target),
            provider="unavailable",
            note=f"faster-whisper is not installed: {exc}",
        )

    model_kwargs: dict[str, Any] = {
        "device": device,
        "compute_type": compute_type,
    }
    if download_root is not None:
        Path(download_root).mkdir(parents=True, exist_ok=True)
        model_kwargs["download_root"] = str(download_root)

    model = WhisperModel(model_size, **model_kwargs)
    raw_segments, info = model.transcribe(str(target))
    segments = [
        TranscriptSegment(
            start=round(float(seg.start), 3),
            end=round(float(seg.end), 3),
            text=seg.text.strip(),
        )
        for seg in raw_segments
    ]
    full_text = " ".join(seg.text for seg in segments if seg.text).strip()
    return Transcript(
        source_file=str(target),
        language=getattr(info, "language", None),
        provider=f"faster-whisper:{model_size}:{device}:{compute_type}",
        segments=segments,
        full_text=full_text,
    )


def validate_edit_plan(
    plan: dict[str, Any],
    *,
    schema_path: Path | str | None = None,
    require_cleared_rights: bool = True,
) -> ValidationReport:
    """Validate a structured JSON Edit Decision List against edit-plan.schema.json."""
    resolved_schema = (
        Path(schema_path)
        if schema_path is not None
        else default_workspace_skill_dir() / "references" / "edit-plan.schema.json"
    )
    if not resolved_schema.is_file():
        return ValidationReport(
            valid=False,
            schema_path=str(resolved_schema),
            errors=[f"Schema file not found: {resolved_schema}"],
        )

    schema = json.loads(resolved_schema.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = [
        f"{'/'.join(str(p) for p in err.path) or '<root>'}: {err.message}"
        for err in sorted(validator.iter_errors(plan), key=lambda e: list(e.path))
    ]

    if require_cleared_rights and isinstance(plan.get("assets"), list):
        for asset in plan["assets"]:
            if isinstance(asset, dict) and asset.get("rights_status") == "not_cleared":
                asset_id = asset.get("asset_id", "<unknown>")
                errors.append(
                    f"assets/{asset_id}: rights_status is 'not_cleared'; clear rights before rendering."
                )

    return ValidationReport(
        valid=len(errors) == 0,
        schema_path=str(resolved_schema),
        errors=errors,
    )
