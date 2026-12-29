#!/bin/bash
# make_app.sh - builds "Beep Robot.app" next to service.py. Nothing is downloaded or installed.
#
#   app/make_app.sh           builds only if launcher.swift or this file has changed
#   app/make_app.sh --force   builds in any case
#
# Careful: macOS sees every new build as a new app and asks about Bluetooth again.
#
# Start the robot's brain:   open -g "$HOME/homelab/robot/Beep Robot.app"
# Start another script with the app's permission, for example the check of the real robot or one show (shows.py ... --args hello):
#   open -n -g -W --env ROBOT_SCRIPT="$HOME/homelab/robot/stage.py" --stdout /tmp/robot.txt --stderr /tmp/robot.txt "$HOME/homelab/robot/Beep Robot.app" --args check
# Always use "open" (or launchd). Python started straight from a terminal or from Claude asks in that program's name, and macOS
# ends it at once if that program has no text about Bluetooth.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
app="$(dirname "$here")/Beep Robot.app"
mark="$(cat "$here/launcher.swift" "$here/make_app.sh" | shasum -a 256 | cut -d' ' -f1)"

if [ "${1:-}" != "--force" ] && [ "$(cat "$app/Contents/Resources/built-from" 2>/dev/null)" = "$mark" ] && codesign --verify "$app" 2>/dev/null; then
    echo "Nothing to do, it is up to date: $app"
    exit 0
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
new="$work/Beep Robot.app"
mkdir -p "$new/Contents/MacOS" "$new/Contents/Resources"
printf '%s' "$mark" > "$new/Contents/Resources/built-from"
cat > "$new/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIdentifier</key><string>com.homelab.robot</string>
    <key>CFBundleName</key><string>Beep Robot</string>
    <key>CFBundleDisplayName</key><string>Beep Robot</string>
    <key>CFBundleExecutable</key><string>Beep Robot</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>LSUIElement</key><true/>
    <key>NSBluetoothAlwaysUsageDescription</key><string>So your robot can dance in its shows.</string>
    <key>NSAppleEventsUsageDescription</key><string>So you can ask your robot for music: it presses the buttons of your Spotify app.</string>
</dict>
</plist>
PLIST
plutil -lint -s "$new/Contents/Info.plist"
swiftc -O -o "$new/Contents/MacOS/Beep Robot" "$here/launcher.swift"
codesign --force --sign - "$new"
codesign --verify --strict "$new"

rm -rf "$app"
mv "$new" "$app"
echo "Built: $app"
