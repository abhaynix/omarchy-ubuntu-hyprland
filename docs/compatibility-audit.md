# Compatibility audit

Scope: Ubuntu 24.04 to 26.10 and Ubuntu-based distributions; Intel, AMD, NVIDIA,
hybrid and VM graphics; desktops and laptops; `x86_64` and `aarch64`.

Sources: two read-only scans of `main` (the first at `ce2a816`, the second dated
2026-12-29), Ubuntu package indexes (amd64; arm64 spot check on resolute) and
`Hyprland --verify-config` in 26.04 and 26.10 chroots. The chroot and package
results predate the merge of the two installers and were not repeated after it.

## Release support

| Ubuntu | Archive Hyprland | Result of the scan |
|---|---|---|
| 24.04 noble | none | cannot run without a third-party source |
| 25.04 plucky / 25.10 questing | 0.41.2, no hyprlock or hypridle | syntax too new |
| 26.04 resolute | 0.53.3 | passes |
| 26.10 stonking | 0.56.2, no hyprscrolling plugin | failed on the removed `togglesplit` dispatcher (fixed) |

The config needs Hyprland 0.53 or later (`windowrule { match:* = ... }` blocks).

## Findings and status

### Paths
| Finding | Status |
|---|---|
| No `/home/<user>` literal in the repo; `config/btop/btop.conf` has `/home/user` in an upstream comment | No action |
| `bin/omarchy-shell-switch` fell back to a clone under `$HOME/Development` | Fixed: Quickshell config deploys to `$OMARCHY_PATH/shell` |
| `.conf` files use `~/.config` and `~/.local/state`, ignoring custom `XDG_*` | Fixed: installer rewrites staged copies |

### GPU and DRM
| Finding | Status |
|---|---|
| Only Intel and NVIDIA were detected | Fixed: AMD, VM, software and simple-framebuffer are handled |
| `GSK_RENDERER`, `NVD_BACKEND` and software cursor set on every machine | Fixed: generated per topology |
| NVIDIA variables set from PCI vendor alone, even with nouveau | Fixed: proprietary variables need the `nvidia` driver |
| `nvidia_drm.modeset=1` not checked | Fixed: reported as a manual action |
| `AQ_DRM_DEVICES` paths contain `:` | Handled with `dri-*` symlinks |

### Display, input and hardware
| Finding | Status |
|---|---|
| Scale 1 and `GDK_SCALE=1` fixed | Fixed: generated `monitors.conf` |
| `kb_layout = us` fixed | Fixed: read from `/etc/default/keyboard` |
| Touchpad, gesture, lid, backlight binds always on | Fixed: `hw/*.conf`, sourced only when the part exists |
| Backlight dimming and keys on machines without a backlight | Fixed: `-c backlight`, no-op script, generated `hypridle.conf` |
| Waybar always lists `battery` | Fixed for `battery`; `bluetooth` and `power-profiles-daemon` still always listed |

### Packages, session and installer
| Finding | Status |
|---|---|
| One missing package aborted the install | Fixed: availability check, per-package retry |
| Hardcoded `x86_64` plugin path; hyprscrolling loaded on 0.54+ | Fixed: generated `plugins.conf` |
| `nvidia-vaapi-driver` installed everywhere; no Intel VA-API packages | Fixed: packages follow the GPU |
| Ghostty hardcoded as terminal | Fixed: fallbacks |
| Polkit agent path hardcoded | Fixed: auto-detected |
| No `pactl` fallback for volume keys; screenshot tools not checked | Fixed |
| No session entry, backup of all changed files, or uninstall | Fixed |

## Open items
- No desktop session has been started on real hardware; GPU logic is tested with mocked `/sys` trees.
- `ALT+TAB` calls the Quickshell plugin `io.github.pouriaalmassi.alt-tab`, which this repo does not ship.
- arm64 is not tested; it has no `intel-media-va-driver` or `i965-va-driver`.

## Not in this repo
`config/fish/functions/`, a `dev` workspace launcher (no `special:devterm`; the
scratchpad is `special:qconsole`), `swappy`/`satty`, `wofi`/`fuzzel`.
