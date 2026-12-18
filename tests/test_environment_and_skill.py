"""Environment, dependency import, skill integrity, and .gitignore protection tests."""

from __future__ import annotations

import hashlib
import importlib
import os
import subprocess
from pathlib import Path

import pytest

from video_reference_analyzer import DEFAULT_SKILL_FILES, load_skill_manifest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "module_name",
    [
        "fastapi",
        "uvicorn",
        "pydantic",
        "pydantic_settings",
        "sqlalchemy",
        "jsonschema",
        "httpx",
        "dotenv",
        "PIL",
        "cv2",
        "scenedetect",
        "moviepy",
        "faster_whisper",
        "video_reference_analyzer",
        "backend.main",
        "config.settings",
        "database.models",
        "intelligence.provider",
        "publishing.gate",
        "voice.interfaces",
    ],
)
def test_core_dependency_imports(module_name: str) -> None:
    """All core free dependencies and project packages must import cleanly."""
    mod = importlib.import_module(module_name)
    assert mod is not None


def test_workspace_skill_integrity() -> None:
    """Workspace copy of video-reference-analyzer skill must contain all 6 valid files."""
    manifest = load_skill_manifest()
    assert manifest.installed is True
    assert manifest.missing_files == []
    assert set(manifest.present_files) == set(DEFAULT_SKILL_FILES)


def test_global_and_workspace_skill_match() -> None:
    """Global Antigravity skill and workspace skill copies must match byte-for-byte."""
    user_profile = os.environ.get("USERPROFILE")
    if not user_profile:
        pytest.skip("USERPROFILE not set")

    global_dir = Path(user_profile) / ".gemini" / "config" / "skills" / "video-reference-analyzer"
    workspace_dir = REPO_ROOT / ".agents" / "skills" / "video-reference-analyzer"

    assert global_dir.is_dir(), f"Global skill directory missing: {global_dir}"
    for rel_path in DEFAULT_SKILL_FILES:
        g_file = global_dir / rel_path
        w_file = workspace_dir / rel_path
        assert g_file.is_file(), f"Missing global skill file: {g_file}"
        assert w_file.is_file(), f"Missing workspace skill file: {w_file}"
        g_hash = hashlib.sha256(g_file.read_bytes()).hexdigest()
        w_hash = hashlib.sha256(w_file.read_bytes()).hexdigest()
        assert g_hash == w_hash, f"Hash mismatch for {rel_path}"


@pytest.mark.parametrize(
    "sample_path",
    [
        ".env",
        ".env.local",
        "credentials.json",
        "client_secret_youtube.json",
        "session_cookies.txt",
        "sample_recording.wav",
        "voice_note.mp3",
        "raw_footage.mp4",
        "render_output.mkv",
        "model_weights.onnx",
        "whisper_model.bin",
        "studio.db",
        "studio.sqlite3",
        ".venv/Scripts/python.exe",
        "frontend/node_modules/react/index.js",
        "temp/frame_0001.jpg",
        "logs/backend.log",
    ],
)
def test_gitignore_protects_sensitive_and_heavy_files(sample_path: str) -> None:
    """Git must ignore secrets, recordings, media, model weights, DBs, and caches."""
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", sample_path],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Expected .gitignore to ignore '{sample_path}'"


def test_gitignore_allows_env_example() -> None:
    """.env.example template must NOT be ignored."""
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", ".env.example"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0, ".env.example should be tracked in Git"
