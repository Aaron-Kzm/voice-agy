# voice-agy

Antigravity 全局自动语音播报插件（基于 `Stop` / `PreInvocation` 生命周期 Hook + 多引擎 `Edge-TTS` / `macOS say` + 原生 macOS 菜单栏控制中心）。

## 特性

- **原生 macOS 菜单栏控制中心（`VoiceAgyBar.app`）**：常驻右上角菜单栏（不占 Dock），点击弹出原生控制面板，支持一键开关、立刻停播、切换语音引擎、选择音色、滑块调语速、最大字数设置、一键试听与开机自启。
- **双语音引擎**：
  - `edge-tts`：免费微软神经语音（默认 `en-US-AvaMultilingualNeural`，按句并发流水线合成，自动探测环境变量/macOS 系统 HTTP 代理，中英混读自然）。
  - `macos-say`：离线零延迟秒出声（支持 `Tingting` / `Meijia` 等系统音色，百分比语速自动换算为 WPM）。
- **代码/Markdown 清洗**：自动跳过代码块、表格、URL、HTML 标签和排版符号，超长回复按句截断。
- **防重叠打断**：新回复到达或发送新消息时自动停止上一条未播完的语音。

## 快速安装（macOS + Python 3.12+）

1. **克隆并安装依赖与全局 CLI**

```bash
git clone https://github.com/Aaron-Kzm/voice-agy.git
cd voice-agy
uv sync
uv tool install --editable . --force
```

2. **注册 Antigravity 全局 Hook（`~/.gemini/config/hooks.json`）**

将 `/path/to/voice-agy` 替换为你的本地仓库路径：

```json
{
  "voice-agy-tts": {
    "enabled": true,
    "Stop": [
      {
        "type": "command",
        "command": "/path/to/voice-agy/.venv/bin/voice-agy-hook",
        "timeout": 10
      }
    ],
    "PreInvocation": [
      {
        "type": "command",
        "command": "/path/to/voice-agy/.venv/bin/voice-agy-hook",
        "timeout": 5
      }
    ]
  }
}
```

3. **编译并启动原生 macOS 菜单栏控制中心**

```bash
./menubar/build_menubar.sh
voice-agy bar
```

点开右上角菜单栏小喇叭图标，可直接在面板底部勾选「开机自启」。

## 常用命令

```bash
voice-agy bar                # 启动顶部菜单栏控制中心
voice-agy bar stop           # 关闭菜单栏图标
voice-agy status             # 查看当前状态、引擎、音色与语速
voice-agy off / on           # 全局关闭 / 开启
voice-agy stop               # 立刻打断当前播报
voice-agy engine edge-tts    # 切换到 Edge-TTS（自然神经语音）
voice-agy engine macos-say   # 切换到 macOS say（离线秒出声）
voice-agy voice ava          # 切换音色（ava / andrew / emma / xiaoxiao / yunxi 等）
voice-agy rate +15%          # 调整语速（-20% ~ +50%）
voice-agy max-chars 350      # 调整最大播报字数（0 表示不截断）
voice-agy test "测试播报"     # 立即试听
```

## 开发与测试

```bash
uv run pytest -v
./menubar/build_menubar.sh && voice-agy bar stop && voice-agy bar
```
