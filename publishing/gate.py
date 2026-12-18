"""Mandatory human-approval gate for YouTube publishing.

Governance rule: AI Video Studio MUST NEVER publish any video automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class PublishRequest:
    """Prepared upload package awaiting explicit human review."""

    project_id: int
    title: str
    artifact_name: str
    approved_by_human: bool = False
    approved_at: datetime | None = None


class PublishApprovalGate:
    """Enforces explicit human approval prior to any publishing handoff."""

    def assert_approved(self, request: PublishRequest) -> None:
        """Raise PermissionError unless an explicit human approval timestamp exists."""
        if not request.approved_by_human or request.approved_at is None:
            raise PermissionError(
                f"Publishing blocked for project {request.project_id} ('{request.title}'): "
                "explicit human approval is required before upload or publication."
            )

    @staticmethod
    def approve_manually(request: PublishRequest) -> PublishRequest:
        """Record explicit human approval for a prepared publish package."""
        return PublishRequest(
            project_id=request.project_id,
            title=request.title,
            artifact_name=request.artifact_name,
            approved_by_human=True,
            approved_at=datetime.now(timezone.utc),
        )
