"""FFmpeg and FFprobe verification tests using purely synthetic generated media."""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image

from video_reference_analyzer import extract_metadata, inspect_source, sample_frames


def _generate_synthetic_mp4(output_file: Path) -> Path:
    """Create a tiny 2-second 320x180 H.264 + silent AAC synthetic test MP4."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=2:size=320x180:rate=24",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-shortest",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        str(output_file),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"Synthetic MP4 generation failed: {res.stderr}"
    return output_file


def test_ffmpeg_ffprobe_probe_and_frame_extraction(tmp_path: Path) -> None:
    """Verify ffprobe metadata parsing and ffmpeg frame extraction on synthetic media."""
    video_path = _generate_synthetic_mp4(tmp_path / "synthetic_test.mp4")

    access = inspect_source(str(video_path), allow_local_path=True)
    assert access.is_valid is True
    assert access.local_media_available is True

    meta = extract_metadata(video_path)
    assert meta.width == 320
    assert meta.height == 180
    assert meta.aspect_ratio == "16:9"
    assert meta.video_codec == "h264"
    assert meta.has_audio is True
    assert 1.5 <= meta.duration_seconds <= 2.5

    frames_dir = tmp_path / "frames"
    frame_set = sample_frames(video_path, frames_dir, interval_seconds=1.0, max_frames=5)
    assert len(frame_set.frame_paths) >= 2

    with Image.open(frame_set.frame_paths[0]) as img:
        assert img.size == (320, 180)
