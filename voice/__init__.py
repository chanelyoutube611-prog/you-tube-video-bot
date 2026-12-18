"""Voice module: local Windows SAPI TTS, optional Piper TTS, audio import, and SRT sync."""

from voice.interfaces import LocalRecordingSpec, TTSProvider, TTSStatus, detect_local_tts_status
from voice.narration import (
    apply_pronunciation_dictionary,
    estimate_sentence_timestamps,
    list_local_voices,
    probe_audio_file,
    synthesize_local_narration,
    write_srt_subtitles,
)

__all__ = [
    "LocalRecordingSpec",
    "TTSProvider",
    "TTSStatus",
    "apply_pronunciation_dictionary",
    "detect_local_tts_status",
    "estimate_sentence_timestamps",
    "list_local_voices",
    "probe_audio_file",
    "synthesize_local_narration",
    "write_srt_subtitles",
]
