"""Persistent user configuration and runtime paths for voice-agy."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_ENGINE = "edge-tts"
SUPPORTED_ENGINES = ("edge-tts", "macos-say")
DEFAULT_VOICE = "en-US-AvaMultilingualNeural"
DEFAULT_SAY_VOICE = "Tingting"
DEFAULT_RATE = "+15%"
DEFAULT_VOLUME = "+0%"
DEFAULT_MAX_CHARS = 350
DEFAULT_SYNTH_TIMEOUT = 30.0


def get_config_dir() -> Path:
    """Return the global configuration directory for voice-agy."""
    override = os.environ.get("VOICE_AGY_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "voice-agy"


def get_state_path() -> Path:
    return get_config_dir() / "state.json"


def get_pid_path() -> Path:
    return get_config_dir() / "player.pid"


@dataclass
class VoiceConfig:
    enabled: bool = True
    engine: str = DEFAULT_ENGINE
    voice: str = DEFAULT_VOICE
    say_voice: str = DEFAULT_SAY_VOICE
    rate: str = DEFAULT_RATE
    volume: str = DEFAULT_VOLUME
    max_chars: int = DEFAULT_MAX_CHARS
    fallback_to_say: bool = False
    synth_timeout: float = DEFAULT_SYNTH_TIMEOUT

    @classmethod
    def load(cls) -> VoiceConfig:
        path = get_state_path()
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        defaults = asdict(cls())
        merged = {k: data.get(k, v) for k, v in defaults.items()}
        if merged["engine"] not in SUPPORTED_ENGINES:
            merged["engine"] = DEFAULT_ENGINE
        return cls(**merged)

    def save(self) -> None:
        path = get_state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
