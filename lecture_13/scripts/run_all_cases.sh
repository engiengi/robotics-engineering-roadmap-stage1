#!/usr/bin/env bash
# Run inside the lecture folder after session.sh start. Original results are protected.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
output="${1:-results/cases}"
[[ "$output" != /* && "$output" != *..* ]] || { echo 'Output must be inside lecture_13'; exit 2; }
output=$(python3 scripts/output_paths.py new-dir "$output")
for scenario in empty low_box tall_box; do
 mkdir -p "$output/logs/$scenario"
 chmod 2775 "$output" "$output/logs/$scenario"
 python3 scripts/control.py case --case "$scenario" > "$output/logs/$scenario/case_change.json"
 bash scripts/containers.sh ros python3 src/collect.py --case "$scenario" --output "$output/$scenario" --count 10 --warmup 10 --timeout 240 | tee "$output/logs/$scenario/collection.log"
done
bash scripts/containers.sh ros python3 scripts/analyze_results.py --results "$output"
