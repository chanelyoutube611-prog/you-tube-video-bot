"""Shorts Factory: candidate segment detection, hook scoring, 9:16 vertical reframing,
burned + SRT subtitle generation, and FFmpeg export.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from editor.renderer import _create_overlay_png
from video_reference_analyzer import extract_metadata, verify_video_export_decode
from voice.narration import estimate_sentence_timestamps, write_srt_subtitles


def score_short_hook(text: str, duration_sec: float) -> tuple[float, str]:
    """Deterministic Shorts hook & retention scorer (0 AI units)."""
    cleaned = text.strip()
    words = len(re.findall(r"\S+", cleaned))
    score = 50.0
    reasons: list[str] = []

    if re.search(r"\b(why|how|what|mistake|secret|hidden|truth|never|actually|\d+)\b", cleaned.lower()):
        score += 18.0
        reasons.append("Curiosity/mechanism trigger word in opening")
    if "?" in cleaned or "!" in cleaned:
        score += 10.0
        reasons.append("Direct question or high-energy punctuation")
    if 10.0 <= duration_sec <= 58.0:
        score += 14.0
        reasons.append("Ideal 10-58s Shorts duration window")
    elif duration_sec <= 60.0:
        score += 8.0
        reasons.append("Fits <=60s Shorts duration limit")
    if words >= 6:
        score += 8.0
        reasons.append("Sufficient standalone spoken context")

    return round(min(100.0, score), 1), "; ".join(reasons) or "Standalone visual beat"


def detect_short_candidates(
    source_video_path: Path | str,
    *,
    scenes: list[dict[str, Any]] | None = None,
    transcript_segments: list[dict[str, Any]] | None = None,
    ffprobe_bin: str = "ffprobe",
) -> list[dict[str, Any]]:
    """Identify candidate standalone Shorts segments from scenes, transcript, or duration windows."""
    meta = extract_metadata(source_video_path, ffprobe_bin=ffprobe_bin)
    total_dur = max(1.0, meta.duration_seconds)
    candidates: list[dict[str, Any]] = []

    if scenes:
        cursor = 0.0
        for idx, sc in enumerate(scenes, start=1):
            dur = min(58.0, max(1.5, float(sc.get("duration_sec", min(15.0, total_dur)))))
            start_s = round(min(cursor, max(0.0, total_dur - 1.0)), 3)
            end_s = round(min(total_dur, start_s + dur), 3)
            if end_s - start_s >= 1.2:
                excerpt = str(sc.get("narration") or sc.get("overlay_text") or f"Segment {idx}").strip()
                h_score, reason = score_short_hook(excerpt, end_s - start_s)
                candidates.append(
                    {
                        "title": str(sc.get("beat_title") or f"Short Candidate #{idx}"),
                        "start_seconds": start_s,
                        "end_seconds": end_s,
                        "duration_seconds": round(end_s - start_s, 3),
                        "hook_score": h_score,
                        "interest_reason": reason,
                        "transcript_excerpt": excerpt,
                    }
                )
            cursor += dur
            if cursor >= total_dur:
                break

    if not candidates and transcript_segments:
        for idx, seg in enumerate(transcript_segments[:6], start=1):
            st = round(max(0.0, float(seg.get("start", 0.0))), 3)
            en = round(min(total_dur, max(st + 2.0, float(seg.get("end", min(total_dur, st + 15.0))))), 3)
            txt = str(seg.get("text", "")).strip()
            h_score, reason = score_short_hook(txt, en - st)
            candidates.append(
                {
                    "title": f"Transcript Highlight #{idx}",
                    "start_seconds": st,
                    "end_seconds": en,
                    "duration_seconds": round(en - st, 3),
                    "hook_score": h_score,
                    "interest_reason": reason,
                    "transcript_excerpt": txt,
                }
            )

    if not candidates:
        clip_len = round(min(30.0, total_dur), 3)
        h_score, reason = score_short_hook("Opening highlight hook", clip_len)
        candidates.append(
            {
                "title": "Opening Vertical Highlight",
                "start_seconds": 0.0,
                "end_seconds": clip_len,
                "duration_seconds": clip_len,
                "hook_score": h_score,
                "interest_reason": reason,
                "transcript_excerpt": "Opening highlight segment",
            }
        )

    candidates.sort(key=lambda c: c["hook_score"], reverse=True)
    return candidates


def render_vertical_short(
    source_video_path: Path | str,
    output_mp4: Path | str,
    *,
    temp_root: Path | str,
    start_seconds: float,
    end_seconds: float,
    title_overlay: str = "",
    caption_text: str = "",
    crop_mode: str = "center",
    width: int = 720,
    height: int = 1280,
    fps: int = 24,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> dict[str, Any]:
    """Reframe a source clip into a 9:16 YouTube Short with safe-margin captions and SRT."""
    src = Path(source_video_path)
    if not src.is_file():
        raise FileNotFoundError(f"Source video not found: {src}")

    meta = extract_metadata(src, ffprobe_bin=ffprobe_bin)
    st = max(0.0, float(start_seconds))
    en = min(meta.duration_seconds, float(end_seconds)) if meta.duration_seconds > 0 else float(end_seconds)
    dur = round(max(1.0, min(59.0, en - st)), 3)

    work_dir = Path(temp_root) / f"short_{uuid.uuid4().hex[:10]}"
    work_dir.mkdir(parents=True, exist_ok=True)
    out = Path(output_mp4)
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        overlay_png = _create_overlay_png(
            work_dir / "short_overlay.png",
            width=width,
            height=height,
            overlay_text=title_overlay[:42],
            caption_text=caption_text[:96],
        )

        if crop_mode == "blur_pad":
            vf = (
                f"[0:v]split[bg][fg];"
                f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},boxblur=18:2[bgb];"
                f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
                f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={fps}[base];"
                f"[base][1:v]overlay=0:0[v]"
            )
        elif crop_mode == "top_focus":
            vf = (
                f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height}:(in_w-{width})/2:0,setsar=1,fps={fps}[base];"
                f"[base][1:v]overlay=0:0[v]"
            )
        else:  # center cover crop
            vf = (
                f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},setsar=1,fps={fps}[base];"
                f"[base][1:v]overlay=0:0[v]"
            )

        cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(st),
            "-t",
            str(dur),
            "-i",
            str(src),
            "-i",
            str(overlay_png),
            "-filter_complex",
            vf,
            "-map",
            "[v]",
        ]
        if meta.has_audio:
            cmd.extend(["-map", "0:a", "-c:a", "aac", "-b:a", "128k"])
        else:
            cmd.extend(
                [
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-map",
                    "2:a",
                    "-c:a",
                    "aac",
                ]
            )

        cmd.extend(
            [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-t",
                str(dur),
                "-movflags",
                "+faststart",
                str(out),
            ]
        )
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Short vertical render failed: {res.stderr.strip()}")

        srt_path = ""
        if caption_text.strip():
            segs = estimate_sentence_timestamps(caption_text.strip(), dur)
            srt_path = write_srt_subtitles(segs, out.with_suffix(".srt"))

        out_meta = extract_metadata(out, ffprobe_bin=ffprobe_bin)
        decode_qa = verify_video_export_decode(out, ffmpeg_bin=ffmpeg_bin)

        return {
            "output_video_path": str(out.resolve()),
            "subtitle_srt_path": srt_path,
            "width": out_meta.width,
            "height": out_meta.height,
            "aspect_ratio": out_meta.aspect_ratio,
            "duration_seconds": out_meta.duration_seconds,
            "decode_ok": decode_qa["decode_ok"],
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
