#!/usr/bin/env bash
set -euo pipefail
terminal=()
if [[ -t 0 ]]; then terminal=(-it); fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
bash "$ROOT/scripts/containers.sh" check-paths
docker exec "${terminal[@]}" -u "1234:$(id -g)" \
  -e HF_HOME=/workspace/lecture_12/models/huggingface -e YOLO_CONFIG_DIR=/workspace/lecture_12/runtime/yolo \
  lecture12-sim bash -lc 'umask 0002; cd /workspace/lecture_12; exec runtime/ai_venv/bin/python src/model_runner.py "$@"' bash "$@"
