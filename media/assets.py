"""Asset Library helpers: file inspection, SHA-256 provenance, and synthetic rights-cleared
studio asset generation for local testing and procedural B-roll/music.
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from video_reference_analyzer import extract_metadata
from voice.narration import probe_audio_file

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def inspect_local_asset(file_path: Path | str, asset_type: str = "") -> dict[str, Any]:
    """Probe dimensions, duration, and SHA-256 of a local video, image, audio, or music file."""
    target = Path(file_path)
    if not target.is_file():
        raise FileNotFoundError(f"Asset file not found: {target}")

    ext = target.suffix.lower()
    inferred_type = asset_type.strip().lower()
    if not inferred_type:
        if ext in VIDEO_EXTENSIONS:
            inferred_type = "video"
        elif ext in IMAGE_EXTENSIONS:
            inferred_type = "image"
        elif ext in AUDIO_EXTENSIONS:
            inferred_type = "audio"
        else:
            raise ValueError(f"Unsupported media file extension '{ext}'.")

    digest = compute_sha256(target)
    if inferred_type == "video":
        meta = extract_metadata(target)
        return {
            "asset_type": "video",
            "duration_seconds": meta.duration_seconds,
            "width": meta.width,
            "height": meta.height,
            "sha256": digest,
        }
    if inferred_type == "image":
        with Image.open(target) as img:
            w, h = img.size
        return {
            "asset_type": "image",
            "duration_seconds": 0.0,
            "width": w,
            "height": h,
            "sha256": digest,
        }
    if inferred_type in {"audio", "music"}:
        info = probe_audio_file(target)
        return {
            "asset_type": inferred_type,
            "duration_seconds": info["duration_seconds"],
            "width": None,
            "height": None,
            "sha256": digest,
        }
    raise ValueError(f"Unsupported asset_type '{inferred_type}'.")


def generate_procedural_studio_asset(
    output_dir: Path | str,
    *,
    kind: str,
    name_slug: str,
    duration_sec: float = 4.0,
    width: int = 1280,
    height: int = 720,
    color_hex: str = "1e293b",
    ffmpeg_bin: str = "ffmpeg",
) -> Path:
    """Generate a 100% original, self-owned procedural B-roll video or ambient background music track."""
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    safe_slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in name_slug)[:48] or "studio_asset"

    if kind == "video":
        target = out_root / f"{safe_slug}.mp4"
        cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x{color_hex.lstrip('#')}:s={width}x{height}:d={duration_sec}:r=24",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-shortest",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(target),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Procedural video asset generation failed: {res.stderr.strip()}")
        return target

    if kind == "music":
        target = out_root / f"{safe_slug}.wav"
        cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=196:sample_rate=44100:duration={duration_sec}",
            "-af",
            "volume=0.06,afade=t=in:st=0:d=0.4",
            str(target),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Procedural music asset generation failed: {res.stderr.strip()}")
        return target

    raise ValueError(f"Unsupported procedural asset kind '{kind}'.")
