#!/usr/bin/env bash
set -euo pipefail
terminal=()
if [[ -t 0 ]]; then terminal=(-it); fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SIM_IMAGE="${L12_SIM_IMAGE:-nvcr.io/nvidia/isaac-sim:6.0.0-dev2}"
ROS_IMAGE="${L12_ROS_IMAGE:-lecture12-ros:jazzy}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-112}"
cd "$ROOT"
check_paths() {
  local name source_path readonly
  [[ -d "$ROOT/../lecture_11" ]] || { echo '인접한 lecture_11 폴더를 먼저 준비하세요.'; return 1; }
  for name in lecture12-sim lecture12-ros; do
    if docker container inspect "$name" >/dev/null 2>&1; then
      source_path=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_12"}}{{.Source}}{{end}}{{end}}' "$name")
      if [[ -z "$source_path" || "$(realpath -m "$source_path")" != "$(realpath "$ROOT")" ]]; then
        echo "$name: 현재 강의 폴더와 연결 경로가 다릅니다. 기존 작업을 유지하고 연결된 폴더에서 다시 시작하세요."
        return 1
      fi
      source_path=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_11"}}{{.Source}}{{end}}{{end}}' "$name")
      readonly=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_11"}}{{.RW}}{{end}}{{end}}' "$name")
      if [[ -z "$source_path" || "$(realpath -m "$source_path")" != "$(realpath "$ROOT/../lecture_11")" || "$readonly" != false ]]; then
        echo "$name: 인접 lecture_11의 읽기 전용 연결이 다릅니다. 기존 작업을 유지하고 연결된 폴더를 확인하세요."
        return 1
      fi
    fi
  done
}
case "${1:-status}" in
 start|sim|ros|ai-setup|stop) check_paths ;;
esac
case "${1:-status}" in
 check-paths) check_paths ;;
  build)
    docker build --build-arg "BASE_IMAGE=${L12_ROS_BASE:-ros:jazzy-ros-base}" -t "$ROS_IMAGE" -f config/Dockerfile.ros . ;;
  ai-setup)
    docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture12-sim bash /workspace/lecture_12/scripts/setup_ai_venv.sh ;;
  start)
    : "${DISPLAY:?Set DISPLAY to the active graphical desktop}"
    bash scripts/prepare_workspace.sh
    source student/prepare_display.sh
    prepare_course_display "$ROOT"
    for kind in sim ros; do
      name="lecture12-$kind"
      if docker container inspect "$name" >/dev/null 2>&1; then
        docker start "$name" >/dev/null
        continue
      fi
      extra=(--gpus all)
      image="$ROS_IMAGE"
      if [[ "$kind" == sim ]]; then extra=(--gpus all); image="$SIM_IMAGE"; fi
      docker run -d --name "$name" "${extra[@]}" --network host --ipc host \
        -e NVIDIA_DRIVER_CAPABILITIES=all -e ACCEPT_EULA=Y -e DISPLAY -e XAUTHORITY=/workspace/lecture_12/runtime/x11/Xauthority \
        -e ROS_DOMAIN_ID -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
        -e FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/lecture_12/config/ros2/fastdds.xml \
        -v "$ROOT:/workspace/lecture_12" -v "$(dirname "$ROOT")/lecture_11:/workspace/lecture_11:ro" -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
        --entrypoint bash "$image" -lc 'sleep infinity'
    done ;;
  sim)
    shift
    [[ "${COURSE_HEADLESS:-0}" != 1 ]] || set -- "$@" --headless
    docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture12-sim bash -lc \
      'umask 0002; export ROS_DISTRO=jazzy; export LD_LIBRARY_PATH=/isaac-sim/exts/isaacsim.ros2.core/jazzy/lib:${LD_LIBRARY_PATH:-}; cd /workspace/lecture_12; /isaac-sim/python.sh src/workcell.py "$@"' bash "$@" ;;
  ros)
    shift
    docker exec "${terminal[@]}" -e LIBGL_ALWAYS_SOFTWARE="${COURSE_HEADLESS:-0}" -u "1234:$(id -g)" -e HOME=/tmp/lecture12-ros-home lecture12-ros bash -lc \
      'umask 0002; mkdir -p "$HOME"; source /opt/ros/jazzy/setup.bash; cd /workspace/lecture_12; source /workspace/lecture_11/moveit/ros_ws/install/local_setup.bash; exec "$@"' bash "$@" ;;
  status) docker ps -a --filter 'name=^/lecture12-(sim|ros)$' ;;
  stop)
    for name in lecture12-sim lecture12-ros; do
      if docker container inspect "$name" >/dev/null 2>&1; then docker stop -t 20 "$name"; fi
    done ;;
  *) echo 'Usage: containers.sh build|start|ai-setup|sim [args]|ros COMMAND [args]|status|stop'; exit 2 ;;
esac
