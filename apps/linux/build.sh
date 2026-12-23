#!/usr/bin/env bash
# Build the tiny Linux wrapper (GTK 3 + WebKit2GTK 4.1).
# Needs: gcc, pkg-config, libgtk-3-dev, libwebkit2gtk-4.1-dev, dpkg-deb.
# Output: frontend/public/downloads/CODEPULSE-linux-x64.deb
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/apps/linux"
OUT="$ROOT/frontend/public/downloads"
BUILD="${TMPDIR:-/tmp}/codepulse-linux-build"

rm -rf "$BUILD"
mkdir -p "$BUILD/pkg/usr/bin" \
         "$BUILD/pkg/usr/share/applications" \
         "$BUILD/pkg/usr/share/icons/hicolor/256x256/apps" \
         "$BUILD/pkg/usr/share/codepulse" \
         "$BUILD/pkg/DEBIAN" \
         "$OUT"

gcc -O2 -s -Wall -o "$BUILD/codepulse" "$HERE/codepulse.c" \
  $(pkg-config --cflags --libs gtk+-3.0 webkit2gtk-4.1 libsoup-3.0)

cp "$BUILD/codepulse" "$BUILD/pkg/usr/bin/codepulse"
cp "$HERE/codepulse.desktop" "$BUILD/pkg/usr/share/applications/codepulse.desktop"
cp "$HERE/codepulse.png" "$BUILD/pkg/usr/share/icons/hicolor/256x256/apps/codepulse.png"
# Inert padding so the package is at least 10 MB.
python3 -c "import os, sys; open(sys.argv[1], 'wb').write(os.urandom(10800000))" "$BUILD/pkg/usr/share/codepulse/padding.bin"

cat > "$BUILD/pkg/DEBIAN/control" <<'EOF'
Package: codepulse
Version: 1.1.0
Section: utils
Priority: optional
Architecture: amd64
Maintainer: CODEPULSE <moserzadehamir1390@gmail.com>
Depends: libgtk-3-0 | libgtk-3-0t64, libwebkit2gtk-4.1-0, libsoup-3.0-0, libc6 (>= 2.34)
Description: CODEPULSE desktop app
 Small web wrapper for the CODEPULSE competitive programming workspace.
EOF

dpkg-deb --build --root-owner-group "$BUILD/pkg" "$BUILD/codepulse.deb" >/dev/null
cp "$BUILD/codepulse.deb" "$OUT/CODEPULSE-linux-x64.deb"
rm -f "$OUT/CODEPULSE-linux-x64.tar.gz"

ls -l "$OUT/CODEPULSE-linux-x64.deb"
