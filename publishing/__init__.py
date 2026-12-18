"""Publishing module: metadata packaging and mandatory human-approval gate."""

from publishing.gate import PublishApprovalGate, PublishRequest

__all__ = ["PublishApprovalGate", "PublishRequest"]
