"""Unified Environment Doctor & local hardware telemetry (zero external dependencies).

Probes Python, FFmpeg filters/encoders (including Intel QSV), FFprobe, D: disk space,
local CPU/RAM, GPU acceleration posture, and video-reference-analyzer skill status.
"""

from __future__ import annotations

import ctypes
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from config.settings import Settings
from video_reference_analyzer import load_skill_manifest

REQUIRED_FFMPEG_FILTERS = ("xfade", "sidechaincompress", "loudnorm", "zoompan", "ass")
CANDIDATE_ENCODERS = ("libx264", "h264_qsv", "hevc_qsv", "h264_nvenc")


def _run_probe(cmd: list[str], timeout: int = 10) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return res.stdout if res.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def probe_ffmpeg_capabilities(ffmpeg_bin: str = "ffmpeg") -> dict[str, Any]:
    """Inspect FFmpeg version, required filters, and hardware/CPU encoders."""
    resolved = shutil.which(ffmpeg_bin)
    if not resolved:
        return {
            "available": False,
            "path": None,
            "version": None,
            "filters": {f: False for f in REQUIRED_FFMPEG_FILTERS},
            "encoders": {e: False for e in CANDIDATE_ENCODERS},
            "recommended_encoder": None,
        }

    ver_out = _run_probe([resolved, "-hide_banner", "-version"])
    ver_match = re.search(r"ffmpeg version (\S+)", ver_out)
    version = ver_match.group(1) if ver_match else "unknown"

    filters_out = _run_probe([resolved, "-hide_banner", "-filters"])
    encoders_out = _run_probe([resolved, "-hide_banner", "-encoders"])

    filters = {
        flt: re.search(rf"^\s*\S+\s+{re.escape(flt)}\s", filters_out, re.M) is not None
        for flt in REQUIRED_FFMPEG_FILTERS
    }
    encoders = {
        enc: re.search(rf"^\s*\S+\s+{re.escape(enc)}\s", encoders_out, re.M) is not None
        for enc in CANDIDATE_ENCODERS
    }

    recommended = "libx264"
    if encoders.get("h264_qsv"):
        recommended = "h264_qsv (fallback: libx264)"

    return {
        "available": True,
        "path": resolved,
        "version": version,
        "filters": filters,
        "encoders": encoders,
        "recommended_encoder": recommended,
    }


def read_local_hardware_snapshot(data_root: Path) -> dict[str, Any]:
    """Read local CPU count, RAM usage, disk space, and CUDA/GPU availability."""
    cpu_count = os.cpu_count() or 1
    ram_total_gb: float | None = None
    ram_free_gb: float | None = None
    ram_used_pct: float | None = None

    if sys.platform == "win32":
        class _MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem = _MemoryStatusEx()
        mem.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            ram_total_gb = round(mem.ullTotalPhys / (1024**3), 2)
            ram_free_gb = round(mem.ullAvailPhys / (1024**3), 2)
            ram_used_pct = float(mem.dwMemoryLoad)

    disk_target = data_root if data_root.exists() else Path.cwd()
    disk = shutil.disk_usage(disk_target)
    disk_free_gb = round(disk.free / (1024**3), 2)
    disk_total_gb = round(disk.total / (1024**3), 2)

    cuda_available = shutil.which("nvidia-smi") is not None
    google_drive_desktop = Path(r"C:\Program Files\Google\Drive File Stream").exists()

    return {
        "platform": platform.platform(),
        "logical_cpus": cpu_count,
        "ram_total_gb": ram_total_gb,
        "ram_free_gb": ram_free_gb,
        "ram_used_pct": ram_used_pct,
        "data_disk_path": str(disk_target),
        "data_disk_free_gb": disk_free_gb,
        "data_disk_total_gb": disk_total_gb,
        "local_cuda_available": cuda_available,
        "local_gpu_note": (
            "NVIDIA GPU detected"
            if cuda_available
            else "No CUDA GPU detected (CPU INT8 for Whisper; Intel QSV / libx264 for FFmpeg)"
        ),
        "google_drive_desktop_installed": google_drive_desktop,
    }


def run_environment_doctor(settings: Settings) -> dict[str, Any]:
    """Run unified setup and capability checks shared by API and CLI."""
    ffmpeg_info = probe_ffmpeg_capabilities(settings.ffmpeg_bin)
    ffprobe_path = shutil.which(settings.ffprobe_bin)
    skill = load_skill_manifest()
    hardware = read_local_hardware_snapshot(settings.data_root)

    checks: list[dict[str, Any]] = [
        {
            "ok": sys.version_info >= (3, 11),
            "label": "Python Runtime",
            "detail": sys.version.split()[0],
        },
        {
            "ok": ffmpeg_info["available"],
            "label": "FFmpeg",
            "detail": (
                f"{ffmpeg_info['version']} (recommended encoder: {ffmpeg_info['recommended_encoder']})"
                if ffmpeg_info["available"]
                else "ffmpeg not found on PATH"
            ),
        },
        {
            "ok": ffprobe_path is not None,
            "label": "FFprobe",
            "detail": ffprobe_path or "ffprobe not found on PATH",
        },
        {
            "ok": all(ffmpeg_info["filters"].values()) if ffmpeg_info["available"] else False,
            "label": "FFmpeg Production Filters",
            "detail": ", ".join(
                f"{k}={'ok' if v else 'missing'}" for k, v in ffmpeg_info["filters"].items()
            ),
        },
        {
            "ok": True if ffmpeg_info["encoders"].get("h264_qsv") else None,
            "label": "Intel QSV Hardware Encoder",
            "detail": (
                "h264_qsv available in FFmpeg build"
                if ffmpeg_info["encoders"].get("h264_qsv")
                else "h264_qsv not listed; CPU libx264 will be used"
            ),
        },
        {
            "ok": skill.installed,
            "label": "video-reference-analyzer Skill",
            "detail": f"{len(skill.present_files)}/6 files verified"
            if skill.installed
            else f"Missing: {', '.join(skill.missing_files)}",
        },
        {
            "ok": hardware["data_disk_free_gb"] >= 10.0,
            "label": "Private Storage Headroom (D:)",
            "detail": f"{hardware['data_disk_free_gb']} GB free / {hardware['data_disk_total_gb']} GB total",
        },
        {
            "ok": not settings.allow_auto_publish and settings.require_human_publish_approval,
            "label": "Human Publish Approval Gate",
            "detail": "Active (ALLOW_AUTO_PUBLISH=false)",
        },
    ]

    return {
        "overall_ok": all(item["ok"] is not False for item in checks),
        "checks": checks,
        "ffmpeg": ffmpeg_info,
        "hardware": hardware,
        "skill": skill.model_dump(),
    }
