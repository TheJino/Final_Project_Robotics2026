#!/usr/bin/env bash
# Run the paired comparison: tm_baseline then tm_phase12, 3 distributions x seeds (default 1-50), 10x10 arena.
# Resumable: re-running skips rows already in results/tm_<variant>.csv.
# Usage: code/scripts/run_comparison.sh [SEEDS] [WORKERS]     e.g.  code/scripts/run_comparison.sh 1-2 6
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; CODE="$(dirname "$HERE")"; PKG="$(dirname "$CODE")"
SEEDS="${1:-1-50}"; WORKERS="${2:-6}"
cd "$PKG"
for n in baseline phase12; do
  R="$CODE/teammate_$n"
  python3 "$CODE/harness/run_experiments.py" --variant "tm_$n" --repo "$R" \
    --controller-library "$R/build/source/CPFA/libCPFA_controller" \
    --loop-library "$R/build/source/CPFA/libCPFA_loop_functions" \
    --templates-dir "$CODE/harness/templates-teammate" \
    --results-dir "$PKG/results" --csv "$PKG/results/tm_$n.csv" \
    --log-dir "$PKG/logs" --work-dir "$PKG/work" \
    --seeds "$SEEDS" --workers "$WORKERS"
done
