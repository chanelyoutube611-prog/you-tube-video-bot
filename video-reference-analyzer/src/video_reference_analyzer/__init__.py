"""Reusable Video Reference Analyzer module integrated with the Antigravity skill."""

from video_reference_analyzer.analyzer import (
    DEFAULT_SKILL_FILES,
    extract_metadata,
    inspect_source,
    load_skill_manifest,
    sample_frames,
    transcribe,
    validate_edit_plan,
)
from video_reference_analyzer.models import (
    AccessReport,
    AnalysisMode,
    FrameSet,
    MediaMetadata,
    SkillManifestStatus,
    SourcePlatform,
    Transcript,
    TranscriptSegment,
    ValidationReport,
)
from video_reference_analyzer.pipeline import (
    LocalReferencePipelineResult,
    SceneBoundary,
    build_contact_sheet,
    compute_file_sha256,
    detect_scenes,
    run_local_reference_pipeline,
    verify_video_export_decode,
)
from video_reference_analyzer.transfer import (
    EXPECTED_TRANSFERRED_RESOURCES,
    get_transfer_checklist_status,
    import_transferred_resource,
)

__all__ = [
    "AccessReport",
    "AnalysisMode",
    "DEFAULT_SKILL_FILES",
    "EXPECTED_TRANSFERRED_RESOURCES",
    "FrameSet",
    "LocalReferencePipelineResult",
    "MediaMetadata",
    "SceneBoundary",
    "SkillManifestStatus",
    "SourcePlatform",
    "Transcript",
    "TranscriptSegment",
    "ValidationReport",
    "build_contact_sheet",
    "compute_file_sha256",
    "detect_scenes",
    "extract_metadata",
    "get_transfer_checklist_status",
    "import_transferred_resource",
    "inspect_source",
    "load_skill_manifest",
    "run_local_reference_pipeline",
    "sample_frames",
    "transcribe",
    "validate_edit_plan",
    "verify_video_export_decode",
]
