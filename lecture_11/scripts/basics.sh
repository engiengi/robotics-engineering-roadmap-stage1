#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${L11_ROS_IMAGE:-lecture11-ros:jazzy}"
NAME="${L11_BASICS_CONTAINER:-lecture11-basics}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-211}"
cd "$ROOT"
owned_container() {
  [[ "$(docker inspect -f '{{index .Config.Labels "lecture11.role"}}' "$NAME")" == basics-cpu ]] || {
    echo 'This name belongs to a different container. Set L11_BASICS_CONTAINER to a new name.' >&2
    exit 1
  }
  [[ "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/workspace/lecture_11"}}{{.Source}}{{end}}{{end}}' "$NAME")" == "$ROOT" ]] || {
    echo 'This container uses a different course folder. Set L11_BASICS_CONTAINER to a new name.' >&2
    exit 1
  }
}
ros_exec() {
  owned_container
  local terminal=()
  if [[ -t 0 ]]; then terminal=(-it); fi
  docker exec "${terminal[@]}" -u "$(id -u):$(id -g)" -e HOME=/tmp/lecture11-basics-home "$NAME" bash -lc \
    'mkdir -p "$HOME"; source /opt/ros/jazzy/setup.bash; cd /workspace/lecture_11; if [[ -f exercises/ros_ws/install/setup.bash ]]; then source exercises/ros_ws/install/setup.bash; fi; exec "$@"' bash "$@"
}
case "${1:-status}" in
  start)
    if docker container inspect "$NAME" >/dev/null 2>&1; then
      owned_container
      docker start "$NAME" >/dev/null
    else
      docker image inspect "$IMAGE" >/dev/null 2>&1 || {
        echo 'ROS image missing. Run: bash scripts/containers.sh build' >&2
        exit 1
      }
      docker run -d --name "$NAME" --label lecture11.role=basics-cpu --network bridge \
        --cpus 2 --memory 2g -e ROS_DOMAIN_ID -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
        -v "$ROOT:/workspace/lecture_11" --entrypoint bash "$IMAGE" -lc 'sleep infinity' >/dev/null
    fi
    ros_exec ros2 pkg prefix example_interfaces >/dev/null || {
      echo 'ROS dependencies missing. Run: bash scripts/basics.sh remove; bash scripts/containers.sh build; bash scripts/basics.sh start' >&2
      exit 1
    }
    echo "CPU ROS container ready: $NAME" ;;
  build) ros_exec bash -c 'cd exercises/ros_ws; colcon build --symlink-install --packages-select course_basics' ;;
  run) ros_exec ros2 run course_basics lab ;;
  ros) shift; ros_exec "$@" ;;
  remove) owned_container; docker rm -f "$NAME" ;;
  status) docker ps -a --filter "name=^/${NAME}$" ;;
  stop)
    if docker container inspect "$NAME" >/dev/null 2>&1; then
      owned_container; docker stop -t 10 "$NAME"
    fi ;;
  *) echo 'Usage: basics.sh start|build|run|ros COMMAND [args]|status|stop|remove'; exit 2 ;;
esac
