#!/usr/bin/env bash
set -euo pipefail
terminal=()
if [[ -t 0 ]]; then terminal=(-it); fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COURSE="$(dirname "$ROOT")"
cd "$ROOT"
export ROS_DOMAIN_ID=114
check_paths() {
  local name source_path readonly
  for name in lecture13-imu-sim lecture13-imu-ros; do
    if docker container inspect "$name" >/dev/null 2>&1; then
      source_path=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_13"}}{{.Source}}{{end}}{{end}}' "$name")
      if [[ -z "$source_path" || "$(realpath -m "$source_path")" != "$(realpath "$COURSE")" ]]; then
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
 start)
  : "${DISPLAY:?그래픽 데스크톱의 터미널에서 실행해 주세요.}"
  mkdir -p runtime/x11 logs results scene captures videos
  chmod 2775 runtime runtime/x11 logs results scene captures videos
  source ../student/prepare_display.sh
  prepare_course_display "$ROOT"
  for kind in sim ros; do
   name="lecture13-imu-$kind"; image=nvcr.io/nvidia/isaac-sim:6.0.0-dev2
   [[ "$kind" != ros ]] || image=lecture13-ros:humble
   if docker container inspect "$name" >/dev/null 2>&1; then docker start "$name" >/dev/null; continue; fi
   docker run -d --init --name "$name" --gpus all --network host --ipc host \
    -e NVIDIA_DRIVER_CAPABILITIES=all -e ACCEPT_EULA=Y -e DISPLAY -e XAUTHORITY=/workspace/lecture_13/part2/runtime/x11/Xauthority \
    -e ROS_DOMAIN_ID -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
    -e FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/lecture_13/part2/config/fastdds_udp.xml \
    -v "$COURSE:/workspace/lecture_13" -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
    --entrypoint bash "$image" -lc 'exec sleep infinity'
  done ;;
 sim)
  shift
  if [[ "${COURSE_HEADLESS:-0}" == 1 && "${1:-}" == src/imu_lab.py ]]; then set -- "$@" --headless; fi
  docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture13-imu-sim bash -lc \
   'umask 0002; export ROS_DISTRO=humble; export FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/lecture_13/part2/config/fastdds_udp.xml; export LD_LIBRARY_PATH=/isaac-sim/exts/isaacsim.ros2.core/humble/lib:${LD_LIBRARY_PATH:-}; cd /workspace/lecture_13/part2; exec /isaac-sim/python.sh "$@"' bash "$@" ;;
 ros)
  shift
  docker exec "${terminal[@]}" -e LIBGL_ALWAYS_SOFTWARE="${COURSE_HEADLESS:-0}" -u "$(id -u):$(id -g)" lecture13-imu-ros bash -lc \
   'export ROS_LOG_DIR=/tmp/lecture13-imu-ros-logs; export FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/lecture_13/part2/config/fastdds_udp.xml; source /opt/ros/humble/setup.bash; cd /workspace/lecture_13/part2; exec "$@"' bash "$@" ;;
 stop)
  for name in lecture13-imu-sim lecture13-imu-ros; do
   if docker container inspect "$name" >/dev/null 2>&1; then docker stop -t 20 "$name"; fi
  done ;;
 status) docker ps -a --filter name=lecture13-imu --format '{{.Names}} {{.Status}}' ;;
 *) exit 2 ;;
esac
