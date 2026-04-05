#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <build|calibrate> [extra args...]"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WIN_SCRIPT="$(wslpath -w "${SCRIPT_DIR}/run_windows.ps1")"

powershell.exe -ExecutionPolicy Bypass -File "${WIN_SCRIPT}" "$@"

