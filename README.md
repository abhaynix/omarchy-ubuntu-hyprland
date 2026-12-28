# Omarchy Hyprland Port for Ubuntu 26.04.1 LTS

Port of **Omarchy (`omacom/omarchy` `quattro` / `v4.6.2`)** desktop aesthetics, geometry, typography, compositor animations, keybindings, Ghostty terminal, and 24 built-in color themes adapted for **Ubuntu 26.04.1 LTS (Resolute Raccoon)** and **Hyprland 0.53.3**.

> **UI/UX Parity Note (`v4.6.2`):** This port matches upstream compositor animations, `26px` bar height, `12px` base typography (`13px` icon font), `0px` sharp default radii, `1px` borders, exact glass blur (`size=4, passes=2, brightness=0.75, noise=0.01, vibrancy=0.35`) and corner toggle (`rounding=6, rounding_power=3`) values. Four Quickshell-only features cannot run identically in Waybar/Mako/Rofi:
> 1. Native Quickshell bottom dock
> 2. Popup `180ms/120ms` scale-fade transitions
> 3. Toast `250ms/200ms` springless stack transitions
> 4. `840ms` theme/wallpaper reveal fade
>
> **Plugins (`plugins.omarchy.org`):** `bin/omarchy-plugin` manages installing, validating, enabling/disabling in `~/.config/omarchy/shell.json`, updating, and removing plugins. Plugins on `plugins.omarchy.org` are **QML plugins for Quickshell (`omarchy-shell`)** and cannot render inside Waybar/Mako/Rofi; Quickshell is not packaged in Ubuntu 26.04.1 LTS apt repos, so rendering QML plugins requires building/installing Quickshell separately.

## Universal Ubuntu & Hardware Compatibility

The installer dynamically detects your OS, architecture, GPU topology, display outputs, form factor, radios, audio stack, and Hyprland version, writing machine-specific overrides into `~/.config/hypr/generated/*.conf` while keeping base configs portable.

### Supported Ubuntu Releases
| Release | Status | Notes |
|---|---|---|
| Ubuntu 24.04 LTS (Noble) | Supported | Uses `rofi-wayland` fallback & Hyprland version-gated gestures |
| Ubuntu 24.10 (Oracular) | Supported | Optional unavailable packages skipped with warnings |
| Ubuntu 25.04 (Plucky) | Supported | Version-aware apt resolution |
| Ubuntu 25.10 (Questing) | Supported | Version-aware apt resolution |
| Ubuntu 26.04 LTS (Resolute) | Primary Target | Full Hyprland 0.53.3+ feature set |
| Ubuntu-based distros | Supported | Best-effort via `apt-cache` probing |

### Supported Hardware Matrix (`x86_64` & `aarch64`)
| Topology / Form Factor | Generated Overrides |
|---|---|
| Intel-only | Native Mesa + `LIBVA_DRIVER_NAME=iHD` (`i965` on older gens); hardware cursor enabled |
| AMD-only | Native `amdgpu`/Mesa, zero NVIDIA env vars; hardware cursor enabled |
| NVIDIA-only | `NVD_BACKEND`, `GSK_RENDERER=gl`, `LIBVA_DRIVER_NAME=nvidia`, `GBM_BACKEND=nvidia-drm`, `__GLX_VENDOR_LIBRARY_NAME=nvidia`, `nvidia_drm.modeset=1` check |
| Hybrid Intel + NVIDIA | iGPU first in `AQ_DRM_DEVICES`, `AQ_MGPU_NO_EXPLICIT=1`, `AQ_NO_MODIFIERS=1`, software cursor (`use_cpu_buffer = true`), DPMS bounce |
| Hybrid AMD + NVIDIA | AMD iGPU first in `AQ_DRM_DEVICES`, `AQ_MGPU_NO_EXPLICIT=1`, `AQ_NO_MODIFIERS=1`, software cursor (`use_cpu_buffer = true`), DPMS bounce |
| Hybrid Intel + AMD | Native Mesa stack (`dri-intel:dri-amd`), `AQ_MGPU_NO_EXPLICIT=1` |
| VM / Software (`virtio_gpu`, `qxl`, `vmware`, `bochs`, `llvmpipe`) | `WLR_RENDERER_ALLOW_SOFTWARE=1`, software cursor, lightweight blur/shadow/animation preset |
| Laptop vs Desktop | Touchpad gestures & lid switch only on laptops; backlight dimming skipped without `/sys/class/backlight/*` |

### Installer Flags
```bash
./install.sh                    # Full install with auto-detection
./install.sh --dry-run          # Show pre-flight table & actions without modifying files
./install.sh --skip-packages    # Fastest config/script redeploy
./install.sh --verify-only      # Run verification checks on existing install
./install.sh --yes              # Non-interactive confirmation
./install.sh --uninstall        # Restore latest backup from ~/.local/state/omarchy-ubuntu/backups/
./install.sh --gpu <auto|hybrid|nvidia>
./install.sh --theme <name> --region <global|cn> --jis | --no-jis
```

### Rollback & Troubleshooting
- **Restore previous configs:** `./install.sh --uninstall` restores the latest timestamped backup from `~/.local/state/omarchy-ubuntu/backups/<timestamp>/` (falls back to legacy `~/.local/state/omarchy/backups/`).
- **Personal overrides:** Keep machine-specific edits in `~/.config/hypr/local.conf` and `~/.config/hypr/monitors.local.conf`; both are preserved across re-runs.
- **NVIDIA black screen / tearing:** Verify `nvidia_drm.modeset=1` is enabled in your kernel cmdline (`cat /sys/module/nvidia_drm/parameters/modeset` returns `Y`) and reboot.
- **Session selection:** Choose **Omarchy (Hyprland)** or **Hyprland** in GDM, SDDM, or LightDM.
- **Audit report:** See [docs/compatibility-audit.md](docs/compatibility-audit.md) for the full component-by-component scan.

## What Was Adapted from `omarchy-src`

Omarchy `4.0.0.alpha` targets Arch Linux with a bleeding-edge Hyprland (`0.56.2`) Lua config layer and a Quickshell desktop (`shell/`). Because Ubuntu 26.04.1 LTS natively packages **Hyprland `0.53.3+ds-4`** (`libhyprlang2`), **Waybar `0.15.0`**, **Mako `1.10.0`**, **Ghostty `1.3.0`**, **Rofi `2.0.0` (Wayland)**, and **SwayOSD `0.3.0`** (and does not package Quickshell, Walker, `pacman`, `yay`, `snapper`, or `limine`), this port translates and maps the stack cleanly:

1. **Hyprland 0.53.3+ Config & Plugins (`config/hypr/`)**
   - Translated `config/hypr/*.lua` and `default/hypr/*.lua` to modular Hyprlang `.conf` files (`hyprland.conf`, `envs.conf`, `gpu-env.conf`, `monitors.conf`, `input.conf`, `looknfeel.conf`, `windows.conf`, `bindings.conf`, `plugins.conf`, `autostart.conf`).
   - Enabled official Ubuntu `hyprland-plugin-hyprbars` and `hyprland-plugin-hyprscrolling` plugins (`plugins.conf`), per-monitor 1–10 workspace blocks (`omarchy-hyprland-monitor-workspaces`), dynamic layout cycling (dwindle / floating / scrolling), window minimizing, saved window widths, and all 10 runtime toggles (`toggles/*.conf`, including `window-glassy`, `bar-glassy`, `dock-glassy`, `corners-*`, `single-window-aspect-ratio`).
   - Restored regional (`global` / `cn`) and Japanese (`jis`) keyboard & `fcitx5` input-method binding packs in `config/hypr/bindings/` with `switch-region.sh`.
   - Replaced deprecated/removed `windowrulev2` and legacy `layerrule` with Hyprland 0.53 block syntax (`windowrule { match:class = ... }` and `layerrule { match:namespace = ... }`).
   - Tailored GPU environment for hybrid Intel + NVIDIA laptops (`GSK_RENDERER=gl`, `NVD_BACKEND=direct`, leaving Intel GLX/VA-API active when Intel drives `boot_vga`).
2. **Waybar, GTK4 Popups, Notifications (OTP Redaction), Ghostty, Rofi, SwayOSD**
   - `config/waybar/`: 26px Omarchy top bar with interactive drag-reorder bar modules (`omarchy-bar-reorder`), GTK4 popups for Calendar, Weather (`wttr.in`), Elsewhen timezone converter, and AI Agents (`omarchy-popup-*`).
   - Stacked GTK4 toast notification daemon (`omarchy-notify-daemon`) with persistent `0600` history (`omarchy-notify-history`) and automatic SMS/OTP code redaction + `Copy Code` action (with `mako` as fallback).
   - `config/ghostty/`, `config/rofi/`, `config/swayosd/`, `config/hypr/hyprlock.conf`, `hypridle.conf`.
3. **Capture, OCR, QR, Webcam Overlay & Voxtype Voice-to-Text**
   - Screen recording (`wf-recorder` / `gpu-screen-recorder` + `ffmpeg` + Waybar status), OCR (`tesseract-ocr`), QR decode (`zbarimg`), PiP webcam overlay (`ffplay`/`mpv` v4l2), and Voxtype voice dictation (`whisper.cpp` + `wtype`/`ydotool` + `config/voxtype/config.toml`).
4. **24 Themes, Animated Wallpapers, Papercraft Icons & Frosted Glass CSS (`themes/`, `templates/`, `icons/`, `assets/`, `bin/`)**
   - Copied all 24 Omarchy themes and translated the 5 `hyprland.lua` overrides into `hyprland.conf`.
   - Animated `.mp4`/`.webm`/`.gif` wallpapers & boot intros via `mpvpaper` (built from source by `install.sh`, with `ffmpeg`+`swaybg` fallback).
   - Dynamic SVG app-icon retinting (`icons/papercraft`, `arcade`, `original`) and Frosted Glass CSS (`window-glassy` + `omarchy-theme-set-glass` across Waybar, Rofi, Mako, SwayOSD, Ghostty, and GTK 4.0).
   - Excluded Arch-only scripts (`pacman`, `yay`, `snapper`, `limine`, `migrations`, `arch-chroot`).

## Shell Modes

One owner per job. Bar, notifications, OSD, wallpaper, lock, idle and polkit run in Quickshell or in the classic stack, never both.

| Mode | What runs |
|---|---|
| `auto` (default) | Quickshell if installed and healthy, else `classic` |
| `quickshell` | One Quickshell process, plus a classic helper for each job it cannot cover yet |
| `classic` | Waybar, Mako, SwayOSD, swaybg, hypridle, polkit agent; Rofi and hyprlock on demand |

```bash
omarchy-shell-switch classic     # auto | quickshell | classic | toggle
omarchy-shell-switch status      # owner of each job
```

`OMARCHY_SHELL_MODE` overrides the saved choice (`env = OMARCHY_SHELL_MODE,classic` in `~/.config/hypr/local.conf`). `OMARCHY_NOTIFIER=omarchy` keeps the Python toast daemon (history, OTP redaction) in classic mode instead of Mako.

Not covered by Quickshell in this port:

- Idle: hypridle stays (the shell has no dim, DPMS or before-sleep hook).
- Lock: hyprlock unless `/etc/pam.d/omarchy-lock-password` exists. `install.sh` does not create it.
- Launcher and menus: Rofi. The shell's menu definition file is not ported, so its bar menu button is incomplete.
- Some bar panels call upstream helpers that are not ported.
- No automatic restart or fallback if Quickshell crashes mid-session; run `omarchy-shell-switch start`.

Lite mode (blur, shadows, animations off, live): `~/.local/share/omarchy-ubuntu/scripts/toggle-lite-mode.sh`.

## Installation

```bash
cd ubuntu-hyprland-port
./install.sh
```

Useful flags:
- `./install.sh --dry-run` — Preview actions without making changes
- `./install.sh --skip-packages` — Deploy configs/scripts/themes without calling `sudo apt-get` or building `mpvpaper`
- `./install.sh --theme catppuccin` — Start with a specific theme
- `./install.sh --region <global|cn>` — Select regional web-app binding pack (`global` or `cn`)
- `./install.sh --jis` / `--no-jis` — Enable or disable Japanese (JIS) keyboard binding overrides (auto-detected from `/etc/default/keyboard` if omitted)
- `./install.sh --verify-only` — Run post-install checks only

Existing `~/.config/{hypr,waybar,mako,ghostty,rofi,swayosd,btop}` targets that differ are backed up automatically under `~/.local/state/omarchy/backups/<timestamp>/`.

## Key Highlights

- `Super + Return`: Ghostty terminal (inherits focused cwd)
- `Super + Space`: Omarchy Control Menu (Rofi)
- `Super + Alt + Space`: App Launcher (`rofi -show drun`)
- `Super + Alt + T`: Theme Switcher; press `Alt + Enter` to live preview, `Enter` to apply, or `Esc` to restore the current theme
- `Super + Up/Down`: Volume up/down; `Super + Ctrl + Up/Down`: Focus up/down windows
- `Ctrl + Scroll` in Ghostty: Zoom in/out; `Ctrl + Shift + =/-` also changes terminal text size
- `Super + Shift + Alt + Space`: Icon Set Switcher (`papercraft`, `arcade`, `original`)
- `Super + Ctrl + W`: Background Picker (`swaybg` / `mpvpaper`)
- `Super + Ctrl + G`: Toggle Frosted Glass (`window-glassy` + CSS backdrop blur)
- `Super + Ctrl + Shift + R`: Region (`global`/`cn`) & JIS Keyboard Switcher
- `Super + L`: Cycle Workspace Layout (dwindle / floating / scrolling)
- `Super + [` / `]`: Scroll column left/right (in scrolling layout)
- `Super + K`: Searchable Keybindings Menu
- `Super + N`: Notification History (GTK4 + OTP redaction)
- `Super + Shift + Ctrl + B`: Reorder Waybar Modules (GTK4 drag-and-drop)
- `Super + Alt + C` / `Super + Ctrl + Alt + W/E/A`: Calendar, Weather, Elsewhen, and AI Agents popups
- `Super + Ctrl + V`: Clipboard History (`cliphist` + Rofi)
- `Super + ` ` (grave): Quake Console (`special:qconsole`)
- `Print` / `Super + Ctrl + Print` / `Alt + Print`: Screenshot / OCR / Screen Recording
- `Super + Alt + W` / `Alt + Space`: Webcam PiP Overlay / Voxtype Voice Dictation
- `Super + Escape`: System Power Menu
