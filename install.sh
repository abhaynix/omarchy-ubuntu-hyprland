#!/bin/bash
# Idempotent installer for the Omarchy Hyprland port on Ubuntu and derivatives.

set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

# Never run as root on behalf of a user: it leaves root-owned files and reads
# root's desktop settings. Restart as that user; sudo is used only where needed.
if [[ $EUID -eq 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]]; then
  # Pass the session variables only when that user is logged in.
  run="/run/user/$(id -u "$SUDO_USER")" session=()
  [[ -d $run ]] && session+=("XDG_RUNTIME_DIR=$run")
  [[ -S $run/bus ]] && session+=("DBUS_SESSION_BUS_ADDRESS=unix:path=$run/bus")
  exec sudo -u "$SUDO_USER" -H env "${session[@]}" bash "$REPO_DIR/install.sh" "$@"
fi
TARGET_HOME="$HOME"

CONFIG_DIR="${XDG_CONFIG_HOME:-$TARGET_HOME/.config}"
DATA_HOME="${XDG_DATA_HOME:-$TARGET_HOME/.local/share}"
DATA_DIR="$DATA_HOME/omarchy-ubuntu"
BIN_DIR="$TARGET_HOME/.local/bin"
STATE_DIR="${XDG_STATE_HOME:-$TARGET_HOME/.local/state}/omarchy"
FONTS_DIR="$DATA_HOME/fonts"
MIN_HYPRLAND=0.53
APPS=(hypr waybar mako ghostty fish fastfetch rofi swayosd btop)

DRY_RUN=false SKIP_PACKAGES=false VERIFY_ONLY=false UNINSTALL=false ASSUME_YES=false ENABLE_PPA=false
EXPLICIT_THEME="" EXPLICIT_REGION="" EXPLICIT_JIS="" GPU_MODE=auto
NOTES_DONE=() NOTES_SKIPPED=() NOTES_MANUAL=()

usage() {
  cat <<'USAGE'
Usage: ./install.sh [OPTIONS]

  --dry-run               Detect, then print every package, copy, backup and
                          generated config. Changes nothing.
  --skip-packages         Deploy and regenerate configs only
  -y, --yes               No prompts
  --uninstall             Restore the latest backup
  --enable-ppa            Ubuntu 24.04/25.10: add third-party ppa:cppiber/hyprland
  --gpu <auto|hybrid|nvidia>  Which GPU drives a hybrid machine (default: auto)
  --theme <name>          Initial theme (default: tokyo-night)
  --region <global|cn>    Web-app binding pack
  --jis | --no-jis        Japanese keyboard binding overrides
  --verify-only           Check the current installation
  -h, --help              This help
USAGE
}

need_value() { [[ -n ${2:-} ]] || { echo "Missing value for $1" >&2; exit 1; }; }

while (($#)); do
  case $1 in
    --dry-run) DRY_RUN=true ;;
    --skip-packages) SKIP_PACKAGES=true ;;
    -y | --yes) ASSUME_YES=true ;;
    --uninstall) UNINSTALL=true ;;
    --enable-ppa) ENABLE_PPA=true ;;
    --verify-only) VERIFY_ONLY=true ;;
    --jis) EXPLICIT_JIS=true ;;
    --no-jis) EXPLICIT_JIS=false ;;
    --theme) need_value "$@"; EXPLICIT_THEME=$2; shift ;;
    --region)
      need_value "$@"
      [[ $2 == global || $2 == cn ]] || { echo "Unsupported --region: $2" >&2; exit 1; }
      EXPLICIT_REGION=$2; shift ;;
    --gpu)
      need_value "$@"
      [[ $2 =~ ^(auto|hybrid|nvidia)$ ]] || { echo "Unsupported --gpu: $2" >&2; exit 1; }
      GPU_MODE=$2; shift ;;
    -h | --help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
  esac
  shift
done

log() { printf '[omarchy-ubuntu] %s\n' "$*"; }
warn() { printf '[omarchy-ubuntu] WARN: %s\n' "$*" >&2; }
err() { printf '[omarchy-ubuntu] ERROR: %s\n' "$*" >&2; }
run_as_root() { if [[ $EUID -eq 0 ]]; then "$@"; else sudo "$@"; fi; }

for part in detect-system packages backup components verify; do
  # shellcheck source=/dev/null
  source "$REPO_DIR/scripts/$part.sh"
done

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

# Build the exact files this machine should get, without touching $HOME.
build_stage() {
  local app f
  mkdir -p "$STAGE/config" "$STAGE/state"
  for app in "${APPS[@]}"; do
    cp -a "$REPO_DIR/config/$app" "$STAGE/config/$app"
  done
  cp -a "$REPO_DIR/config/starship.toml" "$STAGE/config/starship.toml"
  mkdir -p "$STAGE/config/xdg-desktop-portal"
  cp -a "$REPO_DIR/config/xdg-desktop-portal/hyprland-portals.conf" "$STAGE/config/xdg-desktop-portal/"
  find "$STAGE" -name __pycache__ -prune -exec rm -rf {} +

  "$REPO_DIR/scripts/generate-hw-config.sh" --out "$STAGE/config/hypr" \
    --target "$CONFIG_DIR/hypr" --gpu "$GPU_MODE"

  [[ $HAS_BATTERY == true ]] || sed -i '/^[[:space:]]*"battery",$/d' "$STAGE/config/waybar/config.jsonc"

  local region=$EXPLICIT_REGION jis=$EXPLICIT_JIS
  if [[ -z $region ]]; then
    region=$(cat "$STATE_DIR/region" 2>/dev/null || cat "$STATE_DIR/current/region" 2>/dev/null || echo global)
  fi
  if [[ -z $jis ]]; then
    if [[ -f $CONFIG_DIR/hypr/bindings/active-jis.conf ]]; then
      grep -q '^source' "$CONFIG_DIR/hypr/bindings/active-jis.conf" && jis=true || jis=false
    else
      [[ ,$KB_LAYOUT, == *,jp,* ]] && jis=true || jis=false
    fi
  fi
  REGION=$region
  HYPRLAND_INSTANCE_SIGNATURE="" XDG_CONFIG_HOME="$STAGE/config" XDG_STATE_HOME="$STAGE/state" \
    bash "$STAGE/config/hypr/bindings/switch-region.sh" --region "$region" \
    --jis "$([[ $jis == true ]] && echo on || echo off)"

  # These files cannot expand XDG variables, so write real paths when they differ.
  local state_home=${XDG_STATE_HOME:-$TARGET_HOME/.local/state}
  local rewrite=()
  [[ $CONFIG_DIR == "$TARGET_HOME/.config" ]] || rewrite+=(-e "s|~/\.config/|$CONFIG_DIR/|g")
  [[ $DATA_HOME == "$TARGET_HOME/.local/share" ]] ||
    rewrite+=(-e "s|\$HOME/\.local/share/omarchy-ubuntu|$DATA_DIR|g")
  [[ $state_home == "$TARGET_HOME/.local/state" ]] ||
    rewrite+=(-e "s|~/\.local/state/|$state_home/|g" -e "s|\.\./\.\./\.local/state/|$state_home/|g" \
      -e "s|\$HOME/\.local/state/|$state_home/|g")
  if ((${#rewrite[@]})); then
    find "$STAGE/config" -type f \( -name '*.conf' -o -name '*.css' -o -name '*.rasi' \
      -o -name switch-region.sh -o -path '*/ghostty/config' -o -path '*/mako/config' \) \
      -exec sed -i "${rewrite[@]}" {} +
  fi
}

# Relative paths of staged entries that differ from what is deployed.
changed_files() {
  local src rel dst
  while IFS= read -r -d '' src; do
    rel=${src#"$STAGE/config/"}
    dst="$CONFIG_DIR/$rel"
    if [[ -L $src ]]; then
      [[ -L $dst && $(readlink "$src") == "$(readlink "$dst")" ]] || printf '%s\n' "$rel"
    elif [[ ! -f $dst ]] || ! cmp -s "$src" "$dst"; then
      printf '%s\n' "$rel"
    fi
  done < <(find "$STAGE/config" \( -type f -o -type l \) -print0)
}

# Writing through a symlink would change the user's dotfiles repo, and a backup of
# the link alone could not undo it. Back up the link, then deploy to a real copy.
unlink_symlinked_targets() {
  local t l links=()
  for t in "${APPS[@]}" xdg-desktop-portal voxtype omarchy omarchy/defaults gtk-3.0 gtk-4.0 \
    starship.toml xdg-desktop-portal/hyprland-portals.conf gtk-3.0/settings.ini \
    gtk-4.0/settings.ini gtk-4.0/gtk.css mimeapps.list; do
    [[ -L $CONFIG_DIR/$t ]] && links+=("$CONFIG_DIR/$t")
  done
  [[ -L $TARGET_HOME/.bashrc ]] && links+=("$TARGET_HOME/.bashrc")
  for t in "${APPS[@]}"; do
    [[ -d $CONFIG_DIR/$t ]] || continue
    while IFS= read -r -d '' l; do
      [[ -d $l ]] && links+=("$l")
    done < <(find "$CONFIG_DIR/$t/" -type l -print0)
  done
  ((${#links[@]})) || return 0
  backup_now
  for l in "${links[@]}"; do
    if [[ $DRY_RUN == true ]]; then
      log "[dry-run] Would replace symlink $l with a copy (target left untouched)"
      continue
    fi
    [[ -L $l && -e $l ]] || continue
    t=$(readlink -f "$l")
    rm -f "$l"
    cp -a "$t" "$l"
    NOTES_DONE+=("replaced symlink $l with a copy; $t is untouched")
  done
}

deploy_configs() {
  local changes rel app
  changes=$(changed_files)
  if [[ -n $changes || ! -f $CONFIG_DIR/hypr/.omarchy-ubuntu-managed ]]; then
    backup_now
  else
    log "Configs already up to date."
  fi

  if [[ $DRY_RUN == true ]]; then
    while IFS= read -r rel; do
      [[ -n $rel ]] && log "[dry-run] Would write $CONFIG_DIR/$rel"
    done <<<"$changes"
    local f
    for f in gpu-env.conf generated/{plugins,monitors,input,hardware,autostart-hw,performance}.conf; do
      printf '\n----- %s -----\n' "$f"
      cat "$STAGE/config/hypr/$f"
    done
    echo
    [[ -f $CONFIG_DIR/hypr/monitors.local.conf ]] ||
      log "[dry-run] Would create $CONFIG_DIR/hypr/monitors.local.conf"
    [[ -f $CONFIG_DIR/hypr/local.conf ]] || log "[dry-run] Would create $CONFIG_DIR/hypr/local.conf"
    return 0
  fi

  rm -f "$CONFIG_DIR"/hypr/dri-{intel,amd,nvidia,igpu,dgpu}
  # Wholly generated: drop files an earlier install wrote and this one does not.
  rm -rf "$CONFIG_DIR/hypr/generated"
  find "$CONFIG_DIR/waybar" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
  while IFS= read -r -d '' rel; do
    rel=${rel#"$STAGE/config/"}
    mkdir -p "$(dirname "$CONFIG_DIR/$rel")"
    # --remove-destination: replace a symlink rather than writing through it
    cp -a --remove-destination "$STAGE/config/$rel" "$CONFIG_DIR/$rel"
  done < <(find "$STAGE/config" \( -type f -o -type l \) -print0)
  for app in "${APPS[@]}"; do : >"$CONFIG_DIR/$app/.omarchy-ubuntu-managed"; done

  [[ -f $CONFIG_DIR/hypr/monitors.local.conf ]] ||
    printf '# Personal monitor overrides. install.sh never overwrites this file.\n# monitor = eDP-1, 1920x1080@60, 0x0, 1\n' \
      >"$CONFIG_DIR/hypr/monitors.local.conf"
  [[ -f $CONFIG_DIR/hypr/local.conf ]] ||
    printf '# Personal overrides. install.sh never overwrites this file.\n# monitor = DP-1, 2560x1440@144, auto, 1\n' \
      >"$CONFIG_DIR/hypr/local.conf"
  NOTES_DONE+=("configs deployed to $CONFIG_DIR")
}

deploy_data() {
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would deploy themes, templates, toggles, icons, assets, shell and bin to $DATA_DIR"
    log "[dry-run] Would symlink bin/omarchy-* into $BIN_DIR and add one block to ~/.bashrc"
    return 0
  fi
  mkdir -p "$STATE_DIR/toggles/hypr" "$STATE_DIR/workspace-layouts" "$STATE_DIR/current" \
    "$DATA_DIR" "$BIN_DIR" "$FONTS_DIR" "$CONFIG_DIR/omarchy/defaults" "$CONFIG_DIR/voxtype"
  [[ -f $STATE_DIR/toggles/hypr/active.conf ]] || : >"$STATE_DIR/toggles/hypr/active.conf"
  [[ -f $STATE_DIR/workspace-layouts/active.conf ]] || : >"$STATE_DIR/workspace-layouts/active.conf"
  printf '%s\n' "$REGION" >"$STATE_DIR/region"
  [[ -f $CONFIG_DIR/voxtype/config.toml ]] || cp "$REPO_DIR/config/voxtype/config.toml" "$CONFIG_DIR/voxtype/"
  [[ -f $CONFIG_DIR/omarchy/defaults/dictation ]] || echo voxtype >"$CONFIG_DIR/omarchy/defaults/dictation"

  local d script
  for d in themes templates toggles icons assets default bin; do
    rm -rf "${DATA_DIR:?}/$d"
    cp -a "$REPO_DIR/$d" "$DATA_DIR/$d"
  done
  # The session launcher regenerates hardware configs from this copy.
  rm -rf "${DATA_DIR:?}/scripts" "${DATA_DIR:?}/config"
  cp -a "$REPO_DIR/scripts" "$DATA_DIR/scripts"
  mkdir -p "$DATA_DIR/config/hypr"
  cp -a "$REPO_DIR/config/hypr/hypridle.conf" "$DATA_DIR/config/hypr/"
  rm -rf "${DATA_DIR:?}/shell"
  cp -a "$REPO_DIR/config/quickshell" "$DATA_DIR/shell"
  # Newer Hyprland moved this option from dwindle {} to layout {}. Ask the binary.
  local hypr
  if hypr=$(command -v Hyprland) && grep -qaF 'layout:single_window_aspect_ratio' "$hypr"; then
    sed -i 's/^dwindle {/layout {/' "$DATA_DIR/toggles/single-window-aspect-ratio.conf"
  fi
  chmod +x "$DATA_DIR"/bin/*
  for script in "$DATA_DIR"/bin/*; do
    ln -sfn "$script" "$BIN_DIR/$(basename "$script")"
  done

  if ! grep -qF '# >>> omarchy-ubuntu bash >>>' "$TARGET_HOME/.bashrc" 2>/dev/null; then
    backup_now
    cat >>"$TARGET_HOME/.bashrc" <<'RC'

# >>> omarchy-ubuntu bash >>>
if [[ -f "${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-ubuntu/default/bash/rc" ]]; then
  export OMARCHY_PATH="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-ubuntu"
  source "$OMARCHY_PATH/default/bash/rc"
fi
# <<< omarchy-ubuntu bash <<<
RC
  fi

  if ! cmp -s "$REPO_DIR/assets/fonts/omarchy.ttf" "$FONTS_DIR/omarchy.ttf"; then
    cp -a "$REPO_DIR/assets/fonts/omarchy.ttf" "$FONTS_DIR/omarchy.ttf"
  fi
  # Refresh font and icon caches for app launchers.
  if command -v fc-cache >/dev/null 2>&1; then
    fc-cache -f "$FONTS_DIR" >/dev/null 2>&1 || true
  fi
  local icon_dir="$DATA_HOME/icons/hicolor"
  if [[ -d $icon_dir ]] && command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$icon_dir" >/dev/null 2>&1 || true
  fi
}

apply_initial_theme() {
  local theme=${EXPLICIT_THEME:-$(cat "$STATE_DIR/current/theme.name" 2>/dev/null || echo tokyo-night)}
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would apply theme '$theme' (headless)"
    return 0
  fi
  log "Applying theme '$theme'..."
  if OMARCHY_PATH="$DATA_DIR" OMARCHY_THEME_HEADLESS=1 "$DATA_DIR/bin/omarchy-theme-set" "$theme"; then
    NOTES_DONE+=("theme $theme applied")
  else
    NOTES_SKIPPED+=("theme $theme failed to apply")
  fi
}

set_ini() { # file key value
  if grep -q "^$2=" "$1"; then sed -i "s/^$2=.*/$2=$3/" "$1"; else printf '%s=%s\n' "$2" "$3" >>"$1"; fi
}

configure_desktop_defaults() {
  [[ $DRY_RUN == false ]] || { log "[dry-run] Would set GTK cursor, GNOME cursor/scroll keys and unset file defaults"; return 0; }
  local ini key marker="$CONFIG_DIR/hypr/.omarchy-desktop-defaults"
  # First install only, so later choices by the user survive a re-run.
  [[ ! -f $marker ]] || return 0
  backup_now
  for ini in "$CONFIG_DIR/gtk-3.0/settings.ini" "$CONFIG_DIR/gtk-4.0/settings.ini"; do
    mkdir -p "$(dirname "$ini")"
    [[ -f $ini ]] || printf '[Settings]\n' >"$ini"
    set_ini "$ini" gtk-cursor-theme-name macOS
    set_ini "$ini" gtk-cursor-theme-size 24
  done

  if command -v gsettings >/dev/null 2>&1; then
    gsettings set org.gnome.desktop.interface cursor-theme macOS 2>/dev/null || true
    gsettings set org.gnome.desktop.interface cursor-size 24 2>/dev/null || true
    for key in touchpad mouse; do
      gsettings set "org.gnome.desktop.peripherals.$key" natural-scroll false 2>/dev/null || true
    done
  fi

  # Set file defaults only where the user has none; never replace a choice.
  if command -v xdg-mime >/dev/null 2>&1; then
    local app mime
    for mime in inode/directory image/{apng,bmp,gif,jp2,jpeg,png,qoi,tiff,vnd.microsoft.icon,webp} \
      image/{x-dds,x-exr,x-portable-anymap,x-portable-bitmap,x-portable-graymap,x-portable-pixmap} \
      image/{x-tga,x-win-bitmap,x-xbitmap,x-xpixmap,svg+xml,svg+xml-compressed,avif,heic,jxl}; do
      [[ $mime == inode/* ]] && app=org.gnome.Nautilus.desktop || app=org.gnome.Loupe.desktop
      [[ -f /usr/share/applications/$app ]] || continue
      [[ -n $(xdg-mime query default "$mime" 2>/dev/null) ]] ||
        xdg-mime default "$app" "$mime" 2>/dev/null || true
    done
  fi

  : >"$marker"
  if [[ $BLUETOOTH == yes ]] && ! systemctl is-enabled --quiet bluetooth.service 2>/dev/null; then
    NOTES_MANUAL+=("Bluetooth is off at boot: sudo systemctl enable --now bluetooth.service")
  fi
}

install_session_entry() {
  if [[ $SKIP_PACKAGES == true ]]; then
    NOTES_SKIPPED+=("login session entry (--skip-packages)")
    return 0
  fi
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would install /usr/local/bin/omarchy-session, /usr/local/bin/omarchy-hyprland-session and /usr/share/wayland-sessions/omarchy-hyprland.desktop"
    return 0
  fi
  command -v Hyprland >/dev/null 2>&1 || return 0
  if run_as_root install -Dm755 "$REPO_DIR/bin/omarchy-session" /usr/local/bin/omarchy-session &&
    run_as_root install -Dm755 "$REPO_DIR/scripts/omarchy-hyprland-session" /usr/local/bin/omarchy-hyprland-session &&
    run_as_root install -Dm644 "$REPO_DIR/applications/wayland-sessions/omarchy-hyprland.desktop" \
      /usr/share/wayland-sessions/omarchy-hyprland.desktop; then
    NOTES_DONE+=("login session 'Omarchy (Hyprland)' installed")
  else
    NOTES_SKIPPED+=("login session entry (no root)")
  fi
}

collect_notes() {
  local p
  if [[ -z $HYPR_VERSION ]]; then
    NOTES_MANUAL+=("Hyprland is not installed. The desktop will NOT start until Hyprland >= $MIN_HYPRLAND is present")
  elif ! version_ge "$HYPR_VERSION" "$MIN_HYPRLAND"; then
    NOTES_MANUAL+=("Hyprland $HYPR_VERSION is older than $MIN_HYPRLAND: this config will NOT load. See README, Supported releases")
  fi
  if version_ge "$HYPR_VERSION" 0.55; then
    NOTES_MANUAL+=("Hyprland $HYPR_VERSION marks .conf syntax as deprecated; a Lua migration will be needed later")
  fi
  for p in "${PKG_UNAVAILABLE[@]}"; do
    NOTES_SKIPPED+=("$p: not in apt. ${PACKAGE_HINT[$p]:-no fallback}")
  done
  for p in "${PKG_FAILED[@]}"; do NOTES_SKIPPED+=("$p: apt install failed"); done
  for p in "${GPU_VENDOR[@]}"; do
    [[ $p == nvidia ]] || continue
    if [[ $NVIDIA_PROPRIETARY == false ]]; then
      NOTES_MANUAL+=("NVIDIA GPU without the nvidia driver: run 'sudo ubuntu-drivers install', reboot, rerun install.sh")
    elif [[ $NVIDIA_MODESET != Y ]]; then
      NOTES_MANUAL+=("Confirm nvidia_drm.modeset=1: echo 'options nvidia-drm modeset=1' | sudo tee /etc/modprobe.d/nvidia-drm.conf && sudo update-initramfs -u, then reboot")
    fi
    break
  done
  if [[ $LSPCI_HAS_NVIDIA == true ]] && ! gpu_index nvidia >/dev/null; then
    NOTES_MANUAL+=("lspci shows an NVIDIA GPU with no DRM device: install its driver, reboot, rerun")
  fi
}

print_report() {
  local title n
  for title in DONE SKIPPED MANUAL; do
    local -n arr="NOTES_$title"
    ((${#arr[@]})) || { unset -n arr; continue; }
    printf '\n%s:\n' "$title"
    for n in "${arr[@]}"; do printf '  - %s\n' "$n"; done
    unset -n arr
  done
  printf '\n'
}

confirm() {
  [[ $ASSUME_YES == true || $DRY_RUN == true ]] && return 0
  [[ -t 0 ]] || { err "Not a terminal: rerun with --yes"; exit 1; }
  local reply
  read -r -p "$1 [y/N] " reply
  [[ $reply =~ ^[Yy]$ ]]
}

main() {
  if [[ $UNINSTALL == true ]]; then
    confirm "Restore the latest backup?" || exit 0
    uninstall_latest
    exit
  fi

  detect_all
  print_summary

  if [[ $VERIFY_ONLY == true ]]; then
    verify_installation
    exit
  fi

  confirm "Proceed with installation?" || { log "Cancelled; nothing changed."; exit 0; }

  if [[ $SKIP_PACKAGES == false ]]; then
    [[ $ENABLE_PPA == true ]] && enable_hyprland_ppa
    install_packages
    install_nerd_font
    install_apple_cursor_safe
    install_mpvpaper
    # Versions, plugins and lspci may have changed.
    [[ $DRY_RUN == true ]] || detect_all
  else
    NOTES_SKIPPED+=("packages (--skip-packages)")
  fi

  build_stage
  unlink_symlinked_targets
  deploy_configs
  deploy_data
  apply_initial_theme
  configure_desktop_defaults
  install_session_entry
  collect_notes

  local status=0
  if [[ $DRY_RUN == false ]]; then
    verify_installation || status=1
    NOTES_MANUAL+=("Log out, then pick 'Omarchy (Hyprland)' at the login screen (reboot first after driver changes)")
  fi
  print_report
  [[ $DRY_RUN == false ]] || log "Dry-run complete (no files modified)."
  return "$status"
}

# The cursor step writes under ~/.icons and icons/default: back those up first.
install_apple_cursor_safe() {
  if [[ $DRY_RUN == false ]] && { [[ ! -L $TARGET_HOME/.icons/default ]] ||
    ! grep -qx 'Inherits=macOS' "$DATA_HOME/icons/default/index.theme" 2>/dev/null; }; then
    backup_now
  fi
  if [[ -d $TARGET_HOME/.icons/default && ! -L $TARGET_HOME/.icons/default ]]; then
    NOTES_SKIPPED+=("macOS cursor: ~/.icons/default is your own directory")
    return 0
  fi
  install_apple_cursor
}

main
