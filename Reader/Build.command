#!/bin/zsh
set -eu
cd "${0:A:h}"
umask 077
tmp=$(mktemp -d "${TMPDIR:-/tmp}/voiceshelf.XXXXXXXX")
trap '[[ ! -d "$tmp" ]] || /usr/bin/find "$tmp" -depth -delete' EXIT
app="$tmp/VoiceShelf.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$tmp/Voice.iconset"
swiftc -parse-as-library -O VoiceShelf.swift -o "$app/Contents/MacOS/VoiceShelf"
swift ../Desktop/icon.swift "$tmp/Voice.iconset" reader
iconutil -c icns "$tmp/Voice.iconset" -o "$app/Contents/Resources/AppIcon.icns"
cp Mac-Info.plist "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [[ -e VoiceShelf.app ]]; then
  echo '请先移走已有的 VoiceShelf.app 再构建，以免覆盖。'
  exit 1
fi
ditto "$app" VoiceShelf.app
echo "已生成 $PWD/VoiceShelf.app"
