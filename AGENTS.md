# AGENTS.md

## 项目概述

`voice-agy` 是面向 Antigravity 的全局自动语音播报插件与原生 macOS 菜单栏控制中心：
- **生命周期 Hook**：通过 `~/.gemini/config/hooks.json` 注册 `Stop`（正常回复结束 `NO_TOOL_CALL` 时后台异步播报）与 `PreInvocation`（新对话开始时立刻打断未播完语音）。
- **多引擎 TTS 后端**：Python 3.12+（`uv` 管理），支持 `edge-tts`（免费微软神经语音，按句并发流水线合成）与 `macos-say`（离线零延迟，百分比语速自动换算 WPM），引擎分发集中在 `ENGINE_HANDLERS` 便于后续扩展。
- **原生菜单栏控制中心**：单文件 SwiftUI `MenuBarExtra` 应用（`menubar/VoiceAgyBar.swift`），打包为 `dist/VoiceAgyBar.app`（`LSUIElement = true` 不占 Dock），并通过 `~/Library/LaunchAgents/com.voice-agy.menubar.plist` 开机自启。

## 目录结构

```text
src/voice_agy/
  config.py      # 全局配置读写 (~/.config/voice-agy/state.json & player.pid)
  cleaner.py     # Markdown 清洗（去代码块/表格/URL/排版符、按句截断）
  transcript.py  # Antigravity transcript.jsonl 解析（支持 truncated_fields 回退 transcript_full.jsonl）
  player.py      # 异步多引擎播放器、按句流水线合成、进程组 PID 防重叠打断
  hook.py        # Antigravity Stop / PreInvocation Hook 入口（stdout 恒输出 JSON）
  cli.py         # 全局控制命令 voice-agy
menubar/
  VoiceAgyBar.swift  # SwiftUI 原生菜单栏弹窗（与 state.json 双向同步）
  build_menubar.sh   # 使用 swiftc -O 编译打包 dist/VoiceAgyBar.app
tests/
  test_cleaner.py
  test_transcript.py
  test_hook.py
  test_player.py
```

## 常用开发与验证命令

- **同步依赖与运行测试**：`uv sync && uv run pytest -v`
- **重装全局 CLI**：`uv tool install --editable . --force`
- **重新编译并重启菜单栏 App**：`./menubar/build_menubar.sh && voice-agy bar stop && voice-agy bar`
- **查看状态与试听**：`voice-agy status` / `voice-agy test "测试语音"`

## 修改约定

- **Hook 绝不阻塞**：`hook.py` 必须快速返回 `{}` 到 stdout，所有音频合成与播放必须在独立会话子进程（`start_new_session=True`）中异步执行；异常捕获后记录到 `~/.config/voice-agy/last_error.log`，不得抛出非零退出码影响 Antigravity 主循环。
- **配置字段兼容**：`~/.config/voice-agy/state.json` 由 Python（`config.py`）和 Swift（`VoiceAgyBar.swift`）共同读写，增删字段时必须两边同步更新并保持向后兼容默认值。
- **构建产物不入库**：`dist/`、`.venv/`、`.pytest_cache/` 已在 `.gitignore` 中忽略；修改 Swift 源码后需运行 `./menubar/build_menubar.sh` 重新生成本地 App。
