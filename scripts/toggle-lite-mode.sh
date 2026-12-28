#!/bin/bash

# Flip blur, shadows and animations live, without restarting or reloading Hyprland.
# Usage: toggle-lite-mode.sh [on|off|toggle|status]

set -euo pipefail

OPTIONS=(decoration:blur:enabled decoration:shadow:enabled animations:enabled)
STATE="${XDG_RUNTIME_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}}/omarchy-lite-mode"

value() {
  hyprctl -j getoption "$1" | jq -er '.int'
}

# Lite is on only if we saved values AND they are still all off (a config
# reload, e.g. a theme change, restores the normal values behind our back).
is_lite() {
  [[ -f $STATE ]] || return 1
  local opt v
  for opt in "${OPTIONS[@]}"; do
    v=$(value "$opt")
    [[ $v == 0 ]] || return 1
  done
}

lite_on() {
  is_lite && return 0
  local opt v saved="" batch=""
  for opt in "${OPTIONS[@]}"; do
    v=$(value "$opt")
    saved+="$opt $v"$'\n'
    batch+="keyword $opt 0;"
  done
  printf '%s' "$saved" >"$STATE"
  hyprctl --batch "$batch" >/dev/null
  echo "Lite mode: on"
}

lite_off() {
  if is_lite; then
    local opt v batch=""
    while read -r opt v; do
      batch+="keyword $opt $v;"
    done <"$STATE"
    hyprctl --batch "$batch" >/dev/null
  fi
  rm -f "$STATE"
  echo "Lite mode: off"
}

case "${1:-toggle}" in
  on) lite_on ;;
  off) lite_off ;;
  toggle) if is_lite; then lite_off; else lite_on; fi ;;
  status) if is_lite; then echo on; else echo off; fi ;;
  *) echo "Usage: toggle-lite-mode.sh [on|off|toggle|status]" >&2; exit 1 ;;
esac
