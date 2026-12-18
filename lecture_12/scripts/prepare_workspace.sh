#!/usr/bin/env bash
# Prepare only project output directories; do not traverse venv/model caches.
set -euo pipefail
cd "$(dirname "$0")/.."
for directory in runtime runtime/cache runtime/x11 runtime/inference runtime/yolo models logs assets data captures captures/part1 captures/part2 captures/part3 videos results results/images results/measurements; do
  mkdir -p "$directory"
  if [[ -O "$directory" ]]; then
    chgrp "$(id -g)" "$directory"
    chmod 2775 "$directory"
  elif [[ ! -w "$directory" || ! -x "$directory" ]]; then
    echo "Project group cannot write $directory"; exit 1
  fi
done
# Unzipped authored USD and example results are owned by the host user.
# Permit the container UID in the host group to update these project outputs.
for directory in assets results; do
  find "$directory" -uid "$(id -u)" -type d -exec chgrp "$(id -g)" {} + -exec chmod g+rws {} +
  find "$directory" -uid "$(id -u)" -type f -exec chgrp "$(id -g)" {} + -exec chmod g+rw {} +
done
