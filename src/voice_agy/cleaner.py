"""Clean Markdown responses into concise, natural Chinese/English spoken text."""

from __future__ import annotations

import re

from voice_agy.config import DEFAULT_MAX_CHARS

_FENCED_CODE_RE = re.compile(r"(```|~~~)[\s\S]*?\1", re.MULTILINE)
_TABLE_BLOCK_RE = re.compile(
    r"(?:^|\n)(?:\|[^\n]*\|\n)(?:\|[\s:|-]+\|\n)(?:\|[^\n]*\|(?:\n|$))*",
    re.MULTILINE,
)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_URL_RE = re.compile(r"(?:https?|file)://[^\s)>\]\"']+")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+", re.MULTILINE)
_BLOCKQUOTE_RE = re.compile(r"^\s*>\s?(?:\[![A-Z]+\]\s*)?", re.MULTILINE)
_HR_RE = re.compile(r"^\s*([-*_])\1{2,}\s*$", re.MULTILINE)
_LIST_MARKER_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+", re.MULTILINE)
_EMPHASIS_RE = re.compile(r"(\*\*|__|~~|\*|_)")
_ABS_PATH_RE = re.compile(r"(?:/[A-Za-z0-9._-]+){3,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{2,}")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")

_SENTENCE_END_CHARS = ("。", "！", "？", ".", "!", "?", "；", ";")
_TRUNCATION_SUFFIX = "。详细内容请看屏幕。"
_CODE_ONLY_FALLBACK = "已生成代码或内容，请看屏幕。"


def _simplify_inline_code(match: re.Match[str]) -> str:
    inner = match.group(1).strip()
    if not inner:
        return ""
    if _ABS_PATH_RE.fullmatch(inner):
        return inner.rsplit("/", 1)[-1]
    if len(inner) > 40 and ("/" in inner or " " in inner):
        return ""
    return inner


def _truncate_cleanly(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text

    window = text[:max_chars]
    best_cut = -1
    for ch in _SENTENCE_END_CHARS:
        idx = window.rfind(ch)
        if idx > best_cut:
            best_cut = idx

    if best_cut >= int(max_chars * 0.45):
        head = window[: best_cut + 1].rstrip("。！？.!?;； ")
    else:
        head = window.rstrip("，,、:：;； ")

    return f"{head}{_TRUNCATION_SUFFIX}"


def clean_markdown_for_speech(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Strip code blocks, tables, URLs, and Markdown noise for natural speech."""
    if not text or not text.strip():
        return ""

    had_code_or_table = bool(_FENCED_CODE_RE.search(text) or _TABLE_BLOCK_RE.search(text))

    cleaned = text.replace("\r\n", "\n")
    cleaned = _FENCED_CODE_RE.sub("\n", cleaned)
    cleaned = _TABLE_BLOCK_RE.sub("\n", cleaned)
    cleaned = _IMAGE_RE.sub("", cleaned)
    cleaned = _LINK_RE.sub(r"\1", cleaned)
    cleaned = _URL_RE.sub("", cleaned)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = _INLINE_CODE_RE.sub(_simplify_inline_code, cleaned)
    cleaned = _ABS_PATH_RE.sub(lambda m: m.group(0).rsplit("/", 1)[-1], cleaned)
    cleaned = _HR_RE.sub("", cleaned)
    cleaned = _HEADING_RE.sub("", cleaned)
    cleaned = _BLOCKQUOTE_RE.sub("", cleaned)
    cleaned = _LIST_MARKER_RE.sub("", cleaned)
    cleaned = _EMPHASIS_RE.sub("", cleaned)

    lines = [line.strip() for line in cleaned.splitlines()]
    non_empty_lines = [line for line in lines if line]

    if not non_empty_lines:
        return _CODE_ONLY_FALLBACK if had_code_or_table else ""

    joined_parts: list[str] = []
    for line in non_empty_lines:
        line = _MULTI_SPACE_RE.sub(" ", line)
        if joined_parts and not joined_parts[-1].endswith(_SENTENCE_END_CHARS + ("，", ",", "：", ":")):
            joined_parts[-1] += "。"
        joined_parts.append(line)

    result = " ".join(joined_parts)
    result = _MULTI_NEWLINE_RE.sub("。", result)
    result = _MULTI_SPACE_RE.sub(" ", result).strip()

    return _truncate_cleanly(result, max_chars=max_chars)
