#!/bin/bash

# Idempotent installer for Omarchy Hyprland desktop rice on Ubuntu 26.04.1 LTS.
# Installs Ubuntu packages, builds mpvpaper if missing, backs up differing
# ~/.config directories, deploys configs/themes/scripts, applies an initial
# theme, and verifies the complete installation.

set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

# Resolve target user/home cleanly even when invoked via `sudo ./install.sh`
TARGET_USER="${SUDO_USER:-${USER:-$(id -un)}}"
TARGET_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"
if [[ ${EUID:-$(id -u)} -eq 0 && -n ${SUDO_USER:-} && ${SUDO_USER} != "root" ]]; then
  TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)"
  TARGET_HOME="${TARGET_HOME:-$HOME}"
  export HOME="$TARGET_HOME"
else
  TARGET_HOME="$HOME"
fi

CONFIG_DIR="${XDG_CONFIG_HOME:-$TARGET_HOME/.config}"
DATA_DIR="${XDG_DATA_HOME:-$TARGET_HOME/.local/share}/omarchy-ubuntu"
BIN_DIR="$TARGET_HOME/.local/bin"
STATE_DIR="${XDG_STATE_HOME:-$TARGET_HOME/.local/state}/omarchy"
FONTS_DIR="${XDG_DATA_HOME:-$TARGET_HOME/.local/share}/fonts"
BACKUP_ROOT="${XDG_STATE_HOME:-$TARGET_HOME/.local/state}/omarchy-ubuntu/backups/$(date +%Y%m%d-%H%M%S)"
LEGACY_BACKUP_DIR="${XDG_STATE_HOME:-$TARGET_HOME/.local/state}/omarchy/backups"

DRY_RUN=false
SKIP_PACKAGES=false
VERIFY_ONLY=false
ASSUME_YES=false
UNINSTALL=false
EXPLICIT_THEME=""
EXPLICIT_REGION=""
EXPLICIT_JIS=""
GPU_MODE="auto"
DEFAULT_THEME="tokyo-night"
DEFAULT_REGION="global"
BACKUP_CREATED=false
SKIPPED_PACKAGES=()
INSTALLED_COMPONENTS=()
MANUAL_ACTIONS=()

UBUNTU_PACKAGES=(
  hyprland
  hyprland-plugin-hyprbars
  hyprland-plugin-hyprscrolling
  waybar
  mako-notifier
  ghostty
  fish
  starship
  rofi
  swaybg
  hyprlock
  hypridle
  hyprpicker
  swayosd
  hyprpolkitagent
  xdg-desktop-portal-hyprland
  xdg-desktop-portal-gtk
  grim
  slurp
  wl-clipboard
  cliphist
  wf-recorder
  tesseract-ocr
  tesseract-ocr-eng
  ffmpeg
  v4l-utils
  zbar-tools
  whisper.cpp
  wtype
  ydotool
  pipewire-bin
  brightnessctl
  playerctl
  pamixer
  pavucontrol
  pulseaudio-utils
  network-manager-applet
  blueman
  python3
  python3-gi
  gir1.2-gtk-4.0
  jq
  libnotify-bin
  imagemagick
  librsvg2-bin
  gtk-update-icon-cache
  mpv
  libmpv-dev
  libwayland-dev
  wayland-protocols
  meson
  build-essential
  pkg-config
  libegl-dev
  eject
  ninja-build
  git
  fastfetch
  btop
  fzf
  nautilus
  loupe
  curl
  unzip
  fonts-jetbrains-mono
  fonts-font-awesome
  fonts-noto-color-emoji
  nvidia-vaapi-driver
)

usage() {
  cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Options:
  --theme <name>               Initial theme to activate (default: tokyo-night)
  --region <global|cn>         Regional web-app binding pack (default: global)
  --jis                        Enable Japanese (JIS) keyboard binding overrides
  --no-jis                     Disable Japanese (JIS) keyboard binding overrides
  --gpu <auto|nvidia|hybrid>   GPU routing mode (default: auto)
  --skip-packages              Skip apt-get, mpvpaper build, and Nerd Font download
  -y, --yes                    Assume yes / run non-interactively
  --dry-run                    Print actions without modifying the system
  --verify-only                Run verification checks against the current installation
  --uninstall                  Restore latest timestamped config backup
  -h, --help                   Show this help message
EOF
}

while (( $# > 0 )); do
  case "$1" in
    --theme)
      [[ -n ${2:-} ]] || { echo "Missing value for --theme" >&2; exit 1; }
      EXPLICIT_THEME="$2"
      shift 2
      ;;
    --region)
      [[ -n ${2:-} ]] || { echo "Missing value for --region" >&2; exit 1; }
      [[ $2 == "global" || $2 == "cn" ]] || { echo "Unsupported --region: $2 (expected global or cn)" >&2; exit 1; }
      EXPLICIT_REGION="$2"
      shift 2
      ;;
    --jis)
      EXPLICIT_JIS="true"
      shift
      ;;
    --no-jis)
      EXPLICIT_JIS="false"
      shift
      ;;
    --gpu)
      [[ -n ${2:-} ]] || { echo "Missing value for --gpu" >&2; exit 1; }
      [[ $2 == "auto" || $2 == "nvidia" || $2 == "hybrid" ]] || { echo "Unsupported --gpu: $2 (expected auto, nvidia, or hybrid)" >&2; exit 1; }
      GPU_MODE="$2"
      shift 2
      ;;
    --skip-packages)
      SKIP_PACKAGES=true
      shift
      ;;
    -y | --yes)
      ASSUME_YES=true
      shift
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --verify-only)
      VERIFY_ONLY=true
      shift
      ;;
    --uninstall)
      UNINSTALL=true
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

log()  { printf '[omarchy-ubuntu] %s\n' "$*"; }
warn() { printf '[omarchy-ubuntu] WARN: %s\n' "$*" >&2; }
err()  { printf '[omarchy-ubuntu] ERROR: %s\n' "$*" >&2; }

run_as_root() {
  if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
    "$@"
  else
    sudo "$@"
  fi
}

fix_user_ownership() {
  [[ ${EUID:-$(id -u)} -eq 0 && -n ${SUDO_USER:-} && ${SUDO_USER} != "root" ]] || return 0
  local p
  for p in "$@"; do
    [[ -e $p || -L $p ]] && chown -RP "$TARGET_USER:$TARGET_GROUP" "$p"
  done
}

detect_gpu_profile() {
  local pci_dir="/sys/bus/pci/devices"
  local dev vendor device_id boot_vga bdf
  HAS_NVIDIA=false
  NVIDIA_GSP=false
  NVIDIA_IS_DISPLAY=false
  HAS_INTEL=false
  NVIDIA_CARD_PATH=""
  INTEL_CARD_PATH=""

  shopt -s nullglob
  for dev in "$pci_dir"/*; do
    [[ -f $dev/class ]] || continue
    [[ $(<"$dev/class") == 0x03* ]] || continue
    vendor=$(<"$dev/vendor")
    device_id=$(<"$dev/device")
    bdf=$(basename "$dev")
    boot_vga=0
    [[ -f $dev/boot_vga ]] && boot_vga=$(<"$dev/boot_vga")

    if [[ $vendor == "0x10de" ]]; then
      HAS_NVIDIA=true
      (( device_id >= 0x1e00 )) && NVIDIA_GSP=true
      (( boot_vga == 1 )) && NVIDIA_IS_DISPLAY=true
      [[ -e /dev/dri/by-path/pci-${bdf}-card ]] && NVIDIA_CARD_PATH="/dev/dri/by-path/pci-${bdf}-card"
    elif [[ $vendor == "0x8086" ]]; then
      HAS_INTEL=true
      [[ -e /dev/dri/by-path/pci-${bdf}-card ]] && INTEL_CARD_PATH="/dev/dri/by-path/pci-${bdf}-card"
    fi
  done
}

resolve_aq_drm_path() {
  local by_path="$1"
  local link_path="$2"
  if [[ $link_path != *:* ]]; then
    printf '%s\n' "$link_path"
  else
    readlink -f "$by_path"
  fi
}

sync_gpu_dri_symlinks() {
  detect_gpu_profile
  local nvidia_link="$CONFIG_DIR/hypr/dri-nvidia"
  local intel_link="$CONFIG_DIR/hypr/dri-intel"
  rm -f "$nvidia_link" "$intel_link"

  if [[ $HAS_NVIDIA == true && ( $GPU_MODE == "nvidia" || $GPU_MODE == "hybrid" || $NVIDIA_IS_DISPLAY == true ) && -n $NVIDIA_CARD_PATH && $CONFIG_DIR != *:* ]]; then
    ln -sfn "$NVIDIA_CARD_PATH" "$nvidia_link"
    if [[ $HAS_INTEL == true && -n $INTEL_CARD_PATH ]]; then
      ln -sfn "$INTEL_CARD_PATH" "$intel_link"
    fi
  fi
}

render_gpu_env_conf() {
  detect_gpu_profile
  cat <<EOF
# Auto-generated by install.sh from /sys/bus/pci/devices GPU topology (mode: $GPU_MODE)
# Intel iGPU present: $HAS_INTEL | NVIDIA present: $HAS_NVIDIA | NVIDIA GSP: $NVIDIA_GSP | NVIDIA boot_vga: $NVIDIA_IS_DISPLAY
EOF

  if [[ $HAS_NVIDIA == true ]]; then
    if [[ $NVIDIA_GSP == false ]]; then
      printf 'env = NVD_BACKEND,egl\n'
    fi

    if [[ $GPU_MODE == "hybrid" && $HAS_INTEL == true && $NVIDIA_IS_DISPLAY == false ]]; then
      if [[ -n $NVIDIA_CARD_PATH && -n $INTEL_CARD_PATH ]]; then
        local nvidia_aq_path intel_aq_path
        nvidia_aq_path=$(resolve_aq_drm_path "$NVIDIA_CARD_PATH" "$CONFIG_DIR/hypr/dri-nvidia")
        intel_aq_path=$(resolve_aq_drm_path "$INTEL_CARD_PATH" "$CONFIG_DIR/hypr/dri-intel")
        printf '# Hybrid Intel + NVIDIA: Intel drives the compositor and eDP; NVIDIA remains available for explicit offload\n'
        printf '# Colon-free symlinks prevent Aquamarine from splitting /dev/dri/by-path/pci-* on ":"\n'
        printf 'env = AQ_DRM_DEVICES,%s:%s\n' "$intel_aq_path" "$nvidia_aq_path"
        printf '# Disable explicit fences for hybrid multi-GPU scanouts.\n'
        printf 'env = AQ_MGPU_NO_EXPLICIT,1\n'
      fi
      printf '# Keep GLX, Vulkan, and VA-API driver selection unset globally; select NVIDIA per application when needed.\n'
    elif [[ $GPU_MODE == "nvidia" || $NVIDIA_IS_DISPLAY == true || $HAS_INTEL == false ]]; then
      if [[ -n $NVIDIA_CARD_PATH ]]; then
        local nvidia_aq_path intel_aq_path
        nvidia_aq_path=$(resolve_aq_drm_path "$NVIDIA_CARD_PATH" "$CONFIG_DIR/hypr/dri-nvidia")
        if [[ $HAS_INTEL == true && -n $INTEL_CARD_PATH ]]; then
          intel_aq_path=$(resolve_aq_drm_path "$INTEL_CARD_PATH" "$CONFIG_DIR/hypr/dri-intel")
          printf '# NVIDIA primary; keep Intel secondary for eDP-1 scanout\n'
          printf '# Colon-free symlinks prevent Aquamarine from splitting /dev/dri/by-path/pci-* on ":"\n'
          printf 'env = AQ_DRM_DEVICES,%s:%s\n' "$nvidia_aq_path" "$intel_aq_path"
        else
          printf '# Colon-free symlink prevents Aquamarine from splitting /dev/dri/by-path/pci-* on ":"\n'
          printf 'env = AQ_DRM_DEVICES,%s\n' "$nvidia_aq_path"
        fi
      fi
      printf 'env = LIBVA_DRIVER_NAME,nvidia\n'
      printf 'env = __GLX_VENDOR_LIBRARY_NAME,nvidia\n'
      printf 'env = __NV_PRIME_RENDER_OFFLOAD,1\n'
      printf 'env = __VK_LAYER_NV_optimus,NVIDIA_only\n'
    else
      cat <<'EOF'
# Hybrid mode (display driven by iGPU, NVIDIA available for on-demand offload):
# Keeping LIBVA_DRIVER_NAME and __GLX_VENDOR_LIBRARY_NAME unset so Chromium iGPU video works.
EOF
    fi
  else
    printf '# No NVIDIA GPU detected; using default Mesa Wayland drivers.\n'
  fi
}

check_system_preflight() {
  if [[ -x $REPO_DIR/scripts/detect-system.sh ]]; then
    # shellcheck disable=SC1090
    eval "$("$REPO_DIR/scripts/detect-system.sh" --env)"
    log "================ Pre-flight Detection ================"
    "$REPO_DIR/scripts/detect-system.sh" --table | sed 's/^/[omarchy-ubuntu] /'
    log "======================================================"
    if [[ ${HAS_NVIDIA:-false} == true && ${NVIDIA_MODESET:-unknown} != "enabled" ]]; then
      MANUAL_ACTIONS+=("Enable nvidia_drm.modeset=1 in kernel parameters (GRUB / systemd-boot) and reboot.")
    fi
    return 0
  fi

  if [[ -r /etc/os-release ]]; then
    # shellcheck disable=SC1091
    source /etc/os-release
    log "Detected OS: ${PRETTY_NAME:-unknown}"
  fi
  detect_gpu_profile
  log "GPU summary: Intel=$HAS_INTEL NVIDIA=$HAS_NVIDIA (GSP=$NVIDIA_GSP, NVIDIA_display=$NVIDIA_IS_DISPLAY, mode=$GPU_MODE)"
}

install_nerd_font() {
  if fc-list : family 2>/dev/null | grep -qi 'JetBrainsMono Nerd Font'; then
    log "JetBrainsMono Nerd Font is already installed; skipping download."
    return 0
  fi

  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would download JetBrainsMono Nerd Font into $FONTS_DIR/JetBrainsMonoNerdFont"
    return 0
  fi

  command -v curl >/dev/null 2>&1 && command -v unzip >/dev/null 2>&1 || return 0

  log "Installing JetBrainsMono Nerd Font into $FONTS_DIR..."
  local tmp_zip
  tmp_zip=$(mktemp --suffix=.zip)
  if curl -fsSL --connect-timeout 10 --max-time 60 \
    "https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.zip" \
    -o "$tmp_zip"; then
    mkdir -p "$FONTS_DIR/JetBrainsMonoNerdFont"
    unzip -oq "$tmp_zip" '*.ttf' -d "$FONTS_DIR/JetBrainsMonoNerdFont" || true
    fix_user_ownership "$FONTS_DIR"
  else
    warn "Could not download JetBrainsMono Nerd Font (offline?); Ghostty/Waybar will fall back to JetBrains Mono + omarchy.ttf."
  fi
  rm -f "$tmp_zip"
}

install_apple_cursor() {
  local icons_dir="${XDG_DATA_HOME:-$TARGET_HOME/.local/share}/icons"

  if [[ ! -d $icons_dir/macOS/cursors ]]; then
    if [[ $DRY_RUN == true ]]; then
      log "[dry-run] Would download ful1e5/apple_cursor (macOS) into $icons_dir/macOS"
      return 0
    fi

    if command -v curl >/dev/null 2>&1 && command -v tar >/dev/null 2>&1; then
      log "Installing Apple (macOS) cursor theme into $icons_dir..."
      local tmp_tar
      tmp_tar=$(mktemp --suffix=.tar.xz)
      if curl -fsSL --connect-timeout 10 --max-time 60 \
        "https://github.com/ful1e5/apple_cursor/releases/latest/download/macOS.tar.xz" \
        -o "$tmp_tar"; then
        mkdir -p "$icons_dir"
        tar -xJf "$tmp_tar" -C "$icons_dir" || warn "Failed to extract macOS.tar.xz"
      else
        warn "Could not download ful1e5/apple_cursor (offline?); cursor will fall back to system default."
      fi
      rm -f "$tmp_tar"
    fi
  fi

  if [[ $DRY_RUN == false && -d $icons_dir/macOS ]]; then
    mkdir -p "$icons_dir/default" "$TARGET_HOME/.icons"
    printf '[Icon Theme]\nInherits=macOS\n' > "$icons_dir/default/index.theme"
    ln -sfn "$icons_dir/macOS" "$TARGET_HOME/.icons/macOS"
    ln -sfn "$icons_dir/default" "$TARGET_HOME/.icons/default"
    [[ -d $icons_dir/macOS-White ]] && ln -sfn "$icons_dir/macOS-White" "$TARGET_HOME/.icons/macOS-White"
    fix_user_ownership "$icons_dir" "$TARGET_HOME/.icons"
  fi
}

install_mpvpaper() {
  command -v mpvpaper >/dev/null 2>&1 && return 0

  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would clone and build mpvpaper into /usr/local/bin/mpvpaper"
    return 0
  fi

  if ! { command -v git >/dev/null 2>&1 && command -v meson >/dev/null 2>&1 && command -v ninja >/dev/null 2>&1; }; then
    warn "git/meson/ninja unavailable; skipping mpvpaper source build."
    return 0
  fi

  log "Building mpvpaper from source (not packaged in Ubuntu apt)..."
  local mpv_tmp
  mpv_tmp=$(mktemp -d)
  if git clone --depth=1 https://github.com/GhostNaN/mpvpaper.git "$mpv_tmp/src" &&
    meson setup "$mpv_tmp/build" "$mpv_tmp/src" --prefix=/usr/local &&
    ninja -C "$mpv_tmp/build" &&
    run_as_root ninja -C "$mpv_tmp/build" install; then
    log "Installed mpvpaper to /usr/local/bin/mpvpaper"
  else
    warn "Could not build mpvpaper (offline or missing dev headers?); animated wallpapers will fall back to ffmpeg + swaybg."
  fi
  rm -rf "$mpv_tmp"
}

install_packages() {
  if [[ $SKIP_PACKAGES == true ]]; then
    log "Skipping apt package installation (--skip-packages)"
    return 0
  fi

  if [[ $DRY_RUN == false ]] && command -v apt-get >/dev/null 2>&1; then
    run_as_root apt-get update || warn "apt-get update returned non-zero; continuing with cached package metadata."
  fi

  local pkg status installable=() unavailable=()
  for pkg in "${UBUNTU_PACKAGES[@]}"; do
    # Only install nvidia-vaapi-driver when an NVIDIA GPU is detected
    if [[ $pkg == "nvidia-vaapi-driver" && ${HAS_NVIDIA:-false} != true ]]; then
      continue
    fi
    # Handle rofi vs rofi-wayland across Ubuntu releases
    if [[ $pkg == "rofi" ]] && command -v apt-cache >/dev/null 2>&1; then
      if ! apt-cache show rofi >/dev/null 2>&1 && apt-cache show rofi-wayland >/dev/null 2>&1; then
        pkg="rofi-wayland"
      fi
    fi
    status=$(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true)
    [[ $status == "install ok installed" ]] && continue
    if command -v apt-cache >/dev/null 2>&1 && apt-cache show "$pkg" >/dev/null 2>&1; then
      installable+=("$pkg")
    else
      unavailable+=("$pkg")
    fi
  done

  if (( ${#unavailable[@]} > 0 )); then
    warn "Optional/unavailable packages in this Ubuntu release (skipping): ${unavailable[*]}"
    SKIPPED_PACKAGES+=("${unavailable[@]}")
  fi

  if (( ${#installable[@]} == 0 )); then
    log "All available Ubuntu packages are already installed."
  elif [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would run: apt-get install -y ${installable[*]}"
  else
    log "Installing Ubuntu packages (${#installable[@]}): ${installable[*]}"
    if ! run_as_root apt-get install -y "${installable[@]}"; then
      warn "Batch apt install had errors; retrying individually to keep install resilient..."
      local p
      for p in "${installable[@]}"; do
        if ! run_as_root apt-get install -y "$p" >/dev/null 2>&1; then
          warn "Skipped package: $p"
          SKIPPED_PACKAGES+=("$p")
        fi
      done
    fi
    INSTALLED_COMPONENTS+=("apt-packages")
  fi

  if command -v ghostty >/dev/null 2>&1; then
    INSTALLED_COMPONENTS+=("ghostty")
  elif [[ $DRY_RUN == false ]]; then
    warn "ghostty not available via apt on this release; TERMINAL fallback will pick an installed terminal."
    SKIPPED_PACKAGES+=("ghostty")
  fi

  install_nerd_font
  install_apple_cursor
  install_mpvpaper
}

backup_if_needed() {
  local src="$1"
  local dst="$2"
  local rel="${dst#"$CONFIG_DIR"/}"
  local needs_backup=false

  [[ -e $dst || -L $dst ]] || return 0

  if [[ -d $src && -d $dst && ! -L $dst ]]; then
    if [[ ! -f $dst/.omarchy-ubuntu-managed ]]; then
      needs_backup=true
    else
      local file rel_file
      while IFS= read -r -d '' file; do
        rel_file="${file#"$src"/}"
        case "$rel_file" in
          gpu-env.conf | bindings/active-region.conf | bindings/active-jis.conf | */__pycache__/* | __pycache__/*) continue ;;
        esac
        if [[ ! -f $dst/$rel_file ]] || ! cmp -s "$file" "$dst/$rel_file"; then
          needs_backup=true
          break
        fi
      done < <(find "$src" -type f -print0)
    fi
  elif [[ -f $src && -f $dst && ! -L $dst ]]; then
    if ! cmp -s "$src" "$dst"; then
      needs_backup=true
    fi
  else
    needs_backup=true
  fi

  [[ $needs_backup == true ]] || return 0

  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would back up $dst -> $BACKUP_ROOT/$rel"
    return 0
  fi

  mkdir -p "$(dirname "$BACKUP_ROOT/$rel")"
  cp -a "$dst" "$BACKUP_ROOT/$rel"
  BACKUP_CREATED=true
}

sync_dir() {
  local src="$1"
  local dst="$2"
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would sync $src -> $dst"
    return 0
  fi
  mkdir -p "$dst"
  # Remove stale root-owned __pycache__ from older installs so cp -a never hits EACCES
  find "$dst" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
  cp -a "$src/." "$dst/"
  : >"$dst/.omarchy-ubuntu-managed"
}

sync_file() {
  local src="$1"
  local dst="$2"
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would copy $src -> $dst"
    return 0
  fi
  mkdir -p "$(dirname "$dst")"
  cp -a "$src" "$dst"
}

deploy_files() {
  local app
  local apps=(hypr waybar mako ghostty fish fastfetch rofi swayosd btop)

  # Preserve user-local overrides across deploys
  local preserve_local="" preserve_monitors=""
  [[ -f $CONFIG_DIR/hypr/local.conf ]] && preserve_local="$(<"$CONFIG_DIR/hypr/local.conf")"
  [[ -f $CONFIG_DIR/hypr/monitors.local.conf ]] && preserve_monitors="$(<"$CONFIG_DIR/hypr/monitors.local.conf")"

  for app in "${apps[@]}"; do
    backup_if_needed "$REPO_DIR/config/$app" "$CONFIG_DIR/$app"
    sync_dir "$REPO_DIR/config/$app" "$CONFIG_DIR/$app"
  done

  if [[ $DRY_RUN == false ]]; then
    [[ -n $preserve_local ]] && printf '%s\n' "$preserve_local" >"$CONFIG_DIR/hypr/local.conf"
    [[ -n $preserve_monitors ]] && printf '%s\n' "$preserve_monitors" >"$CONFIG_DIR/hypr/monitors.local.conf"
  fi

  if [[ -f $REPO_DIR/config/starship.toml ]]; then
    backup_if_needed "$REPO_DIR/config/starship.toml" "$CONFIG_DIR/starship.toml"
    sync_file "$REPO_DIR/config/starship.toml" "$CONFIG_DIR/starship.toml"
  fi

  backup_if_needed \
    "$REPO_DIR/config/xdg-desktop-portal/hyprland-portals.conf" \
    "$CONFIG_DIR/xdg-desktop-portal/hyprland-portals.conf"
  sync_file \
    "$REPO_DIR/config/xdg-desktop-portal/hyprland-portals.conf" \
    "$CONFIG_DIR/xdg-desktop-portal/hyprland-portals.conf"

  # Generate machine-specific overrides in ~/.config/hypr/generated/*.conf
  if [[ -x $REPO_DIR/scripts/generate-hw-config.sh ]]; then
    if [[ $DRY_RUN == true ]]; then
      "$REPO_DIR/scripts/generate-hw-config.sh" --config-dir "$CONFIG_DIR" --gpu "$GPU_MODE" --dry-run
    else
      "$REPO_DIR/scripts/generate-hw-config.sh" --config-dir "$CONFIG_DIR" --gpu "$GPU_MODE"
      INSTALLED_COMPONENTS+=("hw-config-generated")
    fi
  elif [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would update DRM symlinks and write $CONFIG_DIR/hypr/gpu-env.conf"
  else
    sync_gpu_dri_symlinks
    render_gpu_env_conf >"$CONFIG_DIR/hypr/gpu-env.conf"
  fi

  # Ensure Hyprland toggle & workspace-layout include files exist
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would ensure $STATE_DIR/toggles/hypr/active.conf and $STATE_DIR/workspace-layouts/active.conf"
  else
    mkdir -p "$STATE_DIR/toggles/hypr" "$STATE_DIR/workspace-layouts"
    [[ -f $STATE_DIR/toggles/hypr/active.conf ]] || : >"$STATE_DIR/toggles/hypr/active.conf"
    [[ -f $STATE_DIR/workspace-layouts/active.conf ]] || : >"$STATE_DIR/workspace-layouts/active.conf"
  fi

  # Seed Voxtype config and default dictation backend if missing
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would seed $CONFIG_DIR/voxtype/config.toml and $CONFIG_DIR/omarchy/defaults/dictation (if missing)"
  else
    if [[ -f $REPO_DIR/config/voxtype/config.toml && ! -f $CONFIG_DIR/voxtype/config.toml ]]; then
      sync_file "$REPO_DIR/config/voxtype/config.toml" "$CONFIG_DIR/voxtype/config.toml"
    fi
    mkdir -p "$CONFIG_DIR/omarchy/defaults"
    [[ -f $CONFIG_DIR/omarchy/defaults/dictation ]] || printf 'voxtype\n' >"$CONFIG_DIR/omarchy/defaults/dictation"
  fi

  # Configure region & JIS binding packs
  local target_region="$EXPLICIT_REGION"
  if [[ -z $target_region ]]; then
    if [[ -f $STATE_DIR/current/region ]]; then
      target_region=$(<"$STATE_DIR/current/region")
    else
      target_region="$DEFAULT_REGION"
    fi
  fi
  local target_jis="$EXPLICIT_JIS"
  if [[ -z $target_jis ]]; then
    if [[ -f $STATE_DIR/current/jis && $(<"$STATE_DIR/current/jis") == "true" ]]; then
      target_jis="true"
    else
      target_jis="false"
    fi
  fi
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would configure binding pack: region=$target_region, jis=$target_jis"
  elif [[ -x $CONFIG_DIR/hypr/bindings/switch-region.sh ]]; then
    "$CONFIG_DIR/hypr/bindings/switch-region.sh" \
      --region "$target_region" \
      --jis "$([[ $target_jis == true ]] && echo on || echo off)"
  fi

  # Install Omarchy Ubuntu runtime data (themes, templates, toggles, icons, assets, bin)
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would deploy themes, templates, toggles, icons, assets, and bin to $DATA_DIR"
    log "[dry-run] Would symlink bin/omarchy-* into $BIN_DIR"
  else
    mkdir -p "$DATA_DIR" "$BIN_DIR" "$FONTS_DIR"
    rm -rf "$DATA_DIR/themes" "$DATA_DIR/templates" "$DATA_DIR/toggles" "$DATA_DIR/icons" "$DATA_DIR/assets" "$DATA_DIR/bin" "$DATA_DIR/default" "$DATA_DIR/shell" "$DATA_DIR/config"
    cp -a "$REPO_DIR/config/quickshell" "$DATA_DIR/shell"
    mkdir -p "$DATA_DIR/config/omarchy"
    cp -a "$REPO_DIR/config/omarchy/shell.json" "$DATA_DIR/config/omarchy/shell.json"
    cp -a "$REPO_DIR/themes" "$DATA_DIR/themes"
    cp -a "$REPO_DIR/templates" "$DATA_DIR/templates"
    cp -a "$REPO_DIR/toggles" "$DATA_DIR/toggles"
    [[ -d $REPO_DIR/icons ]] && cp -a "$REPO_DIR/icons" "$DATA_DIR/icons"
    [[ -d $REPO_DIR/assets ]] && cp -a "$REPO_DIR/assets" "$DATA_DIR/assets"
    [[ -d $REPO_DIR/default ]] && cp -a "$REPO_DIR/default" "$DATA_DIR/default"
    [[ -d $REPO_DIR/scripts ]] && rm -rf "$DATA_DIR/scripts" && cp -a "$REPO_DIR/scripts" "$DATA_DIR/scripts" && chmod +x "$DATA_DIR"/scripts/*
    cp -a "$REPO_DIR/bin" "$DATA_DIR/bin"
    chmod +x "$DATA_DIR"/bin/*
    INSTALLED_COMPONENTS+=("configs" "themes" "icons" "bin-scripts")

    # Wire Omarchy bash environment (prompt, aliases, functions, inputrc) into ~/.bashrc once
    if [[ -f $DATA_DIR/default/bash/rc ]]; then
      local bashrc="$TARGET_HOME/.bashrc"
      touch "$bashrc"
      if ! grep -qF '# >>> omarchy-ubuntu bash >>>' "$bashrc"; then
        cat >> "$bashrc" <<'EOF'

# >>> omarchy-ubuntu bash >>>
if [[ -f "$HOME/.local/share/omarchy-ubuntu/default/bash/rc" ]]; then
  export OMARCHY_PATH="$HOME/.local/share/omarchy-ubuntu"
  source "$OMARCHY_PATH/default/bash/rc"
fi
# <<< omarchy-ubuntu bash <<<
EOF
      fi
      fix_user_ownership "$bashrc"
    fi

    local script name
    for script in "$DATA_DIR"/bin/*; do
      [[ -f $script ]] || continue
      name=$(basename "$script")
      ln -sfn "$script" "$BIN_DIR/$name"
    done

    # Install Omarchy glyph font
    if [[ ! -f $FONTS_DIR/omarchy.ttf ]] || ! cmp -s "$REPO_DIR/assets/fonts/omarchy.ttf" "$FONTS_DIR/omarchy.ttf"; then
      cp -a "$REPO_DIR/assets/fonts/omarchy.ttf" "$FONTS_DIR/omarchy.ttf"
      if command -v fc-cache >/dev/null 2>&1; then
        fc-cache -f "$FONTS_DIR" >/dev/null 2>&1 || true
      fi
    fi

    fix_user_ownership "$CONFIG_DIR" "$DATA_DIR" "$BIN_DIR" "$STATE_DIR" "$FONTS_DIR"
  fi

  if [[ $BACKUP_CREATED == true ]]; then
    log "Backed up existing configs to: $BACKUP_ROOT"
  fi
}

apply_initial_theme() {
  local target_theme="$EXPLICIT_THEME"
  if [[ -z $target_theme ]]; then
    if [[ -f $STATE_DIR/current/theme.name ]]; then
      target_theme=$(<"$STATE_DIR/current/theme.name")
    else
      target_theme="$DEFAULT_THEME"
    fi
  fi

  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would apply theme '$target_theme' (headless)"
    return 0
  fi

  log "Applying theme '$target_theme'..."
  OMARCHY_PATH="$DATA_DIR" OMARCHY_THEME_HEADLESS=1 "$DATA_DIR/bin/omarchy-theme-set" "$target_theme"
  fix_user_ownership "$CONFIG_DIR" "$STATE_DIR" "$TARGET_HOME/.local/share/icons"
}

verify_installation() {
  local errors=0 warnings=0

  log "Running verification checks..."

  local required_configs=(
    "$CONFIG_DIR/hypr/hyprland.conf"
    "$CONFIG_DIR/hypr/envs.conf"
    "$CONFIG_DIR/hypr/gpu-env.conf"
    "$CONFIG_DIR/hypr/monitors.conf"
    "$CONFIG_DIR/hypr/input.conf"
    "$CONFIG_DIR/hypr/looknfeel.conf"
    "$CONFIG_DIR/hypr/windows.conf"
    "$CONFIG_DIR/hypr/bindings.conf"
    "$CONFIG_DIR/hypr/plugins.conf"
    "$CONFIG_DIR/hypr/bindings/input-method.conf"
    "$CONFIG_DIR/hypr/bindings/active-region.conf"
    "$CONFIG_DIR/hypr/bindings/active-jis.conf"
    "$CONFIG_DIR/hypr/bindings/jis.conf"
    "$CONFIG_DIR/hypr/bindings/regions/global.conf"
    "$CONFIG_DIR/hypr/bindings/regions/cn.conf"
    "$CONFIG_DIR/hypr/autostart.conf"
    "$CONFIG_DIR/hypr/hyprlock.conf"
    "$CONFIG_DIR/hypr/hypridle.conf"
    "$CONFIG_DIR/waybar/config.jsonc"
    "$CONFIG_DIR/waybar/style.css"
    "$CONFIG_DIR/mako/config"
    "$CONFIG_DIR/ghostty/config"
    "$CONFIG_DIR/rofi/config.rasi"
    "$CONFIG_DIR/swayosd/config.toml"
    "$CONFIG_DIR/swayosd/style.css"
    "$CONFIG_DIR/btop/btop.conf"
    "$CONFIG_DIR/voxtype/config.toml"
    "$CONFIG_DIR/xdg-desktop-portal/hyprland-portals.conf"
  )

  local f
  for f in "${required_configs[@]}"; do
    if [[ ! -f $f ]]; then
      err "Missing config file: $f"
      (( ++errors ))
    fi
  done

  # Verify rendered theme files and ensure zero unresolved {{ ... }} tokens
  local theme_files=(
    "$STATE_DIR/current/theme/hyprland.conf"
    "$STATE_DIR/current/theme/waybar.css"
    "$STATE_DIR/current/theme/mako.conf"
    "$STATE_DIR/current/theme/rofi.rasi"
    "$STATE_DIR/current/theme/ghostty.conf"
    "$STATE_DIR/current/theme/swayosd.css"
    "$STATE_DIR/current/theme/hyprlock.conf"
    "$STATE_DIR/current/theme/btop.theme"
  )

  for f in "${theme_files[@]}"; do
    if [[ ! -f $f ]]; then
      err "Missing rendered theme file: $f"
      (( ++errors ))
    elif grep -qE '\{\{[[:space:]]*[^}]+[[:space:]]*\}\}' "$f"; then
      err "Unresolved template placeholder in: $f"
      (( ++errors ))
    fi
  done

  # Verify script executability & syntax without generating __pycache__
  local script first_line
  for script in "$DATA_DIR"/bin/*; do
    [[ -f $script ]] || continue
    if [[ ! -x $script ]]; then
      err "Script not executable: $script"
      (( ++errors ))
    fi
    first_line=$(head -n1 "$script" 2>/dev/null || true)
    if [[ $first_line == *python* ]]; then
      if command -v python3 >/dev/null 2>&1 && ! python3 -c 'import ast, sys; ast.parse(open(sys.argv[1], "rb").read(), sys.argv[1])' "$script"; then
        err "Python syntax error in: $script"
        (( ++errors ))
      fi
    elif ! bash -n "$script"; then
      err "Bash syntax error in: $script"
      (( ++errors ))
    fi
  done

  if command -v python3 >/dev/null 2>&1 && [[ -d $CONFIG_DIR/waybar/scripts ]]; then
    local pyfile
    for pyfile in "$CONFIG_DIR"/waybar/scripts/*.py; do
      [[ -f $pyfile ]] || continue
      if ! python3 -c 'import ast, sys; ast.parse(open(sys.argv[1], "rb").read(), sys.argv[1])' "$pyfile"; then
        err "Python syntax error in: $pyfile"
        (( ++errors ))
      fi
    done
  fi

  # Validate Waybar JSONC & Voxtype TOML
  if command -v python3 >/dev/null 2>&1; then
    if ! python3 -c "import json, sys; json.load(open(sys.argv[1]))" "$CONFIG_DIR/waybar/config.jsonc"; then
      err "Invalid JSON in $CONFIG_DIR/waybar/config.jsonc"
      (( ++errors ))
    fi
    if ! python3 -c "import tomllib, sys; tomllib.load(open(sys.argv[1], 'rb'))" "$CONFIG_DIR/voxtype/config.toml"; then
      err "Invalid TOML in $CONFIG_DIR/voxtype/config.toml"
      (( ++errors ))
    fi
  fi

  # Validate AQ_DRM_DEVICES paths (Aquamarine splits on ':', so each entry must resolve directly to a DRM char device)
  local aq_line aq_val dev
  while IFS= read -r aq_line; do
    if [[ $aq_line =~ ^[[:space:]]*env[[:space:]]*=[[:space:]]*AQ_DRM_DEVICES[[:space:]]*,[[:space:]]*(.+)$ ]]; then
      aq_val="${BASH_REMATCH[1]}"
      aq_val="${aq_val%%#*}"
      aq_val="${aq_val%"${aq_val##*[![:space:]]}"}"
      if [[ -z $aq_val ]]; then
        err "Empty AQ_DRM_DEVICES value in $CONFIG_DIR/hypr/gpu-env.conf"
        (( ++errors ))
        continue
      fi
      local -a aq_devs=()
      IFS=':' read -r -a aq_devs <<<"$aq_val"
      for dev in "${aq_devs[@]}"; do
        if [[ -z $dev || ! -e $dev || ! -c $dev ]]; then
          err "Invalid AQ_DRM_DEVICES entry '$dev' in $CONFIG_DIR/hypr/gpu-env.conf (paths must not contain ':' and must resolve to a DRM device)"
          (( ++errors ))
        fi
      done
    fi
  done < <(grep -E '^[[:space:]]*env[[:space:]]*=[[:space:]]*AQ_DRM_DEVICES[[:space:]]*,' "$CONFIG_DIR/hypr/gpu-env.conf" 2>/dev/null || true)

  # Verify Hyprland config syntax as TARGET_USER with a valid XDG_RUNTIME_DIR
  if command -v Hyprland >/dev/null 2>&1; then
    local verify_runtime_dir="" created_runtime_dir=false
    if [[ -z ${XDG_RUNTIME_DIR:-} || ! -d ${XDG_RUNTIME_DIR:-} ]]; then
      verify_runtime_dir=$(mktemp -d)
      chmod 700 "$verify_runtime_dir"
      created_runtime_dir=true
    else
      verify_runtime_dir="$XDG_RUNTIME_DIR"
    fi
    local hypr_verify_cmd=(env HOME="$TARGET_HOME" XDG_RUNTIME_DIR="$verify_runtime_dir" Hyprland --verify-config -c "$CONFIG_DIR/hypr/hyprland.conf")
    if [[ ${EUID:-$(id -u)} -eq 0 && -n ${SUDO_USER:-} && ${SUDO_USER} != "root" ]]; then
      [[ $created_runtime_dir == true ]] && chown "$TARGET_USER:$TARGET_GROUP" "$verify_runtime_dir"
      hypr_verify_cmd=(sudo -u "$TARGET_USER" "${hypr_verify_cmd[@]}")
    elif [[ ${EUID:-$(id -u)} -eq 0 ]]; then
      hypr_verify_cmd+=(--i-am-really-stupid)
    fi
    if "${hypr_verify_cmd[@]}" >/dev/null 2>&1; then
      log "PASS: Hyprland --verify-config succeeded"
    else
      err "Hyprland --verify-config failed on $CONFIG_DIR/hypr/hyprland.conf"
      "${hypr_verify_cmd[@]}" || true
      (( ++errors ))
    fi
    [[ $created_runtime_dir == true ]] && rm -rf "$verify_runtime_dir"
  else
    warn "Hyprland binary not installed yet; skipped live Hyprland --verify-config check"
    (( ++warnings ))
  fi

  # Check runtime tools
  local tools=(Hyprland hyprctl waybar mako makoctl ghostty fish fzf nautilus rofi swaybg hyprlock hypridle hyprpicker swayosd-server grim slurp wl-copy cliphist jq wf-recorder tesseract zbarimg ffmpeg)
  local missing_tools=() t
  for t in "${tools[@]}"; do
    command -v "$t" >/dev/null 2>&1 || missing_tools+=("$t")
  done
  if (( ${#missing_tools[@]} > 0 )); then
    warn "Missing desktop binaries (install Ubuntu packages via ./install.sh): ${missing_tools[*]}"
    (( ++warnings ))
  else
    log "PASS: All desktop binaries present in PATH"
  fi

  if (( errors > 0 )); then
    err "Verification failed with $errors error(s) and $warnings warning(s)."
    return 1
  fi

  log "Verification complete: 0 errors, $warnings warning(s)."
  return 0
}

configure_gtk_cursor() {
  local ini
  for ini in "$CONFIG_DIR/gtk-3.0/settings.ini" "$CONFIG_DIR/gtk-4.0/settings.ini"; do
    mkdir -p "$(dirname "$ini")"
    if [[ ! -f $ini ]]; then
      printf '[Settings]\ngtk-cursor-theme-name=macOS\ngtk-cursor-theme-size=24\n' > "$ini"
      continue
    fi
    if grep -q '^gtk-cursor-theme-name=' "$ini"; then
      sed -i 's/^gtk-cursor-theme-name=.*/gtk-cursor-theme-name=macOS/' "$ini"
    else
      printf 'gtk-cursor-theme-name=macOS\n' >> "$ini"
    fi
    if grep -q '^gtk-cursor-theme-size=' "$ini"; then
      sed -i 's/^gtk-cursor-theme-size=.*/gtk-cursor-theme-size=24/' "$ini"
    else
      printf 'gtk-cursor-theme-size=24\n' >> "$ini"
    fi
  done
  fix_user_ownership "$CONFIG_DIR/gtk-3.0" "$CONFIG_DIR/gtk-4.0"
}

configure_desktop_defaults() {
  configure_gtk_cursor

  if command -v gsettings >/dev/null 2>&1; then
    local gsettings_cmd=(gsettings)
    if [[ ${EUID:-$(id -u)} -eq 0 && -n ${SUDO_USER:-} && ${SUDO_USER} != "root" ]]; then
      gsettings_cmd=(sudo -u "$TARGET_USER" gsettings)
    fi
    "${gsettings_cmd[@]}" set org.gnome.desktop.interface cursor-theme 'macOS' 2>/dev/null || true
    "${gsettings_cmd[@]}" set org.gnome.desktop.interface cursor-size 24 2>/dev/null || true
    "${gsettings_cmd[@]}" set org.gnome.desktop.peripherals.touchpad natural-scroll false 2>/dev/null || true
    "${gsettings_cmd[@]}" set org.gnome.desktop.peripherals.mouse natural-scroll false 2>/dev/null || true
  fi

  if command -v xdg-mime >/dev/null 2>&1; then
    local xdg_cmd=(xdg-mime)
    if [[ ${EUID:-$(id -u)} -eq 0 && -n ${SUDO_USER:-} && ${SUDO_USER} != "root" ]]; then
      xdg_cmd=(sudo -u "$TARGET_USER" HOME="$TARGET_HOME" xdg-mime)
    fi
    if command -v nautilus >/dev/null 2>&1; then
      "${xdg_cmd[@]}" default org.gnome.Nautilus.desktop inode/directory 2>/dev/null || true
    fi
    if command -v loupe >/dev/null 2>&1; then
      "${xdg_cmd[@]}" default org.gnome.Loupe.desktop image/apng image/bmp image/gif image/jp2 image/jpeg image/png image/qoi image/tiff image/vnd.microsoft.icon image/webp image/x-dds image/x-exr image/x-portable-anymap image/x-portable-bitmap image/x-portable-graymap image/x-portable-pixmap image/x-tga image/x-win-bitmap image/x-xbitmap image/x-xpixmap image/svg+xml image/svg+xml-compressed image/avif image/heic image/jxl 2>/dev/null || true
    fi
  fi

  # Install portable Wayland session entry when running with privileges
  if [[ -f $REPO_DIR/scripts/omarchy-hyprland-session && -f $REPO_DIR/applications/wayland-sessions/omarchy-hyprland.desktop ]]; then
    if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
      install -m 755 "$REPO_DIR/scripts/omarchy-hyprland-session" /usr/local/bin/omarchy-hyprland-session
      install -d /usr/share/wayland-sessions
      install -m 644 "$REPO_DIR/applications/wayland-sessions/omarchy-hyprland.desktop" /usr/share/wayland-sessions/omarchy-hyprland.desktop
      INSTALLED_COMPONENTS+=("wayland-session")
    else
      MANUAL_ACTIONS+=("Optional: install display manager session with 'sudo install -m755 scripts/omarchy-hyprland-session /usr/local/bin/ && sudo install -m644 applications/wayland-sessions/omarchy-hyprland.desktop /usr/share/wayland-sessions/'.")
    fi
  fi

  # Enable Bluetooth service cleanly without failing non-interactively
  if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files bluetooth.service >/dev/null 2>&1; then
    if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
      systemctl enable --now bluetooth.service >/dev/null 2>&1 || true
    elif ! systemctl is-enabled --quiet bluetooth.service 2>/dev/null; then
      warn "bluetooth.service is not enabled; run 'sudo systemctl enable --now bluetooth.service' to enable Bluetooth."
    fi
  fi

  # Refresh font & icon caches for app launchers (dpkg/Snap/Flatpak)
  if command -v fc-cache >/dev/null 2>&1; then
    fc-cache -f "$FONTS_DIR" >/dev/null 2>&1 || true
  fi
  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    local icon_dir
    for icon_dir in "$TARGET_HOME/.local/share/icons/hicolor" /usr/share/icons/hicolor; do
      if [[ -d $icon_dir && -w $icon_dir ]]; then
        gtk-update-icon-cache -f -t "$icon_dir" >/dev/null 2>&1 || true
      fi
    done
  fi
}

uninstall_restore() {
  local base_dir="${XDG_STATE_HOME:-$TARGET_HOME/.local/state}/omarchy-ubuntu/backups"
  [[ -d $base_dir ]] || base_dir="$LEGACY_BACKUP_DIR"
  if [[ ! -d $base_dir ]]; then
    err "No backup directory found at $base_dir"
    return 1
  fi
  local latest
  latest=$(find "$base_dir" -mindepth 1 -maxdepth 1 -type d | sort | tail -n1)
  if [[ -z $latest ]]; then
    err "No timestamped backups found in $base_dir"
    return 1
  fi
  log "Latest backup: $latest"
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would restore contents of $latest -> $CONFIG_DIR/"
    return 0
  fi
  if [[ $ASSUME_YES == false ]]; then
    read -r -p "Restore backup '$latest' into '$CONFIG_DIR'? [y/N] " reply
    [[ $reply =~ ^[Yy]$ ]] || { log "Uninstall cancelled."; return 0; }
  fi
  cp -a "$latest/." "$CONFIG_DIR/"
  fix_user_ownership "$CONFIG_DIR"
  log "Restored backup from $latest into $CONFIG_DIR"
}

print_summary() {
  log "================ Post-Install Summary ================"
  if (( ${#INSTALLED_COMPONENTS[@]} > 0 )); then
    log "Succeeded : ${INSTALLED_COMPONENTS[*]}"
  fi
  if (( ${#SKIPPED_PACKAGES[@]} > 0 )); then
    log "Skipped   : ${SKIPPED_PACKAGES[*]}"
  fi
  if (( ${#MANUAL_ACTIONS[@]} > 0 )); then
    log "Manual actions:"
    local act
    for act in "${MANUAL_ACTIONS[@]}"; do
      log "  - $act"
    done
  fi
  log "Select 'Omarchy (Hyprland)' or 'Hyprland' at your display manager (GDM/SDDM/LightDM)."
  log "======================================================"
}

main() {
  if [[ $UNINSTALL == true ]]; then
    uninstall_restore
    exit $?
  fi

  check_system_preflight

  if [[ $VERIFY_ONLY == true ]]; then
    verify_installation
    exit $?
  fi

  install_packages
  deploy_files
  apply_initial_theme

  if [[ $DRY_RUN == false ]]; then
    configure_desktop_defaults
    verify_installation
    print_summary
  else
    log "Dry-run complete (no files modified)."
  fi
}

main "$@"
