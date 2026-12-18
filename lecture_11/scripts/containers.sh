#!/usr/bin/env bash
set -euo pipefail
terminal=()
if [[ -t 0 ]]; then terminal=(-it); fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SIM_IMAGE="${L11_SIM_IMAGE:-nvcr.io/nvidia/isaac-sim:6.0.0-dev2}"
ROS_IMAGE="${L11_ROS_IMAGE:-lecture11-ros:jazzy}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-111}"
cd "$ROOT"
check_paths() {
  local name source_path
  for name in lecture11-sim lecture11-ros; do
    if docker container inspect "$name" >/dev/null 2>&1; then
      source_path=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_11"}}{{.Source}}{{end}}{{end}}' "$name")
      if [[ -z "$source_path" || "$(realpath -m "$source_path")" != "$(pwd -P)" ]]; then
        echo "$name: 현재 강의 폴더와 연결 경로가 다릅니다. 기존 작업을 유지하고 연결된 폴더를 확인하세요." >&2
        return 1
      fi
    fi
  done
}
case "${1:-status}" in
  check-paths|start|sim|editor|ros|stop) check_paths ;;
esac
case "${1:-status}" in
  check-paths) ;;
  build)
    docker build --build-arg "BASE_IMAGE=${L11_ROS_BASE:-ros:jazzy-ros-base}" -t "$ROS_IMAGE" -f config/Dockerfile.ros . ;;
  start)
    : "${DISPLAY:?Set DISPLAY to the active graphical desktop}"
    mkdir -p runtime/{cache,x11} logs assets data captures/{part2,part3} videos
    chmod 2775 runtime runtime/cache logs assets data captures captures/part2 captures/part3 videos
    source student/prepare_display.sh
    prepare_course_display "$ROOT"
    for kind in sim ros; do
      name="lecture11-$kind"
      if docker container inspect "$name" >/dev/null 2>&1; then
        docker start "$name" >/dev/null
        continue
      fi
      extra=(--gpus all)
      image="$ROS_IMAGE"
      if [[ "$kind" == sim ]]; then extra=(--gpus all); image="$SIM_IMAGE"; fi
      docker run -d --name "$name" "${extra[@]}" --network host --ipc host \
        -e NVIDIA_DRIVER_CAPABILITIES=all -e ACCEPT_EULA=Y -e DISPLAY -e XAUTHORITY=/workspace/lecture_11/runtime/x11/Xauthority \
        -e ROS_DOMAIN_ID -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
        -e FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/lecture_11/config/ros2/fastdds.xml \
        -v "$ROOT:/workspace/lecture_11" -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
        --entrypoint bash "$image" -lc 'sleep infinity'
    done ;;
  sim)
    shift
    [[ "${COURSE_HEADLESS:-0}" != 1 ]] || set -- "$@" --headless
    docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture11-sim bash -lc \
      'umask 0002; export ROS_DISTRO=jazzy; export LD_LIBRARY_PATH=/isaac-sim/exts/isaacsim.ros2.core/jazzy/lib:${LD_LIBRARY_PATH:-}; cd /workspace/lecture_11; /isaac-sim/python.sh src/workcell.py "$@"' bash "$@" ;;
  editor)
    docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture11-sim bash -lc \
      'umask 0002; export ROS_DISTRO=jazzy; export LD_LIBRARY_PATH=/isaac-sim/exts/isaacsim.ros2.core/jazzy/lib:${LD_LIBRARY_PATH:-}; cd /workspace/lecture_11; /isaac-sim/python.sh src/workcell.py --editor' ;;
  ros)
    shift
    docker exec "${terminal[@]}" -e LIBGL_ALWAYS_SOFTWARE="${COURSE_HEADLESS:-0}" -u "$(id -u):$(id -g)" -e HOME=/tmp/lecture11-home lecture11-ros bash -lc \
      'mkdir -p "$HOME"; source /opt/ros/jazzy/setup.bash; cd /workspace/lecture_11; if [[ -f moveit/ros_ws/install/local_setup.bash ]]; then source moveit/ros_ws/install/local_setup.bash; fi; exec "$@"' bash "$@" ;;
  status) docker ps -a --filter 'name=^/lecture11-(sim|ros)$' ;;
  stop)
    for name in lecture11-sim lecture11-ros; do
      if docker container inspect "$name" >/dev/null 2>&1; then docker stop -t 20 "$name"; fi
    done ;;
  *) echo 'Usage: containers.sh check-paths|build|start|sim [args]|editor|ros COMMAND [args]|status|stop'; exit 2 ;;
esac
