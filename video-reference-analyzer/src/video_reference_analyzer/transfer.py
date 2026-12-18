"""Transfer & validation workflow for the six historical reference reports and presets
documented in `docs/RESOURCE_TRANSFER_CHECKLIST.md`.

Never fabricates missing historical reports or presets. Validates JSON syntax and
sanitizes accidental Windows user-profile paths before writing to disk.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

EXPECTED_TRANSFERRED_RESOURCES: dict[str, dict[str, str]] = {
    "video_reference_analysis_kgycqNmuw30.md": {
        "subdir": "reports",
        "kind": "markdown_report",
        "description": "Historical timestamped reference analysis report (kgycqNmuw30)",
    },
    "video_reference_analysis_w2prXlnrCA8.md": {
        "subdir": "reports",
        "kind": "markdown_report",
        "description": "Historical timestamped reference analysis report (w2prXlnrCA8)",
    },
    "hybrid-editing-recipe.json": {
        "subdir": "recipes",
        "kind": "json_recipe",
        "description": "Reusable hybrid editing recipe JSON",
    },
    "editing-style-guide.md": {
        "subdir": "recipes",
        "kind": "markdown_guide",
        "description": "Reusable editing style guide Markdown",
    },
    "long-form-preset.json": {
        "subdir": "presets",
        "kind": "json_preset",
        "description": "16:9 long-form editing preset JSON",
    },
    "shorts-preset.json": {
        "subdir": "presets",
        "kind": "json_preset",
        "description": "9:16 YouTube Shorts editing preset JSON",
    },
}

_WIN_USER_PATH_RE = re.compile(r"[A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/)[^\\/\r\n\"'`]+", re.IGNORECASE)


def sanitize_public_text(content: str) -> tuple[str, bool]:
    """Replace accidental `C:\\Users\\<username>` paths with `%USERPROFILE%`."""
    cleaned = _WIN_USER_PATH_RE.sub("%USERPROFILE%", content)
    return cleaned, cleaned != content


def get_transfer_checklist_status(repo_root: Path) -> dict[str, Any]:
    """Inspect presence and validity of all six expected transferred resources."""
    analyzer_root = (repo_root / "video-reference-analyzer").resolve()
    items: list[dict[str, Any]] = []
    present_count = 0

    for filename, meta in EXPECTED_TRANSFERRED_RESOURCES.items():
        target = analyzer_root / meta["subdir"] / filename
        exists = target.is_file() and target.stat().st_size > 0
        valid = False
        sha256 = ""
        size_bytes = 0
        if exists:
            present_count += 1
            raw_bytes = target.read_bytes()
            size_bytes = len(raw_bytes)
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            try:
                txt = raw_bytes.decode("utf-8")
                if filename.endswith(".json"):
                    json.loads(txt)
                valid = len(txt.strip()) > 0
            except Exception:
                valid = False

        items.append(
            {
                "filename": filename,
                "subdir": meta["subdir"],
                "kind": meta["kind"],
                "description": meta["description"],
                "target_path": str(target),
                "present": exists,
                "valid": valid,
                "size_bytes": size_bytes,
                "sha256": sha256,
            }
        )

    return {
        "total_expected": len(EXPECTED_TRANSFERRED_RESOURCES),
        "present_count": present_count,
        "missing_count": len(EXPECTED_TRANSFERRED_RESOURCES) - present_count,
        "all_present": present_count == len(EXPECTED_TRANSFERRED_RESOURCES),
        "items": items,
    }


def import_transferred_resource(
    repo_root: Path,
    *,
    filename: str,
    raw_bytes: bytes,
    sanitize_pii: bool = True,
) -> dict[str, Any]:
    """Validate, sanitize, and import one of the six transferred reports/presets."""
    clean_name = Path(filename).name
    if clean_name not in EXPECTED_TRANSFERRED_RESOURCES:
        raise ValueError(
            f"Unexpected transfer filename '{clean_name}'. Expected one of: "
            f"{', '.join(sorted(EXPECTED_TRANSFERRED_RESOURCES))}."
        )
    if not raw_bytes or not raw_bytes.strip():
        raise ValueError(f"Transferred file '{clean_name}' is empty.")
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise ValueError(f"Transferred text resource '{clean_name}' exceeds 5 MB safety limit.")

    text = raw_bytes.decode("utf-8")
    sanitized = False
    if sanitize_pii:
        text, sanitized = sanitize_public_text(text)

    if clean_name.endswith(".json"):
        parsed = json.loads(text)
        if not isinstance(parsed, (dict, list)):
            raise ValueError(f"JSON resource '{clean_name}' must contain a JSON object or array.")
        text = json.dumps(parsed, indent=2, ensure_ascii=False) + "\n"

    meta = EXPECTED_TRANSFERRED_RESOURCES[clean_name]
    dest = (repo_root / "video-reference-analyzer" / meta["subdir"] / clean_name).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")

    out_bytes = dest.read_bytes()
    return {
        "filename": clean_name,
        "subdir": meta["subdir"],
        "kind": meta["kind"],
        "saved_path": str(dest),
        "size_bytes": len(out_bytes),
        "sha256": hashlib.sha256(out_bytes).hexdigest(),
        "pii_paths_sanitized": sanitized,
    }
