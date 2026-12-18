#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/humble/setup.bash
set -u
cd /workspace/lecture_13
echo 'LECTURE 13 | LIVE ROS 2 HUMBLE DIAGNOSTICS | domain 113'
date -u
echo '$ ros2 topic list -t'
ros2 topic list -t
echo '$ ros2 topic echo /scan --once --no-arr'
timeout 15 ros2 topic echo /scan --once --no-arr
echo '$ ros2 topic echo /point_cloud --once --no-arr'
timeout 15 ros2 topic echo /point_cloud --once --no-arr
echo 'RECORDED ros2 topic hz output (message rate includes repeated cached scans):'
tail -3 logs/topic_hz_scan.txt
tail -3 logs/topic_hz_cloud.txt
echo 'Fresh scan payloads: 10 Hz simulation time; see results/audit.json'
echo '$ ros2 param get /lecture13_rviz_lidar use_sim_time'
ros2 param get /lecture13_rviz_lidar use_sim_time
read -r -p 'Press Enter to close.'
