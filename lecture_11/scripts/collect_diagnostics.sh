#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
out="${1:-data/diagnostics}"
mkdir -p "$out"
ros2 node list > "$out/nodes.txt"
ros2 node list --all > "$out/nodes_all.txt"
ros2 topic list -t > "$out/topics.txt"
for topic in joint_states joint_command clock wrist_camera/image_raw wrist_camera/camera_info; do
  ros2 topic info "/$topic" --verbose > "$out/${topic//\//_}_info.txt"
done
ros2 topic echo /joint_states --once > "$out/joint_states.yaml"
ros2 topic echo /clock --once > "$out/clock.yaml"
ros2 topic echo /wrist_camera/camera_info --once > "$out/camera_info.yaml"
timeout 8 ros2 topic hz /joint_states > "$out/joint_hz.txt" 2>&1 || [[ $? == 124 ]]
timeout 8 ros2 topic hz /wrist_camera/image_raw > "$out/camera_hz.txt" 2>&1 || [[ $? == 124 ]]
ros2 param get /lecture11_joint_monitor use_sim_time > "$out/monitor_sim_time.txt"
ros2 control list_controllers > "$out/controllers.txt"
ros2 action list -t > "$out/actions.txt"
(cd "$out"; ros2 run tf2_tools view_frames)
