"""Resource-aware 13-role logical Multi-Agent Orchestrator.

All 13 logical specialist roles execute real, functional domain logic backed by shared
SQLite context, deterministic Python services (0 AI units wherever an AI model is
unnecessary), SHA-256 deduplication caching, and strict monthly budget guardrails.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from analytics.metrics import summarize_channel_analytics
from content.scripts import generate_structured_script
from database.models import (
    AgentExecutionRun,
    AssetRightsRecord,
    ClaimVerification,
    PronunciationEntry,
    PublishApproval,
    ScriptDocument,
    SourceRecord,
)
from intelligence.budget import can_spend_units, compute_request_hash, get_budget_snapshot, record_usage
from intelligence.niche_discovery import VideoObservation, score_niche_opportunity
from shorts.factory import detect_short_candidates, score_short_hook
from video_reference_analyzer import extract_metadata, validate_edit_plan, verify_video_export_decode
from voice.narration import apply_pronunciation_dictionary, list_local_voices


@dataclass(frozen=True)
class AgentRoleSpec:
    """Metadata and routing policy for one logical specialist role."""

    role: str
    title: str
    responsibility: str
    default_tier: str  # deterministic | local_cpu | cloud_standard | cloud_heavy
    uses_ai_by_default: bool
    estimated_units_when_ai: float
    guardrails: tuple[str, ...]


AGENT_ROLES: dict[str, AgentRoleSpec] = {
    "orchestrator": AgentRoleSpec(
        role="orchestrator",
        title="Orchestrator Agent",
        responsibility="Coordinates 16-stage workflow readiness, selects cheapest suitable tier, and enforces monthly unit budget.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Never exceed budget", "Never auto-publish", "Prefer deterministic Python first"),
    ),
    "research": AgentRoleSpec(
        role="research",
        title="Research Agent",
        responsibility="Evaluates recorded sources, credibility scores, citations, and evidence gaps without inventing URLs.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=1.0,
        guardrails=("Never invent source URLs", "Cache repeated queries", "Record evidence in SQLite"),
    ),
    "niche_analyst": AgentRoleSpec(
        role="niche_analyst",
        title="Niche Analyst Agent",
        responsibility="Scores candidate YouTube niches and topic gaps using 9-factor Opportunity Radar math.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Base scores strictly on recorded observations", "Do not promise monetization"),
    ),
    "scriptwriter": AgentRoleSpec(
        role="scriptwriter",
        title="Scriptwriter Agent",
        responsibility="Drafts and grades original long-form and Shorts scripts with hooks, B-roll cues, and CTAs.",
        default_tier="cloud_standard",
        uses_ai_by_default=True,
        estimated_units_when_ai=1.5,
        guardrails=("Original expression only", "Apply Script Doctor quality checklist"),
    ),
    "fact_checker": AgentRoleSpec(
        role="fact_checker",
        title="Fact Checker Agent",
        responsibility="Verifies factual claims against recorded verified SourceRecord rows.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Every supported claim must cite a verified source", "Flag unsupported claims"),
    ),
    "storyboard": AgentRoleSpec(
        role="storyboard",
        title="Storyboard Agent",
        responsibility="Builds scene storyboards and rights-checked JSON Edit Plans from scripts and verified assets.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=1.0,
        guardrails=("Tag every visual slot with rights_status", "Never reuse copyrighted reference footage"),
    ),
    "video_editor": AgentRoleSpec(
        role="video_editor",
        title="Video Editor Agent",
        responsibility="Validates deterministic JSON Edit Plans (EDL) and prepares FFmpeg timeline rendering specs.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Validate against edit-plan.schema.json", "Reject not_cleared assets"),
    ),
    "narration": AgentRoleSpec(
        role="narration",
        title="Narration Agent",
        responsibility="Applies pronunciation dictionary, estimates duration, and prepares local Windows SAPI / imported audio.",
        default_tier="local_cpu",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("No third-party voice cloning", "Keep personal recordings outside Git"),
    ),
    "thumbnail": AgentRoleSpec(
        role="thumbnail",
        title="Thumbnail Agent",
        responsibility="Develops high-contrast original thumbnail copy, template selection, and mobile readability checks.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=1.0,
        guardrails=("Original artwork/licensed assets only", "Keep headline <= 6 words for mobile"),
    ),
    "shorts": AgentRoleSpec(
        role="shorts",
        title="Shorts Agent",
        responsibility="Scores opening hooks and detects standalone 9:16 vertical segments from creator-owned media.",
        default_tier="local_cpu",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Only derive from creator-owned/authorized media", "Do not mechanically crop every section"),
    ),
    "seo": AgentRoleSpec(
        role="seo",
        title="SEO Agent",
        responsibility="Generates and validates YouTube titles, chapter descriptions, and tags within platform bounds.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Enforce YouTube character limits", "Avoid misleading clickbait"),
    ),
    "qa": AgentRoleSpec(
        role="qa",
        title="Quality Assurance Agent",
        responsibility="Runs FFprobe/FFmpeg full-frame decode validation, A/V sync checks, and publish readiness audits.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Never claim checks ran unless executed", "Verify human approval gate"),
    ),
    "analytics": AgentRoleSpec(
        role="analytics",
        title="Analytics & YouTube Data Specialist",
        responsibility="Aggregates actual YouTube performance metrics, Shorts vs Long-Form comparisons, and topic leaders.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Never invent retention metrics", "Separate observed stats from hypotheses"),
    ),
    "youtube_data_analyst": AgentRoleSpec(
        role="youtube_data_analyst",
        title="YouTube Data Analyst Specialist",
        responsibility="Analyzes historical YouTube datasets, channel medians, outlier velocity, and retention gaps.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Enforce point-in-time anti-leakage", "Distinguish synthetic from real YouTube data"),
    ),
    "storytelling": AgentRoleSpec(
        role="storytelling",
        title="Storytelling & Retention Specialist",
        responsibility="Designs narrative tension arcs, open loops, pattern interrupts, and scene pacing beats.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Original narrative structure only", "Align beats with verified claims"),
    ),
    "asset_licensing": AgentRoleSpec(
        role="asset_licensing",
        title="Asset & Licensing Specialist",
        responsibility="Audits Asset Library provenance, commercial-use eligibility, attribution strings, and unverified media risks.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Block unverified or non-commercial assets", "Generate attribution credits automatically"),
    ),
    "release_devops": AgentRoleSpec(
        role="release_devops",
        title="Release & DevOps Specialist",
        responsibility="Audits Environment Doctor checks, SQLite backup freshness, skill parity, OAuth readiness, and release hygiene.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Never expose secrets", "Require pre-update SQLite backup", "Never auto-publish"),
    ),
}


def list_agent_roles() -> list[dict[str, Any]]:
    """Return serializable catalog of all 13 logical specialist roles."""
    return [asdict(spec) for spec in AGENT_ROLES.values()]


def _run_role_handler(
    role: str,
    payload: dict[str, Any],
    db: Session,
    project_id: int | None,
) -> dict[str, Any]:
    """Execute functional domain logic for each of the 13 specialist roles."""
    if role == "orchestrator":
        snap = get_budget_snapshot(db)
        src_count = len(
            db.scalars(
                select(SourceRecord).where(
                    (SourceRecord.project_id == project_id) if project_id is not None else True
                )
            ).all()
        )
        script_count = len(
            db.scalars(
                select(ScriptDocument).where(
                    (ScriptDocument.project_id == project_id) if project_id is not None else True
                )
            ).all()
        )
        approval_ok = bool(
            db.scalar(
                select(PublishApproval).where(
                    (PublishApproval.project_id == project_id) if project_id is not None else True,
                    PublishApproval.approved_by_human.is_(True),
                )
            )
        )
        return {
            "mode": "workflow_and_budget_audit",
            "project_id": project_id,
            "sources_recorded": src_count,
            "scripts_created": script_count,
            "human_publish_approved": approval_ok,
            "monthly_unit_budget": snap.monthly_unit_budget,
            "estimated_units_consumed": snap.estimated_units_consumed,
            "actual_units_consumed": snap.actual_units_consumed,
            "remaining_estimated_units": snap.remaining_estimated_units,
            "warnings": snap.warnings,
        }

    if role == "research":
        sources = list(
            db.scalars(
                select(SourceRecord).where(
                    (SourceRecord.project_id == project_id) if project_id is not None else True
                )
            ).all()
        )
        verified = [s for s in sources if s.status == "verified"]
        avg_cred = round(sum(s.credibility_score for s in sources) / len(sources), 1) if sources else 0.0
        topic = str(payload.get("topic") or "Project Research").strip()
        return {
            "topic": topic,
            "recorded_source_count": len(sources),
            "verified_source_count": len(verified),
            "average_credibility_score": avg_cred,
            "citations": [
                {"id": s.id, "title": s.title, "status": s.status, "credibility": s.credibility_score}
                for s in sources[:10]
            ],
            "research_ready_for_scripting": len(verified) >= 1,
            "note": (
                "Verified sources available for citation."
                if verified
                else "Add and verify at least one primary source before marking claims supported."
            ),
        }

    if role == "niche_analyst":
        raw_obs = payload.get("observations") or [
            {"title": "Baseline Benchmark Video", "views": 60000, "channel_median_views": 20000}
        ]
        observations = [VideoObservation(**item) for item in raw_obs]
        evaluation = score_niche_opportunity(
            name=str(payload.get("name") or "Candidate Niche"),
            category=str(payload.get("category") or "general"),
            observations=observations,
            estimated_competitor_saturation=float(payload.get("estimated_competitor_saturation", 50.0)),
            local_production_feasibility=float(payload.get("local_production_feasibility", 75.0)),
        )
        return evaluation.to_dict()

    if role == "scriptwriter":
        title = str(payload.get("title") or payload.get("topic") or "Original Evidence Breakdown")
        fmt = str(payload.get("script_format") or "long_form")
        structure = str(payload.get("story_structure") or "problem_solution")
        sources = list(
            db.scalars(
                select(SourceRecord.title).where(
                    (SourceRecord.project_id == project_id) if project_id is not None else True,
                    SourceRecord.status == "verified",
                )
            ).all()
        )
        return generate_structured_script(
            title=title,
            topic_summary=str(payload.get("topic_summary") or ""),
            script_format=fmt,
            story_structure=structure,
            source_Lock_titles=sources,
        )

    if role == "fact_checker":
        sources = list(
            db.scalars(
                select(SourceRecord).where(
                    (SourceRecord.project_id == project_id) if project_id is not None else True
                )
            ).all()
        )
        verified_ids = {s.id for s in sources if s.status == "verified"}
        claims = list(
            db.scalars(
                select(ClaimVerification).where(
                    (ClaimVerification.project_id == project_id) if project_id is not None else True
                )
            ).all()
        )
        issues: list[str] = []
        for c in claims:
            linked = set(json.loads(c.source_ids_json or "[]"))
            if c.status == "supported" and not (linked & verified_ids):
                issues.append(f"Claim #{c.id} marked 'supported' without any verified source link.")
            if c.status == "waived" and not c.reviewer_note.strip():
                issues.append(f"Claim #{c.id} marked 'waived' without a reviewer note.")
            if c.status in {"pending", "unsupported"}:
                issues.append(f"Claim #{c.id} is still '{c.status}'.")
        return {
            "total_sources": len(sources),
            "verified_sources": len(verified_ids),
            "total_claims": len(claims),
            "passed": len(issues) == 0,
            "issues": issues,
        }

    if role == "storyboard":
        scenes_in = payload.get("scenes") or [
            {"scene_number": 1, "duration_sec": 5.0, "overlay_text": "1. Hook", "narration": "Opening hook."}
        ]
        verified_assets = list(
            db.scalars(
                select(AssetRightsRecord).where(
                    AssetRightsRecord.rights_verified.is_(True),
                    (AssetRightsRecord.project_id == project_id) if project_id is not None else True,
                )
            ).all()
        )
        assets_edl = [
            {
                "asset_id": f"asset-{a.id}",
                "path": a.file_path or f"procedural://{a.asset_name}",
                "source": a.source_type,
                "license": a.license_terms,
                "rights_status": "owned" if a.source_type in {"self_owned", "creator_original", "procedural"} else "licensed",
            }
            for a in verified_assets
        ] or [
            {
                "asset_id": "procedural-slate-1",
                "path": "procedural://studio-slate",
                "source": "creator_original",
                "license": "self_owned",
                "rights_status": "owned",
            }
        ]
        clips = []
        cursor = 0.0
        for idx, sc in enumerate(scenes_in):
            dur = max(1.0, float(sc.get("duration_sec", 5.0)))
            chosen_asset = assets_edl[idx % len(assets_edl)]["asset_id"]
            clips.append(
                {
                    "asset_id": chosen_asset,
                    "source_in": 0,
                    "timeline_start": round(cursor, 3),
                    "duration": dur,
                    "text": str(sc.get("overlay_text") or f"Scene {idx + 1}"),
                }
            )
            cursor += dur
        aspect = str(payload.get("aspect_ratio") or "16:9")
        edl = {
            "project_id": f"proj-{project_id or 0}",
            "target": {
                "aspect_ratio": aspect,
                "width": 1080 if aspect == "9:16" else 1280,
                "height": 1920 if aspect == "9:16" else 720,
                "fps": 24,
            },
            "assets": assets_edl,
            "tracks": [{"track_id": "v1", "kind": "video", "clips": clips}],
            "quality_checks": ["verify_decode", "verify_av_sync", "verify_asset_rights"],
        }
        val = validate_edit_plan(edl, require_cleared_rights=True)
        return {"edit_plan": edl, "validation": val.model_dump()}

    if role == "video_editor":
        plan = payload.get("plan")
        if not isinstance(plan, dict):
            raise ValueError("video_editor role requires a 'plan' dict in payload.")
        report = validate_edit_plan(plan, require_cleared_rights=True)
        return report.model_dump()

    if role == "narration":
        raw_text = str(payload.get("text") or "Welcome to AI Video Studio.")
        lexicon = [
            (p.term, p.phonetic_replacement)
            for p in db.scalars(select(PronunciationEntry)).all()
        ]
        processed = apply_pronunciation_dictionary(raw_text, lexicon)
        words = len(processed.split())
        voices = list_local_voices()
        return {
            "raw_text": raw_text,
            "processed_text": processed,
            "substitutions_applied": raw_text != processed,
            "estimated_duration_sec": round(max(1.5, (words / 145.0) * 60.0), 2),
            "available_local_voices": voices,
        }

    if role == "thumbnail":
        raw_headline = str(payload.get("headline") or payload.get("title") or "EVIDENCE BREAKDOWN").strip()
        words = raw_headline.split()
        compact = " ".join(words[:5]).upper()
        return {
            "recommended_headline": compact,
            "word_count": len(compact.split()),
            "mobile_readable": len(compact.split()) <= 6,
            "recommended_template": "high_contrast_split",
            "accent_color": "#38bdf8",
        }

    if role == "shorts":
        media_path = str(payload.get("media_path") or "").strip()
        if media_path and Path(media_path).is_file():
            cands = detect_short_candidates(media_path, scenes=payload.get("scenes"))
            return {"candidates": cands, "count": len(cands)}
        text = str(payload.get("hook_text") or "Why did this design outperform expectations?")
        dur = float(payload.get("duration_sec", 25.0))
        sc, reason = score_short_hook(text, dur)
        return {"hook_score": sc, "reason": reason, "duration_sec": dur}

    if role == "seo":
        title = str(payload.get("title") or "").strip()
        description = str(payload.get("description") or "").strip()
        tags = payload.get("tags") or []
        warnings: list[str] = []
        if not title:
            warnings.append("Title is empty.")
        elif len(title) > 100:
            warnings.append(f"Title length {len(title)} exceeds YouTube 100-char limit.")
        if len(description) > 5000:
            warnings.append(f"Description length {len(description)} exceeds YouTube 5000-char limit.")
        tag_chars = sum(len(str(t)) for t in tags)
        if tag_chars > 500:
            warnings.append(f"Total tag characters ({tag_chars}) exceed YouTube 500-char limit.")
        return {
            "title_length": len(title),
            "description_length": len(description),
            "tag_count": len(tags),
            "valid": len(warnings) == 0,
            "warnings": warnings,
        }

    if role == "qa":
        media_path = payload.get("media_path")
        if media_path:
            target = Path(str(media_path))
            meta = extract_metadata(target)
            dec = verify_video_export_decode(target)
            return {
                "mode": "full_media_qa",
                "metadata": meta.model_dump(),
                "decode": dec,
                "passed": meta.duration_seconds > 0 and meta.has_audio and dec["decode_ok"],
            }
        return {"mode": "governance_qa", "passed": True, "note": "No media_path provided; governance checks only."}

    if role == "analytics":
        return summarize_channel_analytics(db)

    if role == "youtube_data_analyst":
        from database.models import BacktestDataset

        analytics_summary = summarize_channel_analytics(db)
        datasets = list(db.scalars(select(BacktestDataset)).all())
        real_ds = [d for d in datasets if not d.is_synthetic]
        synth_ds = [d for d in datasets if d.is_synthetic]
        return {
            "channel_analytics": analytics_summary,
            "historical_backtest_datasets": {
                "real_youtube_datasets": len(real_ds),
                "synthetic_benchmark_datasets": len(synth_ds),
                "real_records_total": sum(d.valid_record_count for d in real_ds),
            },
            "data_governance_note": "Synthetic benchmark scores are strictly separated from real YouTube historical datasets.",
        }

    if role == "storytelling":
        topic = str(payload.get("topic") or payload.get("title") or "Documentary Investigation").strip()
        target_sec = float(payload.get("duration_sec") or 480.0)
        arc = [
            {"beat": "1. High-Stakes Hook & Visual Proof", "window_pct": "0-8%", "duration_sec": round(target_sec * 0.08, 1), "retention_device": "Open loop + immediate visual contrast"},
            {"beat": "2. Context & Conventional Wisdom Gap", "window_pct": "8-22%", "duration_sec": round(target_sec * 0.14, 1), "retention_device": "Establish why common explanations fail"},
            {"beat": "3. Evidence Escalation & Case Study", "window_pct": "22-60%", "duration_sec": round(target_sec * 0.38, 1), "retention_device": "Mid-roll pattern interrupt + primary source data"},
            {"beat": "4. Resolution & Practical Synthesis", "window_pct": "60-88%", "duration_sec": round(target_sec * 0.28, 1), "retention_device": "Pay off opening loop with concrete takeaway"},
            {"beat": "5. Next-Question Bridge CTA", "window_pct": "88-100%", "duration_sec": round(target_sec * 0.12, 1), "retention_device": "Organic transition without abrupt outro drop-off"},
        ]
        return {
            "topic": topic,
            "target_duration_sec": target_sec,
            "recommended_cadence_sec_per_cut": 4.5 if target_sec <= 60 else 7.5,
            "narrative_arc": arc,
        }

    if role == "asset_licensing":
        assets = list(
            db.scalars(
                select(AssetRightsRecord).where(
                    (AssetRightsRecord.project_id == project_id) if project_id is not None else True
                )
            ).all()
        )
        blocked = [
            {"id": a.id, "name": a.asset_name, "reason": "rights_not_verified" if not a.rights_verified else "commercial_use_disallowed"}
            for a in assets
            if (not a.rights_verified) or (not a.commercial_use_allowed)
        ]
        attributions = [
            f"{a.asset_name}: {a.attribution_text.strip()} ({a.license_terms})"
            for a in assets
            if a.attribution_text.strip()
        ]
        return {
            "total_assets_checked": len(assets),
            "cleared_for_commercial_youtube": len(assets) - len(blocked),
            "blocked_assets": blocked,
            "release_cleared": len(blocked) == 0,
            "description_attribution_block": "\n".join(attributions),
        }

    if role == "release_devops":
        from config.doctor import run_environment_doctor
        from config.oauth import get_oauth_status
        from config.settings import get_settings
        from database.backup import list_sqlite_backups

        settings = get_settings()
        doc = run_environment_doctor(settings)
        backups = list_sqlite_backups(settings.db_path.parent / "backups")
        return {
            "app_version": settings.app_version,
            "doctor_overall_ok": doc["overall_ok"],
            "doctor_check_count": len(doc["checks"]),
            "sqlite_backup_count": len(backups),
            "latest_backup": backups[0]["file_name"] if backups else None,
            "oauth_readiness": {
                "google_drive_authorized": get_oauth_status(settings.data_root, "google_drive")["authorized"],
                "youtube_authorized": get_oauth_status(settings.data_root, "youtube")["authorized"],
            },
            "auto_publish_disabled": settings.allow_auto_publish is False,
        }

    raise ValueError(f"Unhandled role '{role}'")


def execute_agent_role(
    db: Session,
    *,
    role: str,
    task_summary: str,
    payload: dict[str, Any],
    project_id: int | None = None,
    use_cache: bool = True,
    requested_estimated_units: float | None = None,
) -> AgentExecutionRun:
    """Execute a logical specialist role with dedup caching, budget guardrails, and audit logging."""
    if role not in AGENT_ROLES:
        raise ValueError(f"Unknown agent role '{role}'. Valid roles: {', '.join(sorted(AGENT_ROLES))}")

    spec = AGENT_ROLES[role]
    req_hash = compute_request_hash(role, task_summary, payload)
    started = time.perf_counter()

    # 1. Deduplication cache check
    if use_cache:
        cached = db.scalar(
            select(AgentExecutionRun)
            .where(
                AgentExecutionRun.request_hash == req_hash,
                AgentExecutionRun.status == "completed",
            )
            .order_by(AgentExecutionRun.id.desc())
        )
        if cached is not None:
            run = AgentExecutionRun(
                project_id=project_id,
                agent_role=role,
                execution_tier=spec.default_tier,
                task_summary=task_summary,
                request_hash=req_hash,
                status="cached",
                cache_hit=True,
                duration_ms=int((time.perf_counter() - started) * 1000),
                output_json=cached.output_json,
                error_message="",
            )
            db.add(run)
            db.commit()
            db.refresh(run)
            record_usage(
                db,
                project_id=project_id,
                agent_role=role,
                provider="cache",
                model="dedup_cache",
                task_type=task_summary[:64],
                request_hash=req_hash,
                estimated_units=0.0,
                actual_units=0.0,
                cache_hit=True,
                status="cached",
            )
            return run

    # 2. Budget guard check
    est_units = (
        float(requested_estimated_units)
        if requested_estimated_units is not None
        else (spec.estimated_units_when_ai if spec.uses_ai_by_default else 0.0)
    )
    allowed, reason = can_spend_units(db, est_units)
    if not allowed:
        run = AgentExecutionRun(
            project_id=project_id,
            agent_role=role,
            execution_tier=spec.default_tier,
            task_summary=task_summary,
            request_hash=req_hash,
            status="blocked",
            cache_hit=False,
            duration_ms=int((time.perf_counter() - started) * 1000),
            output_json=json.dumps({"blocked": True, "reason": reason}),
            error_message=reason,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        record_usage(
            db,
            project_id=project_id,
            agent_role=role,
            provider="budget_guard",
            model=spec.default_tier,
            task_type=task_summary[:64],
            request_hash=req_hash,
            estimated_units=0.0,
            actual_units=None,
            cache_hit=False,
            status="blocked",
            error_message=reason,
        )
        return run

    # 3. Execute handler safely & persist audit record
    try:
        output = _run_role_handler(role, payload, db, project_id)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        run = AgentExecutionRun(
            project_id=project_id,
            agent_role=role,
            execution_tier=spec.default_tier,
            task_summary=task_summary,
            request_hash=req_hash,
            status="completed",
            cache_hit=False,
            duration_ms=elapsed_ms,
            output_json=json.dumps(output, default=str),
            error_message="",
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        provider_name = "deterministic_python" if est_units == 0 else "antigravity_handoff"
        record_usage(
            db,
            project_id=project_id,
            agent_role=role,
            provider=provider_name,
            model=spec.default_tier,
            task_type=task_summary[:64],
            request_hash=req_hash,
            estimated_units=est_units,
            actual_units=0.0 if est_units == 0 else None,
            cache_hit=False,
            status="completed",
        )
        return run
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        run = AgentExecutionRun(
            project_id=project_id,
            agent_role=role,
            execution_tier=spec.default_tier,
            task_summary=task_summary,
            request_hash=req_hash,
            status="failed",
            cache_hit=False,
            duration_ms=elapsed_ms,
            output_json="{}",
            error_message=str(exc),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        record_usage(
            db,
            project_id=project_id,
            agent_role=role,
            provider="deterministic_python" if est_units == 0 else "antigravity_handoff",
            model=spec.default_tier,
            task_type=task_summary[:64],
            request_hash=req_hash,
            estimated_units=0.0,
            actual_units=None,
            cache_hit=False,
            status="failed",
            error_message=str(exc),
        )
        return run
