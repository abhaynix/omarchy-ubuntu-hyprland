# Omarchy -> Ubuntu 26.04.1 LTS Port Audit (`PORT_AUDIT.md`)
Automated comparison of [`./ubuntu-hyprland-port`](ubuntu-hyprland-port) against upstream [`./omarchy-src`](omarchy-src) (`4.0.0.alpha`, commit `f31299d`).
## Verification (2026-12-13) — read this first

The "25 / 25 (100%) parity" figure below is a **design mapping, not a test result**. Testing disproved it. Use this section as the current status.

Test environment: Ubuntu 26.04 chroot with the real archive packages, headless `sway` for client programs. No GPU, so **Hyprland itself was never started**.

| Check | Result |
|---|---|
| All `install.sh` apt packages exist in `resolute` | Pass |
| `install.sh --skip-packages` from clean HOME, then repeat run | Pass (after fix) |
| `Hyprland --verify-config` (0.53.3), all 24 themes | Pass (failed before this change) |
| GTK4 popups, toast deck, OTP redaction, history, bar reorder render | Pass |
| Waybar with repo config | Pass with `battery` removed (test machine has none) |
| `wf-recorder` writes a file, `tesseract` reads test text | Pass (smoke test only) |
| `mpvpaper` source build | Pass |
| Upstream static keybindings (`o.bind` literals) | 160 / 189 (was 129 / 189) |
| hyprbars / hyprscrolling plugins, toast/popup placement, gestures, lid switch, NVIDIA + Intel, lock/idle, webcam, voxtype, QR | **Not tested. Needs the real laptop.** |

### Fixed in this change
- `bindings.conf`: a comma in a description broke the "record region without audio" bind.
- `windows.conf`: `hyprbars:no_bar` rules failed config verification, so `install.sh` exited 1.
- `windows.conf`: popups and toasts had no window rules and would tile.
- `install.sh`: every repeat run made a new backup of `~/.config/hypr`.
- 31 keybindings added (laptop, media, resize, group, menu, lid), with `bin/omarchy-hw`.

### Upstream static keybindings still missing
Loop-generated binds are not counted by this check.

| Upstream file | Keys | Action |
|---|---|---|
| `applications.lua` | `SUPER + ALT + SHIFT + F` | File manager (cwd) |
| `applications.lua` | `SUPER + ALT + RETURN` | Tmux |
| `applications.lua` | `SUPER + CTRL + RETURN` | Herdr |
| `applications.lua` | `SUPER + SHIFT + Q` | Calculator |
| `applications.lua` | `XF86Calculator` | Calculator |
| `applications.lua` | `SUPER + SHIFT + ALT + M` | Music TUI |
| `applications.lua` | `SUPER + SHIFT + D` | Docker |
| `applications.lua` | `SUPER + SHIFT + O` | Obsidian |
| `applications.lua` | `SUPER + SHIFT + W` | Omawrite |
| `input-method.lua` | `CTRL + SPACE` | Direct input for the terminal prefix |
| `media.lua` | `SHIFT + XF86AudioPause` | Switch media source |
| `media.lua` | `SHIFT + XF86AudioPlay` | Switch media source |
| `utilities.lua` | `SUPER + D` | Agent dialogue |
| `utilities.lua` | `SUPER + CTRL + H` | Hardware menu |
| `utilities.lua` | `SUPER + SHIFT + code:201` | Omarchy menu |
| `utilities.lua` | `SUPER + ALT + K` | Tmux keybindings |
| `utilities.lua` | `SUPER + CTRL + K` | Herdr keybindings |
| `utilities.lua` | `SUPER + CTRL + comma` | Control notifications with the keyboard |
| `utilities.lua` | `SUPER + CTRL + ALT + Delete` | Toggle laptop display mirroring |
| `utilities.lua` | `switch:on:Apple SMC power/lid events` | (unnamed) |
| `utilities.lua` | `switch:off:Apple SMC power/lid events` | (unnamed) |
| `utilities.lua` | `switch:on:cros_ec_buttons` | (unnamed) |
| `utilities.lua` | `switch:off:cros_ec_buttons` | (unnamed) |
| `utilities.lua` | `switch:on:gpio-keys` | (unnamed) |
| `utilities.lua` | `switch:off:gpio-keys` | (unnamed) |
| `utilities.lua` | `SUPER + CTRL + S` | Share |
| `utilities.lua` | `SUPER + CTRL + R` | Set reminder |
| `utilities.lua` | `SUPER + CTRL + ALT + R` | Show reminders |
| `utilities.lua` | `SUPER + CTRL + D` | Display |

---

> Sections below are from the earlier audit. Their file and line counts predate this change and were not re-verified.

## Executive Summary
- **Target OS & Compositor**: Ubuntu 26.04.1 LTS (`Resolute Raccoon`), targeting packaged **Hyprland `0.53.3+ds-4`** with `hyprland-plugin-hyprbars` (`0.53.0-1`) & `hyprland-plugin-hyprscrolling` (`0.53.0-1`).
- **Host GPU Profile**: Hybrid Intel UHD Graphics 630 (`0x8086:0x3e9b`, `boot_vga=1`, driving `eDP-1` at `1920x1080@60Hz`) + NVIDIA Quadro T2000 (`0x10de:0x1fb8`, `boot_vga=0`, driver `595.99.02`).
- **Port Size**: **578 files** (550 text files totaling **16,236 lines**, plus 28 binary assets: 24 theme `preview.png` files, 3 icon `preview.png` files, and `omarchy.ttf`).
- **File-Level Breakdown (All 578 files)**: **433 OLD (74.9%)** | **85 MODIFIED (14.7%)** | **60 NEW (10.4%)**.
- **File-Level Breakdown (Text files only, 550 files)**: **405 OLD (73.6%)** | **85 MODIFIED (15.5%)** | **60 NEW (10.9%)**.
- **Line-Level Breakdown (16,236 text lines)**: **9,231 OLD (56.9%)** | **2,757 MODIFIED (17.0%)** | **4,248 NEW (26.2%)**.
- **Desktop Rice Feature Parity (25 subsystems)**: **9 Identical (36.0%)** + **16 Replaced (64.0%)** = **25 / 25 (100.0%) Effective Functional Desktop Parity** (0 Omitted, 0.0%).

### Methodology
1. Every file in `ubuntu-hyprland-port/` is mapped to its corresponding file(s) in `omarchy-src/` (including 1-to-many Lua module consolidations such as `default/hypr/bindings/*.lua` -> `config/hypr/bindings.conf` and `default/hypr/windows.lua` + `default/hypr/apps/*.lua` -> `config/hypr/windows.conf`).
2. **File-level status**: `OLD` = SHA-256 byte-identical to `omarchy-src`; `MODIFIED` = translated/adapted from mapped `omarchy-src` source(s); `NEW` = no upstream file counterpart in `omarchy-src` (note: `omarchy-src` `4.0.0.alpha` removed Waybar/Mako/Walker/Hyprlock in favor of `shell/` Quickshell, so Ubuntu's `config/waybar`, `config/mako`, `config/rofi`, `config/swayosd`, `hyprlock.conf`, and `hypridle.conf` count as `NEW` at the file/line level while scoring as `Replaced` in feature parity).
3. **Line-level status**: Computed over text files via `difflib.SequenceMatcher` opcodes against mapped upstream lines (`equal` -> `OLD`, `replace` -> `MODIFIED`, `insert` -> `NEW`; unmapped files contribute 100% of their lines to `NEW`).

## 1. File-Level & Line-Level Summary
| Metric Scope | Total | OLD (Untouched) | MODIFIED (Adapted) | NEW (Ubuntu-Added) |
|---|---:|---:|---:|---:|
| **Files (All, incl. 28 binaries)** | 578 | 433 (74.91%) | 85 (14.71%) | 60 (10.38%) |
| **Files (Text only)** | 550 | 405 (73.64%) | 85 (15.45%) | 60 (10.91%) |
| **Lines (Text files)** | 16,236 | 9,231 (56.86%) | 2,757 (16.98%) | 4,248 (26.16%) |

## 2. Component-by-Component Breakdown
| Component | Files (Total) | Files `O / M / N` | Lines (Port) | Lines `OLD` | Lines `MODIFIED` | Lines `NEW` | Primary Adaptation |
|---|---:|:---:|---:|---:|---:|---:|---|
| **Hyprland Configs & Toggles** | 23 | 0 / 9 / 14 | 818 | 32 (3.9%) | 575 (70.3%) | 211 (25.8%) | Lua `0.56.2` -> Hyprlang `0.53.3` + `plugins.conf` (`hyprbars`/`hyprscrolling`), `10/10` toggles, `xdg-desktop-portal` |
| **Keybindings & Region Packs** | 8 | 0 / 5 / 3 | 369 | 2 (0.5%) | 266 (72.1%) | 101 (27.4%) | `bindings.conf` + `bindings/` (`jis.conf`, `input-method.conf`, `regions/{global,cn}.conf`, `switch-region.sh`) |
| **Waybar & GTK4 Popups/Notices** | 11 | 0 / 1 / 10 | 2,128 | 7 (0.3%) | 170 (8.0%) | 1,951 (91.7%) | Waybar `0.15.0` + GTK4 popups (`calendar`, `weather`, `elsewhen`, `agents`, `bar_reorder`) + `notify_daemon` (`otp_redact`, `notify_history`) |
| **Mako (Fallback)** | 1 | 0 / 0 / 1 | 37 | 0 (0.0%) | 0 (0.0%) | 37 (100.0%) | Fallback notification daemon (`config/mako/config`) synced with `omarchy-toggle-dnd` |
| **Ghostty** | 1 | 0 / 1 / 0 | 40 | 34 (85.0%) | 5 (12.5%) | 1 (2.5%) | Preserved Omarchy config; added `JetBrains Mono` font fallback |
| **Rofi (Launcher & Menu)** | 1 | 0 / 0 / 1 | 15 | 0 (0.0%) | 0 (0.0%) | 15 (100.0%) | Ubuntu Wayland replacement for `walker` & Quickshell `omarchy.menu` |
| **SwayOSD** | 2 | 0 / 0 / 2 | 51 | 0 (0.0%) | 0 (0.0%) | 51 (100.0%) | Ubuntu GTK4 OSD replacement for Quickshell `osd` plugin |
| **Capture & AI Config** | 1 | 0 / 0 / 1 | 57 | 0 (0.0%) | 0 (0.0%) | 57 (100.0%) | `config/voxtype/config.toml` for Whisper voice-to-text dictation |
| **Themes & Templates** | 76 | 61 / 6 / 9 | 1,459 | 1,207 (82.7%) | 71 (4.9%) | 181 (12.4%) | All 24 themes + 5 `.lua->.conf` overrides + base & Frosted Glass `.tpl` templates (`waybar/rofi/mako/swayosd/ghostty`) |
| **Icons (SVG Sets)** | 367 | 367 / 0 / 0 | 5,556 | 5,556 (100.0%) | 0 (0.0%) | 0 (0.0%) | `icons/{papercraft,arcade,original}` SVG icon sets & previews preserved verbatim for dynamic retinting |
| **Scripts (`bin/`)** | 81 | 2 / 61 / 18 | 4,718 | 2,102 (44.6%) | 1,613 (34.2%) | 1,003 (21.3%) | 80 bash + 1 Python (`omarchy-hyprland-monitor-workspaces`), incl. Capture/OCR/QR/Webcam/Voxtype, `mpvpaper`, icons, glass, popups & notifications |
| **Assets & btop** | 3 | 3 / 0 / 0 | 279 | 279 (100.0%) | 0 (0.0%) | 0 (0.0%) | `omarchy.ttf`, `config/btop/btop.conf`, and `assets/gtk/glass.css` preserved byte-for-byte |
| **Installer & Docs** | 3 | 0 / 2 / 1 | 709 | 12 (1.7%) | 57 (8.0%) | 640 (90.3%) | Idempotent `install.sh` (`--region`, `--jis`, `mpvpaper` build, verification), `README.md`, and `.gitignore` |
| **TOTAL** | **578** | **433 / 85 / 60** | **16,236** | **9,231 (56.9%)** | **2,757 (17.0%)** | **4,248 (26.2%)** | **100% Functional Ubuntu Desktop Port** |

### Scope Excluded from `omarchy-src`
Per porting rules, Arch-specific OS lifecycle and Quickshell/i18n trees in `omarchy-src` were intentionally excluded:
- `migrations/` (450 files), `install/` (188 files), `shell/` Quickshell QML (330 files, functionally replaced by Waybar + GTK4 popups/notifications), `manual/` (2615 files), and Arch-only `bin/` system CLIs (81 desktop-rice scripts ported).

## 3. Feature Parity Score
- **Identical**: **9 / 25 (36.0%)**
- **Replaced / Adapted**: **16 / 25 (64.0%)**
- **Omitted**: **0 / 25 (0.0%)**
- **Effective Functional Desktop Parity (`Identical + Replaced`)**: **25 / 25 (100.0%)**

| Domain | Feature | Status | Notes |
|---|---|---|---|
| Hyprland | Core look & feel (`gaps_in/out`, `border_size`, `animations`, `dwindle`, `groupbar`) | **Identical** | `config/hypr/looknfeel.conf` translated from `default/hypr/looknfeel.lua` |
| Hyprland | Window & app rules (`suppress_event`, XWayland drag fix, PiP, Steam/games `idle_inhibit`) | **Identical** | `config/hypr/windows.conf` translated to `0.53` block `windowrule { match:* }` |
| Hyprland | Hybrid Intel + NVIDIA GPU env (`GSK_RENDERER=gl`, `NVD_BACKEND=direct`, `boot_vga` check) | **Identical** | `config/hypr/envs.conf` + `install.sh` dynamic `gpu-env.conf` |
| Hyprland | Quake console special workspace (`Super + grave` / `` ` ``) | **Replaced** | `omarchy-qconsole-toggle` opens Ghostty in `special:qconsole` |
| Hyprland | Touchpad gestures (3-finger workspace, special `qconsole`, 4-finger fullscreen) | **Replaced** | Static `0.53` `gesture =` rules in `input.conf` |
| Hyprland | Multi-monitor per-monitor workspace blocks (`1-10` per display), `scrolling` layout, `hyprbars` & all `10/10` toggles | **Replaced** | `omarchy-hyprland-monitor-workspaces` Python IPC daemon + `hyprland-plugin-hyprbars` & `hyprland-plugin-hyprscrolling` (`plugins.conf`) + `10/10` `toggles/*.conf` |
| Keybindings | Core WM bindings (focus, move, swap, resize, workspaces `1-10`, scratchpad, groups, zoom) | **Identical** | `config/hypr/bindings.conf` using `bindd`/`bindld`/`bindeld`/`bindm` |
| Keybindings | Universal clipboard (`Super+C/V/X/A`, terminal `Ctrl+Shift` aware) | **Identical** | `sendshortcut` + `bin/omarchy-clipboard-action` |
| Keybindings | App launchers (Ghostty, browser, Nautilus, editor, `btop`, fastfetch about) | **Replaced** | Ubuntu launchers (`omarchy-launch-*`) replacing `uwsm-app` & `omarchy-launch-tui` |
| Keybindings | JIS keyboard & region-specific binding modules | **Replaced** | `config/hypr/bindings/` (`jis.conf`, `input-method.conf`, `regions/{global,cn}.conf`, `switch-region.sh`) + `install.sh` `--region`/`--jis` flags |
| Waybar / Bar | Top bar layout (`26px`, Omarchy glyph, workspaces, clock, tray, net/bt/audio/battery/power) | **Replaced** | Waybar `0.15.0` (`config/waybar/`) replacing Quickshell `shell/plugins/bar` |
| Waybar / Bar | Interactive drag-reorder bar widgets & calendar/weather/elsewhen/agents popups | **Replaced** | GTK4 `omarchy-bar-reorder` (drag-and-drop + live `SIGUSR2` reload) & `omarchy-popup-{calendar,weather,elsewhen,agents}` |
| Mako / Notices | Notification popups (`top-right`, `380px`), urgency timeouts, click/dismiss, Do Not Disturb | **Replaced** | `omarchy-notify-daemon` (GDBus `org.freedesktop.Notifications`) + `mako` fallback + `omarchy-toggle-dnd` |
| Mako / Notices | Stacked toast deck, SMS code auto-redaction & persistent notification history UI | **Replaced** | GTK4 stacked toast deck (up to 5 toasts), `otp_redact.py` (`Copy Code` via `wl-copy`), & `omarchy-notify-history` (`0600` history) |
| Launcher & Menu | App launcher (`drun`), hierarchical control menu, keybindings & clipboard history search | **Replaced** | Rofi `2.0.0` Wayland + `cliphist` + `hyprctl binds` parser replacing `walker`/`omarchy.menu` |
| Launcher & Menu | Emoji picker (`Super + Ctrl + E`) | **Replaced** | Curated emoji picker in `omarchy-menu-emoji` replacing full Unicode panel |
| OSD & Lock | Volume/brightness OSD (`SwayOSD`), lock screen (`hyprlock`), idle daemon (`hypridle` `150s`/`300s`) | **Replaced** | Ubuntu packages replacing Quickshell `osd` & `lock` plugins |
| Capture | Region/window/fullscreen screenshots & color picker | **Replaced** | `grim` + `slurp` + `wl-copy` & `hyprpicker -a` replacing `omasnap` |
| Capture & AI | Screen recording, OCR/QR capture, webcam overlay & voice dictation (`voxtype`) | **Replaced** | `wf-recorder`/`gpu-screen-recorder`, `tesseract` OCR, `zbarimg` QR, `ffplay`/`mpv` PiP webcam (`WebcamOverlay` rules), & `omarchy-voxtype` (`whisper.cpp`/`faster-whisper` + `wtype`/`ydotool`) |
| Ghostty | Ghostty config, padding, CSI-u keys, `epoll` async backend, live `SIGUSR2` theme reload | **Identical** | `config/ghostty/config` (added `"JetBrains Mono"` fallback font) |
| Themes | All 24 built-in theme palettes (`colors.toml`, `preview.png`, `btop.theme`, `chromium.theme`, `keyboard.rgb`) | **Identical** | 59/59 color & preview files copied byte-for-byte |
| Themes | 5 theme-specific Hyprland overrides (`kanagawa`, `last-horizon`, `lumon`, `retro-82`, `solitude`) | **Identical** | Translated from `hyprland.lua` to `hyprland.conf` |
| Themes | Color resolver & template engine (`mix`, gradients, user templates) | **Identical** | `omarchy-theme-color` (untouched) + `omarchy-theme-set-templates` (`mawk`-safe) |
| Themes | Theme/background pickers, wallpaper cycling & generated Omarchy glyph wallpaper | **Replaced** | Rofi preview pickers + `swaybg` + ImageMagick replacing Quickshell + `owe` |
| Themes | Animated `.mp4` wallpaper intros/loops, SVG app-icon retint & Frosted Glass CSS | **Replaced** | `mpvpaper` (+ `ffmpeg`/`swaybg` fallback), `icons/{papercraft,arcade,original}` + `omarchy-theme-set-icons`, & `assets/gtk/glass.css` + `*-glass.*.tpl` + `omarchy-theme-set-glass` |

## 4. Unified Diff Summary of Breaking Changes for Ubuntu 26.04.1 LTS
### 4.1 Hyprland Entrypoint (`0.56.2` Lua -> `0.53.3` Hyprlang)
Ubuntu 26.04.1 ships `hyprland 0.53.3` (`libhyprlang2`), which does not support `hyprland.lua` or `hl.*`/`o.*` APIs.

```diff
--- a/omarchy-src/config/hypr/hyprland.lua
+++ b/ubuntu-hyprland-port/config/hypr/hyprland.conf
@@ -1,32 +1,20 @@
--- Learn how to configure Hyprland: https://wiki.hypr.land/Configuring/Start/
+# Omarchy Hyprland configuration ported to Ubuntu 26.04.1 LTS (Hyprland 0.53.3+)
+# Translated from omarchy-src (v4.0.0.alpha Lua) into Hyprland 0.53.3 Hyprlang syntax.
 
--- Omarchy's bootstrap keeps path setup out of this user config.
-dofile((os.getenv("OMARCHY_PATH") or "/usr/share/omarchy") .. "/default/hypr/bootstrap.lua")
+# Load modular configuration files
+source = ~/.config/hypr/envs.conf
+source = ~/.config/hypr/monitors.conf
+source = ~/.config/hypr/input.conf
+source = ~/.config/hypr/looknfeel.conf
+source = ~/.config/hypr/windows.conf
+source = ~/.config/hypr/bindings.conf
+source = ~/.config/hypr/autostart.conf
 
--- Disable all Omarchy default bindings. Add your own in hypr/bindings.lua.
--- omarchy_default_bindings = false
---
--- Or disable only bindings for Omarchy's preinstalled apps/web apps while
--- keeping core window-manager bindings:
--- omarchy_preinstalled_bindings = false
---
--- Disable Omarchy's default touchpad gestures. Add your own in hypr/input.lua.
--- omarchy_default_gestures = false
+# Dynamic active theme overrides generated by omarchy-theme-set
+source = ~/.local/state/omarchy/current/theme/hyprland.conf
 
--- Load Omarchy defaults.
-require("default.hypr.omarchy")
+# Dynamic runtime toggle overrides (e.g. window-no-gaps, no-animations, window-opaque)
+source = ~/.local/state/omarchy/toggles/hypr/active.conf
 
--- Put your personal overrides in these files. They're loaded after Omarchy's
--- defaults so package updates can improve the defaults without rewriting your
--- ~/.config/hypr files.
-require("hypr.monitors")
-require("hypr.input")
-require("hypr.bindings")
-require("hypr.looknfeel")
-require("hypr.autostart")
-
--- Toggle config flags dynamically.
-require("default.hypr.toggles")
-
--- Add any other personal Hyprland configuration below.
--- o.window("qemu", { workspace = "5" })
+# Personal overrides (place customizations here so updates leave core files clean)
+# windowrule = workspace 5, match:class ^(qemu)$
```

### 4.2 Hyprland `0.53` Rule, Gradient & Theme Overrides
`themes/*/hyprland.lua` table-based `hl.config` calls and `hyprland.lua.tpl` gradient tables were translated to Hyprland `0.53.3` `rgb()`/`rgba()` Hyprlang syntax.

```diff
--- a/omarchy-src/default/themed/hyprland.lua.tpl
+++ b/ubuntu-hyprland-port/templates/hyprland.conf.tpl
@@ -1,18 +1,13 @@
-local active_border_color = {{ hypr_gradient hyprland_active_border accent }}
-local inactive_border_color = {{ hypr_gradient hyprland_inactive_border rgba(595959aa) }}
+# Generated Hyprland 0.53.3 theme overrides
+$activeBorderColor = {{ hypr_conf_border hyprland_active_border accent }}
+$inactiveBorderColor = {{ hypr_conf_border hyprland_inactive_border rgba(595959aa) }}
 
-hl.config({
-  general = {
-    col = {
-      active_border = active_border_color,
-      inactive_border = inactive_border_color,
-    },
-  },
+general {
+    col.active_border = $activeBorderColor
+    col.inactive_border = $inactiveBorderColor
+}
 
-  group = {
-    col = {
-      border_active = active_border_color,
-      border_inactive = inactive_border_color,
-    },
-  },
-})
+group {
+    col.border_active = $activeBorderColor
+    col.border_inactive = $inactiveBorderColor
+}
```

```diff
--- a/omarchy-src/themes/solitude/hyprland.lua
+++ b/ubuntu-hyprland-port/themes/solitude/hyprland.conf
@@ -1,21 +1,15 @@
-local active_border_color = { colors = { "rgba(798186ee)", "rgba(caccccee)" }, angle = 45 }
-local inactive_border_color = "rgb(1e1e1e)"
+# Solitude theme Hyprland 0.53.3 overrides (ported from themes/solitude/hyprland.lua)
+general {
+    col.active_border = rgba(798186ee) rgba(caccccee) 45deg
+    col.inactive_border = rgb(1e1e1e)
+}
 
-hl.config({
-  general = {
-    col = {
-      active_border = active_border_color,
-      inactive_border = inactive_border_color,
-    },
-  },
-  group = {
-    col = {
-      border_active = active_border_color,
-      border_inactive = inactive_border_color,
-    },
-  },
-  decoration = {
-    rounding = 6,
-    rounding_power = 3,
-  },
-})
+group {
+    col.border_active = rgba(798186ee) rgba(caccccee) 45deg
+    col.border_inactive = rgb(1e1e1e)
+}
+
+decoration {
+    rounding = 6
+    rounding_power = 3
+}
```

### 4.3 XDG Desktop Portal & Share Picker
Removed Arch-packaged `folio` file chooser and `hyprland-preview-share-picker` in favor of Ubuntu's GTK portal.

```diff
--- a/omarchy-src/config/xdg-desktop-portal/hyprland-portals.conf
+++ b/ubuntu-hyprland-port/config/xdg-desktop-portal/hyprland-portals.conf
@@ -1,4 +1,4 @@
 [preferred]
 default=hyprland;gtk
-org.freedesktop.impl.portal.FileChooser=folio;gtk
+org.freedesktop.impl.portal.FileChooser=gtk
 org.freedesktop.impl.portal.Secret=gnome-keyring
```

```diff
--- a/omarchy-src/config/hypr/xdph.conf
+++ b/ubuntu-hyprland-port/config/hypr/xdph.conf
@@ -1,4 +1,3 @@
 screencopy {
     allow_token_by_default = true
-    custom_picker_binary = hyprland-preview-share-picker
 }
```

### 4.4 Ghostty Font Fallback on Ubuntu
Added Ubuntu's `fonts-jetbrains-mono` (`JetBrains Mono`) as an explicit secondary `font-family` fallback.

```diff
--- a/omarchy-src/config/ghostty/config
+++ b/ubuntu-hyprland-port/config/ghostty/config
@@ -1,7 +1,9 @@
-# Dynamic theme colors
+# Ghostty configuration ported from omarchy-src/config/ghostty/config
+# Dynamic theme colors generated by omarchy-theme-set
 config-file = ?"~/.local/state/omarchy/current/theme/ghostty.conf"
 
-# Font
+# Font (Nerd Font primary with Ubuntu's JetBrains Mono fallback)
 font-family = "JetBrainsMono Nerd Font"
+font-family = "JetBrains Mono"
 font-style = Regular
 font-size = 9
@@ -11,5 +13,5 @@
 window-padding-x = 14
 window-padding-y = 14
-confirm-close-surface=false
+confirm-close-surface = false
 resize-overlay = never
 gtk-toolbar-style = flat
@@ -20,5 +22,4 @@
 
 # Cursor styling + SSH session terminfo
-# (all shell integration options must be passed together)
 shell-integration-features = no-cursor,ssh-env
 
@@ -26,7 +27,5 @@
 keybind = shift+insert=paste_from_clipboard
 keybind = control+insert=copy_to_clipboard
-# Send Shift+Enter as CSI-u so TUIs can distinguish it from Enter.
 keybind = shift+enter=csi:13;2u
-# Legacy encoding sends Alt+Shift+Enter the same as Alt+Enter; send CSI-u so tmux can match M-S-Enter.
 keybind = alt+shift+enter=csi:13;4u
 keybind = super+control+shift+alt+arrow_down=resize_split:down,100
@@ -38,4 +37,4 @@
 mouse-scroll-multiplier = 0.95
 
-# Fix general slowness on hyprland (https://github.com/ghostty-org/ghostty/discussions/3224)
+# Fix general slowness on hyprland
 async-backend = epoll
```

### 4.5 Hyprland Dispatchers (`hl.dsp.*` -> `0.53.3` Dispatchers)
Replaced `hl.dsp.window.*` Lua dispatcher expressions and `hl.dsp.send_key_state` (post-`0.53`) with native Hyprland `0.53.3` dispatchers (`pin`, `togglefloating`, `resizewindowpixel`, `centerwindow`, `alterzorder`, `setprop`, `sendshortcut`).

```diff
--- a/omarchy-src/bin/omarchy-hyprland-window-pop
+++ b/ubuntu-hyprland-port/bin/omarchy-hyprland-window-pop
@@ -1,11 +1,10 @@
 #!/bin/bash
 
-# omarchy:summary=Toggle to pop-out a tile to stay fixed on a display basis.
-# omarchy:args=[width height x y]
+# Pop out active window as floating, centered, pinned overlay (Hyprland 0.53.3)
 
-width=${1:-1300}
-height=${2:-900}
-x=${3:-}
-y=${4:-}
+set -euo pipefail
+
+width=${1:-1100}
+height=${2:-750}
 
 read -r pinned addr < <(hyprctl activewindow -j | jq -r '"\(.pinned // false) \(.address // "")"')
@@ -13,73 +12,7 @@
 window="address:$addr"
 
-hypr_dispatch() {
-  local lua="$1"
-  shift
-
-  hyprctl dispatch "$lua" >/dev/null 2>&1 || hyprctl dispatch "$@" >/dev/null
-}
-
-hypr_batch() {
-  local joined="" cmd out line total=0 ok_count=0
-  for cmd in "$@"; do
-    joined+="${joined:+ ; }dispatch $cmd"
-  done
-  out=$(hyprctl --batch "$joined" 2>/dev/null) || return 1
-  while IFS= read -r line; do
-    [[ -n $line ]] || continue
-    (( ++total ))
-    [[ $line == "ok" ]] && (( ++ok_count ))
-  done <<<"$out"
-  if (( total == $# && ok_count == $# )); then
-    return 0
-  elif (( ok_count == 0 )); then
-    return 1
-  fi
-  return 2
-}
-
 if [[ $pinned == "true" ]]; then
-  status=0
-  hypr_batch \
-    "hl.dsp.window.pin({ window = \"$window\" })" \
-    "hl.dsp.window.float({ window = \"$window\", action = \"toggle\" })" \
-    "hl.dsp.window.tag({ window = \"$window\", tag = \"-pop\" })" || status=$?
-  if (( status == 1 )); then
-    hypr_dispatch "hl.dsp.window.pin({ window = \"$window\" })" pin "$window"
-    hypr_dispatch "hl.dsp.window.float({ window = \"$window\", action = \"toggle\" })" togglefloating "$window"
-    hypr_dispatch "hl.dsp.window.tag({ window = \"$window\", tag = \"-pop\" })" tagwindow -pop "$window"
-  elif (( status != 0 )); then
-    exit 1
-  fi
+  hyprctl --batch "dispatch pin $window ; dispatch togglefloating $window ; dispatch tagwindow -pop $window" >/dev/null
 else
-  if [[ -n $x && -n $y ]]; then
-    move_lua="hl.dsp.window.move({ window = \"$window\", x = $x, y = $y })"
-  else
-    move_lua="hl.dsp.window.center({ window = \"$window\" })"
-  fi
-
-  status=0
-  hypr_batch \
-    "hl.dsp.window.float({ window = \"$window\", action = \"toggle\" })" \
-    "hl.dsp.window.resize({ window = \"$window\", x = $width, y = $height })" \
-    "$move_lua" \
-    "hl.dsp.window.pin({ window = \"$window\" })" \
-    "hl.dsp.window.alter_zorder({ window = \"$window\", mode = \"top\" })" \
-    "hl.dsp.window.tag({ window = \"$window\", tag = \"+pop\" })" || status=$?
-  if (( status == 1 )); then
-    hypr_dispatch "hl.dsp.window.float({ window = \"$window\", action = \"toggle\" })" togglefloating "$window"
-    hypr_dispatch "hl.dsp.window.resize({ window = \"$window\", x = $width, y = $height })" resizeactive exact "$width" "$height" "$window"
-
-    if [[ -n $x && -n $y ]]; then
-      hypr_dispatch "$move_lua" moveactive "$x" "$y" "$window"
-    else
-      hypr_dispatch "$move_lua" centerwindow "$window"
-    fi
-
-    hypr_dispatch "hl.dsp.window.pin({ window = \"$window\" })" pin "$window"
-    hypr_dispatch "hl.dsp.window.alter_zorder({ window = \"$window\", mode = \"top\" })" alterzorder top "$window"
-    hypr_dispatch "hl.dsp.window.tag({ window = \"$window\", tag = \"+pop\" })" tagwindow +pop "$window"
-  elif (( status != 0 )); then
-    exit 1
-  fi
+  hyprctl --batch "dispatch togglefloating $window ; dispatch resizewindowpixel exact $width $height,$window ; dispatch centerwindow ; dispatch pin $window ; dispatch alterzorder top,$window ; dispatch tagwindow +pop $window" >/dev/null
 fi
```

```diff
--- a/omarchy-src/bin/omarchy-hyprland-window-transparency-toggle
+++ b/ubuntu-hyprland-port/bin/omarchy-hyprland-window-transparency-toggle
@@ -1,5 +1,5 @@
 #!/bin/bash
 
-# omarchy:summary=Toggles transparency for the currently focused window.
+# Toggle opacity on the currently active window (Hyprland 0.53.3)
 
 set -euo pipefail
@@ -9,11 +9,3 @@
 
 window="address:$addr"
-opacity=$(hyprctl getprop "$window" opacity)
-inactive_opacity=$(hyprctl getprop "$window" opacity_inactive)
-
-if [[ $opacity == "1" && $inactive_opacity == "1" ]]; then
-  hyprctl dispatch "hl.dsp.window.tag({ window = \"$window\", tag = \"+transparent\" })" >/dev/null
-  hyprctl dispatch "hl.dsp.window.set_prop({ window = \"$window\", prop = \"opaque\", value = \"false\" })" >/dev/null
-else
-  hyprctl dispatch "hl.dsp.window.set_prop({ window = \"$window\", prop = \"opaque\", value = \"toggle\" })" >/dev/null
-fi
+hyprctl dispatch setprop "$window" opaque toggle >/dev/null
```

### 4.6 Template Engine Compatibility (`gawk` `RT` -> Ubuntu `mawk` `\n`)
Ubuntu's default `awk` is `mawk`, where GNU `awk`'s `RT` variable is empty (which collapsed rendered configs onto a single line). Replaced `RT` with explicit `\n` and replaced Lua `hypr_gradient` with Hyprlang `hypr_conf_border`.

```diff
--- a/omarchy-src/bin/omarchy-theme-set-templates
+++ b/ubuntu-hyprland-port/bin/omarchy-theme-set-templates
@@ -29,5 +18,4 @@
 MIX_TOKEN_PATTERN='\{\{[[:space:]]*mix(_strip|_rgb)?[[:space:]]+[A-Za-z0-9_]+[[:space:]]+[A-Za-z0-9_]+[[:space:]]+[0-9]+([.][0-9]+)?%?[[:space:]]*\}\}'
-GRADIENT_TOKEN_PATTERN='\{\{[[:space:]]*(hypr_gradient|gradient_start|shell_gradient)[[:space:]]+[^}]+[[:space:]]*\}\}'
-
-# Convert hex color to decimal RGB (e.g., "#1e1e2e" -> "30,30,46")
+GRADIENT_TOKEN_PATTERN='\{\{[[:space:]]*(hypr_conf_border|gradient_start|gradient_start_strip)[[:space:]]+[^}]+[[:space:]]*\}\}'
+
 hex_to_rgb() {
@@ -113,5 +98,15 @@
 
-hypr_gradient_value() {
-  local spec index value
-
+color_to_hyprlang() {
+  local color="$1"
+  if [[ $color =~ ^#([0-9A-Fa-f]{6})$ ]]; then
+    REPLY="rgb(${BASH_REMATCH[1]})"
+  elif [[ $color =~ ^#([0-9A-Fa-f]{8})$ ]]; then
+    REPLY="rgba(${BASH_REMATCH[1]})"
+  else
+    REPLY="$color"
+  fi
+}
+
+hypr_conf_border_value() {
+  local spec index value=""
   resolve_theme_ref "$1" "${2:-}"
@@ -213,4 +181,4 @@
   case "$fn" in
-    hypr_gradient)
-      hypr_gradient_value "$key" "$fallback"
+    hypr_conf_border)
+      hypr_conf_border_value "$key" "$fallback"
       ;;
@@ -425,8 +310,5 @@
         output = ARGV[i + 1]
-        # RT holds the terminator each line was read with, so a template that
-        # ends without a newline renders without one, as sed left it.
-        while ((getline line < template) > 0) printf "%s%s", render(line), RT > output
+        while ((getline line < template) > 0) printf "%s\n", render(line) > output
         close(template)
         close(output)
-        # A template with no lines still leaves its output file behind.
         printf "" >> output
```

### 4.7 Summary of Non-Diffed Architectural Replacements
- **Lua `windowrule` / `layerrule` (`default/hypr/windows.lua`, `apps/*.lua`) -> `config/hypr/windows.conf`**: Translated to Hyprland `0.53` block syntax (`windowrule { name = ...; match:class = ...; ... }`, `layerrule { name = ...; match:namespace = ...; ... }`); omitted `windowrulev2` (deprecated in `0.53`).
- **Quickshell (`shell/`) & `walker` -> Waybar + Mako + Rofi + SwayOSD + Hyprlock + Hypridle**: Replaced QML shell widgets/notifications/launcher/OSD/lock with `waybar` (`0.15.0`), `mako-notifier` (`1.10.0`), `rofi` (`2.0.0` Wayland), `swayosd` (`0.3.0`), `hyprlock` (`0.9.2`), `hypridle` (`0.1.7`), `grim`/`slurp`, and `swaybg`.
- **Hybrid GPU Env (`default/hypr/nvidia.lua`) -> `config/hypr/envs.conf` + `install.sh`**: Preserves `GSK_RENDERER=gl` and `NVD_BACKEND=direct`, while inspecting `/sys/bus/pci/devices/*/boot_vga` so Intel-display hybrid laptops do not force `LIBVA_DRIVER_NAME=nvidia` or `__GLX_VENDOR_LIBRARY_NAME=nvidia`.
