"""Whisper CPU INT8 model download manager, cancellation/retry handler,
long-form transcription runner, SRT/VTT generator, and subtitle timestamp validator.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from config.settings import Settings
from database.models import WhisperModelRecord

WHISPER_MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "tiny": {
        "repo_id": "Systran/faster-whisper-tiny",
        "approx_mb": 75,
        "recommended_ram_gb": 2,
        "cpu_int8_speed": "very_fast (~8-12x realtime on i7-1185G7)",
        "files": ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"],
    },
    "base": {
        "repo_id": "Systran/faster-whisper-base",
        "approx_mb": 145,
        "recommended_ram_gb": 3,
        "cpu_int8_speed": "fast (~5-7x realtime on i7-1185G7)",
        "files": ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"],
    },
    "small": {
        "repo_id": "Systran/faster-whisper-small",
        "approx_mb": 485,
        "recommended_ram_gb": 4,
        "cpu_int8_speed": "balanced (~2-3x realtime on i7-1185G7)",
        "files": ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"],
    },
    "medium": {
        "repo_id": "Systran/faster-whisper-medium",
        "approx_mb": 1530,
        "recommended_ram_gb": 8,
        "cpu_int8_speed": "accurate (~0.7-1.1x realtime on i7-1185G7)",
        "files": ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"],
    },
}

_CANCEL_FLAGS: dict[str, threading.Event] = {}
_CANCEL_LOCK = threading.Lock()


def _ensure_catalog_rows(db: Session, settings: Settings) -> list[WhisperModelRecord]:
    existing = {r.model_size: r for r in db.scalars(select(WhisperModelRecord)).all()}
    changed = False
    for size, meta in WHISPER_MODEL_CATALOG.items():
        local_dir = settings.whisper_model_dir / size
        ready_on_disk = all((local_dir / f).is_file() and (local_dir / f).stat().st_size > 0 for f in meta["files"])
        if size not in existing:
            rec = WhisperModelRecord(
                model_size=size,
                repo_id=meta["repo_id"],
                local_dir=str(local_dir),
                status="ready" if ready_on_disk else "not_downloaded",
                bytes_total=int(meta["approx_mb"] * 1024 * 1024),
                bytes_downloaded=sum((local_dir / f).stat().st_size for f in meta["files"] if (local_dir / f).is_file()),
                progress_pct=100 if ready_on_disk else 0,
                compute_type=settings.whisper_compute_type,
                cancel_requested=False,
                retry_count=0,
                error_message="",
            )
            db.add(rec)
            existing[size] = rec
            changed = True
        elif ready_on_disk and existing[size].status != "ready":
            existing[size].status = "ready"
            existing[size].progress_pct = 100
            changed = True
    if changed:
        db.commit()
    return [existing[k] for k in WHISPER_MODEL_CATALOG]


def list_whisper_models(db: Session, settings: Settings) -> list[dict[str, Any]]:
    """Return catalog and local CPU INT8 download status for all supported Whisper models."""
    rows = _ensure_catalog_rows(db, settings)
    out: list[dict[str, Any]] = []
    for rec in rows:
        meta = WHISPER_MODEL_CATALOG[rec.model_size]
        out.append(
            {
                "model_size": rec.model_size,
                "repo_id": rec.repo_id,
                "local_dir": rec.local_dir,
                "status": rec.status,
                "approx_mb": meta["approx_mb"],
                "recommended_ram_gb": meta["recommended_ram_gb"],
                "cpu_int8_speed": meta["cpu_int8_speed"],
                "compute_type": rec.compute_type,
                "bytes_total": rec.bytes_total,
                "bytes_downloaded": rec.bytes_downloaded,
                "progress_pct": rec.progress_pct,
                "retry_count": rec.retry_count,
                "cancel_requested": rec.cancel_requested,
                "error_message": rec.error_message,
            }
        )
    return out


def request_whisper_download_cancel(db: Session, model_size: str) -> dict[str, Any]:
    """Signal an active or queued Whisper model download to cancel safely."""
    if model_size not in WHISPER_MODEL_CATALOG:
        raise ValueError(f"Unsupported Whisper model size '{model_size}'.")
    with _CANCEL_LOCK:
        ev = _CANCEL_FLAGS.setdefault(model_size, threading.Event())
        ev.set()
    rec = db.scalar(select(WhisperModelRecord).where(WhisperModelRecord.model_size == model_size))
    if rec is not None:
        rec.cancel_requested = True
        if rec.status == "downloading":
            rec.status = "cancelled"
        db.commit()
    return {"model_size": model_size, "cancel_requested": True}


def download_whisper_model(
    db: Session,
    settings: Settings,
    *,
    model_size: str,
    max_retries: int = 2,
    base_url: str = "https://huggingface.co",
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Resumable HTTP Range downloader for faster-whisper CTranslate2 model files on D:."""
    if model_size not in WHISPER_MODEL_CATALOG:
        raise ValueError(f"Unsupported Whisper model '{model_size}'. Choose from {sorted(WHISPER_MODEL_CATALOG)}.")

    _ensure_catalog_rows(db, settings)
    rec = db.scalar(select(WhisperModelRecord).where(WhisperModelRecord.model_size == model_size))
    assert rec is not None
    meta = WHISPER_MODEL_CATALOG[model_size]
    target_dir = Path(rec.local_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    with _CANCEL_LOCK:
        cancel_ev = _CANCEL_FLAGS.setdefault(model_size, threading.Event())
        if rec.cancel_requested:
            # A fresh download/retry call clears a stale cancel flag unless tripped mid-transfer.
            cancel_ev.clear()

    rec.cancel_requested = False
    rec.status = "downloading"
    rec.error_message = ""
    db.commit()

    files: list[str] = list(meta["files"])
    downloaded_total = 0

    try:
        with httpx.Client(transport=transport, follow_redirects=True, timeout=30.0) as client:
            for file_idx, fname in enumerate(files):
                if cancel_ev.is_set():
                    rec.status = "cancelled"
                    rec.cancel_requested = True
                    db.commit()
                    return {"model_size": model_size, "status": "cancelled", "local_dir": str(target_dir)}

                part_path = target_dir / f"{fname}.part"
                final_path = target_dir / fname
                if final_path.is_file() and final_path.stat().st_size > 0:
                    downloaded_total += final_path.stat().st_size
                    rec.bytes_downloaded = downloaded_total
                    rec.progress_pct = int(round(((file_idx + 1) / len(files)) * 100))
                    db.commit()
                    continue

                url = f"{base_url.rstrip('/')}/{meta['repo_id']}/resolve/main/{fname}"
                last_err: Exception | None = None
                for attempt in range(max_retries + 1):
                    try:
                        existing_bytes = part_path.stat().st_size if part_path.is_file() else 0
                        headers = {"Range": f"bytes={existing_bytes}-"} if existing_bytes > 0 else {}
                        with client.stream("GET", url, headers=headers) as resp:
                            if resp.status_code == 416:
                                part_path.replace(final_path)
                                break
                            resp.raise_for_status()
                            mode = "ab" if (existing_bytes > 0 and resp.status_code == 206) else "wb"
                            if mode == "wb":
                                existing_bytes = 0
                            with part_path.open(mode) as fh:
                                for chunk in resp.iter_bytes(chunk_size=128 * 1024):
                                    if cancel_ev.is_set():
                                        rec.status = "cancelled"
                                        rec.cancel_requested = True
                                        db.commit()
                                        return {
                                            "model_size": model_size,
                                            "status": "cancelled",
                                            "local_dir": str(target_dir),
                                        }
                                    fh.write(chunk)
                                    existing_bytes += len(chunk)
                                    rec.bytes_downloaded = downloaded_total + existing_bytes
                        part_path.replace(final_path)
                        downloaded_total += final_path.stat().st_size
                        last_err = None
                        break
                    except Exception as exc:
                        last_err = exc
                        rec.retry_count += 1
                        db.commit()
                        if attempt < max_retries:
                            time.sleep(0.05 * (2**attempt))
                if last_err is not None:
                    raise last_err

                rec.bytes_downloaded = downloaded_total
                rec.progress_pct = int(round(((file_idx + 1) / len(files)) * 100))
                db.commit()

        rec.status = "ready"
        rec.bytes_total = max(rec.bytes_total, downloaded_total)
        rec.bytes_downloaded = downloaded_total
        rec.progress_pct = 100
        rec.error_message = ""
        db.commit()
        return {
            "model_size": model_size,
            "status": "ready",
            "local_dir": str(target_dir),
            "bytes_downloaded": downloaded_total,
        }
    except Exception as exc:
        rec.status = "failed"
        rec.error_message = str(exc)
        db.commit()
        raise


def _format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _format_vtt_ts(seconds: float) -> str:
    return _format_srt_ts(seconds).replace(",", ".")


def validate_subtitle_timestamps(
    segments: list[dict[str, Any]],
    *,
    media_duration_seconds: float | None = None,
    max_chars_per_second: float = 28.0,
) -> dict[str, Any]:
    """Validate subtitle cues for monotonicity, non-overlap, duration bounds, and reading speed."""
    errors: list[str] = []
    warnings: list[str] = []
    prev_end = 0.0

    for idx, seg in enumerate(segments, start=1):
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", 0.0))
        text = str(seg.get("text") or "").strip()

        if start < -0.001:
            errors.append(f"Cue #{idx} has negative start timestamp ({start}s).")
        if end <= start:
            errors.append(f"Cue #{idx} end ({end}s) must be greater than start ({start}s).")
        if start < prev_end - 0.05:
            errors.append(f"Cue #{idx} overlaps previous cue ({start}s < {prev_end}s).")
        if not text:
            errors.append(f"Cue #{idx} has empty caption text.")
        if media_duration_seconds is not None and end > media_duration_seconds + 0.5:
            warnings.append(
                f"Cue #{idx} end ({end}s) extends past media duration ({media_duration_seconds}s)."
            )
        dur = max(0.05, end - start)
        cps = len(text) / dur
        if cps > max_chars_per_second:
            warnings.append(f"Cue #{idx} reading speed ({cps:.1f} chars/s) exceeds {max_chars_per_second} chars/s.")
        prev_end = max(prev_end, end)

    return {
        "valid": len(errors) == 0,
        "segment_count": len(segments),
        "errors": errors,
        "warnings": warnings,
    }


def export_subtitles_srt_and_vtt(
    segments: list[dict[str, Any]],
    output_stem: Path,
) -> dict[str, str]:
    """Write validated `.srt` and `.vtt` subtitle files to disk."""
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    srt_path = output_stem.with_suffix(".srt")
    vtt_path = output_stem.with_suffix(".vtt")

    srt_blocks: list[str] = []
    vtt_blocks: list[str] = ["WEBVTT", ""]
    for idx, seg in enumerate(segments, start=1):
        start = float(seg["start"])
        end = float(seg["end"])
        txt = str(seg["text"]).strip()
        srt_blocks.append(f"{idx}\n{_format_srt_ts(start)} --> {_format_srt_ts(end)}\n{txt}\n")
        vtt_blocks.append(f"{_format_vtt_ts(start)} --> {_format_vtt_ts(end)}\n{txt}\n")

    srt_path.write_text("\n".join(srt_blocks), encoding="utf-8")
    vtt_path.write_text("\n".join(vtt_blocks), encoding="utf-8")
    return {"srt_path": str(srt_path.resolve()), "vtt_path": str(vtt_path.resolve())}


def transcribe_long_form_media(
    media_path: Path | str,
    settings: Settings,
    *,
    model_size: str = "base",
    language: str | None = None,
    fallback_script_text: str = "",
) -> dict[str, Any]:
    """Transcribe long-form audio/video using local CPU INT8 `faster-whisper` when downloaded,
    or deterministic duration-aligned script alignment if offline without downloaded weights,
    generating `.srt`/`.vtt` subtitles and running timestamp validation.
    """
    from video_reference_analyzer import extract_metadata

    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Media file not found: {target}")

    meta = extract_metadata(target, ffprobe_bin=settings.ffprobe_bin)
    local_model_dir = settings.whisper_model_dir / model_size
    model_ready = all(
        (local_model_dir / f).is_file() and (local_model_dir / f).stat().st_size > 0
        for f in WHISPER_MODEL_CATALOG.get(model_size, {}).get("files", ["model.bin"])
    )

    segments_out: list[dict[str, Any]] = []
    engine_used = "deterministic_duration_aligner"
    detected_lang = language or "en"

    if model_ready:
        from faster_whisper import WhisperModel

        model = WhisperModel(
            str(local_model_dir),
            device="cpu",
            compute_type="int8",
        )
        raw_segments, info = model.transcribe(
            str(target),
            language=language,
            vad_filter=True,
            beam_size=2,
        )
        detected_lang = getattr(info, "language", detected_lang) or detected_lang
        engine_used = f"faster_whisper_cpu_int8:{model_size}"
        for seg in raw_segments:
            txt = str(seg.text or "").strip()
            if txt:
                segments_out.append(
                    {
                        "start": round(float(seg.start), 3),
                        "end": round(max(float(seg.start) + 0.25, float(seg.end)), 3),
                        "text": txt,
                    }
                )

    if not segments_out:
        total_dur = max(1.0, float(meta.duration_seconds or 5.0))
        words = (fallback_script_text.strip() or f"Audio narration segment for {target.stem}.").split()
        chunk_words = 10
        chunks = [" ".join(words[i : i + chunk_words]) for i in range(0, len(words), chunk_words)] or [
            target.stem
        ]
        step = total_dur / len(chunks)
        for i, ctext in enumerate(chunks):
            st = round(i * step, 3)
            en = round(min(total_dur, (i + 1) * step), 3)
            if en <= st:
                en = round(st + 0.5, 3)
            segments_out.append({"start": st, "end": en, "text": ctext})

    validation = validate_subtitle_timestamps(
        segments_out, media_duration_seconds=meta.duration_seconds
    )
    out_stem = settings.renders_dir / "subtitles" / f"{target.stem}_{int(datetime.now(timezone.utc).timestamp())}"
    paths = export_subtitles_srt_and_vtt(segments_out, out_stem)

    return {
        "media_path": str(target.resolve()),
        "engine": engine_used,
        "language": detected_lang,
        "duration_seconds": meta.duration_seconds,
        "segments": segments_out,
        "transcript_text": " ".join(s["text"] for s in segments_out),
        "timestamp_validation": validation,
        **paths,
    }
