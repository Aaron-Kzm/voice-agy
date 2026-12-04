import json
from pathlib import Path

from voice_agy.transcript import extract_latest_reply


def test_extracts_latest_reply_after_last_user_input(tmp_path: Path) -> None:
    transcript = tmp_path / "transcript.jsonl"
    rows = [
        {"step_index": 0, "type": "USER_INPUT", "content": "第一轮问题"},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "content": "第一轮回复"},
        {"step_index": 2, "type": "USER_INPUT", "content": "第二轮问题"},
        {"step_index": 3, "type": "PLANNER_RESPONSE", "content": "中间过程说明"},
        {"step_index": 4, "type": "PLANNER_RESPONSE", "content": ""},
        {"step_index": 5, "type": "PLANNER_RESPONSE", "content": "第二轮最终回复"},
    ]
    transcript.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    assert extract_latest_reply(transcript) == "第二轮最终回复"


def test_falls_back_to_transcript_full_when_truncated(tmp_path: Path) -> None:
    transcript = tmp_path / "transcript.jsonl"
    full = tmp_path / "transcript_full.jsonl"

    compact_rows = [
        {"step_index": 0, "type": "USER_INPUT", "content": "问"},
        {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "content": "截断后的内容...",
            "truncated_fields": ["content"],
        },
    ]
    full_rows = [
        {"step_index": 0, "type": "USER_INPUT", "content": "问"},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "content": "这是完整未截断的最终回复内容。"},
    ]
    transcript.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in compact_rows), encoding="utf-8"
    )
    full.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in full_rows), encoding="utf-8"
    )
    assert extract_latest_reply(transcript) == "这是完整未截断的最终回复内容。"
