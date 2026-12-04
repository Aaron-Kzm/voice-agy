"""Antigravity lifecycle hook entrypoint (Stop & PreInvocation)."""

from __future__ import annotations

import json
import sys
from typing import Any

from voice_agy.cleaner import clean_markdown_for_speech
from voice_agy.config import VoiceConfig
from voice_agy.player import spawn_playback, stop_active_playback
from voice_agy.transcript import extract_latest_reply


def handle_hook_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Process a parsed Antigravity hook stdin JSON payload and return stdout JSON."""
    event = payload.get("hookEventName", "")

    if event == "PreInvocation":
        # Interrupt any lingering playback as soon as a new turn begins.
        stop_active_playback()
        return {}

    if event == "Stop":
        if payload.get("terminationReason") != "NO_TOOL_CALL":
            return {}

        cfg = VoiceConfig.load()
        if not cfg.enabled:
            return {}

        transcript_path = payload.get("transcriptPath")
        if not isinstance(transcript_path, str) or not transcript_path:
            return {}

        reply_text = extract_latest_reply(transcript_path)
        if not reply_text:
            return {}

        spoken_text = clean_markdown_for_speech(reply_text, max_chars=cfg.max_chars)
        if spoken_text:
            spawn_playback(spoken_text)
        return {}

    return {}


def main() -> None:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        result = handle_hook_payload(payload)
    except Exception:
        # Never fail or block the Antigravity agent loop.
        result = {}

    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
