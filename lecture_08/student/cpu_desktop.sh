#!/usr/bin/env bash
# CPU-only desktop for the small numeric labs. Listens on localhost only.
set -euo pipefail
state="$HOME/.cache/course-cpu-desktop"
mkdir -p "$state"
case "${1:-status}" in
install)
 sudo apt-get update
 sudo apt-get install -y xvfb xfce4 xfce4-terminal dbus-x11 x11vnc novnc websockify x11-utils xauth ristretto xdg-utils
 ;;
start)
 [[ ! -e /tmp/.X98-lock ]] || { echo 'Display :98 is already in use'; exit 1; }
 export DISPLAY=:98 XAUTHORITY="$state/Xauthority"
 touch "$XAUTHORITY";chmod 600 "$XAUTHORITY"
 xauth -f "$XAUTHORITY" add "$DISPLAY" . "$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
 nohup Xvfb :98 -screen 0 1600x1000x24 -nolisten tcp -auth "$XAUTHORITY" > "$state/display.log" 2>&1 < /dev/null & echo $! > "$state/display.pid"
 for _ in $(seq 1 30); do xdpyinfo >/dev/null 2>&1 && break; sleep .2; done
 xdpyinfo >/dev/null
 nohup dbus-run-session -- startxfce4 > "$state/desktop.log" 2>&1 < /dev/null & echo $! > "$state/desktop.pid"
 nohup x11vnc -display :98 -auth "$XAUTHORITY" -localhost -rfbport 5902 -forever -shared -nopw > "$state/vnc.log" 2>&1 < /dev/null & echo $! > "$state/vnc.pid"
 nohup websockify --web=/usr/share/novnc 127.0.0.1:6081 127.0.0.1:5902 > "$state/web.log" 2>&1 < /dev/null & echo $! > "$state/web.pid"
 echo 'Desktop ready: forward localhost port 6081 and open /vnc.html'
 ;;
stop)
 for service in web vnc desktop display; do
  file="$state/$service.pid"; [[ -f "$file" ]] || continue; pid=$(cat "$file")
  if [[ -r "/proc/$pid/environ" ]] && tr '\0' '\n' < "/proc/$pid/environ" | grep -Fxq "XAUTHORITY=$state/Xauthority"; then kill "$pid"; fi
  rm -f "$file"
 done
 ;;
status) DISPLAY=:98 XAUTHORITY="$state/Xauthority" xdpyinfo >/dev/null && echo 'Display :98 ready' ;;
*) echo 'cpu_desktop.sh install|start|status|stop'; exit 2 ;;
esac
