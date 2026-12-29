#!/bin/bash
# Post-install verification. Sourced by install.sh.

verify_installation() {
  local errors=0 warnings=0

  log "Running verification checks..."

  local required_configs=(
    "$CONFIG_DIR/hypr/hyprland.conf"
    "$CONFIG_DIR/hypr/envs.conf"
    "$CONFIG_DIR/hypr/gpu-env.conf"
    "$CONFIG_DIR/hypr/local.conf"
    "$CONFIG_DIR/hypr/monitors.local.conf"
    "$CONFIG_DIR/hypr/generated/autostart-hw.conf"
    "$CONFIG_DIR/hypr/generated/monitors.conf"
    "$CONFIG_DIR/hypr/generated/input.conf"
    "$CONFIG_DIR/hypr/generated/hardware.conf"
    "$CONFIG_DIR/hypr/generated/performance.conf"
    "$CONFIG_DIR/hypr/generated/plugins.conf"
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

  # Verify Hyprland config syntax with a valid XDG_RUNTIME_DIR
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
    [[ ${EUID:-$(id -u)} -ne 0 ]] || hypr_verify_cmd+=(--i-am-really-stupid)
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

