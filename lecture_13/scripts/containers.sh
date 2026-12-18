#!/usr/bin/env bash
set -euo pipefail
terminal=()
if [[ -t 0 ]]; then terminal=(-it); fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
SIM_IMAGE="${L13_SIM_IMAGE:-nvcr.io/nvidia/isaac-sim:6.0.0-dev2}"
ROS_IMAGE="${L13_ROS_IMAGE:-lecture13-ros:humble}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-113}"
check_paths() {
  local name source_path readonly
  for name in lecture13-sim lecture13-ros; do
    if docker container inspect "$name" >/dev/null 2>&1; then
      source_path=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_13"}}{{.Source}}{{end}}{{end}}' "$name")
      if [[ -z "$source_path" || "$(realpath -m "$source_path")" != "$(realpath "$ROOT")" ]]; then
        echo "$name: 현재 강의 폴더와 연결 경로가 다릅니다. 기존 작업을 유지하고 연결된 폴더에서 다시 시작하세요."
        return 1
      fi
    fi
  done
}
case "${1:-status}" in
 start|sim|ros|stop) check_paths ;;
esac
case "${1:-status}" in
 check-paths) check_paths ;;
 build) docker build -t "$ROS_IMAGE" -f config/Dockerfile.ros . ;;
 start)
  : "${DISPLAY:?Use the active graphical desktop DISPLAY}"
  for directory in runtime runtime/x11 logs scene scene/robot_source results captures videos; do
   mkdir -p "$directory"
   if [[ -O "$directory" ]]; then chmod 2775 "$directory"; fi
  done
  source student/prepare_display.sh
  prepare_course_display "$ROOT"
  for kind in sim ros; do
   name="lecture13-$kind"; image="$SIM_IMAGE"; [[ "$kind" != ros ]] || image="$ROS_IMAGE"
   if docker container inspect "$name" >/dev/null 2>&1; then docker start "$name" >/dev/null; continue; fi
   docker run -d --init --name "$name" --gpus all --network host --ipc host \
    -e NVIDIA_DRIVER_CAPABILITIES=all -e ACCEPT_EULA=Y -e DISPLAY -e XAUTHORITY=/workspace/lecture_13/runtime/x11/Xauthority \
    -e ROS_DOMAIN_ID -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
    -e FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/lecture_13/config/fastdds.xml \
    -v "$ROOT:/workspace/lecture_13" -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
    --entrypoint bash "$image" -lc 'exec sleep infinity'
  done ;;
 sim)
  shift
  if [[ "${COURSE_HEADLESS:-0}" == 1 && "${1:-}" == src/workcell.py ]]; then set -- "$@" --headless; fi
  docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture13-sim bash -lc \
   'umask 0002; export ROS_DISTRO=humble; export LD_LIBRARY_PATH=/isaac-sim/exts/isaacsim.ros2.core/humble/lib:${LD_LIBRARY_PATH:-}; cd /workspace/lecture_13; exec /isaac-sim/python.sh "$@"' bash "$@" ;;
 ros)
  shift
  docker exec "${terminal[@]}" -e LIBGL_ALWAYS_SOFTWARE="${COURSE_HEADLESS:-0}" -u "1234:$(id -g)" -e HOME=/tmp/lecture13-ros-home lecture13-ros bash -lc \
   'umask 0002; mkdir -p "$HOME"; source /opt/ros/humble/setup.bash; cd /workspace/lecture_13; exec "$@"' bash "$@" ;;
 status) docker ps -a --filter 'name=^/lecture13-(sim|ros)$' ;;
 stop)
  processes=$(docker top lecture13-sim -eo pid,args 2>/dev/null || true)
  if [[ "$processes" == *src/workcell.py* ]] && [[ -s runtime/sim_status.json ]] && python3 -c 'import json; raise SystemExit(json.load(open("runtime/sim_status.json")).get("state")!="ready")'; then
   python3 scripts/control.py stop --timeout 15 || true
  fi
  for name in lecture13-sim lecture13-ros; do
   if docker container inspect "$name" >/dev/null 2>&1; then docker stop -t 20 "$name"; fi
  done ;;
 *) echo 'Usage: containers.sh build|start|sim SCRIPT [args]|ros COMMAND|status|stop'; exit 2 ;;
esac
