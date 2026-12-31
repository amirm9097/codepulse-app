#!/usr/bin/env bash
# Reusable standalone check for the Linux local quiet-hours logic.
# Does not need GTK, WebKit, or the desktop app. Run from WSL/Linux:
#   bash apps/linux/test_quiet_hours.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/apps/linux"
BUILD="${TMPDIR:-/tmp}/codepulse-linux-quiet-hours-test"
mkdir -p "$BUILD"
gcc -Wall -Wextra -Werror -o "$BUILD/quiet_hours_test" \
  "$HERE/quiet_hours_test.c" "$HERE/quiet_hours.c"
"$BUILD/quiet_hours_test"
