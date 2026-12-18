#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
run="${1:?run name}"
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
for kind in bag camera monitor;do
  file="runtime/pids/${run}_${kind}.pid"
  [[ -f "$file" ]] || continue
  pid="$(cat "$file")"
  if kill -0 "$pid" 2>/dev/null;then
    cmd=$(tr '\0' ' ' < "/proc/$pid/cmdline")
    case "$kind:$cmd" in
      bag:*'ros2 bag record'*|camera:*'src/camera_viewer.py'*|monitor:*'src/joint_state_monitor.py'*) kill -INT "$pid" ;;
      *) echo "PID $pid no longer belongs to this observer; skipped" ;;
    esac
  fi
done
for _ in $(seq 1 100);do
  active=0
  for kind in bag camera monitor;do
    file="runtime/pids/${run}_${kind}.pid"
    [[ -f "$file" ]] || continue
    pid="$(cat "$file")"
    if kill -0 "$pid" 2>/dev/null && [[ "$(ps -p "$pid" -o stat=)" != Z* ]];then active=1;fi
  done
  [[ "$active" == 1 ]] || break
  sleep .1
done
[[ "$active" == 0 ]] || { echo 'An observer has not exited; inspect before continuing';exit 1; }
ros2 bag info "data/$run/rosbag" | tee "data/$run/rosbag_info.txt"
python3 scripts/plot_joint_data.py "data/$run/joint_states.csv" --output "data/$run/plots"
