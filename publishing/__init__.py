"""Publishing module: metadata packaging, OAuth status inspection, and mandatory human-approval gate."""

from publishing.gate import PublishApprovalGate, PublishRequest
from publishing.packages import (
    ALLOWED_VISIBILITIES,
    build_publish_package_manifest,
    inspect_youtube_oauth_status,
    validate_publish_metadata,
)

__all__ = [
    "ALLOWED_VISIBILITIES",
    "PublishApprovalGate",
    "PublishRequest",
    "build_publish_package_manifest",
    "inspect_youtube_oauth_status",
    "validate_publish_metadata",
]
