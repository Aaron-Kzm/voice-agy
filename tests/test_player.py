import json
from pathlib import Path

from voice_agy.cli import main as cli_main
from voice_agy.config import VoiceConfig, get_state_path
from voice_agy.player import (
    detect_http_proxy,
    rate_percent_to_wpm,
    speak_blocking,
    split_for_pipelining,
)


def test_rate_percent_to_wpm_conversion() -> None:
    assert rate_percent_to_wpm("+0%") == 190
    assert rate_percent_to_wpm("+15%") == 218
    assert rate_percent_to_wpm("-20%") == 152
    assert rate_percent_to_wpm("+200%") == 360
    assert rate_percent_to_wpm("invalid") == 190


def test_split_for_pipelining_keeps_first_sentence_fast() -> None:
    text = (
        "第一句话很简单。"
        "第二句话稍微长一点，专门用来超过六十个字符的阈值，以测试流水线分组逻辑，确保并发合成时首句能够更快开始播放。"
        "第三句话用来收尾。"
    )
    chunks = split_for_pipelining(text)
    assert len(chunks) >= 2
    assert chunks[0] == "第一句话很简单。"


def test_config_loads_legacy_json_with_new_defaults(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VOICE_AGY_CONFIG_DIR", str(tmp_path / "cfg"))
    state_path = get_state_path()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps({"enabled": True, "voice": "zh-CN-YunxiNeural", "rate": "+10%"}),
        encoding="utf-8",
    )

    cfg = VoiceConfig.load()
    assert cfg.engine == "edge-tts"
    assert cfg.say_voice == "Tingting"
    assert cfg.voice == "zh-CN-YunxiNeural"


def test_speak_blocking_dispatches_to_macos_say(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VOICE_AGY_CONFIG_DIR", str(tmp_path / "cfg"))
    captured: list[list[str]] = []

    def fake_run(cmd, check=False):
        captured.append(cmd)

    monkeypatch.setattr("voice_agy.player.subprocess.run", fake_run)
    cfg = VoiceConfig(engine="macos-say", say_voice="Meijia", rate="+25%")
    speak_blocking("测试离线播报", cfg=cfg)

    assert captured == [["/usr/bin/say", "-v", "Meijia", "-r", "238", "测试离线播报"]]


def test_detect_http_proxy_prefers_https_and_ignores_socks(monkeypatch) -> None:
    monkeypatch.setattr(
        "voice_agy.player.urllib.request.getproxies",
        lambda: {"all": "socks5://127.0.0.1:8080", "http": "http://127.0.0.1:8080"},
    )
    assert detect_http_proxy() == "http://127.0.0.1:8080"

    monkeypatch.setattr(
        "voice_agy.player.urllib.request.getproxies",
        lambda: {"all": "socks5://127.0.0.1:8080"},
    )
    assert detect_http_proxy() is None


def test_cli_engine_and_voice_commands(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VOICE_AGY_CONFIG_DIR", str(tmp_path / "cfg"))
    assert cli_main(["engine", "macos-say"]) == 0
    assert cli_main(["voice", "Meijia"]) == 0
    assert cli_main(["engine", "edge-tts"]) == 0
    assert cli_main(["voice", "ava"]) == 0

    cfg = VoiceConfig.load()
    assert cfg.engine == "edge-tts"
    assert cfg.voice == "en-US-AvaMultilingualNeural"
    assert cfg.say_voice == "Meijia"
