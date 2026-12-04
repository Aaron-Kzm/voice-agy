"""Asynchronous multi-engine TTS player with sentence pipelining and PID anti-overlap."""

from __future__ import annotations

import asyncio
import os
import re
import signal
import subprocess
import sys
import tempfile
import traceback
import urllib.request
from collections.abc import Callable
from pathlib import Path

from voice_agy.config import VoiceConfig, get_config_dir, get_pid_path

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?])\s*")
_RATE_PCT_RE = re.compile(r"^([+-]?\d+)%$")


def rate_percent_to_wpm(rate: str, base_wpm: int = 190) -> int:
    """Convert Edge-TTS percentage rate (e.g. '+15%', '-10%') into macOS say WPM."""
    match = _RATE_PCT_RE.match(rate.strip())
    if not match:
        return base_wpm
    pct = int(match.group(1))
    wpm = round(base_wpm * (1.0 + pct / 100.0))
    return max(100, min(360, wpm))


def _get_error_log_path() -> Path:
    return get_config_dir() / "last_error.log"


def _log_error(exc: Exception) -> None:
    try:
        path = _get_error_log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            encoding="utf-8",
        )
    except OSError:
        pass


def split_for_pipelining(text: str) -> list[str]:
    """Split text into 1-3 balanced chunks so the first sentence starts playing sooner."""
    text = text.strip()
    if len(text) <= 60:
        return [text] if text else []

    raw_parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text) if p.strip()]
    if len(raw_parts) <= 1:
        return [text]

    chunks: list[str] = [raw_parts[0]]
    buf = ""
    for part in raw_parts[1:]:
        if buf and len(buf) + len(part) > 140:
            chunks.append(buf)
            buf = part
        else:
            buf = f"{buf} {part}".strip() if buf else part
    if buf:
        chunks.append(buf)
    return chunks


def stop_active_playback() -> bool:
    """Terminate any currently running voice-agy background player process group."""
    pid_path = get_pid_path()
    if not pid_path.exists():
        return False
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        pid_path.unlink(missing_ok=True)
        return False

    stopped = False
    if pid > 0 and pid != os.getpid():
        try:
            pgid = os.getpgid(pid)
            os.killpg(pgid, signal.SIGTERM)
            stopped = True
        except ProcessLookupError:
            pass
        except PermissionError:
            try:
                os.kill(pid, signal.SIGTERM)
                stopped = True
            except OSError:
                pass
        except OSError:
            pass

    pid_path.unlink(missing_ok=True)
    return stopped


def _write_pid(pid: int) -> None:
    pid_path = get_pid_path()
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(f"{pid}\n", encoding="utf-8")


def _clear_pid_if_self(pid: int) -> None:
    pid_path = get_pid_path()
    try:
        if pid_path.exists() and pid_path.read_text(encoding="utf-8").strip() == str(pid):
            pid_path.unlink(missing_ok=True)
    except OSError:
        pass


def detect_http_proxy() -> str | None:
    """Detect an HTTP/HTTPS proxy from environment or macOS system proxy settings."""
    proxies = urllib.request.getproxies()
    for key in ("https", "http"):
        val = proxies.get(key)
        if val and val.startswith(("http://", "https://")):
            return val
    return None


async def _synthesize_edge_tts(text: str, out_path: Path, cfg: VoiceConfig) -> None:
    import edge_tts

    proxy = detect_http_proxy()
    try:
        communicate = edge_tts.Communicate(
            text=text,
            voice=cfg.voice,
            rate=cfg.rate,
            volume=cfg.volume,
            proxy=proxy,
        )
        await asyncio.wait_for(communicate.save(str(out_path)), timeout=cfg.synth_timeout)
    except Exception:
        if not proxy:
            raise
        # Retry direct once in case the local proxy is temporarily unavailable.
        communicate = edge_tts.Communicate(
            text=text,
            voice=cfg.voice,
            rate=cfg.rate,
            volume=cfg.volume,
            proxy=None,
        )
        await asyncio.wait_for(communicate.save(str(out_path)), timeout=cfg.synth_timeout)


async def _play_pipelined_edge_tts(text: str, cfg: VoiceConfig) -> None:
    chunks = split_for_pipelining(text)
    if not chunks:
        return

    tmp_paths: list[Path] = []
    for _ in chunks:
        with tempfile.NamedTemporaryFile(prefix="voice-agy-", suffix=".mp3", delete=False) as tmp:
            tmp_paths.append(Path(tmp.name))

    tasks = [
        asyncio.create_task(_synthesize_edge_tts(chunk, path, cfg))
        for chunk, path in zip(chunks, tmp_paths)
    ]

    try:
        for task, path in zip(tasks, tmp_paths):
            await task
            if path.exists() and path.stat().st_size > 0:
                proc = await asyncio.create_subprocess_exec("/usr/bin/afplay", str(path))
                await proc.wait()
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        for path in tmp_paths:
            path.unlink(missing_ok=True)


def _play_with_edge_tts(text: str, cfg: VoiceConfig) -> None:
    try:
        asyncio.run(_play_pipelined_edge_tts(text, cfg))
    except Exception as exc:
        _log_error(exc)
        if cfg.fallback_to_say:
            _play_with_say(text, cfg)


def _play_with_say(text: str, cfg: VoiceConfig | None = None) -> None:
    cmd = ["/usr/bin/say"]
    if cfg is not None:
        if cfg.say_voice:
            cmd.extend(["-v", cfg.say_voice])
        cmd.extend(["-r", str(rate_percent_to_wpm(cfg.rate))])
    cmd.append(text)
    subprocess.run(cmd, check=False)


ENGINE_HANDLERS: dict[str, Callable[[str, VoiceConfig], None]] = {
    "edge-tts": _play_with_edge_tts,
    "macos-say": _play_with_say,
}


def speak_blocking(text: str, cfg: VoiceConfig | None = None) -> None:
    """Synthesize and play text in the current process (intended for background worker)."""
    if not text.strip():
        return
    cfg = cfg or VoiceConfig.load()

    my_pid = os.getpid()
    pid_path = get_pid_path()
    if not (pid_path.exists() and pid_path.read_text(encoding="utf-8").strip() == str(my_pid)):
        stop_active_playback()
    _write_pid(my_pid)

    try:
        handler = ENGINE_HANDLERS.get(cfg.engine, _play_with_edge_tts)
        handler(text, cfg)
    finally:
        _clear_pid_if_self(my_pid)


def spawn_playback(text: str) -> None:
    """Launch a detached background worker to speak text without blocking the caller."""
    if not text.strip():
        return
    stop_active_playback()

    env = os.environ.copy()
    proc = subprocess.Popen(
        [sys.executable, "-m", "voice_agy.player"],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=env,
    )
    _write_pid(proc.pid)
    if proc.stdin is not None:
        try:
            proc.stdin.write(text.encode("utf-8"))
            proc.stdin.close()
        except OSError:
            pass


def main() -> None:
    """Entrypoint for the detached background player worker (reads UTF-8 text from stdin)."""
    text = sys.stdin.read().strip()
    if not text:
        return
    speak_blocking(text)


if __name__ == "__main__":
    main()
