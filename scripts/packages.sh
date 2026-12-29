#!/bin/bash
# Package lists and apt logic. Sourced by install.sh after detect_all.
# shellcheck disable=SC2034  # variables are read by the scripts that source this file

# Without these the desktop does not start or is unusable.
CORE_PACKAGES=(hyprland waybar rofi mako-notifier swaybg wl-clipboard grim slurp jq python3
  xdg-desktop-portal-hyprland xdg-desktop-portal-gtk pipewire-bin libnotify-bin)

OPTIONAL_PACKAGES=(hyprland-plugin-hyprbars hyprland-plugin-hyprscrolling hyprlock hypridle
  hyprpicker hyprpolkitagent ghostty quickshell fish starship swayosd cliphist wf-recorder
  tesseract-ocr tesseract-ocr-eng ffmpeg v4l-utils zbar-tools whisper.cpp wtype ydotool
  brightnessctl playerctl pamixer pavucontrol pulseaudio-utils network-manager-applet blueman
  python3-gi gir1.2-gtk-4.0 imagemagick librsvg2-bin gtk-update-icon-cache mpv eject git
  fastfetch btop fzf nautilus loupe curl unzip pciutils fonts-jetbrains-mono
  fonts-font-awesome fonts-noto-color-emoji)

# Only needed to build mpvpaper.
BUILD_PACKAGES=(libmpv-dev libwayland-dev wayland-protocols meson build-essential pkg-config
  libegl-dev ninja-build)

# Where to get a package when this release does not ship it.
declare -A PACKAGE_HINT=(
  [hyprland]="Ubuntu 24.04-25.10: rerun with --enable-ppa (third party: ppa:cppiber/hyprland)"
  [hyprlock]="same PPA as hyprland" [hypridle]="same PPA as hyprland"
  [hyprpicker]="same PPA as hyprland" [hyprpolkitagent]="same PPA as hyprland"
  [ghostty]="see https://ghostty.org/docs/install/binary" [quickshell]="optional; Waybar is the default"
  [swayosd]="optional; volume/brightness keys work without the overlay"
  [hyprland-plugin-hyprscrolling]="not needed on Hyprland 0.54+ (built in)"
  [starship]="see https://starship.rs" [whisper.cpp]="voice dictation stays off"
)

gpu_packages() {
  local v
  for v in "${GPU_VENDOR[@]}"; do
    case $v in
      intel) [[ $ARCH == x86_64 ]] && printf '%s\n' intel-media-va-driver i965-va-driver ;;
      amd) echo mesa-va-drivers ;;
      nvidia) echo nvidia-vaapi-driver ;;
    esac
  done
  return 0
}

pkg_installed() { [[ $(dpkg-query -W -f='${Status}' "$1" 2>/dev/null) == "install ok installed" ]]; }
pkg_candidate() { apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/ && $2 != "(none)" {print $2}'; }

PKG_UNAVAILABLE=()
PKG_FAILED=()

install_packages() {
  local pkg wanted=() missing=()
  wanted=("${CORE_PACKAGES[@]}" "${OPTIONAL_PACKAGES[@]}")
  command -v mpvpaper >/dev/null 2>&1 || wanted+=("${BUILD_PACKAGES[@]}")
  mapfile -t -O "${#wanted[@]}" wanted < <(gpu_packages)

  if [[ $DRY_RUN == false ]]; then
    run_as_root apt-get update || warn "apt-get update reported errors; using the existing index"
  fi
  for pkg in "${wanted[@]}"; do
    # Some derivatives only ship the Wayland build under its old name.
    [[ $pkg == rofi && -z $(pkg_candidate rofi) && -n $(pkg_candidate rofi-wayland) ]] && pkg=rofi-wayland
    pkg_installed "$pkg" && continue
    if [[ -n $(pkg_candidate "$pkg") ]]; then missing+=("$pkg"); else PKG_UNAVAILABLE+=("$pkg"); fi
  done
  if ((${#missing[@]} == 0)); then
    log "No packages to install."
    return 0
  fi
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would install: ${missing[*]}"
    return 0
  fi
  log "Installing ${#missing[@]} packages: ${missing[*]}"
  if ! run_as_root apt-get install -y "${missing[@]}"; then
    warn "Batch install failed; retrying one package at a time"
    for pkg in "${missing[@]}"; do
      run_as_root apt-get install -y "$pkg" || PKG_FAILED+=("$pkg")
    done
  fi
}

enable_hyprland_ppa() {
  if [[ $OS_ID != ubuntu || ! $UBUNTU_BASE =~ ^(noble|questing)$ ]]; then
    warn "--enable-ppa supports Ubuntu noble and questing only (this is $OS_ID/$UBUNTU_BASE); add a Hyprland source by hand"
    return 0
  fi
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would run: add-apt-repository -y ppa:cppiber/hyprland"
    return 0
  fi
  command -v add-apt-repository >/dev/null 2>&1 || run_as_root apt-get install -y software-properties-common
  run_as_root add-apt-repository -y ppa:cppiber/hyprland || warn "Could not add the PPA"
}
