"""Resumable local Video Reference Analysis pipeline (PySceneDetect, Pillow contact sheets, QA).

Runs 100% locally on CPU without paid APIs or CUDA.
"""

from __future__ import annotations

import hashlib
import math
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image
from pydantic import BaseModel, Field

from video_reference_analyzer.analyzer import extract_metadata, inspect_source, sample_frames, transcribe
from video_reference_analyzer.models import AnalysisMode, FrameSet, MediaMetadata


class SceneBoundary(BaseModel):
    """Detected scene interval in seconds."""

    scene_index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float


class LocalReferencePipelineResult(BaseModel):
    """Structured evidence bundle produced by local media inspection."""

    source_file: str
    source_hash: str
    mode: AnalysisMode
    metadata: MediaMetadata
    scenes: list[SceneBoundary] = Field(default_factory=list)
    frame_set: FrameSet
    contact_sheet_path: str = ""
    transcript_text: str = ""
    evidence_types: list[str] = Field(default_factory=list)
    confidence: str = "medium"
    editing_metrics: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


def compute_file_sha256(file_path: Path | str, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 digest of a local file in streaming chunks."""
    digest = hashlib.sha256()
    with Path(file_path).open("rb") as fh:
        while True:
            block = fh.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def detect_scenes(
    media_path: Path | str,
    *,
    threshold: float = 27.0,
) -> list[SceneBoundary]:
    """Detect visual scene boundaries locally using PySceneDetect ContentDetector."""
    from scenedetect import ContentDetector, SceneManager, open_video

    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Media file not found: {target}")

    video = open_video(str(target))
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=threshold))
    manager.detect_scenes(video)
    raw_scenes = manager.get_scene_list(start_in_scene=True)

    boundaries: list[SceneBoundary] = []
    for idx, (start_tc, end_tc) in enumerate(raw_scenes, start=1):
        start_s = round(float(start_tc.seconds), 3)
        end_s = round(float(end_tc.seconds), 3)
        boundaries.append(
            SceneBoundary(
                scene_index=idx,
                start_seconds=start_s,
                end_seconds=end_s,
                duration_seconds=round(max(0.0, end_s - start_s), 3),
            )
        )
    return boundaries


def build_contact_sheet(
    frame_paths: list[str | Path],
    output_path: Path | str,
    *,
    columns: int = 3,
    thumb_width: int = 320,
) -> str:
    """Assemble sampled JPEG frames into a single review contact sheet using Pillow."""
    valid_paths = [Path(p) for p in frame_paths if Path(p).is_file()]
    if not valid_paths:
        raise ValueError("No valid frame images supplied for contact sheet.")

    cols = max(1, min(columns, len(valid_paths)))
    rows = math.ceil(len(valid_paths) / cols)

    thumbs: list[Image.Image] = []
    thumb_height = 180
    for idx, path in enumerate(valid_paths):
        with Image.open(path) as img:
            rgb = img.convert("RGB")
            if idx == 0 and rgb.width > 0:
                thumb_height = max(60, int(round(rgb.height * (thumb_width / rgb.width))))
            thumbs.append(rgb.resize((thumb_width, thumb_height)))

    sheet = Image.new("RGB", (cols * thumb_width, rows * thumb_height), color=(14, 17, 22))
    for idx, thumb in enumerate(thumbs):
        r, c = divmod(idx, cols)
        sheet.paste(thumb, (c * thumb_width, r * thumb_height))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, format="JPEG", quality=85)
    return str(out)


def verify_video_export_decode(media_path: Path | str, *, ffmpeg_bin: str = "ffmpeg") -> dict[str, Any]:
    """Perform a full-frame decode integrity check using FFmpeg (clean-room QA check)."""
    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Media file not found: {target}")

    cmd = [ffmpeg_bin, "-v", "error", "-i", str(target), "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    stderr_clean = res.stderr.strip()
    return {
        "file": str(target),
        "decode_ok": res.returncode == 0 and stderr_clean == "",
        "returncode": res.returncode,
        "errors": stderr_clean,
    }


def run_local_reference_pipeline(
    media_path: Path | str,
    work_dir: Path | str,
    *,
    mode: AnalysisMode = AnalysisMode.BOTH,
    enable_whisper: bool = False,
    whisper_model_dir: Path | str | None = None,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> LocalReferencePipelineResult:
    """Run local metadata, scene detection, frame sampling, and contact-sheet generation."""
    target = Path(media_path)
    access = inspect_source(str(target), allow_local_path=True)
    if not access.is_valid or not access.local_media_available:
        raise FileNotFoundError(f"Local reference video not accessible: {target}")

    source_hash = compute_file_sha256(target)
    run_dir = Path(work_dir) / f"ref_{source_hash[:12]}"
    frames_dir = run_dir / "frames"

    metadata = extract_metadata(target, ffprobe_bin=ffprobe_bin)
    scenes = detect_scenes(target)

    interval = 2.0 if mode == AnalysisMode.QUICK else 1.0
    max_frames = 6 if mode == AnalysisMode.QUICK else 12
    frame_set = sample_frames(
        target,
        frames_dir,
        interval_seconds=interval,
        max_frames=max_frames,
        ffmpeg_bin=ffmpeg_bin,
    )

    contact_sheet_path = ""
    if frame_set.frame_paths:
        contact_sheet_path = build_contact_sheet(
            frame_set.frame_paths,
            run_dir / "contact_sheet.jpg",
        )

    evidence_types = ["metadata", "direct_frame"]
    limitations: list[str] = [
        f"Frames sampled at fixed {interval:g}s interval (max {max_frames} frames); unsampled moments are not directly observed."
    ]
    transcript_text = ""

    if enable_whisper:
        transcript = transcribe(
            target,
            model_size="base",
            device="cpu",
            compute_type="int8",
            download_root=whisper_model_dir,
        )
        transcript_text = transcript.full_text
        if transcript_text:
            evidence_types.append("transcript")
        elif transcript.note:
            limitations.append(transcript.note)
    else:
        limitations.append("Local Whisper transcription was skipped (opt-in to avoid unexpected model downloads).")

    avg_scene_len = (
        round(sum(s.duration_seconds for s in scenes) / len(scenes), 3)
        if scenes
        else metadata.duration_seconds
    )

    return LocalReferencePipelineResult(
        source_file=str(target),
        source_hash=source_hash,
        mode=mode,
        metadata=metadata,
        scenes=scenes,
        frame_set=frame_set,
        contact_sheet_path=contact_sheet_path,
        transcript_text=transcript_text,
        evidence_types=evidence_types,
        confidence="high" if frame_set.frame_paths else "medium",
        editing_metrics={
            "scene_count": len(scenes),
            "average_scene_duration_seconds": avg_scene_len,
            "frames_sampled": len(frame_set.frame_paths),
            "has_audio": metadata.has_audio,
            "aspect_ratio": metadata.aspect_ratio,
        },
        limitations=limitations,
    )
