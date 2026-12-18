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
    Google Colab GPU execution with runtime hardware detection, SHA-256 checkpointing,
    retries, and a downloadable `colab_results_bundle.json` return payload.

    Never assumes 96 GB GPU availability is permanent or guaranteed.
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
                    "**Interactive Authorization Notice:** Google Colab is an interactive browser session, **not** an always-on server, and a 96 GB GPU is **never guaranteed**. ",
                    "Sign in interactively with your Google AI Pro account, verify assigned GPU VRAM below before starting heavy batches, and download `colab_results_bundle.json` at the end to import results back into AI Video Studio (`POST /api/resources/colab-import`).\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 1. Detect actual assigned Colab hardware (never assume 96 GB VRAM)\n",
                    "import os, shutil, subprocess\n",
                    "gpu_info = {'cuda_available': False, 'device_name': 'CPU_ONLY', 'vram_gb': 0.0}\n",
                    "try:\n",
                    "    import torch\n",
                    "    if torch.cuda.is_available():\n",
                    "        props = torch.cuda.get_device_properties(0)\n",
                    "        gpu_info = {'cuda_available': True, 'device_name': props.name, 'vram_gb': round(props.total_memory / (1024**3), 2)}\n",
                    "except Exception as exc:\n",
                    "    gpu_info['probe_note'] = str(exc)\n",
                    "disk_free_gb = round(shutil.disk_usage('.').free / (1024**3), 2)\n",
                    "print('Detected Runtime Hardware:', gpu_info, 'Free Disk GB:', disk_free_gb)\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 2. Install batch dependencies\n",
                    "!pip install -q faster-whisper scenedetect[opencv]\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 3. Resumable batch runner with checkpointing and retries\n",
                    "import hashlib, json, pathlib, time\n",
                    "from datetime import datetime, timezone\n",
                    "from faster_whisper import WhisperModel\n",
                    "from scenedetect import ContentDetector, SceneManager, open_video\n\n",
                    f"TASK_TYPE = {json.dumps(task_type)}\n",
                    f"BATCH_ITEMS = {json.dumps(items_list)}\n",
                    "CHECKPOINT_FILE = pathlib.Path('colab_batch_checkpoint.json')\n",
                    "checkpoint = json.loads(CHECKPOINT_FILE.read_text()) if CHECKPOINT_FILE.exists() else {'completed': {}}\n",
                    "device = 'cuda' if gpu_info['cuda_available'] else 'cpu'\n",
                    "compute_type = 'float16' if gpu_info['cuda_available'] else 'int8'\n",
                    "model_name = 'large-v3' if gpu_info['vram_gb'] >= 12 else ('medium' if gpu_info['cuda_available'] else 'base')\n",
                    "whisper_model = WhisperModel(model_name, device=device, compute_type=compute_type)\n\n",
                    "for item in BATCH_ITEMS:\n",
                    "    p = pathlib.Path(item)\n",
                    "    if not p.exists():\n",
                    "        print('Skipping missing upload:', item)\n",
                    "        continue\n",
                    "    sha = hashlib.sha256(p.read_bytes()).hexdigest()\n",
                    "    if sha in checkpoint['completed']:\n",
                    "        print('Already checkpointed:', item)\n",
                    "        continue\n",
                    "    for attempt in range(3):\n",
                    "        try:\n",
                    "            segs, info = whisper_model.transcribe(str(p), vad_filter=True)\n",
                    "            seg_list = [{'start': round(s.start, 3), 'end': round(s.end, 3), 'text': s.text.strip()} for s in segs if s.text.strip()]\n",
                    "            vid = open_video(str(p))\n",
                    "            sm = SceneManager(); sm.add_detector(ContentDetector(threshold=27.0)); sm.detect_scenes(vid)\n",
                    "            scenes = [{'scene_index': i+1, 'start_seconds': round(a.seconds,3), 'end_seconds': round(b.seconds,3), 'duration_seconds': round(b.seconds-a.seconds,3)} for i,(a,b) in enumerate(sm.get_scene_list(start_in_scene=True))]\n",
                    "            checkpoint['completed'][sha] = {'source_file': p.name, 'source_hash': sha, 'language': info.language, 'segments': seg_list, 'scenes': scenes}\n",
                    "            CHECKPOINT_FILE.write_text(json.dumps(checkpoint, indent=2))\n",
                    "            break\n",
                    "        except Exception as err:\n",
                    "            if attempt == 2: raise\n",
                    "            time.sleep(2 ** attempt)\n\n",
                    "bundle = {'schema': 'ai_video_studio_colab_bundle_v1', 'task_type': TASK_TYPE, 'generated_at': datetime.now(timezone.utc).isoformat(), 'hardware': gpu_info, 'model_used': model_name, 'items': list(checkpoint['completed'].values())}\n",
                    "pathlib.Path('colab_results_bundle.json').write_text(json.dumps(bundle, indent=2))\n",
                    "print('Saved colab_results_bundle.json with', len(bundle['items']), 'processed item(s).')\n",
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
        "supports_hardware_detection": True,
        "supports_resumable_checkpoints": True,
        "return_bundle_filename": "colab_results_bundle.json",
    }


def import_colab_results_bundle(
    db: Any,
    bundle: dict[str, Any],
    *,
    project_id: int | None = None,
) -> dict[str, Any]:
    """Validate and ingest a returned `colab_results_bundle.json` back into local SQLite."""
    import hashlib
    import json

    from database.models import ReferenceAnalysisRecord
    from voice.whisper_manager import validate_subtitle_timestamps

    if bundle.get("schema") != "ai_video_studio_colab_bundle_v1":
        raise ValueError("Unsupported Colab bundle schema. Expected 'ai_video_studio_colab_bundle_v1'.")

    raw_items = bundle.get("items")
    if not isinstance(raw_items, list):
        raise ValueError("Colab results bundle 'items' must be a list.")

    hw = bundle.get("hardware") or {}
    imported_ids: list[int] = []
    for item in raw_items:
        src_name = str(item.get("source_file") or "colab_batch_item.mp4")
        src_hash = str(item.get("source_hash") or hashlib.sha256(src_name.encode("utf-8")).hexdigest())
        segments = list(item.get("segments") or [])
        ts_check = validate_subtitle_timestamps(segments)
        if not ts_check["valid"]:
            raise ValueError(f"Invalid subtitle timestamps in '{src_name}': {'; '.join(ts_check['errors'])}")
        scenes = list(item.get("scenes") or [])
        transcript_text = " ".join(str(s.get("text") or "").strip() for s in segments).strip()

        rec = ReferenceAnalysisRecord(
            project_id=project_id,
            source=f"colab://{src_name}",
            platform="colab_batch_import",
            source_hash=src_hash,
            mode="detailed",
            access_method="user_colab_gpu_return_bundle",
            metadata_json=json.dumps({"hardware": hw, "model_used": bundle.get("model_used", "")}),
            scenes_json=json.dumps(scenes),
            pacing_json=json.dumps({"scene_count": len(scenes), "segment_count": len(segments)}),
            techniques_json=json.dumps([]),
            transcript_text=transcript_text,
            evidence_types_json=json.dumps(["colab_whisper_transcript", "colab_pyscenedetect"]),
            confidence="high" if segments else "medium",
            recipe_json=json.dumps({"imported_from_colab": True}),
            limitations_json=json.dumps(["Processed interactively in Google Colab and imported locally."]),
        )
        db.add(rec)
        db.flush()
        imported_ids.append(rec.id)

    db.commit()
    return {
        "imported_count": len(imported_ids),
        "reference_analysis_ids": imported_ids,
        "detected_colab_hardware": hw,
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
