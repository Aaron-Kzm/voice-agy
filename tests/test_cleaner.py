from voice_agy.cleaner import clean_markdown_for_speech


def test_strips_fenced_code_and_preserves_chinese_english_prose() -> None:
    md = """## 修复完成

我已经更新了 `hooks.json` 的配置，支持 React 和 Python 混读。

```python
def hello():
    print("should not be spoken")
```

请查看 [实现文档](file:///path/to/voice-agy/README.md) 或 https://example.com/test。
"""
    out = clean_markdown_for_speech(md)
    assert "should not be spoken" not in out
    assert "https://example.com" not in out
    assert "file://" not in out
    assert "hooks.json" in out
    assert "React" in out
    assert "实现文档" in out


def test_strips_markdown_tables() -> None:
    md = """对比结果如下：

| 方案 | 引擎 |
| :--- | :--- |
| A | Edge-TTS |
| B | macOS say |

推荐使用方案 A。
"""
    out = clean_markdown_for_speech(md)
    assert "Edge-TTS" not in out
    assert "推荐使用方案 A" in out


def test_code_only_reply_returns_friendly_fallback() -> None:
    md = "```bash\necho hello\n```"
    out = clean_markdown_for_speech(md)
    assert out == "已生成代码或内容，请看屏幕。"


def test_truncates_long_text_at_sentence_boundary() -> None:
    text = "第一句话讲清楚核心问题。" * 25
    out = clean_markdown_for_speech(text, max_chars=80)
    assert out.endswith("。详细内容请看屏幕。")
    assert len(out) <= 95
