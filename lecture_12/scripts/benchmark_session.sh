#!/usr/bin/env bash
set -euo pipefail
terminal=()
if [[ -t 0 ]]; then terminal=(-it); fi
cd "$(dirname "$0")/.."
bash scripts/containers.sh check-paths
python3 -c "import sys; sys.path.insert(0,'scripts'); from camera_experiments import stop; stop()"
docker exec "${terminal[@]}" -u "1234:$(id -g)" lecture12-sim touch /workspace/lecture_12/runtime/inference/stop
sleep 3
bash scripts/ai.sh --image results/images/metric_baseline/latest_rgb.png --output results/images/metric_models --repeats 30
docker exec "${terminal[@]}" -u "1234:$(id -g)" -e YOLO_CONFIG_DIR=/workspace/lecture_12/runtime/yolo lecture12-sim \
  /workspace/lecture_12/runtime/ai_venv/bin/python /workspace/lecture_12/scripts/vision_basics.py
