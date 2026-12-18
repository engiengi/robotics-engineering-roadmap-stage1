#!/usr/bin/env bash
# One project-scoped launcher. Run on the computer that hosts both containers.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
sim_is_running() {
  local processes
  processes=$(docker top lecture12-sim -eo pid,args 2>/dev/null) || return 1
  [[ "$processes" == *src/workcell.py* ]]
}
case "${1:-status}" in
  start)
  bash scripts/containers.sh check-paths
    if sim_is_running; then
      echo 'A lecture 12 simulation is already running. Use session.sh status or stop first.'; exit 1
    fi
    bash scripts/containers.sh start
    mkdir -p runtime/inference results/images results/measurements captures/part1
    for directory in runtime/inference results results/images results/measurements captures/part1; do
      if [[ -O "$directory" ]]; then chmod 2775 "$directory";
      elif [[ ! -w "$directory" || ! -x "$directory" ]]; then echo "Project group cannot write $directory"; exit 1; fi
    done
    rm -f runtime/sim_status.json runtime/inference/ready.json runtime/inference/request.json runtime/inference/result.json runtime/inference/stop runtime/vision_control.json
    nohup bash scripts/containers.sh ros ros2 launch launch/vision_tf.launch.py > logs/session_tf.log 2>&1 < /dev/null &
    sim_args=(); [[ -f assets/workcell/franka_vision.usd ]] && sim_args+=(--reload)
    nohup bash scripts/containers.sh sim "${sim_args[@]}" > logs/session_sim.log 2>&1 < /dev/null &
    nohup bash scripts/ai.sh --serve > logs/session_ai.log 2>&1 < /dev/null &
    python3 scripts/wait_ready.py
    for i in $(seq 1 120); do [[ -s runtime/inference/ready.json ]] && break; sleep 1; done
    [[ -s runtime/inference/ready.json ]] || { echo 'AI worker did not start; see logs/session_ai.log'; exit 1; }
    nohup bash scripts/containers.sh ros rviz2 -d config/ros2/vision.rviz --ros-args -p use_sim_time:=true > logs/session_rviz.log 2>&1 < /dev/null &
    echo 'READY: RGB-D / TF / AI / RViz. Run session.sh demo OUTPUT_SECONDS OUTPUT_FOLDER MODEL.' ;;
  demo)
    shift
    duration="${1:-30}"; output="${2:-results/images/manual_demo}"; model="${3:-grounding}"
    [[ "$output" != /* && "$output" != *..* ]] || { echo 'Use a new path inside lecture_12'; exit 2; }
    bash scripts/containers.sh ros python3 src/vision_node.py --output "$output" --duration "$duration" --model "$model" --prompt 'a cup. a bottle. a red block.' --gui --ros-args -p use_sim_time:=true ;;
  stop)
    bash scripts/containers.sh check-paths
    # Request orderly simulator/worker completion, then stop only the two course containers.
    if sim_is_running; then
      python3 scripts/sim_request.py stop || true
    fi
    [[ -d runtime/inference ]] && touch runtime/inference/stop
    bash scripts/containers.sh stop ;;
  status) bash scripts/containers.sh status; [[ ! -f runtime/sim_status.json ]] || cat runtime/sim_status.json ;;
  *) echo 'Usage: session.sh start|demo [seconds] [new output folder] [yolo|grounding]|stop|status'; exit 2 ;;
esac
