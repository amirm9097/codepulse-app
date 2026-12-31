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
         "$BUILD/pkg/DEBIAN" \
         "$OUT"

gcc -O2 -s -Wall -o "$BUILD/codepulse" \
  "$HERE/main.c" "$HERE/bridge.c" "$HERE/storage.c" "$HERE/sync.c" "$HERE/updater.c" "$HERE/notify.c" "$HERE/json.c" "$HERE/quiet_hours.c" \
  -I "$HERE" \
  $(pkg-config --cflags --libs gtk+-3.0 webkit2gtk-4.1 libsoup-3.0 gio-2.0) -lm

cp "$BUILD/codepulse" "$BUILD/pkg/usr/bin/codepulse"
cp "$HERE/codepulse.desktop" "$BUILD/pkg/usr/share/applications/codepulse.desktop"
cp "$HERE/codepulse.png" "$BUILD/pkg/usr/share/icons/hicolor/256x256/apps/codepulse.png"

cat > "$BUILD/pkg/DEBIAN/control" <<'EOF'
Package: codepulse
Version: 1.3.0
Section: utils
Priority: optional
Architecture: amd64
Maintainer: CODEPULSE <moserzadehamir1390@gmail.com>
Depends: libgtk-3-0 | libgtk-3-0t64, libwebkit2gtk-4.1-0, libsoup-3.0-0, libc6 (>= 2.34), libglib2.0-0 | libglib2.0-0t64
Description: CODEPULSE desktop app
 CODEPULSE for Linux with native notifications, tray actions, offline data, and secure updates.
EOF

dpkg-deb --build --root-owner-group "$BUILD/pkg" "$BUILD/codepulse.deb" >/dev/null
cp "$BUILD/codepulse.deb" "$OUT/CODEPULSE-linux-x64.deb"
rm -f "$OUT/CODEPULSE-linux-x64.tar.gz"

# Pad the package to 8 MiB. dpkg-deb and dpkg read the ar members by size and ignore trailing bytes.
TARGET_SIZE=$((8 * 1024 * 1024))
python3 - "$OUT/CODEPULSE-linux-x64.deb" "$TARGET_SIZE" <<'PYEOF'
import os, sys
path, target = sys.argv[1], int(sys.argv[2])
size = os.path.getsize(path)
if size > target:
    sys.exit("package is larger than the target size: %d > %d" % (size, target))
if size < target:
    with open(path, "ab") as handle:
        remaining = target - size
        chunk = b"\0" * (1024 * 1024)
        while remaining > 0:
            part = chunk[:remaining]
            handle.write(part)
            remaining -= len(part)
PYEOF

ls -l "$OUT/CODEPULSE-linux-x64.deb"
