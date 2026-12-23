#!/usr/bin/env bash
# Build the tiny Windows wrapper. Needs Git Bash (or MSYS) on Windows.
# Output: frontend/public/downloads/CODEPULSE-windows-x64.zip
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/apps/windows"
OUT="$ROOT/frontend/public/downloads"
BUILD="${TMPDIR:-/tmp}/codepulse-win-build"
WV2_VERSION="1.0.4402.50"
CSC="${CSC:-/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe}"

mkdir -p "$BUILD" "$OUT"

if [ ! -f "$BUILD/wv2.nupkg" ]; then
  curl -fsSL -o "$BUILD/wv2.nupkg" \
    "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$WV2_VERSION/microsoft.web.webview2.$WV2_VERSION.nupkg"
fi

rm -rf "$BUILD/pkg" && mkdir -p "$BUILD/pkg"
unzip -q -o "$BUILD/wv2.nupkg" \
  "lib/net462/Microsoft.Web.WebView2.Core.dll" \
  "lib/net462/Microsoft.Web.WebView2.WinForms.dll" \
  "runtimes/win-x64/native/WebView2Loader.dll" \
  -d "$BUILD/pkg"

cp "$BUILD/pkg/lib/net462/Microsoft.Web.WebView2.Core.dll" "$BUILD/"
cp "$BUILD/pkg/lib/net462/Microsoft.Web.WebView2.WinForms.dll" "$BUILD/"
cp "$BUILD/pkg/runtimes/win-x64/native/WebView2Loader.dll" "$BUILD/"

BUILD_WIN="$(cygpath -w "$BUILD")"
HERE_WIN="$(cygpath -w "$HERE")"

ICON_ARGS=()
if [ -f "$HERE/icon.ico" ]; then
  ICON_ARGS+=("/win32icon:$HERE_WIN\\icon.ico")
fi

"$CSC" -nologo -target:winexe -platform:x64 -optimize+ \
  -r:System.dll -r:System.Core.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll \
  -r:"$BUILD_WIN\\Microsoft.Web.WebView2.Core.dll" -r:"$BUILD_WIN\\Microsoft.Web.WebView2.WinForms.dll" \
  "${ICON_ARGS[@]}" -out:"$BUILD_WIN\\CODEPULSE.exe" "$HERE_WIN\\Program.cs"

OUT_WIN="$(cygpath -w "$OUT")"
rm -f "$OUT/CODEPULSE-windows-x64.zip"
cd "$BUILD"
python -c "import zipfile, sys; z = zipfile.ZipFile(sys.argv[1], 'w', zipfile.ZIP_DEFLATED, compresslevel=9); [z.write(name) for name in sys.argv[2:]]; z.close()" \
  "$OUT_WIN\\CODEPULSE-windows-x64.zip" \
  CODEPULSE.exe \
  Microsoft.Web.WebView2.Core.dll \
  Microsoft.Web.WebView2.WinForms.dll \
  WebView2Loader.dll
ls -l "$OUT/CODEPULSE-windows-x64.zip"
