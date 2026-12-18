"""End-to-end tests for Milestone 1 (Niche Discovery, Reference Pipeline, Provenance),
Environment Doctor, Google AI Pro Resource Control, 13-Role Multi-Agent Orchestrator,
and User-Controlled Cloud Sync/Recovery.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.main import create_app
from config.settings import Settings
from intelligence.niche_discovery import (
    VideoObservation,
    compute_outlier_ratio,
    lexical_overlap_score,
    score_niche_opportunity,
)
from video_reference_analyzer import verify_video_export_decode


def _make_synthetic_two_scene_mp4(output_file: Path) -> Path:
    """Create a tiny 3s 320x180 MP4 with a clean visual cut at 1.5s for PySceneDetect testing."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=320x180:d=1.5:r=24",
        "-f",
        "lavfi",
        "-i",
        "color=c=yellow:s=320x180:d=1.5:r=24",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map",
        "[v]",
        "-map",
        "2:a",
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
    assert res.returncode == 0, f"Synthetic MP4 creation failed: {res.stderr}"
    return output_file


@pytest.fixture()
def studio_env(tmp_path: Path):
    """Isolated FastAPI TestClient + temp private data root."""
    data_root = tmp_path / "ai-video-studio-data"
    test_settings = Settings(
        app_env="test",
        data_root=data_root,
        media_sources_dir=data_root / "media-sources",
        recordings_dir=data_root / "recordings",
        renders_dir=data_root / "renders",
        temp_dir=data_root / "temp",
        models_dir=data_root / "models",
        hf_home=data_root / "models" / "huggingface",
        whisper_model_dir=data_root / "models" / "whisper",
        tts_model_dir=data_root / "models" / "tts",
        db_path=data_root / "db" / "test_milestone1.db",
    )
    app = create_app(settings=test_settings)
    with TestClient(app) as client:
        yield client, test_settings, tmp_path


def test_environment_doctor_endpoint(studio_env) -> None:
    client, _, _ = studio_env
    res = client.get("/api/doctor")
    assert res.status_code == 200
    body = res.json()
    assert body["overall_ok"] is True
    assert body["ffmpeg"]["available"] is True
    assert body["ffmpeg"]["filters"]["loudnorm"] is True
    assert body["ffmpeg"]["filters"]["xfade"] is True
    assert body["hardware"]["logical_cpus"] >= 1
    assert body["skill"]["installed"] is True


def test_niche_outlier_scoring_and_sqlite_persistence(studio_env) -> None:
    client, _, _ = studio_env
    assert compute_outlier_ratio(100_000, 20_000) == 5.0
    assert lexical_overlap_score("AI Video Editing Guide", "Best Video Editing Workflow") >= 50.0

    direct = score_niche_opportunity(
        "Engineering Disasters Explained",
        "documentary",
        [
            VideoObservation("Why This Bridge Failed", 250_000, 40_000, 20),
            VideoObservation("Deep Sea Tunnel Engineering", 90_000, 45_000, 45),
        ],
    )
    assert direct.outlier_count == 1
    assert direct.total_score > 0

    payload = {
        "name": "Engineering Disasters Explained",
        "category": "documentary",
        "estimated_competitor_saturation": 40,
        "local_production_feasibility": 85,
        "observations": [
            {"title": "Why This Bridge Failed", "views": 250000, "channel_median_views": 40000},
            {"title": "Submarine Hull Collapse", "views": 180000, "channel_median_views": 40000},
        ],
    }
    r1 = client.post("/api/niches/evaluate", json=payload)
    assert r1.status_code == 201
    niche = r1.json()
    assert niche["total_score"] > 50

    # Re-evaluating the same niche updates by fingerprint rather than duplicating
    r2 = client.post("/api/niches/evaluate", json=payload)
    assert r2.status_code == 201
    assert r2.json()["id"] == niche["id"]

    t_res = client.post(
        "/api/topics",
        json={
            "niche_id": niche["id"],
            "title": "How a 2mm Bolt Grounded a Fleet",
            "outlier_ratio": 4.2,
            "keyword_overlap_score": 65.0,
            "target_format": "both",
        },
    )
    assert t_res.status_code == 201
    assert len(client.get("/api/topics").json()) == 1


def test_local_reference_pipeline_scenes_contact_sheet_and_cache(studio_env) -> None:
    client, settings, _ = studio_env
    sample_mp4 = _make_synthetic_two_scene_mp4(settings.media_sources_dir / "synthetic_cut.mp4")

    decode_qa = verify_video_export_decode(sample_mp4)
    assert decode_qa["decode_ok"] is True

    # Reject files outside DATA_ROOT
    bad = client.post(
        "/api/references/analyze-local",
        json={"file_path": r"C:\Windows\System32\cmd.exe"},
    )
    assert bad.status_code == 400

    res = client.post(
        "/api/references/analyze-local",
        json={"file_path": str(sample_mp4), "mode": "both", "enable_whisper": False},
    )
    assert res.status_code == 201
    rec = res.json()
    scenes = json.loads(rec["scenes_json"])
    assert len(scenes) >= 2, f"Expected >=2 detected scenes in blue->yellow cut clip, got {scenes}"

    sheet = Path(rec["contact_sheet_path"])
    assert sheet.is_file()
    with Image.open(sheet) as img:
        assert img.width >= 320 and img.height >= 180

    # Second call hits SHA-256 cache and returns the same persisted record ID
    cached_res = client.post(
        "/api/references/analyze-local",
        json={"file_path": str(sample_mp4), "mode": "both", "enable_whisper": False},
    )
    assert cached_res.status_code == 201
    assert cached_res.json()["id"] == rec["id"]


def test_provenance_sources_and_fact_checker_agent(studio_env) -> None:
    client, _, _ = studio_env
    src = client.post(
        "/api/provenance/sources",
        json={
            "title": "Official Engineering Report",
            "url": "https://example.org/report",
            "source_type": "official",
            "status": "verified",
        },
    ).json()

    # Supported claim without verified source is rejected
    bad_claim = client.post(
        "/api/provenance/claims",
        json={"claim_text": "Unverified fact", "status": "supported", "source_ids": [9999]},
    )
    assert bad_claim.status_code == 400

    # Waived claim without reviewer note is rejected
    bad_waive = client.post(
        "/api/provenance/claims",
        json={"claim_text": "Waived fact", "status": "waived", "reviewer_note": ""},
    )
    assert bad_waive.status_code == 400

    ok_claim = client.post(
        "/api/provenance/claims",
        json={
            "claim_text": "Verified technical measurement",
            "status": "supported",
            "source_ids": [src["id"]],
        },
    )
    assert ok_claim.status_code == 201

    fc_run = client.post(
        "/api/agents/execute",
        json={"role": "fact_checker", "task_summary": "verify_claims", "payload": {}},
    )
    assert fc_run.status_code == 201
    out = json.loads(fc_run.json()["output_json"])
    assert out["passed"] is True
    assert out["verified_sources"] == 1


def test_multi_agent_budget_limits_dedup_cache_and_resource_dashboard(studio_env) -> None:
    client, _, _ = studio_env

    # Verify specialist roles are registered
    roles = client.get("/api/agents/roles").json()
    assert len(roles) >= 13

    # Configure tight monthly budget to test warning & hard-stop enforcement
    upd = client.patch(
        "/api/resources/budget",
        json={"monthly_unit_budget": 2.0, "warning_threshold_pct": 50, "hard_stop_at_limit": True},
    )
    assert upd.status_code == 200
    assert upd.json()["monthly_unit_budget"] == 2.0

    # First AI-role execution consumes 1.5 estimated units -> triggers >=50% warning
    run1 = client.post(
        "/api/agents/execute",
        json={
            "role": "scriptwriter",
            "task_summary": "draft_hook_v1",
            "payload": {"topic": "Bridge design"},
            "requested_estimated_units": 1.5,
        },
    )
    assert run1.status_code == 201
    assert run1.json()["status"] == "completed"

    # Repeating identical request hits SHA-256 cache (0 units!)
    run2 = client.post(
        "/api/agents/execute",
        json={
            "role": "scriptwriter",
            "task_summary": "draft_hook_v1",
            "payload": {"topic": "Bridge design"},
            "requested_estimated_units": 1.5,
        },
    )
    assert run2.status_code == 201
    assert run2.json()["status"] == "cached"
    assert run2.json()["cache_hit"] is True

    # New distinct request exceeding 2.0 budget is blocked by budget guard
    run3 = client.post(
        "/api/agents/execute",
        json={
            "role": "scriptwriter",
            "task_summary": "draft_hook_v2",
            "payload": {"topic": "Tunnel design"},
            "requested_estimated_units": 1.0,
        },
    )
    assert run3.status_code == 201
    assert run3.json()["status"] == "blocked"

    # Deterministic 0-unit role still works even when AI unit budget is tight
    det_run = client.post(
        "/api/agents/execute",
        json={
            "role": "seo",
            "task_summary": "check_metadata",
            "payload": {"title": "How Bridges Survive Storms", "description": "Explainer", "tags": ["engineering"]},
        },
    )
    assert det_run.status_code == 201
    assert det_run.json()["status"] == "completed"

    status_res = client.get("/api/resources/status").json()
    assert status_res["budget"]["estimated_units_consumed"] == 1.5
    assert status_res["budget"]["actual_units_consumed"] == 0.0
    assert status_res["budget"]["warning_active"] is True
    assert status_res["budget"]["cache_hits_this_month"] >= 1
    assert len(status_res["failed_requests"]) >= 1
    assert status_res["google_ai_pro"]["billing_activation_allowed"] is False


def test_cloud_sync_privacy_guard_dedup_progress_and_restore(studio_env) -> None:
    client, settings, tmp_path = studio_env
    mirror_dir = tmp_path / "cloud_mirror_target"
    mirror_dir.mkdir(parents=True, exist_ok=True)

    # 1. Private recording upload is blocked by default
    priv_rec = settings.recordings_dir / "my_voice_take.wav"
    priv_rec.write_bytes(b"RIFF-fake-private-recording")
    blocked = client.post(
        "/api/cloud/sync/queue",
        json={"local_path": str(priv_rec), "category": "original_media", "user_approved": True},
    )
    assert blocked.status_code == 403

    # 2. Research asset requires explicit user approval
    doc_file = settings.renders_dir / "package_manifest.json"
    doc_file.write_text('{"episode": 1}', encoding="utf-8")
    unapproved = client.post(
        "/api/cloud/sync/queue",
        json={"local_path": str(doc_file), "category": "publishing_packages", "user_approved": False},
    )
    assert unapproved.status_code == 403

    # 3. Enable user-configured local_mirror target, queue, sync, dedup, and restore
    client.patch(
        "/api/resources/budget",
        json={
            "cloud_storage_enabled": True,
            "cloud_storage_provider": "local_mirror",
            "cloud_storage_target": str(mirror_dir),
        },
    )
    q1 = client.post(
        "/api/cloud/sync/queue",
        json={"local_path": str(doc_file), "category": "publishing_packages", "user_approved": True},
    )
    assert q1.status_code == 201
    sync_id = q1.json()["id"]

    synced = client.post("/api/cloud/sync/run")
    assert synced.status_code == 200
    assert synced.json()[0]["status"] == "synced"
    assert synced.json()[0]["progress_pct"] == 100

    # Duplicate content detection skips redundant re-upload
    q2 = client.post(
        "/api/cloud/sync/queue",
        json={"local_path": str(doc_file), "category": "publishing_packages", "user_approved": True},
    )
    assert q2.status_code == 201
    assert q2.json()["status"] == "duplicate_skipped"

    # Verified restore to fresh path inside DATA_ROOT
    restored_path = settings.temp_dir / "restored_manifest.json"
    restored = client.post(
        f"/api/cloud/restore/{sync_id}",
        json={"destination_path": str(restored_path)},
    )
    assert restored.status_code == 200
    assert restored.json()["sha256_verified"] is True
    assert restored_path.read_text(encoding="utf-8") == '{"episode": 1}'


def test_no_personal_windows_username_in_docs() -> None:
    """Guard against leaking local C:\\Users\\<username> paths into public repository docs."""
    repo_root = Path(__file__).resolve().parents[1]
    docs_dir = repo_root / "docs"
    current_user = Path.home().name
    ci_generic_users = {"runner", "runneradmin", "root", "ubuntu", "vscode", "codespace"}
    md_files = list(docs_dir.glob("*.md")) + list(repo_root.glob("*.md"))
    for md_file in md_files:
        content = md_file.read_text(encoding="utf-8")
        if current_user and len(current_user) >= 3 and current_user.lower() not in ci_generic_users:
            assert current_user not in content, f"Local profile username leaked in {md_file.name}"
        if current_user:
            assert f"C:\\Users\\{current_user}" not in content, f"Absolute user path leaked in {md_file.name}"
            assert f"/home/{current_user}" not in content, f"Absolute home path leaked in {md_file.name}"
