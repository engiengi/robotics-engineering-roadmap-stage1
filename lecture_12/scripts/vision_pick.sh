#!/usr/bin/env bash
# Use the same live lecture 11 RGB-D scene for observation and motion.
set -euo pipefail
cd "$(dirname "$0")/../../lecture_11"
output="${1:-data/vision_pick/practice01}"
[[ "$output" != /* && "$output" != *..* ]] || { echo 'Use a new course-relative output directory'; exit 2; }
output=$(python3 scripts/output_paths.py new-dir "$output")
bash scripts/containers.sh ros python3 src/capture_pick_target.py --output "$output/target.json" --ros-args -p use_sim_time:=true
bash scripts/containers.sh ros python3 src/pick_lift_demo.py --target-json "$output/target.json" --output "$output/pick" --record-bag --ros-args -p use_sim_time:=true
