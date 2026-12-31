#!/usr/bin/env bash
# Reusable check for the Android and Linux quiet-hours logic.
# Run from WSL/Linux: bash apps/check_quiet_hours.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
bash "$ROOT/apps/linux/test_quiet_hours.sh"
bash "$ROOT/apps/android/test_quiet_hours.sh"
