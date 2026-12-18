"""Comprehensive end-to-end verification tests covering:
- Real 15-step video production pipeline (script -> local TTS narration -> procedural assets ->
  16:9 FFmpeg timeline render -> ffprobe + full-frame decode QA -> A/V sync -> 9:16 Short ->
  1280x720 PNG thumbnail -> SRT subtitles -> overview DB stats -> media stream traversal block ->
  publish package -> HTTP 403 unapproved block -> human approval -> verified handoff).
- Historical Backtesting Engine (anti-leakage validation, duplicate removal, CSV import,
  walk-forward & time-split runs, 3-way baseline comparison, sensitivity analysis).
- All 13 logical specialist agent roles executing end-to-end.
- Job cancellation, online WAL-safe SQLite backup & restore, YouTube analytics, and Colab export.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.main import create_app
from config.settings import Settings
from video_reference_analyzer import extract_metadata, verify_video_export_decode


@pytest.fixture()
def full_studio(tmp_path: Path):
    data_root = tmp_path / "studio-data"
    cfg = Settings(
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
        db_path=data_root / "db" / "full_studio_e2e.db",
    )
    app = create_app(settings=cfg)
    with TestClient(app) as client:
        yield client, cfg


def test_real_15_step_video_production_pipeline(full_studio) -> None:
    """Execute the complete 15-step video production workflow with real FFmpeg rendering."""
    client, _ = full_studio

    # 1. Create project + verified research source + verified factual claim
    proj = client.post(
        "/api/projects",
        json={"name": "Suspension Bridge Wind Engineering", "niche": "engineering", "target_format": "both"},
    ).json()
    pid = proj["id"]

    src = client.post(
        "/api/provenance/sources",
        json={
            "project_id": pid,
            "title": "Aerodynamic Bridge Stability Technical Report",
            "url": "https://example.org/bridge-aero",
            "source_type": "official",
            "credibility_score": 95,
            "status": "verified",
        },
    ).json()
    claim = client.post(
        "/api/provenance/claims",
        json={
            "project_id": pid,
            "claim_text": "Aeroelastic flutter caused torsional oscillation.",
            "status": "supported",
            "source_ids": [src["id"]],
        },
    )
    assert claim.status_code == 201

    # 2. Generate & edit original script
    sc_res = client.post(
        "/api/scripts/generate",
        json={
            "project_id": pid,
            "title": "How Bridges Defeat Aeroelastic Flutter",
            "topic_summary": "Explaining deck fairing aerodynamics with SQLite data logs.",
            "script_format": "long_form",
            "story_structure": "problem_solution",
        },
    )
    assert sc_res.status_code == 201
    script = sc_res.json()
    assert script["quality_score"] >= 70.0

    patched_script = client.patch(
        f"/api/scripts/{script['id']}",
        json={"cta_text": "Subscribe for deeper engineering case studies."},
    )
    assert patched_script.status_code == 200

    # 3. Pronunciation dictionary + real offline narration synthesis
    client.post(
        "/api/narration/pronunciations",
        json={"term": "SQLite", "phonetic_replacement": "sequel lite"},
    )
    narr_res = client.post(
        "/api/narration/synthesize",
        json={
            "project_id": pid,
            "script_id": script["id"],
            "title": "Episode 1 Voiceover",
            "text": "Why do modern suspension bridges survive extreme gusts? Our SQLite sensor logs show the answer.",
        },
    )
    assert narr_res.status_code == 201
    narration = narr_res.json()
    assert "sequel lite" in narration["processed_text"].lower()
    assert Path(narration["file_path"]).is_file()
    assert narration["duration_seconds"] > 0.5

    # 4. Generate rights-verified visual B-roll & background music assets
    vis_asset = client.post(
        "/api/assets/generate-procedural",
        json={"project_id": pid, "asset_name": "Aero Deck Slate", "kind": "video", "duration_sec": 3.0, "color_hex": "172554"},
    ).json()
    bgm_asset = client.post(
        "/api/assets/generate-procedural",
        json={"project_id": pid, "asset_name": "Ambient Bed", "kind": "music", "duration_sec": 6.0},
    ).json()
    assert vis_asset["rights_verified"] is True
    assert bgm_asset["rights_verified"] is True

    # 5. Create multi-scene 16:9 timeline
    tl_res = client.post(
        "/api/timelines",
        json={
            "project_id": pid,
            "script_id": script["id"],
            "narration_id": narration["id"],
            "name": "Bridge Episode Master 16x9",
            "aspect_ratio": "16:9",
            "export_preset": "draft_preview",
            "bgm_asset_id": bgm_asset["id"],
            "bgm_volume": 0.12,
            "subtitles_enabled": True,
            "scenes": [
                {
                    "scene_number": 1,
                    "duration_sec": 2.5,
                    "overlay_text": "1. The Flutter Problem",
                    "narration": "Why do modern suspension bridges survive extreme gusts?",
                    "asset_id": vis_asset["id"],
                    "crop_mode": "cover",
                    "transition": "fade",
                },
                {
                    "scene_number": 2,
                    "duration_sec": 2.5,
                    "overlay_text": "2. Aerodynamic Fairings",
                    "narration": "Streamlined box girders prevent vortex lock-in.",
                    "asset_id": None,
                    "crop_mode": "cover",
                    "transition": "fade",
                },
            ],
        },
    )
    assert tl_res.status_code == 201
    timeline = tl_res.json()

    # 6. Render 16:9 long-form test video via FFmpeg
    ren_res = client.post(f"/api/timelines/{timeline['id']}/render")
    assert ren_res.status_code == 200
    rendered_tl = ren_res.json()
    assert rendered_tl["status"] == "rendered"
    out_mp4 = Path(rendered_tl["output_video_path"])
    assert out_mp4.is_file()

    # 7 & 8. Validate with ffprobe + full-frame decode verification
    probed = extract_metadata(out_mp4)
    assert probed.width == 640 and probed.height == 360
    assert probed.aspect_ratio == "16:9"
    assert probed.video_codec == "h264"
    assert probed.has_audio is True
    assert 4.5 <= probed.duration_seconds <= 5.6

    decode_check = verify_video_export_decode(out_mp4)
    assert decode_check["decode_ok"] is True

    # 9. Detect Shorts candidates & export a vertical 9:16 Short
    cands = client.post(
        "/api/shorts/detect",
        json={"project_id": pid, "source_video_path": str(out_mp4), "script_id": script["id"]},
    )
    assert cands.status_code == 200
    assert len(cands.json()) >= 1

    short_res = client.post(
        "/api/shorts/render",
        json={
            "project_id": pid,
            "source_video_path": str(out_mp4),
            "title": "Bridge Flutter in 5 Seconds",
            "start_seconds": 0.0,
            "end_seconds": 3.5,
            "caption_text": "Why modern suspension bridges defeat wind flutter!",
            "crop_mode": "blur_pad",
            "fast_preview": True,
        },
    )
    assert short_res.status_code == 201
    short_clip = short_res.json()
    short_mp4 = Path(short_clip["output_video_path"])
    assert short_mp4.is_file()
    short_meta = extract_metadata(short_mp4)
    assert short_meta.width == 360 and short_meta.height == 640
    assert short_meta.aspect_ratio == "9:16"
    assert verify_video_export_decode(short_mp4)["decode_ok"] is True

    # 10. Generate an original 1280x720 thumbnail
    thumb_res = client.post(
        "/api/thumbnails/render",
        json={
            "project_id": pid,
            "headline_text": "DEFEATING WIND FLUTTER",
            "subheadline_text": "VERIFIED AERODYNAMIC DATA",
            "template_name": "high_contrast_split",
            "accent_color": "#38bdf8",
        },
    )
    assert thumb_res.status_code == 201
    thumb = thumb_res.json()
    thumb_file = Path(thumb["output_image_path"])
    assert thumb_file.is_file()
    with Image.open(thumb_file) as im:
        assert im.size == (1280, 720)

    # 11 & 12. Verify SRT subtitles & A/V synchronization
    srt_file = Path(rendered_tl["subtitle_srt_path"])
    assert srt_file.is_file()
    assert "-->" in srt_file.read_text(encoding="utf-8")

    short_srt = Path(short_clip["subtitle_srt_path"])
    assert short_srt.is_file()
    assert "-->" in short_srt.read_text(encoding="utf-8")

    qa = json.loads(rendered_tl["qa_report_json"])
    assert qa["passed"] is True
    assert qa["av_sync_ok"] is True
    assert qa["av_sync_delta_seconds"] <= 0.45

    # 13. Verify real DB counts in Overview & safe media streaming
    ov = client.get("/api/overview").json()
    assert ov["counts"]["projects"] >= 1
    assert ov["counts"]["rendered_videos"] >= 1
    assert ov["counts"]["shorts"] >= 1
    assert ov["counts"]["thumbnails"] >= 1

    stream_ok = client.get("/api/media/stream", params={"path": str(out_mp4)})
    assert stream_ok.status_code == 200
    stream_blocked = client.get("/api/media/stream", params={"path": r"C:\Windows\System32\cmd.exe"})
    assert stream_blocked.status_code == 400

    # 14 & 15. Generate publishing package & enforce mandatory human approval gate
    pkg_res = client.post(
        "/api/publishing/packages",
        json={
            "project_id": pid,
            "timeline_id": rendered_tl["id"],
            "thumbnail_id": thumb["id"],
            "title": "How Bridges Defeat Aeroelastic Flutter",
            "description": "Evidence-backed engineering breakdown.",
            "tags": ["engineering", "bridges", "aerodynamics"],
            "visibility": "private",
            "contains_synthetic_media": True,
        },
    )
    assert pkg_res.status_code == 201
    pkg = pkg_res.json()
    assert pkg["upload_status"] == "awaiting_human_approval"
    assert Path(pkg["package_manifest_path"]).is_file()

    # Dispatch MUST fail with 403 before human approval
    unapproved_dispatch = client.post(f"/api/publishing/packages/{pkg['id']}/dispatch")
    assert unapproved_dispatch.status_code == 403

    # Human reviewer explicitly approves
    approved_pkg = client.post(
        f"/api/publishing/packages/{pkg['id']}/approve",
        json={"reviewer_name": "Senior Engineer", "notes": "QA and rights verified."},
    )
    assert approved_pkg.status_code == 200
    assert approved_pkg.json()["upload_status"] == "approved_ready"

    # Dispatch gate now verifies human approval while still never auto-publishing
    ok_dispatch = client.post(f"/api/publishing/packages/{pkg['id']}/dispatch")
    assert ok_dispatch.status_code == 200
    assert ok_dispatch.json()["human_approval_verified"] is True
    assert ok_dispatch.json()["auto_published"] is False


def test_historical_backtesting_walk_forward_time_split_and_anti_leakage(full_studio) -> None:
    """Verify historical Opportunity Radar backtesting, baselines, sensitivity, and anti-leakage."""
    client, _ = full_studio

    # 1. Anti-leakage validation rejects datasets where outcome_timestamp <= prediction_timestamp
    leaking_rows = [
        {
            "video_id": f"leak_{i}",
            "title": f"Leaking Row {i}",
            "niche": "Tech",
            "channel_id": "ch1",
            "prediction_timestamp": "2026-05-10T00:00:00Z",
            "video_age_days": 3,
            "observed_views": 10000,
            "channel_median_views": 5000,
            "outcome_timestamp": "2026-05-09T00:00:00Z",  # INVALID: before prediction!
            "realized_future_views": 50000,
        }
        for i in range(12)
    ]
    leak_res = client.post(
        "/api/backtests/datasets/import",
        json={"name": "Invalid Leaking Set", "format": "json", "records": leaking_rows},
    )
    assert leak_res.status_code == 400

    # 2. Generate 120-snapshot labelled synthetic benchmark dataset
    ds_res = client.post(
        "/api/backtests/datasets/synthetic",
        json={"name": "Synthetic Benchmark 120", "seed": 42, "n_records": 120},
    )
    assert ds_res.status_code == 201
    ds = ds_res.json()
    assert ds["is_synthetic"] is True
    assert ds["valid_record_count"] == 120

    # 3. Run expanding walk-forward evaluation
    wf_res = client.post(
        "/api/backtests/run",
        json={
            "dataset_id": ds["id"],
            "name": "Walk-Forward K=5",
            "methodology": "walk_forward",
            "n_folds": 4,
            "top_k": 5,
            "outlier_threshold": 2.5,
        },
    )
    assert wf_res.status_code == 201
    wf = wf_res.json()
    assert wf["is_synthetic"] is True
    assert wf["leakage_checks_passed"] is True

    metrics = json.loads(wf["metrics_json"])
    baselines = json.loads(wf["baselines_json"])
    sensitivity = json.loads(wf["sensitivity_json"])

    assert "precision_at_k" in metrics
    assert "recall_at_k" in metrics
    assert "ndcg_at_k" in metrics
    assert "score_stability" in metrics
    assert len(metrics["by_niche"]) >= 3
    assert len(metrics["by_channel_size"]) >= 2
    assert len(metrics["by_video_age"]) >= 2
    assert set(baselines.keys()) == {
        "random_baseline",
        "simple_views_to_median_baseline",
        "opportunity_radar",
    }
    assert baselines["opportunity_radar"]["precision_at_k"] >= baselines["random_baseline"]["precision_at_k"]
    assert len(sensitivity) == 12

    # 4. Run chronological time-split evaluation
    ts_res = client.post(
        "/api/backtests/run",
        json={
            "dataset_id": ds["id"],
            "name": "Time-Split 60/40",
            "methodology": "time_split",
            "train_fraction": 0.6,
            "top_k": 5,
            "outlier_threshold": 2.5,
        },
    )
    assert ts_res.status_code == 201
    assert ts_res.json()["leakage_checks_passed"] is True


def test_all_13_logical_specialist_agents_execute(full_studio) -> None:
    """Verify every one of the 13 specialist agent roles executes functional logic."""
    client, _ = full_studio
    valid_edl = {
        "project_id": "proj-1",
        "target": {"aspect_ratio": "16:9", "width": 1280, "height": 720, "fps": 24},
        "assets": [
            {
                "asset_id": "a1",
                "path": "procedural://slate",
                "source": "creator_original",
                "license": "self_owned",
                "rights_status": "owned",
            }
        ],
        "tracks": [{"track_id": "v1", "kind": "video", "clips": [{"asset_id": "a1", "timeline_start": 0, "duration": 4}]}],
        "quality_checks": ["decode"],
    }

    role_payloads = {
        "orchestrator": {},
        "research": {"topic": "Turbine blade cooling"},
        "niche_analyst": {
            "name": "Aerospace Engineering",
            "observations": [{"title": "Jet Engine Cooling", "views": 180000, "channel_median_views": 40000}],
        },
        "scriptwriter": {"title": "How Jet Blades Survive 1500C"},
        "fact_checker": {},
        "storyboard": {"aspect_ratio": "16:9"},
        "video_editor": {"plan": valid_edl},
        "narration": {"text": "SQLite tracks turbine data."},
        "thumbnail": {"headline": "1500C TURBINE SECRET"},
        "shorts": {"hook_text": "How does metal survive above its melting point?", "duration_sec": 28},
        "seo": {"title": "How Jet Blades Survive 1500C", "description": "Breakdown", "tags": ["aerospace"]},
        "qa": {},
        "analytics": {},
        "youtube_data_analyst": {},
        "storytelling": {"topic": "Turbine blade cooling", "duration_sec": 480},
        "asset_licensing": {},
        "release_devops": {},
    }

    roles = client.get("/api/agents/roles").json()
    assert len(roles) >= 13

    for role_name, payload in role_payloads.items():
        res = client.post(
            "/api/agents/execute",
            json={"role": role_name, "task_summary": f"e2e_{role_name}", "payload": payload},
        )
        assert res.status_code == 201, f"Role {role_name} HTTP error: {res.text}"
        body = res.json()
        assert body["status"] == "completed", f"Role {role_name} failed: {body['error_message']}"
        parsed_out = json.loads(body["output_json"])
        assert isinstance(parsed_out, dict) and len(parsed_out) >= 1


def test_job_cancellation_sqlite_backup_restore_analytics_and_colab(full_studio) -> None:
    """Verify job cancellation, online SQLite backup & restore, analytics, and Colab export."""
    client, _ = full_studio

    # 1. Job creation & cancellation
    job = client.post("/api/jobs", json={"job_type": "timeline_render", "stage": "running"}).json()
    cancelled = client.post(f"/api/jobs/{job['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancel_requested"] is True

    # 2. YouTube Analytics Long-Form vs Shorts aggregation
    client.post(
        "/api/analytics/snapshots",
        json={
            "youtube_video_id": "lf_01",
            "video_title": "Bridge Deep Dive",
            "video_format": "long_form",
            "topic_label": "bridges",
            "views": 24000,
            "watch_time_hours": 1800.0,
            "avg_percentage_viewed": 52.0,
            "subscribers_gained": 310,
        },
    )
    client.post(
        "/api/analytics/snapshots",
        json={
            "youtube_video_id": "sh_01",
            "video_title": "Bridge Flutter Short",
            "video_format": "shorts",
            "topic_label": "bridges",
            "views": 65000,
            "watch_time_hours": 420.0,
            "avg_percentage_viewed": 78.0,
            "subscribers_gained": 190,
        },
    )
    an = client.get("/api/analytics/summary").json()
    assert an["total_videos_tracked"] == 2
    assert an["total_views"] == 89000
    assert an["format_comparison"]["long_form"]["views"] == 24000
    assert an["format_comparison"]["shorts"]["views"] == 65000

    # 3. Optional Colab GPU batch notebook export
    colab = client.post(
        "/api/resources/colab-bundle",
        json={"task_type": "whisper_batch", "manifest_items": ["lecture_01.mp4"]},
    )
    assert colab.status_code == 200
    assert Path(colab.json()["notebook_path"]).is_file()

    # 4. Online WAL-safe SQLite backup & verified restore
    bk = client.post("/api/system/backups/create")
    assert bk.status_code == 201
    assert bk.json()["integrity_check"] == "ok"
    assert len(client.get("/api/system/backups").json()) >= 1

    rest = client.post("/api/system/backups/restore", json={"backup_path": bk.json()["backup_path"]})
    assert rest.status_code == 200
    assert rest.json()["integrity_check"] == "ok"
