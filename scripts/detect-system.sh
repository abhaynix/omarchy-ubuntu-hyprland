#!/bin/bash

# Detect OS, architecture, GPU topology (filtering simpledrm/simple-framebuffer),
# form factor, laptop hardware, audio stack, display manager, and Hyprland version.
# Usage: scripts/detect-system.sh [--env | --table]

set -euo pipefail

MODE="env"
while (( $# > 0 )); do
  case "$1" in
    --env)   MODE="env"; shift ;;
    --table) MODE="table"; shift ;;
    -h|--help)
      echo "Usage: scripts/detect-system.sh [--env | --table]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

# OS detection
OS_ID="unknown"
OS_VERSION_ID="unknown"
OS_CODENAME="unknown"
OS_PRETTY_NAME="Unknown Linux"
if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  OS_ID="${ID:-unknown}"
  OS_VERSION_ID="${VERSION_ID:-unknown}"
  OS_CODENAME="${VERSION_CODENAME:-${UBUNTU_CODENAME:-unknown}}"
  OS_PRETTY_NAME="${PRETTY_NAME:-$OS_ID $OS_VERSION_ID}"
fi

KERNEL_VERSION="$(uname -r 2>/dev/null || echo unknown)"
ARCH="$(uname -m 2>/dev/null || echo unknown)"

# Hyprland version detection
HYPRLAND_VERSION="${OMARCHY_MOCK_HYPRLAND_VERSION:-}"
if [[ -z $HYPRLAND_VERSION ]] && command -v hyprctl >/dev/null 2>&1; then
  HYPRLAND_VERSION="$(hyprctl version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)"
fi
if [[ -z $HYPRLAND_VERSION ]] && command -v Hyprland >/dev/null 2>&1; then
  HYPRLAND_VERSION="$(Hyprland --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)"
fi
HYPRLAND_MAJOR=0
HYPRLAND_MINOR=0
if [[ $HYPRLAND_VERSION =~ ^([0-9]+)\.([0-9]+) ]]; then
  HYPRLAND_MAJOR="${BASH_REMATCH[1]}"
  HYPRLAND_MINOR="${BASH_REMATCH[2]}"
fi

# VM detection
IS_VM=false
VM_TYPE="none"
if [[ -n ${OMARCHY_MOCK_VM_TYPE:-} ]]; then
  VM_TYPE="$OMARCHY_MOCK_VM_TYPE"
  [[ $VM_TYPE != "none" ]] && IS_VM=true
elif command -v systemd-detect-virt >/dev/null 2>&1; then
  virt="$(systemd-detect-virt --vm 2>/dev/null || true)"
  if [[ -n $virt && $virt != "none" ]]; then
    IS_VM=true
    VM_TYPE="$virt"
  fi
fi

# GPU & DRM detection (filtering out simple-framebuffer / simpledrm)
PCI_DIR="${OMARCHY_MOCK_SYS_PCI:-/sys/bus/pci/devices}"
DRI_BY_PATH="${OMARCHY_MOCK_DRI_BY_PATH:-/dev/dri/by-path}"

HAS_INTEL=false
HAS_AMD=false
HAS_NVIDIA=false
HAS_VM_GPU=false
NVIDIA_GSP=false
NVIDIA_IS_DISPLAY=false
INTEL_IS_DISPLAY=false
AMD_IS_DISPLAY=false
INTEL_CARD_PATH=""
AMD_CARD_PATH=""
NVIDIA_CARD_PATH=""
VM_CARD_PATH=""
INTEL_VAAPI_DRIVER="iHD"

is_simple_drm_card() {
  local card_path="$1"
  local real_dev card_name uevent driver_link drv
  real_dev="$(readlink -f "$card_path" 2>/dev/null || true)"
  [[ -n $real_dev ]] || return 1
  card_name="$(basename "$real_dev")"
  uevent="/sys/class/drm/$card_name/device/uevent"
  driver_link="/sys/class/drm/$card_name/device/driver"
  if [[ -r $uevent ]] && grep -qiE 'simple-framebuffer|simpledrm' "$uevent" 2>/dev/null; then
    return 0
  fi
  if [[ -L $driver_link ]]; then
    drv="$(basename "$(readlink -f "$driver_link" 2>/dev/null || true)")"
    [[ $drv == "simple-framebuffer" || $drv == "simpledrm" ]] && return 0
  fi
  return 1
}

shopt -s nullglob
for dev in "$PCI_DIR"/*; do
  [[ -f $dev/class ]] || continue
  class_hex="$(<"$dev/class")"
  [[ $class_hex == 0x03* ]] || continue
  vendor="$(<"$dev/vendor")"
  device_id="0x0000"
  [[ -f $dev/device ]] && device_id="$(<"$dev/device")"
  bdf="$(basename "$dev")"
  boot_vga=0
  [[ -f $dev/boot_vga ]] && boot_vga="$(<"$dev/boot_vga")"
  drv=""
  [[ -L $dev/driver ]] && drv="$(basename "$(readlink -f "$dev/driver" 2>/dev/null || true)")"

  card_candidate=""
  if [[ -e "$DRI_BY_PATH/pci-${bdf}-card" ]]; then
    if ! is_simple_drm_card "$DRI_BY_PATH/pci-${bdf}-card"; then
      card_candidate="$DRI_BY_PATH/pci-${bdf}-card"
    fi
  fi

  case "$vendor" in
    0x10de)
      HAS_NVIDIA=true
      if (( device_id >= 0x1e00 )); then
        NVIDIA_GSP=true
      fi
      (( boot_vga == 1 )) && NVIDIA_IS_DISPLAY=true
      [[ -n $card_candidate && -z $NVIDIA_CARD_PATH ]] && NVIDIA_CARD_PATH="$card_candidate"
      ;;
    0x8086)
      HAS_INTEL=true
      (( boot_vga == 1 )) && INTEL_IS_DISPLAY=true
      [[ -n $card_candidate && -z $INTEL_CARD_PATH ]] && INTEL_CARD_PATH="$card_candidate"
      # Older Intel gens (pre-Broadwell, device_id < 0x1600) use i965
      if (( device_id > 0 && device_id < 0x1600 )); then
        INTEL_VAAPI_DRIVER="i965"
      fi
      ;;
    0x1002)
      HAS_AMD=true
      (( boot_vga == 1 )) && AMD_IS_DISPLAY=true
      [[ -n $card_candidate && -z $AMD_CARD_PATH ]] && AMD_CARD_PATH="$card_candidate"
      ;;
    0x1af4|0x1b36|0x15ad|0x1234|0x80ee)
      HAS_VM_GPU=true
      [[ -n $card_candidate && -z $VM_CARD_PATH ]] && VM_CARD_PATH="$card_candidate"
      if [[ $IS_VM == false && -n $drv ]]; then
        case "$drv" in
          virtio-pci|virtio_gpu|qxl|vmwgfx|bochs-drm|vboxvideo)
            IS_VM=true
            VM_TYPE="$drv"
            ;;
        esac
      fi
      ;;
  esac
done

# Detect nvidia_drm.modeset=1
NVIDIA_MODESET="unknown"
if [[ $HAS_NVIDIA == true ]]; then
  if [[ -r /sys/module/nvidia_drm/parameters/modeset ]]; then
    val="$(< /sys/module/nvidia_drm/parameters/modeset)"
    if [[ $val == "Y" || $val == "1" ]]; then
      NVIDIA_MODESET="enabled"
    else
      NVIDIA_MODESET="disabled"
    fi
  elif [[ -r /proc/cmdline ]] && grep -qE '(^|[[:space:]])nvidia_drm\.modeset=1([[:space:]]|$)' /proc/cmdline 2>/dev/null; then
    NVIDIA_MODESET="enabled"
  else
    NVIDIA_MODESET="missing"
  fi
fi

# Classify GPU topology
if [[ -n ${OMARCHY_MOCK_GPU_TOPOLOGY:-} ]]; then
  GPU_TOPOLOGY="$OMARCHY_MOCK_GPU_TOPOLOGY"
elif [[ $IS_VM == true && $HAS_NVIDIA == false && $HAS_INTEL == false && $HAS_AMD == false ]] || [[ $HAS_VM_GPU == true && $HAS_NVIDIA == false && $HAS_INTEL == false && $HAS_AMD == false ]]; then
  GPU_TOPOLOGY="vm-software"
elif [[ $HAS_INTEL == true && $HAS_NVIDIA == true ]]; then
  GPU_TOPOLOGY="hybrid-intel-nvidia"
elif [[ $HAS_AMD == true && $HAS_NVIDIA == true ]]; then
  GPU_TOPOLOGY="hybrid-amd-nvidia"
elif [[ $HAS_INTEL == true && $HAS_AMD == true ]]; then
  GPU_TOPOLOGY="hybrid-intel-amd"
elif [[ $HAS_NVIDIA == true ]]; then
  GPU_TOPOLOGY="nvidia-only"
elif [[ $HAS_AMD == true ]]; then
  GPU_TOPOLOGY="amd-only"
elif [[ $HAS_INTEL == true ]]; then
  GPU_TOPOLOGY="intel-only"
elif [[ $IS_VM == true ]]; then
  GPU_TOPOLOGY="vm-software"
else
  GPU_TOPOLOGY="unknown"
fi

# Battery / Backlight / Lid / Form factor
POWER_DIR="${OMARCHY_MOCK_SYS_POWER:-/sys/class/power_supply}"
BACKLIGHT_DIR="${OMARCHY_MOCK_SYS_BACKLIGHT:-/sys/class/backlight}"

HAS_BATTERY=false
if [[ -n ${OMARCHY_MOCK_HAS_BATTERY:-} ]]; then
  HAS_BATTERY="$OMARCHY_MOCK_HAS_BATTERY"
else
  bat_list=("$POWER_DIR"/BAT*)
  (( ${#bat_list[@]} > 0 )) && HAS_BATTERY=true
fi

HAS_BACKLIGHT=false
if [[ -n ${OMARCHY_MOCK_HAS_BACKLIGHT:-} ]]; then
  HAS_BACKLIGHT="$OMARCHY_MOCK_HAS_BACKLIGHT"
else
  bl_list=("$BACKLIGHT_DIR"/*)
  (( ${#bl_list[@]} > 0 )) && HAS_BACKLIGHT=true
fi

HAS_LID=false
if [[ -d /proc/acpi/button/lid ]]; then
  lid_list=(/proc/acpi/button/lid/*)
  (( ${#lid_list[@]} > 0 )) && HAS_LID=true
fi

if [[ -n ${OMARCHY_MOCK_FORM_FACTOR:-} ]]; then
  FORM_FACTOR="$OMARCHY_MOCK_FORM_FACTOR"
elif [[ $IS_VM == true ]]; then
  FORM_FACTOR="vm"
elif [[ $HAS_BATTERY == true || $HAS_LID == true ]]; then
  FORM_FACTOR="laptop"
else
  chassis=""
  [[ -r /sys/class/dmi/id/chassis_type ]] && chassis="$(< /sys/class/dmi/id/chassis_type)"
  case "$chassis" in
    8|9|10|11|14|30|31|32) FORM_FACTOR="laptop" ;;
    *) FORM_FACTOR="desktop" ;;
  esac
fi

IS_LAPTOP=false
[[ $FORM_FACTOR == "laptop" ]] && IS_LAPTOP=true

# Wireless & Bluetooth
HAS_WIFI=false
if [[ -d /sys/class/net ]]; then
  for iface in /sys/class/net/*; do
    if [[ -d "$iface/wireless" || -d "$iface/phy80211" ]]; then
      HAS_WIFI=true
      break
    fi
  done
fi

HAS_BLUETOOTH=false
if [[ -d /sys/class/bluetooth ]]; then
  bt_list=(/sys/class/bluetooth/hci*)
  (( ${#bt_list[@]} > 0 )) && HAS_BLUETOOTH=true
fi

# Audio stack
AUDIO_STACK="none"
if command -v wpctl >/dev/null 2>&1 || command -v pipewire >/dev/null 2>&1; then
  AUDIO_STACK="pipewire"
elif command -v pactl >/dev/null 2>&1; then
  AUDIO_STACK="pulseaudio"
fi

# Display manager
DISPLAY_MANAGER="none"
if [[ -L /etc/systemd/system/display-manager.service ]]; then
  DISPLAY_MANAGER="$(basename "$(readlink -f /etc/systemd/system/display-manager.service 2>/dev/null || true)" .service)"
elif [[ -f /etc/X11/default-display-manager ]]; then
  DISPLAY_MANAGER="$(basename "$(< /etc/X11/default-display-manager)")"
fi

# Connected displays
CONNECTED_MONITORS=""
if command -v hyprctl >/dev/null 2>&1 && [[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]]; then
  CONNECTED_MONITORS="$(hyprctl monitors -j 2>/dev/null | jq -r '.[].name' 2>/dev/null | paste -sd, - || true)"
fi
if [[ -z $CONNECTED_MONITORS && -d /sys/class/drm ]]; then
  for st in /sys/class/drm/card*-*/status; do
    [[ -r $st && $(<"$st") == "connected" ]] || continue
    out="$(basename "$(dirname "$st")")"
    out="${out#card*-}"
    CONNECTED_MONITORS+="${CONNECTED_MONITORS:+,}$out"
  done
fi
[[ -n $CONNECTED_MONITORS ]] || CONNECTED_MONITORS="auto"

# Primary iGPU/dGPU paths
IGPU_CARD_PATH="${INTEL_CARD_PATH:-${AMD_CARD_PATH:-$VM_CARD_PATH}}"
DGPU_CARD_PATH="${NVIDIA_CARD_PATH:-}"
if [[ $GPU_TOPOLOGY == "hybrid-intel-amd" ]]; then
  IGPU_CARD_PATH="$INTEL_CARD_PATH"
  DGPU_CARD_PATH="$AMD_CARD_PATH"
fi

if [[ $MODE == "table" ]]; then
  printf '%-20s %s\n' "OS"               "$OS_PRETTY_NAME ($OS_ID $OS_VERSION_ID / $OS_CODENAME)"
  printf '%-20s %s\n' "Kernel / Arch"    "$KERNEL_VERSION / $ARCH"
  printf '%-20s %s\n' "Hyprland"         "${HYPRLAND_VERSION:-not installed}"
  printf '%-20s %s\n' "Form factor"      "$FORM_FACTOR (VM=$IS_VM:$VM_TYPE)"
  printf '%-20s %s\n' "GPU topology"     "$GPU_TOPOLOGY"
  printf '%-20s %s\n' "GPUs"             "Intel=$HAS_INTEL AMD=$HAS_AMD NVIDIA=$HAS_NVIDIA (GSP=$NVIDIA_GSP, modeset=$NVIDIA_MODESET)"
  printf '%-20s %s\n' "Power / Display"  "Battery=$HAS_BATTERY Backlight=$HAS_BACKLIGHT Lid=$HAS_LID"
  printf '%-20s %s\n' "Radios"           "WiFi=$HAS_WIFI Bluetooth=$HAS_BLUETOOTH"
  printf '%-20s %s\n' "Audio stack"      "$AUDIO_STACK"
  printf '%-20s %s\n' "Display manager"  "$DISPLAY_MANAGER"
  printf '%-20s %s\n' "Monitors"         "$CONNECTED_MONITORS"
  exit 0
fi

emit_kv() {
  printf '%s=%q\n' "$1" "$2"
}

emit_kv OS_ID "$OS_ID"
emit_kv OS_VERSION_ID "$OS_VERSION_ID"
emit_kv OS_CODENAME "$OS_CODENAME"
emit_kv OS_PRETTY_NAME "$OS_PRETTY_NAME"
emit_kv KERNEL_VERSION "$KERNEL_VERSION"
emit_kv ARCH "$ARCH"
emit_kv HYPRLAND_VERSION "$HYPRLAND_VERSION"
emit_kv HYPRLAND_MAJOR "$HYPRLAND_MAJOR"
emit_kv HYPRLAND_MINOR "$HYPRLAND_MINOR"
emit_kv FORM_FACTOR "$FORM_FACTOR"
emit_kv IS_LAPTOP "$IS_LAPTOP"
emit_kv IS_VM "$IS_VM"
emit_kv VM_TYPE "$VM_TYPE"
emit_kv HAS_INTEL "$HAS_INTEL"
emit_kv HAS_AMD "$HAS_AMD"
emit_kv HAS_NVIDIA "$HAS_NVIDIA"
emit_kv HAS_VM_GPU "$HAS_VM_GPU"
emit_kv NVIDIA_GSP "$NVIDIA_GSP"
emit_kv NVIDIA_IS_DISPLAY "$NVIDIA_IS_DISPLAY"
emit_kv INTEL_IS_DISPLAY "$INTEL_IS_DISPLAY"
emit_kv AMD_IS_DISPLAY "$AMD_IS_DISPLAY"
emit_kv NVIDIA_MODESET "$NVIDIA_MODESET"
emit_kv GPU_TOPOLOGY "$GPU_TOPOLOGY"
emit_kv INTEL_CARD_PATH "$INTEL_CARD_PATH"
emit_kv AMD_CARD_PATH "$AMD_CARD_PATH"
emit_kv NVIDIA_CARD_PATH "$NVIDIA_CARD_PATH"
emit_kv VM_CARD_PATH "$VM_CARD_PATH"
emit_kv IGPU_CARD_PATH "$IGPU_CARD_PATH"
emit_kv DGPU_CARD_PATH "$DGPU_CARD_PATH"
emit_kv INTEL_VAAPI_DRIVER "$INTEL_VAAPI_DRIVER"
emit_kv HAS_BATTERY "$HAS_BATTERY"
emit_kv HAS_BACKLIGHT "$HAS_BACKLIGHT"
emit_kv HAS_LID "$HAS_LID"
emit_kv HAS_WIFI "$HAS_WIFI"
emit_kv HAS_BLUETOOTH "$HAS_BLUETOOTH"
emit_kv AUDIO_STACK "$AUDIO_STACK"
emit_kv DISPLAY_MANAGER "$DISPLAY_MANAGER"
emit_kv CONNECTED_MONITORS "$CONNECTED_MONITORS"
