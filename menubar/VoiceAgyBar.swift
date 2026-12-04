import AppKit
import Foundation
import SwiftUI

struct VoiceState: Codable, Equatable {
    var enabled: Bool = true
    var engine: String = "edge-tts"
    var voice: String = "en-US-AvaMultilingualNeural"
    var sayVoice: String = "Tingting"
    var rate: String = "+15%"
    var volume: String = "+0%"
    var maxChars: Int = 350
    var fallbackToSay: Bool = false
    var synthTimeout: Double = 30.0

    enum CodingKeys: String, CodingKey {
        case enabled
        case engine
        case voice
        case sayVoice = "say_voice"
        case rate
        case volume
        case maxChars = "max_chars"
        case fallbackToSay = "fallback_to_say"
        case synthTimeout = "synth_timeout"
    }

    init() {}

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        enabled = (try? c.decode(Bool.self, forKey: .enabled)) ?? true
        engine = (try? c.decode(String.self, forKey: .engine)) ?? "edge-tts"
        voice = (try? c.decode(String.self, forKey: .voice)) ?? "en-US-AvaMultilingualNeural"
        sayVoice = (try? c.decode(String.self, forKey: .sayVoice)) ?? "Tingting"
        rate = (try? c.decode(String.self, forKey: .rate)) ?? "+15%"
        volume = (try? c.decode(String.self, forKey: .volume)) ?? "+0%"
        maxChars = (try? c.decode(Int.self, forKey: .maxChars)) ?? 350
        fallbackToSay = (try? c.decode(Bool.self, forKey: .fallbackToSay)) ?? false
        synthTimeout = (try? c.decode(Double.self, forKey: .synthTimeout)) ?? 30.0
    }
}

struct VoiceOption: Identifiable, Hashable {
    let id: String
    let label: String
}

let edgeVoiceOptions: [VoiceOption] = [
    VoiceOption(id: "en-US-AvaMultilingualNeural", label: "Ava · 多语言对话女声（推荐）"),
    VoiceOption(id: "en-US-AndrewMultilingualNeural", label: "Andrew · 多语言对话男声"),
    VoiceOption(id: "en-US-EmmaMultilingualNeural", label: "Emma · 多语言清新女声"),
    VoiceOption(id: "en-US-BrianMultilingualNeural", label: "Brian · 多语言沉稳男声"),
    VoiceOption(id: "zh-CN-XiaoxiaoNeural", label: "晓晓 · 中文温暖女声"),
    VoiceOption(id: "zh-CN-YunxiNeural", label: "云希 · 中文清爽男声"),
    VoiceOption(id: "zh-CN-XiaoyiNeural", label: "晓伊 · 中文活泼女声"),
    VoiceOption(id: "zh-CN-YunyangNeural", label: "云扬 · 中文新闻男声"),
    VoiceOption(id: "zh-TW-HsiaoChenNeural", label: "晓臻 · 台湾柔和女声"),
]

let sayVoiceOptions: [VoiceOption] = [
    VoiceOption(id: "Tingting", label: "Tingting · 婷婷（普通话）"),
    VoiceOption(id: "Meijia", label: "Meijia · 美佳（台湾）"),
    VoiceOption(id: "Flo (中文（中国大陆）)", label: "Flo · 中文女声"),
    VoiceOption(id: "Eddy (中文（中国大陆）)", label: "Eddy · 中文男声"),
    VoiceOption(id: "Shelley (中文（中国大陆）)", label: "Shelley · 中文柔和女声"),
]

@MainActor
final class VoiceStore: ObservableObject {
    @Published var state = VoiceState()
    @Published var launchAtLogin: Bool = false
    @Published var statusNote: String = ""

    private let stateURL: URL
    private let launchAgentURL: URL
    private let cliPath: String
    private let appExecutablePath: String
    private var lastMtime: Date?
    private var pollTimer: Timer?

    init() {
        let home = FileManager.default.homeDirectoryForCurrentUser
        stateURL = home.appendingPathComponent(".config/voice-agy/state.json")
        launchAgentURL = home.appendingPathComponent("Library/LaunchAgents/com.voice-agy.menubar.plist")
        appExecutablePath = Bundle.main.executablePath
            ?? URL(fileURLWithPath: CommandLine.arguments[0]).standardizedFileURL.path

        let repoRoot = Bundle.main.bundleURL
            .deletingLastPathComponent()
            .deletingLastPathComponent()
        let candidates = [
            repoRoot.appendingPathComponent(".venv/bin/voice-agy").path,
            home.appendingPathComponent(".local/bin/voice-agy").path,
            "/opt/homebrew/bin/voice-agy",
            "/usr/local/bin/voice-agy",
        ]
        cliPath = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0) })
            ?? candidates[0]

        loadState()
        launchAtLogin = FileManager.default.fileExists(atPath: launchAgentURL.path)

        pollTimer = Timer.scheduledTimer(withTimeInterval: 2.0, repeats: true) { [weak self] _ in
            Task { @MainActor in
                self?.reloadIfChanged()
            }
        }
    }

    var ratePercent: Double {
        let trimmed = state.rate.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "%", with: "")
        return Double(trimmed) ?? 15.0
    }

    func setRatePercent(_ value: Double) {
        let intVal = Int(value.rounded())
        let formatted = intVal >= 0 ? "+\(intVal)%" : "\(intVal)%"
        if state.rate != formatted {
            state.rate = formatted
            saveState()
        }
    }

    func setEnabled(_ enabled: Bool) {
        state.enabled = enabled
        saveState()
        if !enabled {
            stopPlayback()
        }
    }

    func setEngine(_ engine: String) {
        guard state.engine != engine else { return }
        state.engine = engine
        saveState()
    }

    func setActiveVoice(_ voiceId: String) {
        if state.engine == "macos-say" {
            state.sayVoice = voiceId
        } else {
            state.voice = voiceId
        }
        saveState()
    }

    var activeVoice: String {
        state.engine == "macos-say" ? state.sayVoice : state.voice
    }

    func setMaxChars(_ value: Int) {
        state.maxChars = value
        saveState()
    }

    func loadState() {
        guard FileManager.default.fileExists(atPath: stateURL.path) else { return }
        do {
            let data = try Data(contentsOf: stateURL)
            let decoded = try JSONDecoder().decode(VoiceState.self, from: data)
            state = decoded
            let attrs = try? FileManager.default.attributesOfItem(atPath: stateURL.path)
            lastMtime = attrs?[.modificationDate] as? Date
        } catch {
            // Keep existing defaults if JSON is temporarily unreadable.
        }
    }

    private func reloadIfChanged() {
        guard let attrs = try? FileManager.default.attributesOfItem(atPath: stateURL.path),
              let mtime = attrs[.modificationDate] as? Date else {
            return
        }
        if lastMtime == nil || mtime > lastMtime! {
            loadState()
        }
    }

    func saveState() {
        do {
            try FileManager.default.createDirectory(
                at: stateURL.deletingLastPathComponent(),
                withIntermediateDirectories: true
            )
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
            var data = try encoder.encode(state)
            data.append(0x0A)
            try data.write(to: stateURL, options: .atomic)
            let attrs = try? FileManager.default.attributesOfItem(atPath: stateURL.path)
            lastMtime = attrs?[.modificationDate] as? Date
        } catch {
            statusNote = "保存配置失败"
        }
    }

    func stopPlayback() {
        runCLI(args: ["stop"])
        statusNote = "已停止当前播报"
    }

    func testPlayback() {
        saveState()
        let sample = "你好，这是 Antigravity 语音播报试听，当前语速 \(state.rate)，支持中英文自然混读。"
        runCLI(args: ["test", sample])
        statusNote = state.engine == "edge-tts" ? "正在合成 Edge-TTS 试听..." : "正在播报试听..."
    }

    func setLaunchAtLogin(_ enabled: Bool) {
        launchAtLogin = enabled
        do {
            if enabled {
                try FileManager.default.createDirectory(
                    at: launchAgentURL.deletingLastPathComponent(),
                    withIntermediateDirectories: true
                )
                let plist = """
                <?xml version="1.0" encoding="UTF-8"?>
                <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
                <plist version="1.0">
                <dict>
                    <key>Label</key>
                    <string>com.voice-agy.menubar</string>
                    <key>ProgramArguments</key>
                    <array>
                        <string>\(appExecutablePath)</string>
                    </array>
                    <key>RunAtLoad</key>
                    <true/>
                    <key>KeepAlive</key>
                    <false/>
                </dict>
                </plist>
                """
                try plist.write(to: launchAgentURL, atomically: true, encoding: .utf8)
                statusNote = "已开启开机自启"
            } else {
                if FileManager.default.fileExists(atPath: launchAgentURL.path) {
                    try FileManager.default.removeItem(at: launchAgentURL)
                }
                statusNote = "已关闭开机自启"
            }
        } catch {
            statusNote = "更新开机自启失败"
        }
    }

    private func runCLI(args: [String]) {
        let path = cliPath
        DispatchQueue.global(qos: .userInitiated).async {
            let proc = Process()
            proc.executableURL = URL(fileURLWithPath: path)
            proc.arguments = args
            proc.standardOutput = FileHandle.nullDevice
            proc.standardError = FileHandle.nullDevice
            try? proc.run()
        }
    }
}

struct ControlPanelView: View {
    @ObservedObject var store: VoiceStore

    private let ratePresets: [(String, Double)] = [
        ("原速", 0),
        ("+15%", 15),
        ("+25%", 25),
        ("+35%", 35),
    ]

    private let maxCharOptions: [(String, Int)] = [
        ("200字", 200),
        ("350字", 350),
        ("600字", 600),
        ("不限", 0),
    ]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            // Header: Master toggle + Stop button
            HStack {
                HStack(spacing: 6) {
                    Image(systemName: store.state.enabled ? "speaker.wave.2.fill" : "speaker.slash.fill")
                        .foregroundStyle(store.state.enabled ? Color.accentColor : Color.secondary)
                    Text("Voice AGY")
                        .font(.headline)
                }
                Spacer()
                Button {
                    store.stopPlayback()
                } label: {
                    Label("停止", systemImage: "stop.fill")
                        .labelStyle(.titleAndIcon)
                }
                .buttonStyle(.bordered)
                .controlSize(.small)

                Toggle("", isOn: Binding(
                    get: { store.state.enabled },
                    set: { store.setEnabled($0) }
                ))
                .toggleStyle(.switch)
                .labelsHidden()
            }

            Divider()

            // Engine picker
            VStack(alignment: .leading, spacing: 6) {
                Text("语音引擎")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Picker("语音引擎", selection: Binding(
                    get: { store.state.engine },
                    set: { store.setEngine($0) }
                )) {
                    Text("Edge-TTS（自然）").tag("edge-tts")
                    Text("macOS say（秒出）").tag("macos-say")
                }
                .pickerStyle(.segmented)
                .labelsHidden()
            }

            // Voice selector
            VStack(alignment: .leading, spacing: 6) {
                Text("音色选择")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                let options = store.state.engine == "macos-say" ? sayVoiceOptions : edgeVoiceOptions
                Picker("音色", selection: Binding(
                    get: { store.activeVoice },
                    set: { store.setActiveVoice($0) }
                )) {
                    ForEach(options) { opt in
                        Text(opt.label).tag(opt.id)
                    }
                    if !options.contains(where: { $0.id == store.activeVoice }) {
                        Text(store.activeVoice).tag(store.activeVoice)
                    }
                }
                .labelsHidden()
                .frame(maxWidth: .infinity)
            }

            // Speech rate slider + presets
            VStack(alignment: .leading, spacing: 6) {
                HStack {
                    Text("播报语速")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Spacer()
                    Text(store.state.rate)
                        .font(.caption.monospacedDigit())
                        .fontWeight(.medium)
                }
                Slider(
                    value: Binding(
                        get: { store.ratePercent },
                        set: { store.setRatePercent($0) }
                    ),
                    in: -20...50,
                    step: 5
                )
                HStack(spacing: 6) {
                    ForEach(ratePresets, id: \.0) { title, pct in
                        Button(title) {
                            store.setRatePercent(pct)
                        }
                        .buttonStyle(.bordered)
                        .controlSize(.mini)
                        .tint(Int(store.ratePercent) == Int(pct) ? .accentColor : .secondary)
                    }
                }
            }

            // Max chars
            VStack(alignment: .leading, spacing: 6) {
                Text("最大播报字数")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Picker("最大字数", selection: Binding(
                    get: { store.state.maxChars },
                    set: { store.setMaxChars($0) }
                )) {
                    ForEach(maxCharOptions, id: \.1) { title, count in
                        Text(title).tag(count)
                    }
                }
                .pickerStyle(.segmented)
                .labelsHidden()
            }

            // Test button
            Button {
                store.testPlayback()
            } label: {
                Label("试听当前音色与语速", systemImage: "play.fill")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.regular)

            if !store.statusNote.isEmpty {
                Text(store.statusNote)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
            }

            Divider()

            // Footer: Launch at login + Quit
            HStack {
                Toggle("开机自启", isOn: Binding(
                    get: { store.launchAtLogin },
                    set: { store.setLaunchAtLogin($0) }
                ))
                .toggleStyle(.checkbox)
                .font(.caption)

                Spacer()

                Button("退出图标") {
                    NSApplication.shared.terminate(nil)
                }
                .buttonStyle(.plain)
                .font(.caption)
                .foregroundStyle(.secondary)
            }
        }
        .padding(14)
        .frame(width: 310)
        .onAppear {
            store.loadState()
        }
    }
}

@main
struct VoiceAgyBarApp: App {
    @StateObject private var store = VoiceStore()

    var body: some Scene {
        MenuBarExtra(
            "Voice AGY",
            systemImage: store.state.enabled ? "speaker.wave.2.fill" : "speaker.slash.fill"
        ) {
            ControlPanelView(store: store)
        }
        .menuBarExtraStyle(.window)
    }
}
