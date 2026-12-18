#!/usr/bin/env bash
# Actual X11 pixels only. Start both RViz windows first; never overwrites evidence.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
export L13_CAPTURE_SIZE="${L13_CAPTURE_SIZE:-1600x1000}"
for scenario in empty low_box tall_box; do
 python3 scripts/control.py case --case "$scenario" > "results/$scenario/logs/capture_case.json"
 python3 scripts/control.py view --json '{"view":"overview"}' >/dev/null
 sleep 2
 bash scripts/containers.sh ros wmctrl -a 'Isaac Sim Python'
 sleep 1
 bash scripts/capture_screen.sh png "results/$scenario/screenshots/isaac_stage.png"
 bash scripts/containers.sh ros wmctrl -a 'config/scan.rviz'
 sleep 1
 bash scripts/capture_screen.sh png "results/$scenario/screenshots/rviz_2d.png"
 bash scripts/containers.sh ros wmctrl -a 'config/lidar.rviz'
 sleep 1
 bash scripts/capture_screen.sh png "results/$scenario/screenshots/rviz_3d.png"
done
