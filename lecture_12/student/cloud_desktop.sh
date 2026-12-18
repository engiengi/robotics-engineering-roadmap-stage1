#!/usr/bin/env bash
# GPU-backed Xorg desktop: Isaac Sim and ROS windows share one browser display.
set -euo pipefail
desk="$HOME/.cache/robot-course-desktop"
mkdir -p "$desk"
case "${1:-start}" in
 install)
  sudo apt-get update
  sudo apt-get install -y xserver-xorg-core xfce4 xfce4-terminal dbus-x11 x11vnc novnc websockify xauth x11-utils mesa-utils ristretto parole gstreamer1.0-libav
  command -v nvidia-smi >/dev/null
  nvidia-smi
  if ! find /usr/lib -name nvidia_drv.so -print -quit 2>/dev/null | grep -q .; then
    branch=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | cut -d. -f1)
    echo "NVIDIA Xorg 모듈이 필요합니다. 설치된 드라이버 계열과 맞는 xserver-xorg-video-nvidia-${branch} 패키지를 설치하고 재부팅하세요."
    exit 1
  fi
  ;;
 start)
  for tool in Xorg startxfce4 dbus-run-session x11vnc websockify xauth xdpyinfo; do
    command -v "$tool" >/dev/null || { echo '먼저 cloud_desktop.sh install을 실행하세요.'; exit 1; }
  done
  [[ ! -e /tmp/.X99-lock && ! -e /tmp/.X11-unix/X99 ]] || { echo '화면 :99가 사용 중입니다. 기존 실습 데스크톱을 먼저 종료하세요.'; exit 1; }
  nvidia-smi >/dev/null
  sudo install -d -m 1777 -o root -g root /tmp/.X11-unix
  export DISPLAY=:99 XAUTHORITY="$desk/Xauthority" COURSE_HEADLESS=0
  touch "$XAUTHORITY";chmod 600 "$XAUTHORITY"
  xauth -f "$XAUTHORITY" add "$DISPLAY" . "$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
  cat > "$desk/xorg.conf" <<'CONF'
Section "ServerLayout"
 Identifier "CourseLayout"
 Screen 0 "CourseScreen"
EndSection
Section "Device"
 Identifier "CourseGPU"
 Driver "nvidia"
 Option "AllowEmptyInitialConfiguration" "True"
 Option "UseDisplayDevice" "None"
EndSection
Section "Screen"
 Identifier "CourseScreen"
 Device "CourseGPU"
 DefaultDepth 24
 SubSection "Display"
  Depth 24
  Virtual 1920 1080
 EndSubSection
EndSection
Section "ServerFlags"
 Option "AutoAddDevices" "False"
EndSection
CONF
  # sudo owns Xorg only; all desktop programs run as the login user.
  sudo -v
  nohup sudo -n Xorg "$DISPLAY" -noreset -nolisten tcp -config "$desk/xorg.conf" -auth "$XAUTHORITY" -logfile "$desk/Xorg.log" > "$desk/xorg-launch.log" 2>&1 < /dev/null &
  echo $! > "$desk/xorg-launch.pid"
  for _ in $(seq 1 100); do xdpyinfo >/dev/null 2>&1 && break;sleep .2;done
  xdpyinfo >/dev/null 2>&1 || { echo "GPU 화면 시작 실패: $desk/Xorg.log 확인. NVIDIA Xorg 드라이버 설치 여부를 확인하세요."; exit 1; }
  # Inherit GUI mode in every terminal opened in this desktop.
  {
   printf 'export DISPLAY=%q\n' "$DISPLAY"
   printf 'export XAUTHORITY=%q\n' "$XAUTHORITY"
   printf 'export COURSE_HEADLESS=0\n'
  } > "$desk/environment.sh"
  nohup dbus-run-session -- startxfce4 > "$desk/desktop.log" 2>&1 < /dev/null &
  echo $! > "$desk/desktop.pid"
  nohup x11vnc -display "$DISPLAY" -auth "$XAUTHORITY" -localhost -rfbport 5901 -forever -shared -nopw > "$desk/vnc.log" 2>&1 < /dev/null &
  echo $! > "$desk/vnc.pid"
  nohup websockify --web=/usr/share/novnc 127.0.0.1:6080 127.0.0.1:5901 > "$desk/web.log" 2>&1 < /dev/null &
  echo $! > "$desk/web.pid"
  sleep 2
  for process in desktop vnc web; do kill -0 "$(cat "$desk/$process.pid")" 2>/dev/null || { echo "시작 실패: $desk/$process.log";exit 1; };done
  echo 'GUI 데스크톱 준비 완료. 6080 포트 연결 후 브라우저에서 접속하세요.'
  ;;
 status)
  source "$desk/environment.sh"
  xdpyinfo > "$desk/display-info.txt"
  sed -n '1,12p' "$desk/display-info.txt"
  glxinfo -B
  ;;
 stop)
  for process in web vnc desktop; do
   file="$desk/$process.pid";[[ -f "$file" ]] || continue;pid=$(cat "$file")
   if [[ -r "/proc/$pid/environ" ]] && tr '\0' '\n' < "/proc/$pid/environ" | grep -Fxq "XAUTHORITY=$desk/Xauthority"; then kill "$pid";fi
   rm -f "$file"
  done
  if [[ -f /tmp/.X99-lock ]]; then
   pid=$(tr -d ' ' < /tmp/.X99-lock)
   # Stop only this exact server, never the physical desktop's Xorg.
   if sudo cat "/proc/$pid/cmdline" | tr '\0' '\n' | grep -Fxq "$desk/xorg.conf";then sudo kill "$pid";fi
  fi
  ;;
 *) echo 'cloud_desktop.sh install|start|status|stop';exit 2 ;;
esac
