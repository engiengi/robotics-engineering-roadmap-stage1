#!/usr/bin/env bash
# Source from a course launcher; use the current user's X11 session.
prepare_course_display() {
  local root="$1" source_file='' candidate temp
  : "${DISPLAY:?그래픽 데스크톱의 터미널에서 실행해 주세요.}"
  for candidate in "${XAUTHORITY:-}" "$HOME/.Xauthority" "/run/user/$(id -u)/gdm/Xauthority"; do
    if [[ -n "$candidate" && -r "$candidate" ]] && [[ -n "$(xauth -f "$candidate" nlist "$DISPLAY" 2>/dev/null)" ]]; then
      source_file="$candidate"; break
    fi
  done
  [[ -n "$source_file" ]] || { echo '화면 인증 정보를 찾지 못했습니다. 로그인한 데스크톱에서 터미널을 다시 열어 주세요.'; return 1; }
  mkdir -p "$root/runtime/x11"
  chmod g+rx "$root/runtime" "$root/runtime/x11"
  temp=$(mktemp "$root/runtime/x11/auth.XXXXXX")
  xauth -f "$source_file" nlist "$DISPLAY" | sed 's/^..../ffff/' | xauth -f "$temp" nmerge -
  [[ -s "$temp" ]] || { rm -f "$temp"; return 1; }
  chmod 640 "$temp"
  mv "$temp" "$root/runtime/x11/Xauthority"
}
