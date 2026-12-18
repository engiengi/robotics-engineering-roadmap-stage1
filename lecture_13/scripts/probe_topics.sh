#!/usr/bin/env bash
# Executed inside Humble container after source /opt/ros/humble/setup.bash.
set -euo pipefail
mkdir -p logs
ros2 topic list -t > logs/topic_list.txt
ros2 topic info /scan -v > logs/topic_info_scan.txt
ros2 topic info /point_cloud -v > logs/topic_info_cloud.txt
timeout 15 ros2 topic echo /scan --once --no-arr > logs/topic_echo_scan.txt
timeout 15 ros2 topic echo /point_cloud --once --no-arr > logs/topic_echo_cloud.txt
timeout 15 ros2 topic echo /point_cloud --once --field fields > logs/pointcloud_fields.txt
timeout 15 ros2 topic echo /tf_static --once --qos-durability transient_local --qos-reliability reliable --qos-depth 1 > logs/tf_static.txt
timeout 20 env PYTHONUNBUFFERED=1 ros2 topic hz /scan > logs/topic_hz_scan.txt 2>&1 & p1=$!
timeout 20 env PYTHONUNBUFFERED=1 ros2 topic hz /point_cloud > logs/topic_hz_cloud.txt 2>&1 & p2=$!
wait "$p1" || [[ $? == 124 ]]
wait "$p2" || [[ $? == 124 ]]
