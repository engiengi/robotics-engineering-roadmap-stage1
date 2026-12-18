#!/usr/bin/env bash
# Raw desktop video; transitions are actual simulator case changes.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
mode="${1:-3d}";output="${2:-videos/lidar_${mode}_comparison.mp4}"
title='config/lidar.rviz'; [[ "$mode" != 2d ]] || title='config/scan.rviz'
python3 scripts/control.py case --case empty >/dev/null
bash scripts/containers.sh ros wmctrl -a "$title"
sleep 2
export L13_CAPTURE_SIZE=1600x1000
bash scripts/capture_screen.sh video "$output" 21 > "logs/video_${mode}.log" 2>&1 & capture=$!
sleep 6
python3 scripts/control.py case --case low_box > "logs/video_${mode}_low.json"
sleep 7
python3 scripts/control.py case --case tall_box > "logs/video_${mode}_tall.json"
wait "$capture"
