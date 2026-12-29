#!/bin/bash
# Read-only hardware/OS detection. Source it and call detect_all, or run it to
# print the summary (--table) or KEY=value facts (--env). SYSFS_ROOT, DEV_ROOT, PROC_ROOT, ETC_ROOT, VIRT_OVERRIDE
# and HYPR_VERSION_OVERRIDE allow mocked inputs.
# shellcheck disable=SC2034  # variables are read by the scripts that source this file

_first_line() { [[ -r $1 ]] && head -n1 "$1" 2>/dev/null || true; }
_link_name() { [[ -e $1 || -L $1 ]] && basename "$(readlink -f "$1")" || true; }

detect_os() {
  local f="${ETC_ROOT:-/etc}/os-release" key val
  OS_ID=unknown OS_LIKE="" OS_VERSION_ID="" OS_CODENAME="" UBUNTU_BASE="" OS_PRETTY=unknown
  if [[ -r $f ]]; then
    while IFS='=' read -r key val; do
      val="${val%\"}" val="${val#\"}"
      case $key in
        ID) OS_ID=$val ;; ID_LIKE) OS_LIKE=$val ;; VERSION_ID) OS_VERSION_ID=$val ;;
        VERSION_CODENAME) OS_CODENAME=$val ;; UBUNTU_CODENAME) UBUNTU_BASE=$val ;;
        PRETTY_NAME) OS_PRETTY=$val ;;
      esac
    done <"$f"
  fi
  UBUNTU_BASE=${UBUNTU_BASE:-$OS_CODENAME}
  KERNEL=$(uname -r)
  ARCH=${ARCH_OVERRIDE:-$(uname -m)}
  case $ARCH in
    x86_64) MULTIARCH=x86_64-linux-gnu ;;
    aarch64 | arm64) ARCH=aarch64 MULTIARCH=aarch64-linux-gnu ;;
    *) MULTIARCH="$ARCH-linux-gnu" ;;
  esac
}

detect_hypr_version() {
  HYPR_VERSION=${HYPR_VERSION_OVERRIDE-}
  [[ -n ${HYPR_VERSION_OVERRIDE+x} ]] && return 0
  if command -v Hyprland >/dev/null 2>&1; then
    HYPR_VERSION=$(dpkg-query -W -f='${Version}' hyprland 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -n1 || true)
    [[ -n $HYPR_VERSION ]] ||
      HYPR_VERSION=$(XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}" Hyprland --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)
  fi
}

version_ge() { [[ -n $1 ]] && [[ $(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1) == "$2" ]]; }

detect_virt() {
  if [[ -n ${VIRT_OVERRIDE-} ]]; then
    VIRT=$VIRT_OVERRIDE
  else
    VIRT=$(systemd-detect-virt --vm 2>/dev/null || true)
    VIRT=${VIRT:-none}
  fi
}

# Parallel arrays, one entry per usable DRM card.
detect_gpus() {
  local sys="${SYSFS_ROOT:-/sys}" dev="${DEV_ROOT:-/dev}" c name drv ven link bp conn
  GPU_CARD=() GPU_VENDOR=() GPU_DRIVER=() GPU_PATH=() GPU_BOOT=() GPU_OUTPUTS=() GPU_SLOT=() GPU_DEVICE=()
  for c in "$sys"/class/drm/card*; do
    name=${c##*/}
    [[ $name =~ ^card[0-9]+$ ]] || continue
    drv=$(_link_name "$c/device/driver")
    link=$(readlink -f "$c/device" 2>/dev/null || true)
    case "$drv:$link" in
      simple-framebuffer:* | simpledrm:* | efifb:* | vesa-framebuffer:* | *:*simple-framebuffer*) continue ;;
    esac
    case $(_first_line "$c/device/vendor") in
      0x8086) ven=intel ;; 0x1002) ven=amd ;; 0x10de) ven=nvidia ;; *) ven=other ;;
    esac
    case $drv in
      virtio_gpu | virtio-pci | qxl | vmwgfx | bochs | bochs-drm | vboxvideo | hyperv_drm | cirrus | cirrus-qemu) ven=virtual ;;
    esac
    case $(_first_line "$c/device/vendor") in
      0x1af4 | 0x1b36 | 0x15ad | 0x1234 | 0x80ee) ven=virtual ;;
    esac
    bp="$dev/dri/$name"
    for link in "$dev"/dri/by-path/*-card; do
      [[ -e $link && $(basename "$(readlink -f "$link")") == "$name" ]] && { bp=$link; break; }
    done
    conn=""
    for link in "$c/$name"-* "$sys/class/drm/$name"-*; do
      [[ -r $link/status && $(<"$link/status") == connected ]] || continue
      [[ " $conn " == *" ${link##*/"$name"-} "* ]] || conn+="${conn:+ }${link##*/"$name"-}"
    done
    GPU_CARD+=("$name") GPU_VENDOR+=("$ven") GPU_DRIVER+=("${drv:-none}") GPU_PATH+=("$bp")
    GPU_BOOT+=("$(_first_line "$c/device/boot_vga")") GPU_OUTPUTS+=("$conn")
    GPU_DEVICE+=("$(_first_line "$c/device/device")")
    GPU_SLOT+=("$(basename "$(readlink -f "$c/device" 2>/dev/null)" 2>/dev/null || true)")
  done

  # NVIDIA hardware with no DRM node (driver missing) is only visible to lspci.
  local lspci_out=""
  if [[ -n ${LSPCI_CMD-} ]]; then
    lspci_out=$($LSPCI_CMD 2>/dev/null || true)
  elif command -v lspci >/dev/null 2>&1; then
    lspci_out=$(lspci -Dnn 2>/dev/null || true)
  fi
  LSPCI_HAS_NVIDIA=false LSPCI_HAS_INTEL=false
  grep -E '\[03[0-9a-f]{2}\]' <<<"$lspci_out" | grep -q '\[10de:' && LSPCI_HAS_NVIDIA=true
  grep -E '\[03[0-9a-f]{2}\]' <<<"$lspci_out" | grep -q '\[8086:' && LSPCI_HAS_INTEL=true
  return 0
}

# Index of the first card of a vendor, or nothing.
gpu_index() {
  local i
  for i in "${!GPU_VENDOR[@]}"; do
    [[ ${GPU_VENDOR[i]} == "$1" ]] && { echo "$i"; return 0; }
  done
  return 1
}

classify_gpus() {
  local i has_i=false has_a=false has_n=false has_v=false has_o=false
  for i in "${!GPU_VENDOR[@]}"; do
    case ${GPU_VENDOR[i]} in
      intel) has_i=true ;; amd) has_a=true ;; nvidia) has_n=true ;;
      virtual) has_v=true ;; *) has_o=true ;;
    esac
  done
  if $has_i && $has_n; then TOPOLOGY=hybrid-intel-nvidia
  elif $has_a && $has_n; then TOPOLOGY=hybrid-amd-nvidia
  elif $has_i && $has_a; then TOPOLOGY=hybrid-intel-amd
  elif $has_n; then TOPOLOGY=nvidia
  elif $has_a; then TOPOLOGY=amd
  elif $has_i; then TOPOLOGY=intel
  elif $has_v; then TOPOLOGY=vm
  elif $has_o; then TOPOLOGY=generic
  else TOPOLOGY=software
  fi
  NVIDIA_PROPRIETARY=false
  if i=$(gpu_index nvidia) && [[ ${GPU_DRIVER[i]} == nvidia ]]; then NVIDIA_PROPRIETARY=true; fi
  # Turing (0x1e00) and newer use GSP firmware. An unreadable ID counts as new.
  NVIDIA_GSP=true
  if i=$(gpu_index nvidia) && [[ ${GPU_DEVICE[i]} == 0x* ]] && ((GPU_DEVICE[i] < 0x1e00)); then
    NVIDIA_GSP=false
  fi
  # Pre-Broadwell Intel needs the i965 VA-API driver.
  INTEL_VAAPI_DRIVER=iHD
  if i=$(gpu_index intel) && [[ ${GPU_DEVICE[i]} == 0x* ]] && ((GPU_DEVICE[i] > 0 && GPU_DEVICE[i] < 0x1600)); then
    INTEL_VAAPI_DRIVER=i965
  fi
  # Y, N or unknown.
  NVIDIA_MODESET=unknown
  local m="${SYSFS_ROOT:-/sys}/module/nvidia_drm/parameters/modeset"
  if [[ -r $m ]]; then
    NVIDIA_MODESET=$(<"$m")
    [[ $NVIDIA_MODESET == 1 ]] && NVIDIA_MODESET=Y
  elif grep -qE '(^| )nvidia[-_]drm\.modeset=1( |$)' "${PROC_ROOT:-/proc}/cmdline" 2>/dev/null; then
    NVIDIA_MODESET=Y
  fi
  return 0
}

detect_form_factor() {
  local sys="${SYSFS_ROOT:-/sys}" input="${PROC_ROOT:-/proc}/bus/input/devices" p
  HAS_BATTERY=false HAS_BACKLIGHT=false HAS_KBD_BACKLIGHT=false HAS_TOUCHPAD=false HAS_LID=false
  for p in "$sys"/class/power_supply/*; do
    # scope=Device is a mouse or headset battery, not the machine's.
    [[ $(_first_line "$p/type") == Battery && $(_first_line "$p/scope") != Device ]] && HAS_BATTERY=true
  done
  compgen -G "$sys/class/backlight/*" >/dev/null && HAS_BACKLIGHT=true
  compgen -G "$sys/class/leds/*kbd_backlight*" >/dev/null && HAS_KBD_BACKLIGHT=true
  if [[ -r $input ]]; then
    grep -qiE '^N: Name=.*(touchpad|trackpad|glidepoint)' "$input" && HAS_TOUCHPAD=true
    grep -q '^N: Name="Lid Switch"' "$input" && HAS_LID=true
  fi
  if [[ $VIRT != none ]]; then FORM_FACTOR=vm
  elif $HAS_BATTERY || $HAS_LID; then FORM_FACTOR=laptop
  else
    case $(_first_line "$sys/class/dmi/id/chassis_type") in
      8 | 9 | 10 | 11 | 14 | 30 | 31 | 32) FORM_FACTOR=laptop ;;
      *) FORM_FACTOR=desktop ;;
    esac
  fi
}

detect_keyboard() {
  local f="${ETC_ROOT:-/etc}/default/keyboard" key val
  KB_LAYOUT=us KB_VARIANT="" KB_MODEL="" KB_OPTIONS=""
  [[ -r $f ]] || return 0
  while IFS='=' read -r key val; do
    val=${val//[^A-Za-z0-9_,:+()-]/}
    case $key in
      XKBLAYOUT) KB_LAYOUT=${val:-us} ;; XKBVARIANT) KB_VARIANT=$val ;;
      XKBMODEL) KB_MODEL=$val ;; XKBOPTIONS) KB_OPTIONS=$val ;;
    esac
  done <"$f"
}

detect_services() {
  DISPLAY_MANAGER=none
  local f="${ETC_ROOT:-/etc}/X11/default-display-manager"
  local unit="${ETC_ROOT:-/etc}/systemd/system/display-manager.service"
  if [[ -L $unit ]]; then
    DISPLAY_MANAGER=$(basename "$(readlink -f "$unit")" .service)
  elif [[ -r $f ]]; then
    DISPLAY_MANAGER=$(basename "$(<"$f")")
  fi
  SESSION_TYPE=${XDG_SESSION_TYPE:-tty}
  AUDIO=none
  if pgrep -x pipewire >/dev/null 2>&1; then
    AUDIO=pipewire
    pgrep -x wireplumber >/dev/null 2>&1 && AUDIO="pipewire+wireplumber"
  elif pgrep -x pulseaudio >/dev/null 2>&1; then AUDIO=pulseaudio
  elif command -v wpctl >/dev/null 2>&1 || command -v pipewire >/dev/null 2>&1; then AUDIO="pipewire (not running)"
  elif command -v pactl >/dev/null 2>&1; then AUDIO="pulseaudio (not running)"
  fi
  local sys="${SYSFS_ROOT:-/sys}"
  BLUETOOTH=no WIFI=no
  compgen -G "$sys/class/bluetooth/hci*" >/dev/null && BLUETOOTH=yes
  compgen -G "$sys/class/net/*/wireless" >/dev/null && WIFI=yes
  return 0
}

detect_all() {
  detect_os
  detect_hypr_version
  detect_virt
  detect_gpus
  classify_gpus
  detect_form_factor
  detect_keyboard
  detect_services
}

print_summary() {
  local i row='  %-16s %s\n'
  printf '\nPre-flight summary\n'
  printf "$row" OS "$OS_PRETTY (id=$OS_ID, version=$OS_VERSION_ID, ubuntu base=$UBUNTU_BASE)"
  printf "$row" Kernel/arch "$KERNEL / $ARCH"
  printf "$row" Session "$SESSION_TYPE, display manager: $DISPLAY_MANAGER"
  printf "$row" Audio "$AUDIO"
  printf "$row" Bluetooth/Wi-Fi "$BLUETOOTH / $WIFI"
  printf "$row" "GPU topology" "$TOPOLOGY"
  for i in "${!GPU_CARD[@]}"; do
    printf "$row" "  ${GPU_CARD[i]}" "${GPU_VENDOR[i]} driver=${GPU_DRIVER[i]} ${GPU_PATH[i]} outputs=[${GPU_OUTPUTS[i]}]"
  done
  [[ $NVIDIA_PROPRIETARY == true ]] && printf "$row" "nvidia modeset" "$NVIDIA_MODESET"
  printf "$row" "Form factor" "$FORM_FACTOR (virt=$VIRT)"
  printf "$row" Hardware "battery=$HAS_BATTERY backlight=$HAS_BACKLIGHT kbd-light=$HAS_KBD_BACKLIGHT touchpad=$HAS_TOUCHPAD lid=$HAS_LID"
  printf "$row" Keyboard "$KB_LAYOUT ${KB_VARIANT}"
  printf "$row" Hyprland "${HYPR_VERSION:-not installed}"
  printf '\n'
}

print_env() {
  local v
  for v in OS_ID OS_VERSION_ID OS_CODENAME UBUNTU_BASE KERNEL ARCH HYPR_VERSION VIRT FORM_FACTOR \
    TOPOLOGY NVIDIA_PROPRIETARY NVIDIA_GSP NVIDIA_MODESET INTEL_VAAPI_DRIVER HAS_BATTERY HAS_BACKLIGHT \
    HAS_KBD_BACKLIGHT HAS_TOUCHPAD HAS_LID BLUETOOTH WIFI AUDIO DISPLAY_MANAGER KB_LAYOUT; do
    printf '%s=%q\n' "$v" "${!v}"
  done
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
  set -uo pipefail
  case ${1-} in
    '' | --table) detect_all; print_summary ;;
    --env) detect_all; print_env ;;
    -h | --help) echo "Usage: detect-system.sh [--table | --env]" ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
fi
