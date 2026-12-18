#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
case "${1:-status}" in
 start)
  bash scripts/containers.sh check-paths
  processes=$(docker top lecture13-sim -eo pid,args 2>/dev/null || true)
  [[ "$processes" != *src/workcell.py* ]] || { echo 'Lecture 13 simulator is already running'; exit 1; }
  bash scripts/containers.sh start
  [[ -s scene/import_result.json ]] || bash scripts/prepare_robot.sh
  rm -f runtime/sim_status.json runtime/request.json runtime/response.json
  nohup bash scripts/containers.sh sim src/workcell.py > logs/sim.log 2>&1 < /dev/null &
  python3 scripts/wait_ready.py
  nohup bash scripts/containers.sh ros python3 src/tf_node.py > logs/tf.log 2>&1 < /dev/null &
  bash scripts/containers.sh ros python3 scripts/wait_topics.py ;;
 rviz)
  bash scripts/containers.sh check-paths
  nohup bash scripts/containers.sh ros rviz2 -d "config/${2:-lidar}.rviz" --ros-args -r "__node:=lecture13_rviz_${2:-lidar}" -p use_sim_time:=true > "logs/rviz_${2:-lidar}.log" 2>&1 < /dev/null & ;;
 stop) bash scripts/containers.sh stop ;;
 status) bash scripts/containers.sh status; [[ ! -f runtime/sim_status.json ]] || cat runtime/sim_status.json ;;
 *) echo 'session.sh start|rviz [lidar|scan]|status|stop'; exit 2 ;;
esac
