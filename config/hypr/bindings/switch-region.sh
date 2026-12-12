#!/bin/bash

# Switch active Omarchy Hyprland region binding pack (global / cn) and JIS keyboard overrides.
# Usage:
#   switch-region.sh                    # Interactive Rofi picker
#   switch-region.sh --region <global|cn>
#   switch-region.sh --jis <on|off>

set -euo pipefail

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/bindings"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy"
mkdir -p "$CONFIG_DIR" "$STATE_DIR"

set_region() {
  local region="$1"
  if [[ $region != "global" && $region != "cn" ]]; then
    echo "Unsupported region: $region (expected: global or cn)" >&2
    return 1
  fi
  cat >"$CONFIG_DIR/active-region.conf" <<EOF
# Active region binding pack (managed by install.sh / switch-region.sh)
source = ~/.config/hypr/bindings/regions/${region}.conf
EOF
  printf '%s\n' "$region" >"$STATE_DIR/region"
}

set_jis() {
  local mode="$1"
  if [[ $mode == "on" || $mode == "true" ]]; then
    cat >"$CONFIG_DIR/active-jis.conf" <<'EOF'
# Active JIS keyboard binding pack (managed by install.sh / switch-region.sh)
source = ~/.config/hypr/bindings/jis.conf
EOF
  elif [[ $mode == "off" || $mode == "false" ]]; then
    cat >"$CONFIG_DIR/active-jis.conf" <<'EOF'
# Active JIS keyboard binding pack (managed by install.sh / switch-region.sh)
# source = ~/.config/hypr/bindings/jis.conf
EOF
  else
    echo "Unsupported JIS mode: $mode (expected: on or off)" >&2
    return 1
  fi
}

reload_hypr() {
  if [[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]] && command -v hyprctl >/dev/null 2>&1; then
    hyprctl reload >/dev/null 2>&1 || true
  fi
}

if (( $# == 0 )); then
  if ! command -v rofi >/dev/null 2>&1; then
    echo "Usage: $0 [--region <global|cn>] [--jis <on|off>]" >&2
    exit 1
  fi
  choice=$(printf '%s\n' \
    "Region: global (ChatGPT, YouTube, Spotify, X, Google)" \
    "Region: cn (DeepSeek, Qwen, Bilibili, Amap, Weibo)" \
    "JIS Keyboard Overrides: ON" \
    "JIS Keyboard Overrides: OFF" | rofi -dmenu -i -p "Region & Keyboard") || exit 0
  case "$choice" in
    "Region: global"*) set_region global ;;
    "Region: cn"*) set_region cn ;;
    "JIS Keyboard Overrides: ON") set_jis on ;;
    "JIS Keyboard Overrides: OFF") set_jis off ;;
    *) exit 0 ;;
  esac
  reload_hypr
  exit 0
fi

while (( $# > 0 )); do
  case "$1" in
    --region)
      [[ -n ${2:-} ]] || { echo "Missing value for --region" >&2; exit 1; }
      set_region "$2"
      shift 2
      ;;
    --jis)
      [[ -n ${2:-} ]] || { echo "Missing value for --jis" >&2; exit 1; }
      set_jis "$2"
      shift 2
      ;;
    -h | --help)
      echo "Usage: $0 [--region <global|cn>] [--jis <on|off>]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

reload_hypr
