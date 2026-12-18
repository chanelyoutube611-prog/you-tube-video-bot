"""Video Production Studio: Deterministic FFmpeg timeline renderer with scene arrangement,
text overlays, cropping/reframing, transitions, narration + BGM mixing, subtitles,
Intel QSV / CPU fallback, job cancellation, temp-file cleanup, and full-decode QA.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import textwrap
import threading
import uuid
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from video_reference_analyzer import extract_metadata, verify_video_export_decode
from voice.narration import estimate_sentence_timestamps, probe_audio_file, write_srt_subtitles

EXPORT_PRESETS: dict[str, dict[str, Any]] = {
    "youtube_1080p": {"width": 1920, "height": 1080, "fps": 24, "aspect_ratio": "16:9", "crf": 21},
    "youtube_720p_fast": {"width": 1280, "height": 720, "fps": 24, "aspect_ratio": "16:9", "crf": 23},
    "shorts_1080x1920": {"width": 1080, "height": 1920, "fps": 24, "aspect_ratio": "9:16", "crf": 22},
    "draft_preview": {"width": 640, "height": 360, "fps": 24, "aspect_ratio": "16:9", "crf": 26},
    "shorts_draft": {"width": 360, "height": 640, "fps": 24, "aspect_ratio": "9:16", "crf": 26},
}

_ACTIVE_PROCS: dict[int, subprocess.Popen[str]] = {}
_PROCS_LOCK = threading.Lock()
_CANCELLED_JOBS: set[int] = set()


class RenderCancelledError(RuntimeError):
    """Raised when a user cancels an in-flight rendering job."""


def request_job_cancellation(job_id: int) -> bool:
    """Flag job_id as cancelled and terminate any active FFmpeg subprocess bound to it."""
    with _PROCS_LOCK:
        _CANCELLED_JOBS.add(job_id)
        proc = _ACTIVE_PROCS.get(job_id)
    if proc is not None and proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
        return True
    return False


def clear_job_cancellation(job_id: int) -> None:
    with _PROCS_LOCK:
        _CANCELLED_JOBS.discard(job_id)


def _run_ffmpeg_tracked(cmd: list[str], job_id: int | None = None) -> subprocess.CompletedProcess[str]:
    if job_id is not None:
        with _PROCS_LOCK:
            if job_id in _CANCELLED_JOBS:
                raise RenderCancelledError(f"Job #{job_id} was cancelled before subprocess launch.")

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if job_id is not None:
        with _PROCS_LOCK:
            _ACTIVE_PROCS[job_id] = proc
    try:
        stdout, stderr = proc.communicate()
    finally:
        if job_id is not None:
            with _PROCS_LOCK:
                _ACTIVE_PROCS.pop(job_id, None)

    if job_id is not None:
        with _PROCS_LOCK:
            if job_id in _CANCELLED_JOBS:
                raise RenderCancelledError(f"Job #{job_id} cancelled during FFmpeg execution.")

    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)


def _load_overlay_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in (r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _create_overlay_png(
    output_png: Path,
    *,
    width: int,
    height: int,
    overlay_text: str,
    caption_text: str = "",
) -> Path:
    """Render a transparent RGBA PNG containing lower-third title and safe-margin subtitle."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if overlay_text.strip():
        font_sz = max(18, int(min(width, height) * 0.042))
        font = _load_overlay_font(font_sz)
        pad_x = int(width * 0.05)
        top_y = int(height * 0.07)
        box_w = min(width - 2 * pad_x, max(220, len(overlay_text) * int(font_sz * 0.62) + 44))
        draw.rounded_rectangle(
            [(pad_x, top_y), (pad_x + box_w, top_y + int(font_sz * 1.9))],
            radius=10,
            fill=(11, 16, 26, 210),
            outline=(56, 189, 248, 235),
            width=2,
        )
        draw.text(
            (pad_x + 18, top_y + int(font_sz * 0.35)),
            overlay_text.strip()[:56],
            font=font,
            fill=(241, 245, 249, 255),
        )

    if caption_text.strip():
        cap_sz = max(16, int(min(width, height) * 0.038))
        cap_font = _load_overlay_font(cap_sz)
        max_chars = 28 if height > width else 52
        wrapped = textwrap.wrap(caption_text.strip(), width=max_chars)[:2]
        line_h = int(cap_sz * 1.38)
        block_h = len(wrapped) * line_h + 24
        margin_x = int(width * 0.08)
        bottom_y = height - int(height * (0.14 if height > width else 0.08))
        draw.rounded_rectangle(
            [(margin_x, bottom_y - block_h), (width - margin_x, bottom_y)],
            radius=12,
            fill=(8, 12, 20, 215),
        )
        cy = bottom_y - block_h + 10
        for line in wrapped:
            draw.text((margin_x + 20, cy), line, font=cap_font, fill=(255, 255, 255, 255))
            cy += line_h

    output_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_png, format="PNG")
    return output_png


def _build_scale_filter(width: int, height: int, crop_mode: str, fps: int) -> str:
    if crop_mode == "contain_pad":
        return (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x0b0f17,setsar=1,fps={fps}"
        )
    if crop_mode == "blur_pad":
        return (
            f"split[bg][fg];"
            f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=16:2[bgb];"
            f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={fps}"
        )
    # Default: cover crop
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps={fps}"
    )


def _select_video_encoder_args(
    preference: str,
    crf: int,
    ffmpeg_bin: str = "ffmpeg",
) -> tuple[list[str], str]:
    """Select Intel QSV when requested and functional, otherwise reliable CPU libx264."""
    if preference == "qsv":
        test = subprocess.run(
            [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=128x128:d=0.2:r=24",
                "-c:v",
                "h264_qsv",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        if test.returncode == 0:
            return (
                ["-c:v", "h264_qsv", "-global_quality", str(crf), "-pix_fmt", "nv12"],
                "h264_qsv",
            )
    return (
        ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"],
        "libx264",
    )


def render_timeline_project(
    *,
    scenes: list[dict[str, Any]],
    output_mp4: Path | str,
    temp_root: Path | str,
    export_preset: str = "youtube_720p_fast",
    aspect_ratio: str | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int | None = None,
    narration_audio_path: Path | str | None = None,
    narration_sync_offset_ms: int = 0,
    bgm_audio_path: Path | str | None = None,
    bgm_volume: float = 0.14,
    subtitles_enabled: bool = True,
    subtitle_output_srt: Path | str | None = None,
    encoder_preference: str = "cpu",
    job_id: int | None = None,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> dict[str, Any]:
    """Render a complete multi-scene timeline to MP4 using FFmpeg and run full QA."""
    if not scenes:
        raise ValueError("Timeline requires at least one scene.")

    preset = EXPORT_PRESETS.get(export_preset, EXPORT_PRESETS["youtube_720p_fast"])
    w = int(width or preset["width"])
    h = int(height or preset["height"])
    if aspect_ratio == "9:16" and w > h:
        w, h = h, w
    elif aspect_ratio == "16:9" and h > w:
        w, h = h, w
    rate = int(fps or preset["fps"])
    crf = int(preset["crf"])

    work_dir = Path(temp_root) / f"render_{uuid.uuid4().hex[:10]}"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_file = Path(output_mp4)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    try:
        segment_files: list[Path] = []
        srt_segments: list[dict[str, Any]] = []
        timeline_cursor = 0.0
        palette = ("111827", "0f172a", "172554", "1e293b", "0c4a6e")

        for idx, sc in enumerate(scenes, start=1):
            dur = round(max(1.0, float(sc.get("duration_sec", 4.0))), 3)
            asset_path_raw = str(sc.get("asset_path") or "").strip()
            asset_type = str(sc.get("asset_type") or "").strip().lower()
            overlay_text = str(sc.get("overlay_text") or "").strip()
            narration_line = str(sc.get("narration") or "").strip()
            crop_mode = str(sc.get("crop_mode") or "cover").strip()
            transition = str(sc.get("transition") or "fade").strip()
            trim_in = max(0.0, float(sc.get("trim_in", 0.0)))

            caption_line = narration_line if subtitles_enabled else ""
            if narration_line:
                sub_parts = estimate_sentence_timestamps(narration_line, dur)
                for sp in sub_parts:
                    srt_segments.append(
                        {
                            "start": round(timeline_cursor + float(sp["start"]), 3),
                            "end": round(timeline_cursor + float(sp["end"]), 3),
                            "text": sp["text"],
                        }
                    )

            overlay_png = _create_overlay_png(
                work_dir / f"overlay_{idx:03d}.png",
                width=w,
                height=h,
                overlay_text=overlay_text,
                caption_text=caption_line[:110],
            )

            seg_out = work_dir / f"seg_{idx:03d}.mp4"
            fade_str = ""
            if transition == "fade" and dur >= 1.2:
                fade_out_st = round(max(0.2, dur - 0.35), 3)
                fade_str = f",fade=t=in:st=0:d=0.3,fade=t=out:st={fade_out_st}:d=0.3"

            asset_file = Path(asset_path_raw) if asset_path_raw else None
            if asset_file and asset_file.is_file():
                is_img = asset_type == "image" or asset_file.suffix.lower() in {
                    ".png",
                    ".jpg",
                    ".jpeg",
                    ".webp",
                    ".bmp",
                }
                scale_chain = _build_scale_filter(w, h, crop_mode, rate)
                if is_img:
                    cmd = [
                        ffmpeg_bin,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-y",
                        "-loop",
                        "1",
                        "-t",
                        str(dur),
                        "-i",
                        str(asset_file),
                        "-i",
                        str(overlay_png),
                        "-filter_complex",
                        f"[0:v]{scale_chain}[base];[base][1:v]overlay=0:0{fade_str}[v]",
                        "-map",
                        "[v]",
                        "-t",
                        str(dur),
                        "-c:v",
                        "libx264",
                        "-preset",
                        "ultrafast",
                        "-crf",
                        "18",
                        "-pix_fmt",
                        "yuv420p",
                        str(seg_out),
                    ]
                else:
                    cmd = [
                        ffmpeg_bin,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-y",
                        "-stream_loop",
                        "-1",
                        "-ss",
                        str(trim_in),
                        "-i",
                        str(asset_file),
                        "-i",
                        str(overlay_png),
                        "-filter_complex",
                        f"[0:v]{scale_chain}[base];[base][1:v]overlay=0:0{fade_str}[v]",
                        "-map",
                        "[v]",
                        "-t",
                        str(dur),
                        "-c:v",
                        "libx264",
                        "-preset",
                        "ultrafast",
                        "-crf",
                        "18",
                        "-pix_fmt",
                        "yuv420p",
                        str(seg_out),
                    ]
            else:
                bg_hex = str(sc.get("color_hex") or palette[(idx - 1) % len(palette)]).lstrip("#")
                cmd = [
                    ffmpeg_bin,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c=0x{bg_hex}:s={w}x{h}:d={dur}:r={rate}",
                    "-i",
                    str(overlay_png),
                    "-filter_complex",
                    f"[0:v][1:v]overlay=0:0{fade_str}[v]",
                    "-map",
                    "[v]",
                    "-t",
                    str(dur),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    str(seg_out),
                ]

            res = _run_ffmpeg_tracked(cmd, job_id=job_id)
            if res.returncode != 0:
                raise RuntimeError(f"Scene #{idx} FFmpeg render failed: {res.stderr.strip()}")
            segment_files.append(seg_out)
            timeline_cursor += dur

        total_video_dur = round(timeline_cursor, 3)

        # Concatenate normalized visual segments
        concat_list = work_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in segment_files),
            encoding="utf-8",
        )
        visual_master = work_dir / "visual_master.mp4"
        c_res = _run_ffmpeg_tracked(
            [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(visual_master),
            ],
            job_id=job_id,
        )
        if c_res.returncode != 0:
            raise RuntimeError(f"Timeline segment concat failed: {c_res.stderr.strip()}")

        # Write synchronized .srt subtitle file if requested
        srt_saved_path = ""
        if subtitles_enabled and srt_segments:
            srt_target = (
                Path(subtitle_output_srt)
                if subtitle_output_srt
                else out_file.with_suffix(".srt")
            )
            srt_saved_path = write_srt_subtitles(srt_segments, srt_target)

        # Build audio mix (narration + optional BGM + silent padding to match video duration)
        enc_args, encoder_used = _select_video_encoder_args(
            encoder_preference, crf, ffmpeg_bin=ffmpeg_bin
        )
        has_narr = bool(narration_audio_path and Path(narration_audio_path).is_file())
        has_bgm = bool(bgm_audio_path and Path(bgm_audio_path).is_file())

        final_cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(visual_master),
        ]

        if has_narr and has_bgm:
            delay_ms = max(0, int(narration_sync_offset_ms))
            vol = max(0.0, min(1.0, float(bgm_volume)))
            final_cmd.extend(
                [
                    "-i",
                    str(narration_audio_path),
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(bgm_audio_path),
                    "-filter_complex",
                    (
                        f"[1:a]aresample=44100,adelay={delay_ms}|{delay_ms},apad=whole_dur={total_video_dur}[na];"
                        f"[2:a]aresample=44100,volume={vol},atrim=0:{total_video_dur}[bg];"
                        f"[na][bg]amix=inputs=2:duration=first:dropout_transition=0,"
                        f"atrim=0:{total_video_dur}[aout]"
                    ),
                    "-map",
                    "0:v",
                    "-map",
                    "[aout]",
                ]
            )
        elif has_narr:
            delay_ms = max(0, int(narration_sync_offset_ms))
            final_cmd.extend(
                [
                    "-i",
                    str(narration_audio_path),
                    "-filter_complex",
                    f"[1:a]aresample=44100,adelay={delay_ms}|{delay_ms},apad=whole_dur={total_video_dur},atrim=0:{total_video_dur}[aout]",
                    "-map",
                    "0:v",
                    "-map",
                    "[aout]",
                ]
            )
        elif has_bgm:
            vol = max(0.0, min(1.0, float(bgm_volume)))
            final_cmd.extend(
                [
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(bgm_audio_path),
                    "-filter_complex",
                    f"[1:a]aresample=44100,volume={vol},atrim=0:{total_video_dur}[aout]",
                    "-map",
                    "0:v",
                    "-map",
                    "[aout]",
                ]
            )
        else:
            final_cmd.extend(
                [
                    "-f",
                    "lavfi",
                    "-i",
                    f"anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-map",
                    "0:v",
                    "-map",
                    "1:a",
                    "-t",
                    str(total_video_dur),
                ]
            )

        final_cmd.extend(
            [
                *enc_args,
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                "-t",
                str(total_video_dur),
                str(out_file),
            ]
        )

        f_res = _run_ffmpeg_tracked(final_cmd, job_id=job_id)
        if f_res.returncode != 0 and encoder_used != "libx264":
            # Hardware encoder fallback to CPU libx264
            cpu_args, encoder_used = _select_video_encoder_args("cpu", crf, ffmpeg_bin=ffmpeg_bin)
            idx_cv = final_cmd.index("-c:v")
            idx_ca = final_cmd.index("-c:a")
            final_cmd = final_cmd[:idx_cv] + cpu_args + final_cmd[idx_ca:]
            f_res = _run_ffmpeg_tracked(final_cmd, job_id=job_id)

        if f_res.returncode != 0:
            raise RuntimeError(f"Final timeline mux/encode failed: {f_res.stderr.strip()}")

        # Post-render QA: ffprobe + audio/video sync delta + full-frame decode check
        meta = extract_metadata(out_file, ffprobe_bin=ffprobe_bin)
        audio_info = probe_audio_file(out_file, ffprobe_bin=ffprobe_bin)
        decode_qa = verify_video_export_decode(out_file, ffmpeg_bin=ffmpeg_bin)
        av_sync_delta_sec = round(abs(meta.duration_seconds - audio_info["duration_seconds"]), 3)

        qa_report = {
            "passed": (
                decode_qa["decode_ok"]
                and meta.width == w
                and meta.height == h
                and meta.has_audio
                and av_sync_delta_sec <= 0.45
            ),
            "encoder_used": encoder_used,
            "width": meta.width,
            "height": meta.height,
            "aspect_ratio": meta.aspect_ratio,
            "duration_seconds": meta.duration_seconds,
            "audio_duration_seconds": audio_info["duration_seconds"],
            "av_sync_delta_seconds": av_sync_delta_sec,
            "av_sync_ok": av_sync_delta_sec <= 0.45,
            "full_decode_ok": decode_qa["decode_ok"],
            "decode_errors": decode_qa["errors"],
            "subtitle_srt_path": srt_saved_path,
        }

        return {
            "output_video_path": str(out_file.resolve()),
            "subtitle_srt_path": srt_saved_path,
            "qa_report": qa_report,
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
