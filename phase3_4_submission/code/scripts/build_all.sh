#!/usr/bin/env bash
# Build both CPFA variants against the system ARGoS 3.0.0-beta59 (no sudo needed).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; CODE="$(dirname "$HERE")"
for n in teammate_baseline teammate_phase12; do
  echo "== building $n"; (cd "$CODE/$n" && ./build.sh Release "${1:-$(nproc)}")
done
