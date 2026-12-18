#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
tag=IsaacSim-6.0.0-dev2
if [[ ! -d moveit/upstream/.git ]]; then
  git clone --depth 1 --branch "$tag" https://github.com/isaac-sim/IsaacSim-ros_workspaces.git moveit/upstream
fi
expected=f68349d84ccf8195b5a27d9816b42a68e9d2c4cf
[[ "$(git -C moveit/upstream rev-parse HEAD)" == "$expected" ]] || { echo 'Unexpected upstream revision; review before building'; exit 1; }
git -C moveit/upstream submodule update --init --depth 1 jazzy_ws/src/moveit/moveit_resources jazzy_ws/src/moveit/topic_based_ros2_control
mkdir -p moveit/ros_ws/src
for package in isaac_moveit moveit_resources topic_based_ros2_control; do
  [[ -e moveit/ros_ws/src/$package ]] || ln -s "../../upstream/jazzy_ws/src/moveit/$package" "moveit/ros_ws/src/$package"
done
bash scripts/containers.sh ros bash -c 'cd moveit/ros_ws; colcon build --symlink-install --parallel-workers 4 --cmake-args -DBUILD_TESTING=OFF'
bash scripts/containers.sh ros python3 scripts/prepare_rviz.py
