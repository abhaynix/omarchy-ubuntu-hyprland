#!/bin/bash
# Run generate-hw-config.sh against mocked /sys, /dev and /proc trees.
# Usage: scripts/test-hw-config.sh            run the assertions
#        scripts/test-hw-config.sh --keep DIR also leave each topology's output in DIR

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"
[[ ${1-} == --keep ]] && { WORK=$2; mkdir -p "$WORK"; }
FAILED=0 ROOT="" OUT=""

mock() {
  ROOT="$WORK/$1/root" OUT="$WORK/$1/out"
  mkdir -p "$ROOT"/{sys/class/drm,dev/dri/by-path,proc/bus/input,etc/default,sys/drivers}
}

# card <n> <vendor-hex> <driver> <pci-slot> [connector width]
card() {
  local n=$1 ven=$2 drv=$3 slot=$4 conn=${5-} width=${6-}
  local dev="$ROOT/sys/devices/$slot"
  mkdir -p "$dev" "$ROOT/sys/drivers/$drv" "$ROOT/sys/class/drm/card$n"
  echo "$ven" >"$dev/vendor"
  ln -sfn "$ROOT/sys/drivers/$drv" "$dev/driver"
  ln -sfn "$dev" "$ROOT/sys/class/drm/card$n/device"
  : >"$ROOT/dev/dri/card$n"
  ln -sfn "../card$n" "$ROOT/dev/dri/by-path/pci-$slot-card"
  if [[ -n $conn ]]; then
    mkdir -p "$ROOT/sys/class/drm/card$n-$conn"
    echo connected >"$ROOT/sys/class/drm/card$n-$conn/status"
    echo "${width}x1080" >"$ROOT/sys/class/drm/card$n-$conn/modes"
  fi
}

laptop_parts() {
  mkdir -p "$ROOT/sys/class/power_supply/BAT0" "$ROOT/sys/class/backlight/panel"
  echo Battery >"$ROOT/sys/class/power_supply/BAT0/type"
  printf 'N: Name="SYNA Touchpad"\nN: Name="Lid Switch"\n' >"$ROOT/proc/bus/input/devices"
}

run() { # run <virt> <hypr-version> [extra args]
  local virt=$1 ver=$2
  shift 2
  SYSFS_ROOT="$ROOT/sys" DEV_ROOT="$ROOT/dev" PROC_ROOT="$ROOT/proc" ETC_ROOT="$ROOT/etc" \
    VIRT_OVERRIDE="$virt" HYPR_VERSION_OVERRIDE="$ver" LSPCI_CMD=true \
    bash "$SCRIPT_DIR/generate-hw-config.sh" --out "$OUT" "$@" || fail "generator exited non-zero"
}

CASE=""
fail() { echo "FAIL [$CASE] $*"; FAILED=1; }
has() { grep -qF -- "$2" "$OUT/$1" || fail "$1 lacks: $2"; }
lacks() { ! grep -qiF -- "$2" "$OUT/$1" || fail "$1 must not contain: $2"; }
order() { # order <first-link> <second-link>
  has gpu-env.conf "env = AQ_DRM_DEVICES,$OUT/$1:$OUT/$2"
}

CASE=intel; mock $CASE
card 0 0x8086 i915 0000:00:02.0 eDP-1 1920
laptop_parts; run none 0.53.3
lacks gpu-env.conf nvidia; lacks gpu-env.conf AQ_; lacks generated/hardware.conf cursor
has generated/hardware.conf hw/laptop.conf; has generated/hardware.conf hw/backlight.conf
has generated/hardware.conf hw/touchpad.conf
has generated/monitors.conf "monitor = eDP-1, preferred, auto, 1"

CASE=amd; mock $CASE
card 0 0x1002 amdgpu 0000:03:00.0 DP-1 3840
run none 0.56.2
lacks gpu-env.conf nvidia; lacks gpu-env.conf AQ_; lacks generated/hardware.conf source
has generated/monitors.conf GDK_SCALE,2; lacks generated/monitors.conf "monitor ="
has generated/plugins.conf "scrolling {"

CASE=nvidia; mock $CASE
card 0 0x10de nvidia 0000:01:00.0 DP-1 2560
run none 0.53.3
has gpu-env.conf LIBVA_DRIVER_NAME,nvidia; has gpu-env.conf GBM_BACKEND,nvidia-drm
has gpu-env.conf NVD_BACKEND,direct; lacks gpu-env.conf AQ_
has generated/hardware.conf no_hardware_cursors; lacks generated/hardware.conf dpms

CASE=nouveau; mock $CASE
card 0 0x10de nouveau 0000:01:00.0 DP-1 1920
run none 0.53.3
lacks gpu-env.conf LIBVA; lacks gpu-env.conf GBM_BACKEND

CASE=hybrid-intel-nvidia; mock $CASE
card 0 0x10de nvidia 0000:01:00.0
card 1 0x8086 i915 0000:00:02.0 eDP-1 1920
laptop_parts; run none 0.53.3
order dri-intel dri-nvidia
has gpu-env.conf AQ_MGPU_NO_EXPLICIT,1; has gpu-env.conf AQ_NO_MODIFIERS,1
lacks gpu-env.conf LIBVA; lacks gpu-env.conf GBM_BACKEND
has generated/hardware.conf use_cpu_buffer; has generated/hardware.conf "dpms on"
[[ $(readlink -f "$OUT/dri-intel") == "$ROOT/dev/dri/card1" ]] || fail "dri-intel points at the wrong card"

CASE=hybrid-intel-nvidia-dgpu-display; mock $CASE
card 0 0x8086 i915 0000:00:02.0
card 1 0x10de nvidia 0000:01:00.0 HDMI-A-1 1920
run none 0.53.3
order dri-nvidia dri-intel; has gpu-env.conf LIBVA_DRIVER_NAME,nvidia; lacks gpu-env.conf GBM_BACKEND
run none 0.53.3 --gpu hybrid
order dri-intel dri-nvidia; lacks gpu-env.conf LIBVA

CASE=hybrid-amd-nvidia; mock $CASE
card 0 0x10de nvidia 0000:01:00.0
card 1 0x1002 amdgpu 0000:05:00.0 eDP-1 2560
run none 0.53.3
order dri-amd dri-nvidia; has gpu-env.conf AQ_NO_MODIFIERS,1

CASE=hybrid-intel-amd; mock $CASE
card 0 0x1002 amdgpu 0000:03:00.0
card 1 0x8086 i915 0000:00:02.0 eDP-1 1920
run none 0.53.3
order dri-intel dri-amd; lacks gpu-env.conf AQ_NO; lacks gpu-env.conf nvidia
lacks generated/hardware.conf dpms

CASE=vm; mock $CASE
card 0 0x1af4 virtio_gpu 0000:00:01.0 Virtual-1 1920
run kvm 0.53.3
has gpu-env.conf WLR_RENDERER_ALLOW_SOFTWARE,1
has generated/hardware.conf no_hardware_cursors; has generated/performance.conf "enabled = false"
lacks generated/hardware.conf dpms

CASE=simpledrm-ignored; mock $CASE
card 0 0x0000 simple-framebuffer simple-framebuffer.0
card 1 0x1002 amdgpu 0000:03:00.0 DP-1 1920
run none 0.53.3
has gpu-env.conf "topology: amd"; lacks gpu-env.conf AQ_

((FAILED)) && exit 1
echo "All topology tests passed (outputs in $WORK)"
