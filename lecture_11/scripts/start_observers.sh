#!/usr/bin/env bash
# Run inside lecture11-ros with ROS sourced. Foreground programs have explicit PIDs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
run="${1:-run1}"
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo 'Invalid run name';exit 2; }
out="$ROOT/data/$run"
[[ ! -e "$out" ]] || { echo 'Choose a new run name';exit 2; }
mkdir -p "$out" runtime/pids
python3 scripts/signal_exec.py python3 src/joint_state_monitor.py --output "$out/joint_states.csv" --ros-args -p use_sim_time:=true > "$out/joint_monitor.log" 2>&1 &
echo $! > "runtime/pids/${run}_monitor.pid"
python3 scripts/signal_exec.py python3 src/camera_viewer.py --video --output "$out/camera" --ros-args -p use_sim_time:=true > "$out/camera_viewer.log" 2>&1 &
echo $! > "runtime/pids/${run}_camera.pid"
python3 scripts/signal_exec.py ros2 bag record -o "$out/rosbag" --storage mcap \
  /joint_states /joint_command /clock /tf /tf_static \
  /wrist_camera/image_raw /wrist_camera/camera_info /display_planned_path \
  /panda_arm_controller/controller_state > "$out/rosbag_record.log" 2>&1 &
echo $! > "runtime/pids/${run}_bag.pid"
echo "Observers recording to data/$run"
wait
