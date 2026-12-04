#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_DIR="$ROOT_DIR/dist/VoiceAgyBar.app"
MACOS_DIR="$APP_DIR/Contents/MacOS"
SRC_FILE="$ROOT_DIR/menubar/VoiceAgyBar.swift"

mkdir -p "$MACOS_DIR"

echo "Compiling VoiceAgyBar.swift..."
swiftc -O \
  -parse-as-library \
  -framework SwiftUI \
  -framework AppKit \
  "$SRC_FILE" \
  -o "$MACOS_DIR/VoiceAgyBar"

cat > "$APP_DIR/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>VoiceAgyBar</string>
    <key>CFBundleDisplayName</key>
    <string>Voice AGY</string>
    <key>CFBundleIdentifier</key>
    <string>com.voice-agy.menubar</string>
    <key>CFBundleVersion</key>
    <string>0.2.0</string>
    <key>CFBundleShortVersionString</key>
    <string>0.2.0</string>
    <key>CFBundleExecutable</key>
    <string>VoiceAgyBar</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>LSUIElement</key>
    <true/>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
PLIST

echo "Built $APP_DIR"
