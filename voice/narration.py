"""AI Narration Studio: zero-cost offline Windows SAPI TTS, audio import, pronunciation
dictionary, and synchronized SRT subtitle generation.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any


def apply_pronunciation_dictionary(text: str, entries: list[tuple[str, str]]) -> str:
    """Apply case-insensitive word-boundary phonetic substitutions prior to TTS synthesis."""
    result = text
    for term, phonetic in entries:
        clean_term = term.strip()
        if not clean_term:
            continue
        pattern = re.compile(rf"\b{re.escape(clean_term)}\b", re.IGNORECASE)
        result = pattern.sub(phonetic.strip(), result)
    return result


def list_local_voices() -> list[dict[str, str]]:
    """Query installed offline Windows SAPI voices safely without passing untrusted arguments."""
    voices: list[dict[str, str]] = []
    if sys.platform == "win32":
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.GetInstalledVoices() | ForEach-Object { "
            "[PSCustomObject]@{ name = $_.VoiceInfo.Name; culture = $_.VoiceInfo.Culture.Name } "
            "} | ConvertTo-Json -Compress; "
            "$s.Dispose()"
        )
        try:
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                parsed = json.loads(res.stdout.strip())
                if isinstance(parsed, dict):
                    parsed = [parsed]
                for item in parsed:
                    voices.append(
                        {
                            "name": str(item.get("name", "Default")),
                            "culture": str(item.get("culture", "en-US")),
                            "engine": "windows_sapi",
                        }
                    )
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    if not voices:
        voices.append({"name": "fallback_tone", "culture": "en-US", "engine": "ffmpeg_tone"})
    return voices


def probe_audio_file(audio_path: Path | str, ffprobe_bin: str = "ffprobe") -> dict[str, Any]:
    """Measure audio duration and sample rate using ffprobe."""
    target = Path(audio_path)
    if not target.is_file():
        raise FileNotFoundError(f"Audio file not found: {target}")

    res = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(target),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe audio check failed: {res.stderr.strip()}")

    payload = json.loads(res.stdout)
    fmt = payload.get("format", {})
    streams = payload.get("streams", [])
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if a_stream is None:
        raise ValueError(f"File contains no audio stream: {target}")

    duration = round(float(fmt.get("duration") or a_stream.get("duration") or 0.0), 3)
    sample_rate = int(a_stream.get("sample_rate") or 22050)
    return {
        "duration_seconds": max(0.1, duration),
        "sample_rate": sample_rate,
        "codec_name": str(a_stream.get("codec_name") or "pcm_s16le"),
    }


def _synthesize_fallback_tone_wav(text: str, output_wav: Path, ffmpeg_bin: str = "ffmpeg") -> None:
    words = max(3, len(re.findall(r"\S+", text)))
    dur = round(max(2.0, min(60.0, (words / 145.0) * 60.0)), 2)
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=220:sample_rate=22050:duration={dur}",
        "-af",
        "volume=0.08",
        str(output_wav),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Fallback audio generation failed: {res.stderr.strip()}")


def synthesize_local_narration(
    text: str,
    output_wav: Path | str,
    *,
    temp_dir: Path | str,
    voice_name: str = "",
    rate: int = 0,
    pronunciation_entries: list[tuple[str, str]] | None = None,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> dict[str, Any]:
    """Synthesize offline WAV speech via Windows SAPI (reading text from a UTF-8 file,
    never interpolating untrusted text into a shell command) with FFmpeg fallback.
    """
    cleaned_raw = text.strip()
    if not cleaned_raw:
        raise ValueError("Narration text must not be empty.")

    processed = apply_pronunciation_dictionary(cleaned_raw, pronunciation_entries or [])
    out_path = Path(output_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    work_tmp = Path(temp_dir)
    work_tmp.mkdir(parents=True, exist_ok=True)

    txt_file = work_tmp / f"tts_input_{uuid.uuid4().hex[:10]}.txt"
    engine_used = "windows_sapi"

    try:
        txt_file.write_text(processed, encoding="utf-8")

        if sys.platform == "win32":
            safe_rate = max(-5, min(5, int(rate)))
            child_env = {
                **os.environ,
                "AVS_TTS_TEXT_PATH": str(txt_file.resolve()),
                "AVS_TTS_OUT_PATH": str(out_path.resolve()),
                "AVS_TTS_VOICE": voice_name.strip(),
                "AVS_TTS_RATE": str(safe_rate),
            }
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "try { "
                "  $v = ([string]$env:AVS_TTS_VOICE).Trim(); "
                "  if ($v -and $v -ne 'default' -and $v -ne 'fallback_tone') { "
                "    $match = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Name -eq $v } | Select-Object -First 1; "
                "    if ($match) { $s.SelectVoice($v) } "
                "  } "
                "  $s.Rate = [int]$env:AVS_TTS_RATE; "
                "  $s.SetOutputToWaveFile($env:AVS_TTS_OUT_PATH); "
                "  $body = [string](Get-Content -LiteralPath $env:AVS_TTS_TEXT_PATH -Raw -Encoding UTF8); "
                "  $s.Speak($body); "
                "} finally { $s.Dispose() }"
            )
            res = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    ps_script,
                ],
                env=child_env,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if res.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 200:
                engine_used = "ffmpeg_tone"
                _synthesize_fallback_tone_wav(processed, out_path, ffmpeg_bin=ffmpeg_bin)
        else:
            engine_used = "ffmpeg_tone"
            _synthesize_fallback_tone_wav(processed, out_path, ffmpeg_bin=ffmpeg_bin)
    finally:
        txt_file.unlink(missing_ok=True)

    probe = probe_audio_file(out_path, ffprobe_bin=ffprobe_bin)
    timings = estimate_sentence_timestamps(processed, probe["duration_seconds"])
    return {
        "file_path": str(out_path.resolve()),
        "engine": engine_used,
        "voice_name": voice_name.strip() or "default",
        "raw_text": cleaned_raw,
        "processed_text": processed,
        "duration_seconds": probe["duration_seconds"],
        "sample_rate": probe["sample_rate"],
        "segments": timings,
    }


def estimate_sentence_timestamps(
    text: str,
    total_duration_sec: float,
    *,
    sync_offset_ms: int = 0,
) -> list[dict[str, Any]]:
    """Partition spoken text into proportional timestamped caption segments matching audio duration."""
    raw_chunks = [c.strip() for c in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if c.strip()]
    if not raw_chunks:
        raw_chunks = [text.strip() or "..."]

    # Further split long sentences (>12 words) into readable caption phrases
    phrases: list[str] = []
    for chunk in raw_chunks:
        words = chunk.split()
        if len(words) <= 10:
            phrases.append(chunk)
        else:
            for i in range(0, len(words), 9):
                phrases.append(" ".join(words[i : i + 9]))

    weights = [max(1, len(p)) for p in phrases]
    total_weight = sum(weights)
    offset_sec = sync_offset_ms / 1000.0

    cursor = max(0.0, offset_sec)
    effective_dur = max(0.5, total_duration_sec)
    segments: list[dict[str, Any]] = []

    for idx, (phrase, w) in enumerate(zip(phrases, weights), start=1):
        seg_dur = effective_dur * (w / total_weight)
        start_t = round(cursor, 3)
        end_t = round(cursor + seg_dur, 3)
        cursor += seg_dur
        segments.append({"index": idx, "start": start_t, "end": max(start_t + 0.2, end_t), "text": phrase})

    return segments


def _fmt_srt_time(seconds: float) -> str:
    safe = max(0.0, seconds)
    hrs = int(safe // 3600)
    mins = int((safe % 3600) // 60)
    secs = int(safe % 60)
    millis = int(round((safe - int(safe)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def write_srt_subtitles(segments: list[dict[str, Any]], output_srt: Path | str) -> str:
    """Write standard UTF-8 SubRip (.srt) subtitle file from timed caption segments."""
    out = Path(output_srt)
    out.parent.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        start_str = _fmt_srt_time(float(seg["start"]))
        end_str = _fmt_srt_time(float(seg["end"]))
        blocks.append(f"{idx}\n{start_str} --> {end_str}\n{str(seg['text']).strip()}\n")
    out.write_text("\n".join(blocks), encoding="utf-8")
    return str(out.resolve())
