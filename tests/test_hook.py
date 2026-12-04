import json
from pathlib import Path

from voice_agy.config import VoiceConfig
from voice_agy.hook import handle_hook_payload


def test_stop_hook_spawns_playback_on_normal_completion(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VOICE_AGY_CONFIG_DIR", str(tmp_path / "cfg"))
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text(
        "\n".join(
            [
                json.dumps({"step_index": 0, "type": "USER_INPUT", "content": "hi"}),
                json.dumps({"step_index": 1, "type": "PLANNER_RESPONSE", "content": "你好，任务完成了。"}),
            ]
        ),
        encoding="utf-8",
    )

    spoken: list[str] = []
    monkeypatch.setattr("voice_agy.hook.spawn_playback", lambda text: spoken.append(text))

    result = handle_hook_payload(
        {
            "hookEventName": "Stop",
            "terminationReason": "NO_TOOL_CALL",
            "transcriptPath": str(transcript),
        }
    )
    assert result == {}
    assert spoken == ["你好，任务完成了。"]


def test_stop_hook_skips_when_disabled_or_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VOICE_AGY_CONFIG_DIR", str(tmp_path / "cfg"))
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text(
        json.dumps({"step_index": 1, "type": "PLANNER_RESPONSE", "content": "不应播报"}),
        encoding="utf-8",
    )

    spoken: list[str] = []
    monkeypatch.setattr("voice_agy.hook.spawn_playback", lambda text: spoken.append(text))

    # Non-normal termination reason
    assert (
        handle_hook_payload(
            {
                "hookEventName": "Stop",
                "terminationReason": "ERROR",
                "transcriptPath": str(transcript),
            }
        )
        == {}
    )
    assert spoken == []

    # Disabled state
    VoiceConfig(enabled=False).save()
    assert (
        handle_hook_payload(
            {
                "hookEventName": "Stop",
                "terminationReason": "NO_TOOL_CALL",
                "transcriptPath": str(transcript),
            }
        )
        == {}
    )
    assert spoken == []


def test_pre_invocation_stops_active_playback(monkeypatch) -> None:
    called: list[bool] = []
    monkeypatch.setattr("voice_agy.hook.stop_active_playback", lambda: called.append(True) or True)

    result = handle_hook_payload({"hookEventName": "PreInvocation", "invocationNum": 1})
    assert result == {}
    assert called == [True]
