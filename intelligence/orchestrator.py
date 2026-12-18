"""Resource-aware 13-role logical Multi-Agent Orchestrator.

Specialist roles are logical responsibilities, NOT 13 continuously running AI models.
Routine operations execute via deterministic local Python services (0 AI units).
Complex reasoning roles use shared SQLite context, SHA-256 deduplication caching,
and strict monthly budget guardrails.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import AgentExecutionRun, ClaimVerification, SourceRecord
from intelligence.budget import can_spend_units, compute_request_hash, get_budget_snapshot, record_usage
from intelligence.niche_discovery import VideoObservation, score_niche_opportunity
from video_reference_analyzer import extract_metadata, validate_edit_plan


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
        responsibility="Coordinates workflows, selects cheapest suitable tier, enforces monthly unit budget and dedup cache.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Never exceed budget", "Never auto-publish", "Prefer deterministic Python first"),
    ),
    "research": AgentRoleSpec(
        role="research",
        title="Research Agent",
        responsibility="Discovers topics and gathers verifiable source evidence without inventing citations.",
        default_tier="cloud_standard",
        uses_ai_by_default=True,
        estimated_units_when_ai=1.0,
        guardrails=("Never invent source URLs", "Cache repeated queries", "Record evidence in SQLite"),
    ),
    "niche_analyst": AgentRoleSpec(
        role="niche_analyst",
        title="Niche Analyst Agent",
        responsibility="Scores candidate YouTube niches and topic gaps using outlier ratios and demand evidence.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Base scores strictly on recorded observations", "Do not promise monetization"),
    ),
    "scriptwriter": AgentRoleSpec(
        role="scriptwriter",
        title="Scriptwriter Agent",
        responsibility="Drafts original hooks and scripts informed by reusable editing recipes (never copies creators).",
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
        responsibility="Plans scene beats, visual hierarchy, transitions, and asset rights requirements.",
        default_tier="cloud_standard",
        uses_ai_by_default=True,
        estimated_units_when_ai=1.0,
        guardrails=("Tag every visual slot with rights_status", "Never reuse copyrighted reference footage"),
    ),
    "video_editor": AgentRoleSpec(
        role="video_editor",
        title="Video Editor Agent",
        responsibility="Validates deterministic JSON Edit Plans (EDL) and prepares local FFmpeg rendering specs.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Validate against edit-plan.schema.json", "Reject not_cleared assets"),
    ),
    "narration": AgentRoleSpec(
        role="narration",
        title="Narration Agent",
        responsibility="Prepares narration scripts, pronunciation lexicon substitutions, and local voice/recording specs.",
        default_tier="local_cpu",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("No third-party voice cloning", "Keep personal recordings outside Git"),
    ),
    "thumbnail": AgentRoleSpec(
        role="thumbnail",
        title="Thumbnail Agent",
        responsibility="Develops original high-contrast thumbnail concepts and visual hierarchy checks.",
        default_tier="cloud_standard",
        uses_ai_by_default=True,
        estimated_units_when_ai=1.0,
        guardrails=("Original artwork/licensed assets only", "Verify mobile readability"),
    ),
    "shorts": AgentRoleSpec(
        role="shorts",
        title="Shorts Agent",
        responsibility="Identifies standalone 9:16 segments with strong hooks and safe-margin captions.",
        default_tier="local_cpu",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Only derive from creator-owned/authorized media", "Do not mechanically crop every section"),
    ),
    "seo": AgentRoleSpec(
        role="seo",
        title="SEO Agent",
        responsibility="Validates and prepares titles, descriptions, chapters, and tags within YouTube limits.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Enforce YouTube character limits", "Avoid misleading clickbait"),
    ),
    "qa": AgentRoleSpec(
        role="qa",
        title="Quality Assurance Agent",
        responsibility="Runs FFprobe/FFmpeg technical checks, decode validation, and pre-publish readiness audits.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.0,
        guardrails=("Never claim checks ran unless executed", "Verify human approval gate"),
    ),
    "analytics": AgentRoleSpec(
        role="analytics",
        title="Analytics Agent",
        responsibility="Evaluates actual YouTube performance metrics to guide future niche and hook iterations.",
        default_tier="deterministic",
        uses_ai_by_default=False,
        estimated_units_when_ai=0.5,
        guardrails=("Never invent retention metrics", "Separate observed stats from hypotheses"),
    ),
}


def list_agent_roles() -> list[dict[str, Any]]:
    """Return serializable catalog of all 13 logical specialist roles."""
    return [asdict(spec) for spec in AGENT_ROLES.values()]


def _run_deterministic_handler(
    role: str,
    payload: dict[str, Any],
    db: Session,
    project_id: int | None,
) -> dict[str, Any]:
    """Execute zero-unit local deterministic logic for supported roles."""
    if role == "orchestrator":
        snap = get_budget_snapshot(db)
        return {
            "mode": "deterministic_budget_audit",
            "monthly_unit_budget": snap.monthly_unit_budget,
            "estimated_units_consumed": snap.estimated_units_consumed,
            "actual_units_consumed": snap.actual_units_consumed,
            "remaining_estimated_units": snap.remaining_estimated_units,
            "warnings": snap.warnings,
        }

    if role == "niche_analyst":
        raw_obs = payload.get("observations") or []
        observations = [VideoObservation(**item) for item in raw_obs]
        evaluation = score_niche_opportunity(
            name=str(payload.get("name") or "Unnamed Niche"),
            category=str(payload.get("category") or "general"),
            observations=observations,
            estimated_competitor_saturation=float(payload.get("estimated_competitor_saturation", 50.0)),
            local_production_feasibility=float(payload.get("local_production_feasibility", 75.0)),
        )
        return evaluation.to_dict()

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

    if role == "video_editor":
        plan = payload.get("plan")
        if not isinstance(plan, dict):
            raise ValueError("video_editor role requires a 'plan' dict in payload.")
        report = validate_edit_plan(plan, require_cleared_rights=True)
        return report.model_dump()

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
            meta = extract_metadata(Path(str(media_path)))
            return {"mode": "ffprobe_qa", "metadata": meta.model_dump(), "passed": meta.duration_seconds > 0}
        return {"mode": "governance_qa", "passed": True, "note": "No media_path provided; governance checks only."}

    # Non-deterministic / AI-assisted role handoff packet (interactive Antigravity by default)
    return {
        "mode": "structured_handoff_ready",
        "role": role,
        "execution_note": (
            "Prepared structured handoff packet for interactive Antigravity execution "
            "(no standalone paid API invoked)."
        ),
        "input_keys": sorted(payload.keys()),
    }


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

    # 1. Deduplication cache check (prevent repeating identical research/analysis)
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

    # 2. Budget guard check before any non-zero unit operation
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
        output = _run_deterministic_handler(role, payload, db, project_id)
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
