"""Voice module: optional local CPU TTS interface and personal voice recording ingestion."""

from voice.interfaces import LocalRecordingSpec, TTSProvider, TTSStatus, detect_local_tts_status

__all__ = [
    "LocalRecordingSpec",
    "TTSProvider",
    "TTSStatus",
    "detect_local_tts_status",
]
