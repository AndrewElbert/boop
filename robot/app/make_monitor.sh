#!/bin/bash
# make_monitor.sh - builds "Boop Monitor.app" next to service.py: the window with Boop's health that is always open on this Mac. Nothing is downloaded or installed.
#
#   app/make_monitor.sh           builds only if monitor.swift or this file has changed
#   app/make_monitor.sh --force   builds in any case
#
# "robot monitor" calls it. The app reads the page's key from data/remote.key when it starts; no key stands in the app.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; home="$(dirname "$here")"
app="$home/Boop Monitor.app"
mark="$(cat "$here/monitor.swift" "$here/make_monitor.sh" | shasum -a 256 | cut -d' ' -f1)"

if [ "${1:-}" != "--force" ] && [ "$(cat "$app/Contents/Resources/built-from" 2>/dev/null)" = "$mark" ] && codesign --verify "$app" 2>/dev/null; then
    echo "Nothing to do, it is up to date: $app"
    exit 0
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
new="$work/Boop Monitor.app"
mkdir -p "$new/Contents/MacOS" "$new/Contents/Resources"
printf '%s' "$mark" > "$new/Contents/Resources/built-from"
cat > "$new/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIdentifier</key><string>com.homelab.boop-monitor</string>
    <key>CFBundleName</key><string>Boop Monitor</string>
    <key>CFBundleDisplayName</key><string>Boop Monitor</string>
    <key>CFBundleExecutable</key><string>Boop Monitor</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>LSUIElement</key><true/>
    <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
    <key>BoopFolder</key><string>$home</string>
</dict>
</plist>
PLIST
plutil -lint -s "$new/Contents/Info.plist"
swiftc -O -o "$new/Contents/MacOS/Boop Monitor" "$here/monitor.swift"
codesign --force --sign - "$new"
codesign --verify --strict "$new"

rm -rf "$app"
mv "$new" "$app"
echo "Built: $app"
