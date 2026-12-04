"""CLI for controlling global voice-agy playback settings."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from voice_agy.cleaner import clean_markdown_for_speech
from voice_agy.config import SUPPORTED_ENGINES, VoiceConfig, get_state_path
from voice_agy.player import speak_blocking, spawn_playback, stop_active_playback

VOICE_ALIASES: dict[str, str] = {
    "ava": "en-US-AvaMultilingualNeural",
    "andrew": "en-US-AndrewMultilingualNeural",
    "emma": "en-US-EmmaMultilingualNeural",
    "brian": "en-US-BrianMultilingualNeural",
    "xiaoxiao": "zh-CN-XiaoxiaoNeural",
    "yunxi": "zh-CN-YunxiNeural",
    "xiaoyi": "zh-CN-XiaoyiNeural",
    "yunjian": "zh-CN-YunjianNeural",
    "yunyang": "zh-CN-YunyangNeural",
    "hsiaochen": "zh-TW-HsiaoChenNeural",
}

MENUBAR_APP_PATH = Path(__file__).resolve().parents[2] / "dist" / "VoiceAgyBar.app"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voice-agy",
        description="Control automatic TTS voice playback for Antigravity.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("on", help="Enable global automatic voice playback.")
    sub.add_parser("off", help="Disable global automatic voice playback and stop audio.")
    sub.add_parser("stop", help="Immediately stop any currently playing audio.")
    sub.add_parser("status", help="Show current voice-agy configuration.")

    p_engine = sub.add_parser("engine", help="Switch TTS engine (edge-tts or macos-say).")
    p_engine.add_argument("name", choices=SUPPORTED_ENGINES, help="Target TTS engine.")

    p_voice = sub.add_parser("voice", help="Set voice name or alias for the active engine.")
    p_voice.add_argument(
        "name",
        help="Voice name (e.g. en-US-AvaMultilingualNeural / Tingting) or alias (ava, andrew, yunxi).",
    )

    p_rate = sub.add_parser("rate", help="Set speech rate (e.g. +10%%, +15%%, -5%%).")
    p_rate.add_argument("value", help="Rate adjustment string such as +15%% or -5%%.")

    p_max = sub.add_parser("max-chars", help="Set maximum spoken character length.")
    p_max.add_argument("value", type=int, help="Maximum characters (0 disables truncation).")

    p_test = sub.add_parser("test", help="Speak a sample or custom message immediately.")
    p_test.add_argument("text", nargs="*", help="Optional custom text to speak.")
    p_test.add_argument(
        "--blocking",
        action="store_true",
        help="Wait until audio finishes playing instead of running in the background.",
    )

    p_bar = sub.add_parser("bar", help="Start or stop the macOS menu bar controller app.")
    p_bar.add_argument(
        "action",
        nargs="?",
        default="start",
        choices=("start", "stop"),
        help="Start (default) or stop VoiceAgyBar.app.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = VoiceConfig.load()

    if args.command == "on":
        cfg.enabled = True
        cfg.save()
        active_voice = cfg.say_voice if cfg.engine == "macos-say" else cfg.voice
        print(f"voice-agy 已开启（引擎: {cfg.engine}，音色: {active_voice}，语速: {cfg.rate}）")
        return 0

    if args.command == "off":
        cfg.enabled = False
        cfg.save()
        stop_active_playback()
        print("voice-agy 已关闭（已停止当前播报）")
        return 0

    if args.command == "stop":
        stopped = stop_active_playback()
        print("已停止当前播报" if stopped else "当前没有正在播放的语音")
        return 0

    if args.command == "status":
        state = "开启 (on)" if cfg.enabled else "关闭 (off)"
        print(f"状态: {state}")
        print(f"引擎: {cfg.engine}")
        print(f"Edge-TTS 音色: {cfg.voice}")
        print(f"macOS say 音色: {cfg.say_voice}")
        print(f"语速: {cfg.rate}")
        print(f"最大字数: {cfg.max_chars}")
        print(f"离线降级 say: {'开启' if cfg.fallback_to_say else '关闭'}")
        print(f"配置文件: {get_state_path()}")
        return 0

    if args.command == "engine":
        cfg.engine = args.name
        cfg.save()
        active_voice = cfg.say_voice if cfg.engine == "macos-say" else cfg.voice
        print(f"引擎已切换为: {cfg.engine}（音色: {active_voice}）")
        return 0

    if args.command == "voice":
        if cfg.engine == "macos-say":
            cfg.say_voice = args.name
            cfg.save()
            print(f"macOS say 音色已切换为: {cfg.say_voice}")
        else:
            resolved = VOICE_ALIASES.get(args.name.lower(), args.name)
            cfg.voice = resolved
            cfg.save()
            print(f"Edge-TTS 音色已切换为: {cfg.voice}")
        return 0

    if args.command == "rate":
        value = args.value.strip()
        if not (value.startswith(("+", "-")) and value.endswith("%")):
            print("语速格式示例: +15% 或 -5%", file=sys.stderr)
            return 2
        cfg.rate = value
        cfg.save()
        print(f"语速已设置为: {cfg.rate}")
        return 0

    if args.command == "max-chars":
        if args.value < 0:
            print("max-chars 必须大于等于 0", file=sys.stderr)
            return 2
        cfg.max_chars = args.value
        cfg.save()
        print(f"最大播报字数已设置为: {cfg.max_chars}")
        return 0

    if args.command == "test":
        raw_text = (
            " ".join(args.text)
            if args.text
            else "你好，Antigravity 自动语音播报已就绪，支持 Python、TypeScript 和中文自然混读。"
        )
        spoken = clean_markdown_for_speech(raw_text, max_chars=cfg.max_chars)
        print(f"播报内容: {spoken}")
        if args.blocking:
            speak_blocking(spoken, cfg=cfg)
        else:
            spawn_playback(spoken)
        return 0

    if args.command == "bar":
        if args.action == "stop":
            subprocess.run(["/usr/bin/pkill", "-x", "VoiceAgyBar"], check=False)
            print("已关闭 VoiceAgyBar 菜单栏图标")
            return 0
        if not MENUBAR_APP_PATH.exists():
            print(f"未找到 {MENUBAR_APP_PATH}，请先运行 menubar/build_menubar.sh 编译", file=sys.stderr)
            return 1
        subprocess.run(["/usr/bin/open", str(MENUBAR_APP_PATH)], check=False)
        print("已启动 VoiceAgyBar 菜单栏图标")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
