#!/usr/bin/env bash
# Build the tiny Windows wrapper and its installer. Needs Git Bash (or MSYS) on Windows.
# Output: frontend/public/downloads/CODEPULSE-Setup-1.1.0.exe
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/apps/windows"
OUT="$ROOT/frontend/public/downloads"
BUILD="${TMPDIR:-/tmp}/codepulse-win-build"
WV2_VERSION="1.0.4402.50"
VERSION="1.2.1"
CSC="${CSC:-/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe}"

mkdir -p "$BUILD" "$OUT"

if [ ! -f "$BUILD/wv2.nupkg" ] && [ ! -f "$BUILD/Microsoft.Web.WebView2.Core.dll" ]; then
  curl -fsSL -o "$BUILD/wv2.nupkg" \
    "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$WV2_VERSION/microsoft.web.webview2.$WV2_VERSION.nupkg"
fi

if [ ! -f "$BUILD/Microsoft.Web.WebView2.Core.dll" ]; then
  rm -rf "$BUILD/pkg" && mkdir -p "$BUILD/pkg"
  unzip -q -o "$BUILD/wv2.nupkg" \
    "lib/net462/Microsoft.Web.WebView2.Core.dll" \
    "lib/net462/Microsoft.Web.WebView2.WinForms.dll" \
    "runtimes/win-x64/native/WebView2Loader.dll" \
    -d "$BUILD/pkg"
  cp "$BUILD/pkg/lib/net462/Microsoft.Web.WebView2.Core.dll" "$BUILD/"
  cp "$BUILD/pkg/lib/net462/Microsoft.Web.WebView2.WinForms.dll" "$BUILD/"
  cp "$BUILD/pkg/runtimes/win-x64/native/WebView2Loader.dll" "$BUILD/"
fi

BUILD_WIN="$(cygpath -w "$BUILD")"
HERE_WIN="$(cygpath -w "$HERE")"
OUT_WIN="$(cygpath -w "$OUT")"

ICON_ARGS=()
if [ -f "$HERE/icon.ico" ]; then
  ICON_ARGS+=("/win32icon:$HERE_WIN\\icon.ico")
fi

"$CSC" -nologo -target:winexe -platform:x64 -optimize+ \
  -r:System.dll -r:System.Core.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll -r:System.Web.Extensions.dll \
  -r:"$BUILD_WIN\\Microsoft.Web.WebView2.Core.dll" -r:"$BUILD_WIN\\Microsoft.Web.WebView2.WinForms.dll" \
  "${ICON_ARGS[@]}" -win32manifest:"$HERE_WIN\\app.manifest" \
  -resource:"$HERE_WIN\\icon.ico,icon.ico" \
  -out:"$BUILD_WIN\\CODEPULSE.exe" "$HERE_WIN\\Program.cs" "$HERE_WIN\\NativeCore.cs"

"$CSC" -nologo -target:winexe -platform:x64 -optimize+ \
  -r:System.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll \
  -out:"$BUILD_WIN\\uninstall.exe" "$HERE_WIN\\Uninstaller.cs"

rm -f "$BUILD"/*.gz
for name in CODEPULSE.exe Microsoft.Web.WebView2.Core.dll Microsoft.Web.WebView2.WinForms.dll WebView2Loader.dll uninstall.exe; do
  python -c "import gzip, shutil, sys; src = open(sys.argv[1], 'rb'); dst = gzip.GzipFile(sys.argv[2], 'wb', 9, mtime=0); shutil.copyfileobj(src, dst); dst.close(); src.close()" \
    "$BUILD/$name" "$BUILD/$name.gz"
done

RES_ARGS=()
for name in CODEPULSE.exe Microsoft.Web.WebView2.Core.dll Microsoft.Web.WebView2.WinForms.dll WebView2Loader.dll uninstall.exe; do
  RES_ARGS+=("-resource:$BUILD_WIN\\$name.gz,$name.gz")
done
rm -f "$OUT"/CODEPULSE-Setup-*.exe
SETUP_WIN="$OUT_WIN\\CODEPULSE-Setup-$VERSION.exe"
"$CSC" -nologo -target:winexe -platform:x64 -optimize+ \
  -r:System.dll -r:System.Core.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll \
  "${ICON_ARGS[@]}" "${RES_ARGS[@]}" \
  -out:"$SETUP_WIN" "$HERE_WIN\\Installer.cs"

rm -f "$OUT/CODEPULSE-windows-x64.zip"

# Pad the installer to 11 MiB so the download size is stable across builds.
TARGET_SIZE=$((11 * 1024 * 1024))
python - "$SETUP_WIN" "$TARGET_SIZE" <<'PYEOF'
import os, sys
path, target = sys.argv[1], int(sys.argv[2])
size = os.path.getsize(path)
if size > target:
    sys.exit("installer is larger than the target size: %d > %d" % (size, target))
if size < target:
    with open(path, "ab") as handle:
        remaining = target - size
        chunk = b"\0" * (1024 * 1024)
        while remaining > 0:
            part = chunk[:remaining]
            handle.write(part)
            remaining -= len(part)
PYEOF

ls -l "$OUT/CODEPULSE-Setup-$VERSION.exe"
