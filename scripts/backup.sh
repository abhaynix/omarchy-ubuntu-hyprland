#!/bin/bash
# Timestamped snapshots and restore. Sourced by install.sh.

BACKUP_BASE="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-ubuntu/backups"
BACKUP_DIR=""

managed_targets() {
  local a
  for a in hypr waybar mako ghostty fish fastfetch rofi swayosd btop starship.toml \
    xdg-desktop-portal/hyprland-portals.conf voxtype/config.toml omarchy/defaults/dictation \
    gtk-3.0/settings.ini gtk-4.0/settings.ini gtk-4.0/gtk.css mimeapps.list; do
    printf '%s\n' "$CONFIG_DIR/$a"
  done
  printf '%s\n' "$DATA_HOME/icons/default/index.theme" "$HOME/.icons/default" \
    "$HOME/.icons/macOS" "$HOME/.icons/macOS-White" "$HOME/.bashrc"
}

GSETTINGS_KEYS=(
  "org.gnome.desktop.interface cursor-theme" "org.gnome.desktop.interface cursor-size"
  "org.gnome.desktop.interface color-scheme" "org.gnome.desktop.interface gtk-theme"
  "org.gnome.desktop.peripherals.touchpad natural-scroll"
  "org.gnome.desktop.peripherals.mouse natural-scroll"
)

# snapshot <dir>: copy every managed target and record which ones did not exist.
snapshot() {
  local dir=$1 path n=0 key val
  mkdir -p "$dir/files"
  : >"$dir/manifest.tsv"
  while IFS= read -r path; do
    n=$((n + 1))
    if [[ -e $path || -L $path ]]; then
      cp -a "$path" "$dir/files/$n"
      printf '%s\tpresent\t%s\n' "$n" "$path" >>"$dir/manifest.tsv"
    else
      printf '%s\tabsent\t%s\n' "$n" "$path" >>"$dir/manifest.tsv"
    fi
  done < <(managed_targets)
  : >"$dir/gsettings.tsv"
  if command -v gsettings >/dev/null 2>&1; then
    for key in "${GSETTINGS_KEYS[@]}"; do
      # shellcheck disable=SC2086
      val=$(gsettings get $key 2>/dev/null) && printf '%s\t%s\n' "$key" "$val" >>"$dir/gsettings.tsv"
    done
  fi
  # Marks a snapshot taken before this installer ever touched the machine.
  [[ -f $CONFIG_DIR/hypr/.omarchy-ubuntu-managed ]] || : >"$dir/pre-install"
  return 0
}

backup_now() {
  [[ -z $BACKUP_DIR ]] || return 0
  BACKUP_DIR="$BACKUP_BASE/$(date +%Y%m%d-%H%M%S)"
  while [[ -e $BACKUP_DIR || -e $BACKUP_DIR.restored ]]; do BACKUP_DIR+="-1"; done
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would back up all managed files to $BACKUP_DIR"
    return 0
  fi
  snapshot "$BACKUP_DIR"
  log "Backup: $BACKUP_DIR"
}

latest_backup() {
  local d last=""
  for d in "$BACKUP_BASE"/2*; do
    [[ -d $d && $d != *.restored && -f $d/manifest.tsv ]] && last=$d
  done
  [[ -n $last ]] && printf '%s\n' "$last"
}

# Backups made by the earlier installer on main: plain copies of ~/.config
# entries, with no manifest.
restore_plain_backup() {
  local d last="" base
  for base in "$BACKUP_BASE" "${XDG_STATE_HOME:-$HOME/.local/state}/omarchy/backups"; do
    for d in "$base"/2*; do
      [[ -d $d && $d != *.restored && ! -f $d/manifest.tsv ]] && last=$d
    done
    [[ -z $last ]] || break
  done
  [[ -n $last ]] || { err "No backup found in $BACKUP_BASE"; return 1; }
  if [[ $DRY_RUN == true ]]; then
    log "[dry-run] Would copy $last over $CONFIG_DIR"
    return 0
  fi
  cp -a "$last/." "$CONFIG_DIR/"
  mv "$last" "$last.restored"
  log "Restored $last into $CONFIG_DIR"
}

uninstall_latest() {
  local dir n state path key val link safety pre=false
  dir=$(latest_backup) || { restore_plain_backup; return; }
  [[ -f $dir/pre-install ]] && pre=true
  log "Restoring $dir"
  if [[ $DRY_RUN == true ]]; then
    awk -F'\t' '{print ($2=="present" ? "[dry-run] restore " : "[dry-run] remove  ") $3}' "$dir/manifest.tsv"
    [[ $pre == true ]] && log "[dry-run] Would also remove $DATA_DIR, omarchy symlinks and the session entry"
    return 0
  fi
  safety="$BACKUP_BASE/pre-uninstall-$(date +%Y%m%d-%H%M%S)"
  snapshot "$safety"
  log "Current state saved to $safety"
  while IFS=$'\t' read -r n state path; do
    [[ $path == "$HOME"/?* || $path == "$CONFIG_DIR"/?* || $path == "$DATA_HOME"/?* ]] || continue
    rm -rf "$path"
    if [[ $state == present ]]; then
      mkdir -p "$(dirname "$path")"
      cp -a "$dir/files/$n" "$path"
    fi
  done <"$dir/manifest.tsv"
  if command -v gsettings >/dev/null 2>&1; then
    while IFS=$'\t' read -r key val; do
      # shellcheck disable=SC2086
      gsettings set $key "$val" 2>/dev/null || true
    done <"$dir/gsettings.tsv"
  fi
  if [[ $pre == true ]]; then
    for link in "$BIN_DIR"/omarchy-*; do
      [[ -L $link && $(readlink "$link") == "$DATA_DIR"/* ]] && rm -f "$link"
    done
    rm -rf "$DATA_DIR"
    if [[ -f /usr/share/wayland-sessions/omarchy-hyprland.desktop ]]; then
      run_as_root rm -f /usr/share/wayland-sessions/omarchy-hyprland.desktop /usr/local/bin/omarchy-session \
        /usr/local/bin/omarchy-hyprland-session ||
        warn "Remove the omarchy-hyprland session entry by hand"
    fi
  fi
  mv "$dir" "$dir.restored"
  log "Restore complete. Installed packages were left in place."
}
