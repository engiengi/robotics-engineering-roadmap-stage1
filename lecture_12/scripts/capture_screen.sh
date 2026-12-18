#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
: "${DISPLAY:?Set the actual graphical desktop DISPLAY}"
kind="${1:?png or video}"; destination="${2:?Path relative to lecture_12}"
[[ "$destination" != /* && "$destination" != *..* ]] || { echo 'Use a path inside lecture_12'; exit 2; }
mkdir -p "$(dirname "$destination")"
[[ ! -e "$destination" ]] || { echo "Refusing to overwrite $destination"; exit 2; }
size="${L12_CAPTURE_SIZE:-1920x1080}"
case "$kind" in
  png) ffmpeg -hide_banner -loglevel error -f x11grab -draw_mouse 0 -video_size "$size" -i "$DISPLAY" -frames:v 1 "$destination" ;;
  video) ffmpeg -hide_banner -loglevel warning -f x11grab -draw_mouse 1 -framerate 15 -video_size "$size" -i "$DISPLAY" \
           -t "${3:-25}" -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p "$destination" ;;
  *) exit 2 ;;
esac
sha256sum "$destination" >> logs/capture_checksums.sha256
