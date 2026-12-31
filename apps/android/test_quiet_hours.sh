#!/usr/bin/env bash
# Reusable JVM check for the Android local quiet-hours logic.
# Does not need an Android device or emulator. Run from WSL/Linux:
#   bash apps/android/test_quiet_hours.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/apps/android"
BUILD="${TMPDIR:-/tmp}/codepulse-android-quiet-hours-test"

export PATH="/usr/lib/jvm/java-17-openjdk-amd64/bin:$PATH"
rm -rf "$BUILD"
mkdir -p "$BUILD"
javac -d "$BUILD" \
  "$HERE/src/app/codepulse/mobile/QuietHours.java" \
  "$HERE/test/QuietHoursCheck.java"
java -cp "$BUILD" app.codepulse.mobile.QuietHoursCheck
