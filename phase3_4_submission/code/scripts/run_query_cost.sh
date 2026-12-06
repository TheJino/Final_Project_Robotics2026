#!/usr/bin/env bash
# Rebuild and run the query-cost microbenchmark 5 times (pinned to one core if taskset exists), then aggregate.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; CODE="$(dirname "$HERE")"; PKG="$(dirname "$CODE")"
make -C "$CODE/query_cost"
PIN=""; command -v taskset >/dev/null && PIN="taskset -c ${PIN_CPU:-3}"
OUT="$PKG/results/query_cost_raw.csv"; : > "$OUT"
for r in 1 2 3 4 5; do
  $PIN "$CODE/query_cost/query_cost" "$r" 21 > "/tmp/qc_run_$r.csv"
  if [ "$r" = 1 ]; then cat "/tmp/qc_run_$r.csv" > "$OUT"; else tail -n +2 "/tmp/qc_run_$r.csv" >> "$OUT"; fi
done
python3 "$CODE/analysis/query_cost_aggregate.py"
