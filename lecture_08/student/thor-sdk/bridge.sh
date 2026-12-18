#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
load_operator() {
 [[ -f ./operator.env ]] || { echo 'Create operator.env using operator.env.example first.' >&2; return 2; }
 source ./operator.env
 : "${NIC:?}" "${RT_CPU:?}" "${IO_CPU:?}" "${APP_CPUS:?}" "${AXES_MASK:?}" "${ROS_DOMAIN_ID:?}"
 [[ "$NIC" != replace* ]] || { echo 'Set NIC in operator.env first'; return 2; }
 [[ "$ROS_DOMAIN_ID" == 77 && "$AXES_MASK" == 5 ]] || { echo 'This lesson requires ROS_DOMAIN_ID=77 and AXES_MASK=5 (wire axes 0 and 2).'; return 2; }
 [[ "$RT_CPU" =~ ^[0-9]+$ && "$IO_CPU" =~ ^[0-9]+$ && "$APP_CPUS" =~ ^[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*$ ]] || { echo 'Set RT_CPU, IO_CPU and APP_CPUS using the prepared host configuration.'; return 2; }
}
container=lesson-phorce
case ${1:-help} in
 direct|stored)
  load_operator
  mode=command; mailbox=false; poll=0.0
  if [[ $1 == stored ]]; then mode=op_idle; mailbox=true; poll=2.0; fi
  docker run --rm --name "$container" --network host --pid host \
    --cap-drop ALL --cap-add NET_RAW --cap-add NET_ADMIN --cap-add SYS_NICE \
    --ulimit memlock=-1:-1 --ulimit rtprio=99:99 --read-only --tmpfs /tmp \
    -e ROS_DOMAIN_ID="$ROS_DOMAIN_ID" -e ROS_LOCALHOST_ONLY=1 \
    --mount "type=bind,src=$PWD,dst=/lesson,readonly" \
    --mount type=bind,src=/run/agr-ethercat-nic.lock,dst=/run/agr-ethercat-nic.lock \
    --mount "type=bind,src=/run/agr-ethercat-$NIC.lock,dst=/run/agr-ethercat-$NIC.lock" \
    lesson-phorce:367f940 taskset -c "$APP_CPUS" \
    ros2 run agx_phorce_bridge phorce_monitor --ros-args \
    -p nic:="$NIC" -p mode:="$mode" -p axes:="$AXES_MASK" -p moving_axes:="$AXES_MASK" \
    -p source:=topic -p auto_control_mode:=true -p rt_cpu:="$RT_CPU" -p io_cpu:="$IO_CPU" \
    -p mbx_enabled:="$mailbox" -p motion_poll_hz:="$poll" \
    -p adapt:=ramp -p adapt_window_ms:=10.0 -p source_period_ms:=10.0 -p max_hold_s:=1.0 ;;
 exec) load_operator; shift; docker exec "$container" /usr/local/bin/phorce-rev13-env taskset -c "$APP_CPUS" "$@" ;;
 collect)
  label=${2:-run}
  [[ "$label" =~ ^[A-Za-z0-9_-]+$ ]] || { echo 'Use a simple result label (e.g. direct or stored).'; exit 2; }
  mkdir -p results
  dest=$(mktemp -d "results/${label}_XXXXXX")
  docker cp "$container":/tmp/lesson-result/. "$dest/"
  echo "Results: $dest" ;;
 stop) docker stop --signal SIGINT --timeout 10 "$container" ;;
 *) echo 'Usage: bash bridge.sh direct|stored|exec COMMAND...|collect [direct|stored]|stop' ;;
esac
