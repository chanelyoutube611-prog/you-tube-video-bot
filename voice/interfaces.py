"""Interfaces for optional local CPU TTS and personal voice recording intake.

Personal voice recordings MUST live under D:\\ai-video-studio-data\\recordings
and MUST NEVER be committed to Git.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class TTSStatus:
    """Availability status of optional free local CPU TTS engines."""

    provider: str
    installed: bool
    requires_cuda: bool
    note: str


@dataclass(frozen=True)
class LocalRecordingSpec:
    """Metadata describing a user-supplied personal voice recording."""

    file_path: Path
    speaker_label: str = "creator_self"
    consent_confirmed: bool = True


class TTSProvider(Protocol):
    """Replaceable contract for local narration synthesis."""

    def synthesize(self, text: str, output_wav: Path) -> Path:
        """Generate a local WAV narration track."""
        ...


def detect_local_tts_status() -> TTSStatus:
    """Check whether optional `piper-tts` is installed in the active environment."""
    if importlib.util.find_spec("piper") is not None:
        return TTSStatus(
            provider="piper-tts",
            installed=True,
            requires_cuda=False,
            note="Optional CPU ONNX Piper TTS is installed.",
        )
    return TTSStatus(
        provider="none",
        installed=False,
        requires_cuda=False,
        note="Optional TTS not installed yet (install via `pip install -e \".[voice]\"` when needed). Personal recordings are supported.",
    )
