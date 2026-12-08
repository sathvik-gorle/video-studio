#!/usr/bin/env bash
# Builds desktop/build/Video Studio.app with swiftc (Xcode Command Line Tools are enough; no Xcode project).
# Usage: desktop/build.sh            -> universal (arm64 + x86_64) if the SDK allows, else arm64
#        ARCHS=arm64 desktop/build.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD="$HERE/build"
APP="$BUILD/Video Studio.app"
MIN=13.0
ARCHS="${ARCHS:-arm64 x86_64}"

command -v swiftc >/dev/null || { echo "build: swiftc not found (install the Xcode Command Line Tools: xcode-select --install)" >&2; exit 1; }
SDK="$(xcrun --show-sdk-path 2>/dev/null || true)"

rm -rf "$APP" "$BUILD/obj"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "$BUILD/obj"

# ---- binary (one slice per arch, then lipo)
slices=()
for a in $ARCHS; do
  out="$BUILD/obj/VideoStudio-$a"
  if swiftc -O -swift-version 5 -target "$a-apple-macos$MIN" ${SDK:+-sdk "$SDK"} \
       -framework AppKit -framework WebKit -framework UserNotifications \
       -o "$out" "$HERE"/Sources/*.swift 2> "$BUILD/obj/swiftc-$a.log"; then
    slices+=("$out")
  else
    if [ "$a" = arm64 ]; then
      cat "$BUILD/obj/swiftc-$a.log" >&2; echo "build: swiftc failed for $a" >&2; exit 1
    fi
    echo "build: skipping $a (see $BUILD/obj/swiftc-$a.log)" >&2
  fi
done
grep -h "warning:" "$BUILD"/obj/swiftc-*.log 2>/dev/null | sort -u | head -20 >&2 || true
if [ ${#slices[@]} -gt 1 ]; then
  lipo -create "${slices[@]}" -output "$APP/Contents/MacOS/VideoStudio"
else
  cp "${slices[0]}" "$APP/Contents/MacOS/VideoStudio"
fi

# ---- Info.plist + icon
cp "$HERE/Info.plist" "$APP/Contents/Info.plist"
printf 'APPL????' > "$APP/Contents/PkgInfo"
rm -rf "$BUILD/obj/AppIcon.iconset"
swiftc -O -swift-version 5 ${SDK:+-sdk "$SDK"} -o "$BUILD/obj/make_icon" "$HERE/Tools/make_icon.swift" 2>/dev/null
"$BUILD/obj/make_icon" "$BUILD/obj/AppIcon.iconset"
iconutil -c icns "$BUILD/obj/AppIcon.iconset" -o "$APP/Contents/Resources/AppIcon.icns"

# ---- ad-hoc signature (local use; no Developer ID, so Gatekeeper shows the normal first-run prompt at most)
codesign -s - --force --deep --timestamp=none "$APP"
codesign --verify --deep --strict "$APP"
echo "built: $APP ($(lipo -archs "$APP/Contents/MacOS/VideoStudio"))"
