# Compatibility Audit (`abhaynix/omarchy-ubuntu-hyprland`)

**Scope:** Universal Ubuntu support (24.04 LTS, 24.10, 25.04, 25.10, 26.04 LTS, and Ubuntu-based distros) across all hardware profiles (Intel-only, AMD-only, NVIDIA-only, Hybrid Intel+NVIDIA, Hybrid AMD+NVIDIA, Hybrid Intel+AMD, desktops, laptops, VMs, `x86_64`, and `aarch64`).

**Date:** 2026-12-29

---

## 1. Hardcoded Usernames / Home Paths
- **Base repo configs:** Clean of `/home/devx`; `config/btop/btop.conf:165` only contains a documentation comment example (`/home/user`).
- **`bin/omarchy-shell-switch:24`:** Contains hardcoded fallback path `"$HOME/Development/omarchy-ubuntu-hyprland/config/quickshell"`. Should be removed in favor of `$OMARCHY_PATH/shell` and `$XDG_CONFIG_HOME/quickshell`.
- **Quickshell & icons:** `config/quickshell/` uses `Quickshell.env("HOME")` / `OMARCHY_PATH`; `omarchy-papercraft` / `omarchy-arcade` icon rendering uses `$HOME` / `$XDG_DATA_HOME` / `$XDG_CONFIG_HOME`.

## 2. Hardcoded GPU / DRM / Vendor Environment Variables
- **`config/hypr/envs.conf:33,38`:** Hardcodes `env = GSK_RENDERER,gl` and `env = NVD_BACKEND,direct` globally, with machine-specific comments referencing `Intel UHD 630 + Quadro T2000`. Must move to generated hardware overrides so Intel-only, AMD-only, and VM setups do not inherit NVIDIA variables.
- **`config/hypr/hyprland.conf:26-31` & `config/hypr/looknfeel.conf:111-117`:** Duplicate `cursor { no_hardware_cursors = true; ... }` blocks hardcoded unconditionally. Should live in generated hardware config so `no_hardware_cursors = true` is enabled only for hybrid NVIDIA and VM/software rendering.
- **`config/hypr/gpu-env.conf`:** Tracked generated file comment assumes hybrid Intel+NVIDIA. Should be replaced with dynamically generated `~/.config/hypr/generated/gpu-env.conf` (and kept as a stub for backward compatibility).
- **`install.sh:209-306`:** Only detects Intel (`0x8086`) and NVIDIA (`0x10de`). Missing:
  - AMD (`0x1002`) detection and Hybrid AMD+NVIDIA / Intel+AMD topologies
  - Filtering out `simple-framebuffer` / `simpledrm` DRM devices before selecting `/dev/dri/by-path/*-card`
  - VM / software rendering detection (`virtio_gpu`, `qxl`, `vmware`, `bochs`, `llvmpipe`)
  - `nvidia_drm.modeset=1` check and `AQ_NO_MODIFIERS=1` for hybrid NVIDIA
  - Intel `LIBVA_DRIVER_NAME` (`iHD` with `i965` fallback) on Intel-only
  - Conditional `cursor { ... }` + DPMS bounce only on hybrid NVIDIA

## 3. Hardcoded Monitors / Resolutions / Scales
- **`config/hypr/monitors.conf:5`:** Uses `monitor = , preferred, auto, 1` with a comment referencing `1920x1080 eDP-1`. Should default to `monitor = , preferred, auto, auto` in generated/base config, with user monitor overrides kept in a separate preserved file (`~/.config/hypr/monitors.local.conf`).
- **`config/hypr/looknfeel.conf:112` & `install.sh:286`:** Comments mention `eDP-1`.
- **`bin/omarchy-theme-bg-generate`:** Uses `1920x1080` as a fallback generated solid wallpaper canvas (acceptable for fallback image generation).

## 4. Hardcoded Hardware Device Names & Laptop Assumptions
- **`config/hypr/input.conf:32-34`:** Unconditionally declares Hyprland 0.51+ gesture syntax (`gesture = 3, horizontal, workspace`, etc.). Must be version-gated and emitted only on laptops (with `gestures { workspace_swipe = true }` fallback on Hyprland 0.45–0.50).
- **`config/hypr/bindings.conf:274-275`:** Unconditionally binds `switch:on:Lid Switch` and `switch:off:Lid Switch`. Should be moved to generated laptop-only config (`generated/input.conf` or `generated/laptop.conf`).
- **`config/hypr/hypridle.conf:12-13`:** Unconditionally runs `brightnessctl -s set 10%` / `brightnessctl -r`, which fails on desktops/VMs without `/sys/class/backlight/*`.
- **`config/waybar/config.jsonc`:** Always includes `battery`, `bluetooth`, and `power-profiles-daemon` modules even on desktops/VMs without batteries or Bluetooth radios.
- **`bin/omarchy-network-status:26`:** Filters only `wlp*` and `wlan*` — good dynamic default-route detection, no hardcoded interface names.
- **`bin/omarchy-hw:50`:** Uses dynamic `hyprctl devices -j` query for touchpad name (safe, no hardcoded model).

## 5. Ubuntu Version & Package Availability Gaps / Hyprland Syntax Differences
- **`install.sh:42-116`:** Hard-fails `apt-get install -y "${missing[@]}"` if any single package is unavailable in the target Ubuntu release (e.g., `ghostty`, `hyprland-plugin-hyprbars`, `hyprland-plugin-hyprscrolling`, `hyprpolkitagent`, `swayosd`, `whisper.cpp`, `fastfetch`, `loupe`, `nvidia-vaapi-driver` on non-NVIDIA or 24.04/24.10/25.04, `rofi` vs `rofi-wayland`).
- **`install.sh:314-316`:** Warns for everything except `26.04*` instead of recognizing the full 24.04 → 26.04 matrix and Ubuntu derivatives.
- **Hyprland version differences:**
  - `gesture = ...` syntax requires Hyprland ≥ 0.51; older releases (0.45–0.50) use `gestures { workspace_swipe = true }`.
  - `windowrule { match:* = ... }` blocks require Hyprland ≥ 0.53; `ecosystem { ... }` requires ≥ 0.45.
- **Missing `rofi-wayland` handling** for Ubuntu releases where `rofi` lacks Wayland support.
- **Missing `nvidia-vaapi-driver` gating** (only install when NVIDIA GPU is detected).
- **Missing `x86_64` / `aarch64` awareness** for Nerd Font / `apple_cursor` / optional binary installs.

## 6. Error Handling, Idempotency & Missing Component Resilience
- **`bin/omarchy-launch-terminal`:** Hardcodes `exec ghostty` with no fallback to `$TERMINAL`, `kitty`, `alacritty`, `foot`, `wezterm`, `x-terminal-emulator`, or `gnome-terminal`.
- **`bin/omarchy-brightness-display`:** Does not guard for missing `/sys/class/backlight/*` or missing `brightnessctl`.
- **`bin/omarchy-audio-output-volume`:** Falls back from `swayosd-client` to `wpctl`, but lacks `pactl` fallback for PulseAudio systems.
- **`bin/omarchy-capture-screenshot`:** Does not check for `grim` / `slurp` / `wl-copy` availability before running.
- **`config/hypr/autostart.conf:9`:** Hardcodes `systemctl --user start hyprpolkitagent || /usr/libexec/hyprpolkitagent`. Should auto-detect available polkit agent (`hyprpolkitagent`, `polkit-gnome-authentication-agent-1`, `lxpolkit`, `polkit-kde-authentication-agent-1`, etc.).
- **`install.sh`:**
  - Missing `--yes`/`-y` and `--uninstall` (backup restore) flags.
  - Missing modular `scripts/detect-system.sh` and `scripts/generate-hw-config.sh`.
  - Missing Wayland session wrapper + `/usr/share/wayland-sessions/omarchy-hyprland.desktop` generation.
  - Missing `xdg-mime default org.gnome.Nautilus.desktop inode/directory` preservation when Nautilus is installed.
  - Missing concise post-install report (succeeded, skipped/fallback, manual actions).

## 7. Components Not Present in Repo (Skipped)
- `config/fish/functions/` (only `config/fish/config.fish` exists).
- Dedicated `dev` workspace launcher script (none currently exists in `bin/`; noted rather than inventing an unrequested replacement).
- `swappy` / `satty` screenshot editor configs (repo uses `grim` + `slurp` + `wl-copy`).
- `wofi` / `fuzzel` configs (repo uses `rofi`).
