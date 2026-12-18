"""Application settings and private storage path management.

All large media, recordings, renders, temp frames, SQLite databases, and AI
model caches default to D:\\ai-video-studio-data (outside Git).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings loaded from `.env` and process environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "AI Video Studio"
    app_version: str = "1.1.0"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"
    frontend_origin: str = "http://127.0.0.1:5173"

    # Private storage root (outside Git, on D:)
    data_root: Path = Field(default=Path(r"D:\ai-video-studio-data"))
    media_sources_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\media-sources"))
    recordings_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\recordings"))
    renders_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\renders"))
    temp_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\temp"))
    models_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\models"))
    db_path: Path = Field(default=Path(r"D:\ai-video-studio-data\db\ai_video_studio.db"))

    # Local AI model caches (kept off C:)
    hf_home: Path = Field(default=Path(r"D:\ai-video-studio-data\models\huggingface"))
    whisper_model_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\models\whisper"))
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # Optional local TTS
    tts_provider: str = "none"
    tts_model_dir: Path = Field(default=Path(r"D:\ai-video-studio-data\models\tts"))

    # Media tooling
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    video_encoder_preference: str = "cpu"

    # AI / Intelligence provider (EUR 0/month default)
    ai_provider: str = "manual"
    gemini_api_key: str = ""

    # Governance & Safety
    require_human_publish_approval: bool = True
    allow_auto_publish: bool = False

    @field_validator("allow_auto_publish")
    @classmethod
    def forbid_auto_publish(cls, value: bool) -> bool:
        """Governance invariant: automatic publishing is disabled by design."""
        if value:
            raise ValueError(
                "ALLOW_AUTO_PUBLISH cannot be enabled; explicit human approval is required."
            )
        return False

    @model_validator(mode="after")
    def _derive_storage_paths_from_data_root(self) -> Settings:
        """Re-anchor default storage subdirectories whenever `data_root` is overridden."""
        sub_map = {
            "media_sources_dir": ("media-sources",),
            "recordings_dir": ("recordings",),
            "renders_dir": ("renders",),
            "temp_dir": ("temp",),
            "models_dir": ("models",),
            "db_path": ("db", "ai_video_studio.db"),
            "hf_home": ("models", "huggingface"),
            "whisper_model_dir": ("models", "whisper"),
            "tts_model_dir": ("models", "tts"),
        }
        norm_root = str(self.data_root).replace("\\", "/").rstrip("/")
        if "data_root" in self.model_fields_set or norm_root.lower() != "d:/ai-video-studio-data":
            for attr, parts in sub_map.items():
                current_norm = str(getattr(self, attr)).replace("\\", "/")
                default_norm = f"d:/ai-video-studio-data/{'/'.join(parts)}"
                if attr not in self.model_fields_set or current_norm.lower() == default_norm:
                    setattr(self, attr, self.data_root.joinpath(*parts))
        return self

    def ensure_storage_dirs(self) -> dict[str, str]:
        """Create required private storage directories outside Git and set cache env vars."""
        dirs = {
            "data_root": self.data_root,
            "media_sources_dir": self.media_sources_dir,
            "recordings_dir": self.recordings_dir,
            "renders_dir": self.renders_dir,
            "temp_dir": self.temp_dir,
            "models_dir": self.models_dir,
            "hf_home": self.hf_home,
            "whisper_model_dir": self.whisper_model_dir,
            "tts_model_dir": self.tts_model_dir,
            "db_dir": self.db_path.parent,
        }
        for path in dirs.values():
            path.mkdir(parents=True, exist_ok=True)

        # Route HuggingFace / faster-whisper caches to D: rather than C:\Users\...\.cache
        os.environ.setdefault("HF_HOME", str(self.hf_home))

        # Auto-hydrate Windows Machine + User Registry PATH entries so newly installed
        # tools (ffmpeg, ffprobe, node, git) work immediately without restarting the IDE.
        if os.name == "nt":
            try:
                import winreg

                reg_parts: list[str] = []
                for hive, subkey in (
                    (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                    (winreg.HKEY_CURRENT_USER, r"Environment"),
                ):
                    try:
                        with winreg.OpenKey(hive, subkey) as key:
                            val, _ = winreg.QueryValueEx(key, "Path")
                            if isinstance(val, str) and val:
                                reg_parts.append(os.path.expandvars(val))
                    except OSError:
                        continue
                if reg_parts:
                    seen: set[str] = set()
                    merged: list[str] = []
                    raw_entries = [
                        *os.environ.get("PATH", "").split(os.pathsep),
                        *(p for block in reg_parts for p in block.split(os.pathsep)),
                    ]
                    for entry in raw_entries:
                        cleaned = entry.strip()
                        if not cleaned:
                            continue
                        norm = os.path.normcase(cleaned)
                        if norm not in seen:
                            seen.add(norm)
                            merged.append(cleaned)
                    os.environ["PATH"] = os.pathsep.join(merged)
            except OSError:
                pass

        return {k: str(v) for k, v in dirs.items()}

    def safe_summary(self) -> dict[str, object]:
        """Return non-secret configuration summary suitable for diagnostics/UI."""
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "app_env": self.app_env,
            "data_root": str(self.data_root),
            "db_path": str(self.db_path),
            "models_dir": str(self.models_dir),
            "whisper_device": self.whisper_device,
            "whisper_compute_type": self.whisper_compute_type,
            "tts_provider": self.tts_provider,
            "ai_provider": self.ai_provider,
            "gemini_api_key_configured": bool(self.gemini_api_key.strip()),
            "require_human_publish_approval": self.require_human_publish_approval,
            "allow_auto_publish": self.allow_auto_publish,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
