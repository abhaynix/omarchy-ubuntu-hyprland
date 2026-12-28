#!/bin/bash
# Run inside your Hyprland session, from the repo root: bash scripts/ui-verify.sh
# Backs up ~/.config, deploys this checkout, exercises the UI, restores your theme.
# Never locks the session. Results land in /tmp/omarchy-ui-test/.
set -uo pipefail

[[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]] || { echo "Not inside a Hyprland session" >&2; exit 1; }
REPO=$(cd "$(dirname "$0")/.." && pwd)
CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}
STATE=${XDG_STATE_HOME:-$HOME/.local/state}
OUT=/tmp/omarchy-ui-test
BACKUP=$STATE/omarchy-ubuntu/backups/$(date +%Y%m%d-%H%M%S)
export PATH=$HOME/.local/bin:$PATH
mkdir -p "$OUT" "$BACKUP" || exit 1

result() { printf '%-4s %s\n' "$1" "$2" | tee -a "$OUT/report.txt"; }
check() { local name=$1; shift; if "$@" >>"$OUT/checks.log" 2>&1; then result PASS "$name"; else result FAIL "$name"; fi; }
shot() { sleep "${2:-1}"; check "screenshot $1.png" grim "$OUT/$1.png"; }

: >"$OUT/report.txt"; : >"$OUT/checks.log"
ORIGINAL=$(cat "$STATE/omarchy/current/theme.name" 2>/dev/null || true)
cp -a "$CONFIG/." "$BACKUP/" || { echo "Backup failed, stopping" >&2; exit 1; }
result INFO "config backup: $BACKUP"

check "deploy (install.sh --skip-packages)" "$REPO/install.sh" --skip-packages --theme "${ORIGINAL:-tokyo-night}"
check "hyprctl reload" hyprctl reload
sleep 1
errors=$(hyprctl configerrors); printf '%s\n' "$errors" >"$OUT/hypr-configerrors.log"
if [[ -z ${errors//[[:space:]]/} || $errors == "no errors" ]]; then result PASS "hyprctl configerrors"; else result FAIL "hyprctl configerrors (see hypr-configerrors.log)"; fi

if pgrep -x waybar >/dev/null; then
  pkill -x waybar; sleep 1
  setsid -f waybar >"$OUT/waybar.log" 2>&1
  shot bar 4
  if grep -q '\[error\]' "$OUT/waybar.log"; then result FAIL "waybar log has errors (waybar.log)"; else result PASS "waybar log"; fi
elif pgrep -x quickshell >/dev/null || pgrep -x qs >/dev/null; then
  result INFO "Quickshell is the active shell: restart it with omarchy-shell-switch and check its log"
  shot bar 1
fi

for urgency in low normal critical; do
  check "notify $urgency" notify-send -u "$urgency" -i dialog-information -h int:value:62 "$urgency notification" \
    "A deliberately long body that must wrap across several lines without clipping or overflowing the card."
done
shot notifications 2
command -v makoctl >/dev/null && makoctl dismiss --all 2>/dev/null

for menu in "launcher:rofi -show drun" "windows:rofi -show window" "clipboard:omarchy-menu-clipboard" "power:omarchy-menu system"; do
  timeout 6 ${menu#*:} >>"$OUT/checks.log" 2>&1 &
  shot "rofi-${menu%%:*}" 2
  pkill -x rofi; wait
done

ghostty -e bash -c 'for i in {0..15}; do printf "\e[48;5;%sm  %2s  \e[0m" $i $i; (( i == 7 )) && echo; done; printf "\n\n\uf015 \uf07c \ue0b0 \U000f02a0 Nerd Font glyphs\n"; sleep 6' >>"$OUT/checks.log" 2>&1 &
shot terminal 3
wait

for theme in tokyo-night catppuccin-latte; do
  check "theme set $theme" omarchy-theme-set "$theme"
  shot "theme-$theme" 4
done
[[ -n $ORIGINAL ]] && check "restore theme $ORIGINAL" omarchy-theme-set "$ORIGINAL"

check "hyprlock config present" test -s "$STATE/omarchy/current/theme/hyprlock.conf"
if [[ $(xdg-mime query default inode/directory) == org.gnome.Nautilus.desktop ]]; then result PASS "nautilus is default for directories"; else result FAIL "nautilus is not default for directories"; fi

echo; cat "$OUT/report.txt"; echo "Screenshots and logs: $OUT"
