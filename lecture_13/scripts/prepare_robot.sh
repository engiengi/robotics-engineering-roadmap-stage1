#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/containers.sh ros bash -c '
 cp -r /opt/ros/humble/share/turtlebot3_description/. scene/robot_source/
 xacro scene/robot_source/urdf/turtlebot3_burger.urdf namespace:= > scene/tb3_burger_processed.urdf
 dpkg-query -W ros-humble-turtlebot3-description > scene/robot_source_version.txt
'
bash scripts/containers.sh sim scripts/import_robot.py > logs/import_robot.log 2>&1
