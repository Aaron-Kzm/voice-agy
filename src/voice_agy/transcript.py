"""Extract the latest assistant reply from Antigravity transcript JSONL logs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    records.append(obj)
    except OSError:
        return []
    return records


def _lookup_full_content(transcript_path: Path, step_index: Any) -> str | None:
    full_path = transcript_path.with_name("transcript_full.jsonl")
    if not full_path.exists():
        return None
    for record in reversed(_load_jsonl(full_path)):
        if record.get("step_index") == step_index:
            content = record.get("content")
            if isinstance(content, str) and content.strip():
                return content
    return None


def extract_latest_reply(transcript_path: str | Path) -> str:
    """Return the latest non-empty PLANNER_RESPONSE content after the last USER_INPUT."""
    path = Path(transcript_path)
    if not path.exists():
        return ""

    records = _load_jsonl(path)
    if not records:
        return ""

    last_user_pos = -1
    for idx, rec in enumerate(records):
        if rec.get("type") == "USER_INPUT":
            last_user_pos = idx

    search_slice = records[last_user_pos + 1 :] if last_user_pos >= 0 else records

    for rec in reversed(search_slice):
        if rec.get("type") != "PLANNER_RESPONSE":
            continue
        content = rec.get("content")
        if not isinstance(content, str) or not content.strip():
            continue

        truncated = rec.get("truncated_fields")
        if isinstance(truncated, list) and "content" in truncated:
            full_content = _lookup_full_content(path, rec.get("step_index"))
            if full_content:
                return full_content

        return content

    return ""
