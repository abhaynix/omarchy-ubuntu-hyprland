#!/bin/bash
# Fonts, cursor theme and mpvpaper. Sourced by install.sh.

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

