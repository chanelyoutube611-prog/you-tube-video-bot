"""Resource-aware AI unit budget manager (default 200 monthly units, EUR 0 extra spend).

- Stores estimated and actual unit consumption separately.
- Caches repeated requests by SHA-256 request_hash to prevent duplicate AI calls.
- Warns before approaching user-configured budget and blocks over-budget requests
  when hard_stop_at_limit is enabled.
- Never purchases additional units or enables billing.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.models import AIUsageRecord, ResourceQuotaConfig


@dataclass(frozen=True)
class BudgetSnapshot:
    """Current monthly consumption, separate estimated vs actual totals, and warnings."""

    monthly_unit_budget: float
    warning_threshold_pct: int
    hard_stop_at_limit: bool
    estimated_units_consumed: float
    actual_units_consumed: float
    actual_unit_records_count: int
    remaining_estimated_units: float
    utilization_pct: float
    warning_active: bool
    budget_exceeded: bool
    cache_hits_this_month: int
    failed_requests_this_month: int
    warnings: list[str]
    cloud_gpu_enabled: bool
    cloud_storage_enabled: bool
    allow_private_recording_upload: bool
    cloud_storage_provider: str
    cloud_storage_target: str


def compute_request_hash(agent_role: str, task_type: str, payload: dict[str, Any]) -> str:
    """Produce a deterministic SHA-256 hash for request deduplication."""
    canonical = json.dumps(
        {"agent_role": agent_role, "task_type": task_type, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_or_create_quota_config(db: Session) -> ResourceQuotaConfig:
    """Return the singleton ResourceQuotaConfig row, creating defaults if missing."""
    cfg = db.scalar(select(ResourceQuotaConfig).order_by(ResourceQuotaConfig.id.asc()))
    if cfg is None:
        cfg = ResourceQuotaConfig(
            monthly_unit_budget=200.0,
            warning_threshold_pct=80,
            hard_stop_at_limit=True,
            cloud_gpu_enabled=False,
            cloud_storage_enabled=False,
            allow_private_recording_upload=False,
            cloud_storage_provider="none",
            cloud_storage_target="",
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _month_start_utc() -> datetime:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


def get_budget_snapshot(db: Session) -> BudgetSnapshot:
    """Compute current calendar-month estimated vs actual AI unit usage and warnings."""
    cfg = get_or_create_quota_config(db)
    month_start = _month_start_utc()

    rows = list(
        db.scalars(
            select(AIUsageRecord).where(AIUsageRecord.created_at >= month_start)
        ).all()
    )

    estimated_total = round(
        sum(r.estimated_units for r in rows if not r.cache_hit and r.status == "completed"), 4
    )
    actual_rows = [r for r in rows if r.actual_units is not None and not r.cache_hit]
    actual_total = round(sum(float(r.actual_units or 0.0) for r in actual_rows), 4)
    cache_hits = sum(1 for r in rows if r.cache_hit or r.status == "cached")
    failed_count = sum(1 for r in rows if r.status in {"failed", "blocked"})

    budget = max(0.0, float(cfg.monthly_unit_budget))
    effective_used = actual_total if actual_rows and actual_total > estimated_total else estimated_total
    remaining = round(max(0.0, budget - effective_used), 4)
    utilization_pct = round((effective_used / budget) * 100.0, 2) if budget > 0 else 100.0

    warning_active = utilization_pct >= float(cfg.warning_threshold_pct)
    budget_exceeded = budget > 0 and effective_used >= budget

    warnings: list[str] = []
    if budget_exceeded:
        warnings.append(
            f"Monthly AI unit budget reached ({effective_used:.2f} / {budget:.2f} units). "
            "New paid/cloud AI requests are blocked; deterministic local tools remain available. "
            "Automatic credit purchases are disabled."
        )
    elif warning_active:
        warnings.append(
            f"Approaching monthly AI unit budget: {utilization_pct:.1f}% used "
            f"({effective_used:.2f} / {budget:.2f} units)."
        )
    if not actual_rows and estimated_total > 0:
        warnings.append(
            "Actual provider unit telemetry has not been reported yet; figures reflect local estimates only."
        )

    return BudgetSnapshot(
        monthly_unit_budget=budget,
        warning_threshold_pct=cfg.warning_threshold_pct,
        hard_stop_at_limit=cfg.hard_stop_at_limit,
        estimated_units_consumed=estimated_total,
        actual_units_consumed=actual_total,
        actual_unit_records_count=len(actual_rows),
        remaining_estimated_units=remaining,
        utilization_pct=utilization_pct,
        warning_active=warning_active,
        budget_exceeded=budget_exceeded,
        cache_hits_this_month=cache_hits,
        failed_requests_this_month=failed_count,
        warnings=warnings,
        cloud_gpu_enabled=cfg.cloud_gpu_enabled,
        cloud_storage_enabled=cfg.cloud_storage_enabled,
        allow_private_recording_upload=cfg.allow_private_recording_upload,
        cloud_storage_provider=cfg.cloud_storage_provider,
        cloud_storage_target=cfg.cloud_storage_target,
    )


def find_cached_usage(db: Session, request_hash: str) -> AIUsageRecord | None:
    """Return an existing completed AIUsageRecord for the same request hash."""
    return db.scalar(
        select(AIUsageRecord)
        .where(
            AIUsageRecord.request_hash == request_hash,
            AIUsageRecord.status == "completed",
        )
        .order_by(AIUsageRecord.id.desc())
    )


def can_spend_units(db: Session, requested_estimated_units: float) -> tuple[bool, str]:
    """Verify whether spending requested_estimated_units stays within user-configured limits."""
    if requested_estimated_units <= 0:
        return True, "Deterministic/local operation consumes 0 AI units."

    snap = get_budget_snapshot(db)
    if snap.hard_stop_at_limit and (
        snap.estimated_units_consumed + requested_estimated_units > snap.monthly_unit_budget
    ):
        return (
            False,
            f"Blocked by monthly budget guard ({snap.estimated_units_consumed:.2f} + "
            f"{requested_estimated_units:.2f} > {snap.monthly_unit_budget:.2f} units). "
            "No automatic billing or unit purchase is permitted.",
        )
    return True, "Within configured monthly unit budget."


def record_usage(
    db: Session,
    *,
    project_id: int | None,
    agent_role: str,
    provider: str,
    model: str,
    task_type: str,
    request_hash: str,
    estimated_units: float,
    actual_units: float | None = None,
    cache_hit: bool = False,
    status: str = "completed",
    error_message: str = "",
) -> AIUsageRecord:
    """Persist an AI usage audit record keeping estimated and actual units separate."""
    rec = AIUsageRecord(
        project_id=project_id,
        agent_role=agent_role,
        provider=provider,
        model=model,
        task_type=task_type,
        request_hash=request_hash,
        estimated_units=0.0 if cache_hit else round(max(0.0, float(estimated_units)), 4),
        actual_units=None if actual_units is None else round(max(0.0, float(actual_units)), 4),
        cache_hit=cache_hit,
        status=status,
        error_message=error_message,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def total_usage_count(db: Session) -> int:
    """Return total recorded usage entries."""
    return int(db.scalar(select(func.count()).select_from(AIUsageRecord)) or 0)
