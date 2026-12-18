"""Backend API, SQLite database, reference analyzer, and governance tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from config.settings import Settings
from publishing.gate import PublishApprovalGate, PublishRequest


@pytest.fixture()
def client(tmp_path: Path):
    """Provide an isolated TestClient backed by a temporary SQLite DB and storage root."""
    test_settings = Settings(
        app_env="test",
        data_root=tmp_path / "data",
        media_sources_dir=tmp_path / "data" / "media-sources",
        recordings_dir=tmp_path / "data" / "recordings",
        renders_dir=tmp_path / "data" / "renders",
        temp_dir=tmp_path / "data" / "temp",
        models_dir=tmp_path / "data" / "models",
        hf_home=tmp_path / "data" / "models" / "huggingface",
        whisper_model_dir=tmp_path / "data" / "models" / "whisper",
        tts_model_dir=tmp_path / "data" / "models" / "tts",
        db_path=tmp_path / "data" / "db" / "test_studio.db",
    )
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint_and_governance(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["runtime"]["sqlite_connected"] is True
    assert body["runtime"]["ffmpeg_available"] is True
    assert body["runtime"]["ffprobe_available"] is True
    assert body["skill"]["installed"] is True
    assert body["governance"]["additional_monthly_budget_eur"] == 0
    assert body["governance"]["require_human_publish_approval"] is True
    assert body["governance"]["allow_auto_publish"] is False


def test_projects_and_resumable_jobs_crud(client: TestClient) -> None:
    p_res = client.post(
        "/api/projects",
        json={"name": "Niche Research Sprint 1", "niche": "undecided", "target_format": "both"},
    )
    assert p_res.status_code == 201
    project = p_res.json()
    assert project["id"] >= 1

    j_res = client.post(
        "/api/jobs",
        json={
            "project_id": project["id"],
            "job_type": "reference_analysis",
            "stage": "intake",
            "checkpoint_json": '{"step": 1}',
        },
    )
    assert j_res.status_code == 201
    job = j_res.json()
    assert job["status"] == "pending"

    u_res = client.patch(
        f"/api/jobs/{job['id']}",
        json={
            "status": "running",
            "stage": "frame_sampling",
            "progress_pct": 45,
            "checkpoint_json": '{"step": 2, "frames_extracted": 6}',
        },
    )
    assert u_res.status_code == 200
    updated = u_res.json()
    assert updated["status"] == "running"
    assert updated["progress_pct"] == 45
    assert "frames_extracted" in updated["checkpoint_json"]


@pytest.mark.parametrize(
    ("url", "expected_platform", "expected_valid"),
    [
        ("https://www.youtube.com/watch?v=kgycqNmuw30", "youtube", True),
        ("https://www.instagram.com/reel/ABC123456/", "instagram", True),
        ("https://www.facebook.com/watch/?v=123456789", "facebook", True),
        ("https://example.com/video.mp4", "unknown", False),
        (r"C:\Windows\System32\cmd.exe", "unknown", False),
    ],
)
def test_reference_inspect_endpoint(
    client: TestClient, url: str, expected_platform: str, expected_valid: bool
) -> None:
    res = client.post("/api/reference/inspect", json={"source": url})
    assert res.status_code == 200
    body = res.json()
    assert body["platform"] == expected_platform
    assert body["is_valid"] is expected_valid


def test_edit_plan_schema_and_rights_validation(client: TestClient) -> None:
    valid_plan = {
        "project_id": "proj-001",
        "target": {"aspect_ratio": "16:9", "width": 1920, "height": 1080, "fps": 30},
        "assets": [
            {
                "asset_id": "clip-1",
                "path": "D:/ai-video-studio-data/media-sources/original_clip.mp4",
                "source": "creator_original",
                "license": "self_owned",
                "rights_status": "owned",
            }
        ],
        "tracks": [
            {
                "track_id": "v1",
                "kind": "video",
                "clips": [{"asset_id": "clip-1", "source_in": 0, "timeline_start": 0, "duration": 5}],
            }
        ],
        "quality_checks": ["verify_audio_levels", "verify_safe_margins"],
    }
    ok_res = client.post("/api/reference/validate-edit-plan", json={"plan": valid_plan})
    assert ok_res.status_code == 200
    assert ok_res.json()["valid"] is True

    uncleared_plan = {
        **valid_plan,
        "assets": [
            {
                **valid_plan["assets"][0],
                "rights_status": "not_cleared",
            }
        ],
    }
    bad_res = client.post("/api/reference/validate-edit-plan", json={"plan": uncleared_plan})
    assert bad_res.status_code == 200
    assert bad_res.json()["valid"] is False
    assert any("not_cleared" in err for err in bad_res.json()["errors"])


def test_publish_approval_gate_and_settings_invariants() -> None:
    gate = PublishApprovalGate()
    req = PublishRequest(project_id=1, title="Test Episode", artifact_name="ep01.mp4")

    with pytest.raises(PermissionError):
        gate.assert_approved(req)

    approved = gate.approve_manually(req)
    gate.assert_approved(approved)

    with pytest.raises(ValueError):
        Settings(allow_auto_publish=True)
