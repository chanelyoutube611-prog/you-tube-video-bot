"""Google AI Pro verified vs. estimated resource registry.

Strictly distinguishes verified local/Antigravity capabilities from user-reported
subscription benefits that require interactive authentication or explicit setup.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from config.doctor import read_local_hardware_snapshot
from config.settings import Settings


def export_colab_batch_notebook(
    output_dir: Path,
    *,
    task_type: str = "whisper_batch_transcription",
    manifest_items: list[str] | None = None,
) -> dict[str, Any]:
    """Generate a self-contained `.ipynb` notebook bundle for optional user-triggered
    Google Colab GPU execution (never assumes Colab is an always-on headless server).
    """
    import json

    output_dir.mkdir(parents=True, exist_ok=True)
    nb_path = output_dir / f"ai_video_studio_colab_{task_type}.ipynb"
    items_list = manifest_items or ["sample_long_archive.mp4"]

    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "accelerator": "GPU",
        },
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# AI Video Studio — Optional Google Colab GPU Batch Runner\n",
                    "Run this notebook interactively under your Google AI Pro account only for heavy GPU batches. ",
                    "Check your Colab compute unit balance before selecting high-VRAM GPUs.\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "!nvidia-smi\n",
                    "!pip install -q faster-whisper scenedetect[opencv]\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "import json\n",
                    f"BATCH_ITEMS = {json.dumps(items_list)}\n",
                    "print('Ready to process user-uploaded batch items:', BATCH_ITEMS)\n",
                ],
            },
        ],
    }
    nb_path.write_text(json.dumps(notebook, indent=2), encoding="utf-8")
    return {
        "notebook_path": str(nb_path.resolve()),
        "task_type": task_type,
        "item_count": len(items_list),
        "execution_mode": "user_triggered_interactive_colab",
    }


def build_google_ai_pro_profile(
    settings: Settings,
    quota_config: dict[str, Any],
) -> dict[str, Any]:
    """Return structured, transparent subscription and resource status."""
    hw = read_local_hardware_snapshot(settings.data_root)
    has_api_key = bool(settings.gemini_api_key.strip())

    return {
        "subscription_plan": "Google AI Pro",
        "billing_activation_allowed": False,
        "additional_monthly_budget_eur": 0,
        "verified_facts": [
            {
                "resource": "Google Antigravity Interactive AI",
                "status": "verified_active",
                "programmatic_api": False,
                "detail": "Authenticated interactively in Antigravity (Gemini 4 Neon / Carbon / Hydrogen / Orchestrator available in app).",
            },
            {
                "resource": "Local CPU & FFmpeg Pipeline",
                "status": "verified_active",
                "programmatic_api": True,
                "detail": f"{hw['logical_cpus']} logical CPUs, {hw['ram_total_gb']} GB RAM, {hw['data_disk_free_gb']} GB free on data drive; {hw['local_gpu_note']}.",
            },
            {
                "resource": "Standalone Gemini Developer API Key",
                "status": "configured_opt_in" if has_api_key else "not_configured",
                "programmatic_api": has_api_key,
                "detail": (
                    "Opt-in key detected in environment (no billing enabled by app)."
                    if has_api_key
                    else "Not set. Google AI Pro does NOT automatically grant unlimited standalone Gemini API quota."
                ),
            },
            {
                "resource": "Google Drive Local Integration",
                "status": "desktop_installed" if hw["google_drive_desktop_installed"] else "not_connected",
                "programmatic_api": bool(quota_config.get("cloud_storage_enabled")),
                "detail": (
                    "Google Drive for Desktop detected locally."
                    if hw["google_drive_desktop_installed"]
                    else "Google Drive for Desktop not installed and no Google Drive OAuth/plugin account connected yet."
                ),
            },
        ],
        "reported_subscription_benefits_requiring_verification": [
            {
                "resource": "Cloud GPU (Reported: 96 GB GPU via Google Colab)",
                "programmatic_status": "interactive_only_not_daemon",
                "enabled_in_app": bool(quota_config.get("cloud_gpu_enabled")),
                "constraints": [
                    "Google Colab is an interactive notebook runtime with session timeouts and ephemeral local disk—not a permanently running server.",
                    "Actual assigned GPU (T4 / L4 / A100 / 96 GB class) and unit burn rate vary dynamically by availability.",
                    "Use only for batch-heavy workloads (e.g., large-v3 transcription, heavy visual batching) via explicit export/import handoff.",
                ],
                "recommended_workloads": [
                    "Batch Whisper large-v3 transcription on long source archives",
                    "Heavy multi-video visual analysis or batch image generation when explicitly triggered",
                ],
                "keep_local_workloads": [
                    "ffprobe metadata, PySceneDetect cuts, frame contact sheets, SQLite queries, niche outlier math, short CPU INT8 Whisper, FFmpeg encoding",
                ],
            },
            {
                "resource": "Monthly AI Usage Allowance (Reported: 200 units/month)",
                "programmatic_status": "tracked_locally_estimated_until_provider_reports",
                "configured_budget_units": float(quota_config.get("monthly_unit_budget", 200.0)),
                "warning_threshold_pct": int(quota_config.get("warning_threshold_pct", 80)),
                "constraints": [
                    "Unit burn rate is NOT uniform across models or Colab GPU classes; estimated and actual consumption are stored separately.",
                    "Application never purchases additional credits or enables overage billing.",
                ],
            },
            {
                "resource": "Cloud Storage (Reported: 5 TB Google One / Google Drive)",
                "programmatic_status": (
                    f"configured:{quota_config.get('cloud_storage_provider', 'none')}"
                    if quota_config.get("cloud_storage_enabled")
                    else "unconnected_optional"
                ),
                "enabled_in_app": bool(quota_config.get("cloud_storage_enabled")),
                "constraints": [
                    "Keep SQLite database and active editing scratch local on D:\\ai-video-studio-data.",
                    "Requires user-approved setup (Antigravity Google Drive plugin, OAuth Desktop credentials, or mounted archival path).",
                    "Private voice recordings and raw source footage are blocked from upload unless explicitly enabled by user.",
                ],
            },
        ],
        "model_providers": [
            {
                "id": "deterministic_python",
                "tier": "deterministic",
                "unit_cost_estimate": 0.0,
                "available": True,
                "purpose": "Outlier math, EDL validation, FFmpeg/FFprobe QA, fact-link checks, SHA-256 caching",
            },
            {
                "id": "local_cpu_media",
                "tier": "local_cpu",
                "unit_cost_estimate": 0.0,
                "available": True,
                "purpose": "PySceneDetect, Pillow contact sheets, faster-whisper CPU INT8, FFmpeg QSV/libx264",
            },
            {
                "id": "antigravity_interactive",
                "tier": "cloud_standard",
                "unit_cost_estimate": None,
                "available": True,
                "purpose": "Complex research, niche synthesis, script quality, visual reasoning via Antigravity session",
            },
            {
                "id": "gemini_api_opt_in",
                "tier": "cloud_standard",
                "unit_cost_estimate": None,
                "available": has_api_key,
                "purpose": "Optional programmatic Gemini calls (only if user supplies a no-billing API key)",
            },
            {
                "id": "colab_gpu_handoff",
                "tier": "cloud_heavy",
                "unit_cost_estimate": None,
                "available": bool(quota_config.get("cloud_gpu_enabled")),
                "purpose": "Optional interactive notebook offload for heavy GPU-bound batches",
            },
        ],
    }
