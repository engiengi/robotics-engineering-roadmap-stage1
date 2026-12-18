#!/usr/bin/env bash
# Start, collect and finish one IMU exercise without mixing previous runs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
finish_recording() {
  touch runtime/recording.stop
  for _ in $(seq 1 100); do
    [[ ! -f runtime/recording.active || -s results/ros/metadata.json ]] && break
    sleep .2
  done
  if [[ -f runtime/recording.active && ! -s results/ros/metadata.json ]]; then
    echo '수집 로그를 확인하세요: logs/recorder.log'; return 1
  fi
  rm -f runtime/recording.active
}
case "${1:-status}" in
 start)
  bash scripts/containers.sh check-paths
  processes=$(docker top lecture13-imu-sim -eo pid,args 2>/dev/null || true)
  [[ "$processes" != *src/imu_lab.py* ]] || { echo '실습이 실행 중입니다. 먼저 session.sh stop을 실행하세요.'; exit 1; }
  processes=$(docker top lecture13-imu-ros -eo pid,args 2>/dev/null || true)
  [[ "$processes" != *src/collect_ros.py* ]] || { echo '수집기가 실행 중입니다. 먼저 session.sh stop을 실행하세요.'; exit 1; }
  archive="archive_runs/$(date +%Y%m%d_%H%M%S)_$$"
  for directory in results captures videos scene; do
    if [[ -d "$directory" && -n "$(find "$directory" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
      mkdir -p "$archive"; mv "$directory" "$archive/"
    fi
    mkdir -p "$directory"; chmod 2775 "$directory"
  done
  mkdir -p runtime logs
  chmod 2775 runtime logs
  rm -f runtime/request.json runtime/response.json runtime/sim_status.json runtime/recording.stop runtime/recording.active
  bash scripts/containers.sh start
  nohup bash scripts/containers.sh sim src/imu_lab.py > logs/simulator.log 2>&1 < /dev/null &
  simulator_pid=$!
  ready=0
  for _ in $(seq 1 600); do
    kill -0 "$simulator_pid" 2>/dev/null || { echo '시작 로그를 확인하세요: logs/simulator.log'; exit 1; }
    if python3 -c 'import json; from pathlib import Path; raise SystemExit(json.loads(Path("runtime/sim_status.json").read_text()).get("state")!="ready")' 2>/dev/null; then ready=1; break; fi
    sleep 1
  done
  [[ "$ready" == 1 ]] || { echo '시작 로그를 확인하세요: logs/simulator.log'; exit 1; }
  nohup bash scripts/containers.sh ros python3 src/collect_ros.py --output results/ros --stop-file runtime/recording.stop > logs/recorder.log 2>&1 < /dev/null &
  for _ in $(seq 1 60); do grep -q ROS_RECORDER_READY logs/recorder.log && break; sleep 1; done
  grep -q ROS_RECORDER_READY logs/recorder.log || { echo '수집 로그를 확인하세요: logs/recorder.log'; exit 1; }
  touch runtime/recording.active
  echo 'READY: IMU / ROS2 / recording. 세 가지 case를 순서대로 실행하세요.'
  ;;
 finish)
  bash scripts/containers.sh check-paths
  for name in stationary yaw roll; do
    [[ -s "results/$name/manifest.json" ]] || { echo "$name 실험을 먼저 실행하세요."; exit 1; }
  done
  finish_recording
  python3 scripts/control.py stop
  for script in analyze_results make_videos audit_results audit_cdr; do
    bash scripts/containers.sh ros env MPLCONFIGDIR=/tmp/lecture13-imu-mpl python3 "scripts/$script.py"
  done
  echo '완료: results/summary.json, results/figures/, videos/'
  ;;
 stop)
  bash scripts/containers.sh check-paths
  [[ ! -f runtime/recording.active ]] || finish_recording
  processes=$(docker top lecture13-imu-sim -eo pid,args 2>/dev/null || true)
  if [[ "$processes" == *src/imu_lab.py* ]] && [[ -s runtime/sim_status.json ]] && python3 -c 'import json; raise SystemExit(json.load(open("runtime/sim_status.json")).get("state")!="ready")'; then
    python3 scripts/control.py stop --timeout 30 || true
  fi
  bash scripts/containers.sh stop
  ;;
 status) bash scripts/containers.sh status ;;
 *) echo '사용법: session.sh start|finish|stop|status'; exit 2 ;;
esac
