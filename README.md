# Omarchy Hyprland Port for Ubuntu

Port of **Omarchy (`omacom/omarchy` `quattro` / `v4.6.2`)** desktop aesthetics, geometry, typography, compositor animations, keybindings, Ghostty terminal, and 24 built-in color themes adapted for Ubuntu and Ubuntu-based distributions. It needs **Hyprland 0.53 or later**; see [Supported releases](#supported-releases).

> **UI/UX Parity Note (`v4.6.2`):** This port matches upstream compositor animations, `26px` bar height, `12px` base typography (`13px` icon font), `0px` sharp default radii, `1px` borders, exact glass blur (`size=4, passes=2, brightness=0.75, noise=0.01, vibrancy=0.35`) and corner toggle (`rounding=6, rounding_power=3`) values. Four Quickshell-only features cannot run identically in Waybar/Mako/Rofi:
> 1. Native Quickshell bottom dock
> 2. Popup `180ms/120ms` scale-fade transitions
> 3. Toast `250ms/200ms` springless stack transitions
> 4. `840ms` theme/wallpaper reveal fade
>
> **Plugins (`plugins.omarchy.org`):** `bin/omarchy-plugin` manages installing, validating, enabling/disabling in `~/.config/omarchy/shell.json`, updating, and removing plugins. Plugins on `plugins.omarchy.org` are **QML plugins for Quickshell (`omarchy-shell`)** and cannot render inside Waybar/Mako/Rofi; Quickshell is not packaged in Ubuntu 26.04.1 LTS apt repos, so rendering QML plugins requires building/installing Quickshell separately.

## What Was Adapted from `omarchy-src`

Omarchy `4.0.0.alpha` targets Arch Linux with a bleeding-edge Hyprland (`0.56.2`) Lua config layer and a Quickshell desktop (`shell/`). Because Ubuntu 26.04.1 LTS natively packages **Hyprland `0.53.3+ds-4`** (`libhyprlang2`), **Waybar `0.15.0`**, **Mako `1.10.0`**, **Ghostty `1.3.0`**, **Rofi `2.0.0` (Wayland)**, and **SwayOSD `0.3.0`** (and does not package Quickshell, Walker, `pacman`, `yay`, `snapper`, or `limine`), this port translates and maps the stack cleanly:

1. **Hyprland 0.53.3+ Config & Plugins (`config/hypr/`)**
   - Translated `config/hypr/*.lua` and `default/hypr/*.lua` to modular Hyprlang `.conf` files (`hyprland.conf`, `envs.conf`, `gpu-env.conf`, `monitors.conf`, `input.conf`, `looknfeel.conf`, `windows.conf`, `bindings.conf`, `plugins.conf`, `autostart.conf`).
   - Enabled official Ubuntu `hyprland-plugin-hyprbars` and `hyprland-plugin-hyprscrolling` plugins (`plugins.conf`), per-monitor 1–10 workspace blocks (`omarchy-hyprland-monitor-workspaces`), dynamic layout cycling (dwindle / floating / scrolling), window minimizing, saved window widths, and all 10 runtime toggles (`toggles/*.conf`, including `window-glassy`, `bar-glassy`, `dock-glassy`, `corners-*`, `single-window-aspect-ratio`).
   - Restored regional (`global` / `cn`) and Japanese (`jis`) keyboard & `fcitx5` input-method binding packs in `config/hypr/bindings/` with `switch-region.sh`.
   - Replaced deprecated/removed `windowrulev2` and legacy `layerrule` with Hyprland 0.53 block syntax (`windowrule { match:class = ... }` and `layerrule { match:namespace = ... }`).
   - GPU, monitor, input and plugin settings are generated for each machine at install time.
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

## Supported releases

The config needs Hyprland 0.53 or later. What the Ubuntu archive ships decides how much work a release needs.

| Ubuntu | Archive Hyprland | What to do | Tested |
| --- | --- | --- | --- |
| 24.04 LTS | none | `./install.sh --enable-ppa` | `--dry-run` only; the PPA is **not tested** |
| 24.10, 25.04 | 0.41 or older | These releases are end of life. Upgrade | Not tested |
| 25.10 | 0.41.2 | `./install.sh --enable-ppa` | Not tested |
| 26.04 LTS | 0.53.3 | `./install.sh` | Full install in a container |
| 26.10 | 0.56.2 | `./install.sh` | Config deploy and parse in a container |

- `--enable-ppa` adds the third-party `ppa:cppiber/hyprland`. Read what it ships before you trust it.
- Ubuntu-based distributions use the same logic through `UBUNTU_CODENAME`. None was tested.
- Hyprland 0.55+ marks `.conf` syntax as deprecated. A Lua migration will be needed later.
- `quickshell`, `ghostty` and `swayosd` are optional. A missing package is listed at the end, not fatal.
- "Tested" means install and `Hyprland --verify-config`. No desktop session was started on real hardware.

## Hardware matrix

GPU handling is checked with mocked `/sys` trees, not on physical GPUs.

| Hardware | Generated settings |
| --- | --- |
| Intel only | Driver defaults; `iHD` and `i965` VA-API packages on x86_64 |
| AMD only | Mesa defaults, no NVIDIA variables |
| NVIDIA only (`nvidia` driver) | VA-API, GLX, GBM and NVDEC variables, software cursor |
| NVIDIA with `nouveau` | No proprietary variables |
| Intel or AMD + NVIDIA | iGPU first in `AQ_DRM_DEVICES`, no explicit sync or modifiers, CPU cursor buffer, DPMS bounce |
| Intel + AMD | iGPU first |
| VM or software rendering | Software GL allowed, no blur, shadows or animations, software cursor |
| Laptop parts | Battery, lid, backlight and touchpad settings only if the part exists |
| arm64 | Same logic. Not tested; Intel VA-API packages are skipped |

On a hybrid machine, if **all** connected displays are wired to the NVIDIA GPU, NVIDIA goes first. Force a choice with `--gpu hybrid` or `--gpu nvidia`.

## Installation

```bash
git clone https://github.com/abhaynix/omarchy-ubuntu-hyprland.git
cd omarchy-ubuntu-hyprland
./install.sh --dry-run   # detect and preview
./install.sh
```

| Flag | Effect |
| --- | --- |
| `--dry-run` | Print detection, packages, copies, backup path and generated config. Change nothing |
| `--skip-packages` | Deploy and regenerate configs only |
| `-y`, `--yes` | No prompts |
| `--uninstall` | Restore the latest backup |
| `--enable-ppa` | Ubuntu 24.04 and 25.10 only |
| `--gpu <auto\|hybrid\|nvidia>` | GPU order on hybrid machines (default `auto`) |
| `--theme <name>` | Initial theme |
| `--region <global\|cn>` | Web-app binding pack |
| `--jis`, `--no-jis` | Japanese keyboard overrides |
| `--verify-only` | Run the post-install checks |

## Your overrides

- Put personal settings in `~/.config/hypr/local.conf` (monitor rules can go in `monitors.local.conf`). Both load last and the installer never overwrites them.
- Do not edit `gpu-env.conf` or `generated/`. Each install writes them again.
- Other edited config files are replaced on re-run, after a backup.
- GTK cursor and GNOME cursor and scroll keys are set on the first install only.
- A symlinked config (stow, dotfiles repo) is replaced by a copy. The link target is not changed.
- Run `./install.sh` again after a GPU, driver or Hyprland change.

## Troubleshooting

**NVIDIA: black screen or no session.** Check `cat /sys/module/nvidia_drm/parameters/modeset`. It must print `Y`.

```bash
echo 'options nvidia-drm modeset=1' | sudo tee /etc/modprobe.d/nvidia-drm.conf
sudo update-initramfs -u && sudo reboot
```

**Hybrid GPU: invisible or ghost cursor, black panel.** Confirm that `~/.config/hypr/generated/hardware.conf` has the `cursor` block. If an external display stays black, try `./install.sh --gpu nvidia`.

**Wrong scale.** Add a line to `local.conf`, for example `monitor = eDP-1, preferred, auto, 1.25`.

**Which session?** Choose **Omarchy (Hyprland)** or **Hyprland** in your display manager.

**Config error at login.** Run `./install.sh --verify-only` and check `hyprctl version`.

**Rollback.** Backups are in `~/.local/state/omarchy-ubuntu/backups/<timestamp>/`.

```bash
./install.sh --uninstall   # restore the latest backup; run again to step further back
```

Uninstall keeps installed packages. It removes the installed data only when it restores the first (pre-install) backup.

## Tests

```bash
scripts/test-hw-config.sh   # mocked GPU and form-factor cases
```

See [docs/compatibility-audit.md](docs/compatibility-audit.md) for the component-by-component scan.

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

## License

Original code, scripts and the Ubuntu installer in this repository are licensed under the **MIT License** (see [LICENSE](LICENSE)).

Upstream Omarchy code and assets, and other third-party icons, fonts and wallpapers, retain their respective licenses (see [ASSET_SOURCES.md](ASSET_SOURCES.md), [ASSET_LICENSES/](ASSET_LICENSES/) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
