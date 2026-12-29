# Compatibility audit (read-only scan of `main` at ce2a816)

Sources: repo scan, Ubuntu package indexes (amd64; arm64 spot check on resolute),
and `Hyprland --verify-config` in 26.04 and 26.10 chroots.

## Blockers

| Ubuntu | Archive Hyprland | Repo config |
|---|---|---|
| 24.04 noble | none | cannot run without a third-party source |
| 25.04 plucky / 25.10 questing | 0.41.2, no hyprlock or hypridle | syntax too new |
| 26.04 resolute | 0.53.3 | passes |
| 26.10 stonking | 0.56.2, no hyprscrolling plugin | fails: `togglesplit` dispatcher removed |

## 1. Paths
- No `/home/<user>` literal in the repo.
- `bin/omarchy-shell-switch` falls back to `$HOME/Development/omarchy-ubuntu-hyprland/config/quickshell`. `config/quickshell` is never deployed, so Quickshell mode needs that clone path.
- `.conf` files use `~/.config` and `~/.local/state`, which ignore custom `XDG_*` values.
- `install.sh` writes `$HOME/.local/share/...` into `.bashrc` and ignores `XDG_DATA_HOME` there.

## 2. GPU and DRM
- No PCI bus ID in git. `install.sh` detects from PCI and links `dri-nvidia` / `dri-intel` (needed because Aquamarine splits `AQ_DRM_DEVICES` on `:`).
- Only NVIDIA and Intel are detected. AMD, VM, ARM and simpledrm are not handled.
- `envs.conf` sets `GSK_RENDERER=gl` and `NVD_BACKEND=direct` on every machine.
- `looknfeel.conf` and `hyprland.conf` set `cursor:no_hardware_cursors` on every machine.
- NVIDIA env vars are set from the PCI vendor alone, even with nouveau or no driver.
- Default mode: the script says `nvidia`, help and AGENTS.md say `hybrid`.

## 3. Display and input
- `monitors.conf`: scale 1 and `GDK_SCALE=1` fixed.
- `input.conf`: `kb_layout = us` fixed; touchpad block and gestures always on.
- `bindings.conf`: brightness, keyboard backlight, touchpad and lid binds always on.
- README says JIS is auto-detected. No code does this.
- `brightnessctl` calls have no `-c backlight`, so a desktop can dim a keyboard LED.
- Waybar always lists `battery`.

## 4. Hardware workarounds
- Software cursor is global (see 2).
- The repo has no DPMS bounce `exec-once`.

## 5. Ubuntu versions and packages
- `plugins.conf` hardcodes `/usr/lib/x86_64-linux-gnu` (breaks arm64) and loads hyprscrolling, which is core from 0.54.
- One flat apt list: a single missing name aborts the whole install.
- `nvidia-vaapi-driver` is installed on every machine.
- No Intel VA-API driver packages in the list.
- `rofi-wayland` does not exist on Ubuntu. `rofi` 1.7.5 (24.04 to 25.10) is the X11 build.
- arm64 has no `intel-media-va-driver` or `i965-va-driver`.
- `togglesplit` must be `layoutmsg, togglesplit` from 0.54.

## 6. Shell and session
- Login shell and display manager are not changed by `install.sh`. `bin/omarchy-setup-greetd` does change the DM, only when run by hand.
- No session `.desktop` file or launcher wrapper.
- `install.sh` changes files with no backup: GTK `settings.ini`, `~/.icons/default`, `mimeapps.list`; also GNOME gsettings.
- `xdg-mime` overwrites existing image and directory defaults on each run.
- No uninstall path.
