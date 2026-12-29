# Design audit (2026-12-29)

## Fixed on this branch
| Finding | Where |
|---|---|
| Popups read `color0`-`color8`, which no theme defines, so surfaces stayed Tokyo Night on every theme | `ui_theme.py` |
| Popup buttons and calendar used stock GTK styling | `ui_theme.py` |
| Notification progress filled with solid accent and hid the text | `mako.conf.tpl` |
| Muted and status text below 4.5:1 on many themes (as low as 1.7:1) | resolver, templates |
| Window/layer animations 240-430ms, popin 87% | `looknfeel.conf` |
| Lock screen fades 500ms; no caps-lock color | `hyprlock` |
| Bluetooth icon shown with no adapter | `config.jsonc` |
| Glass alpha differed (0.72, 0.75, 0.78) | glass templates |
| Off-grid padding and 2px/3px selection bars | Waybar, Rofi, Ghostty, SwayOSD |
| `.skills/` was committed | `.gitignore` |

## Open
- Rounded-corner toggle affects Hyprland only, not Waybar, Rofi or Mako.
- Hyprbars button colors and group bar text are fixed values (hyprbars is off by default).
- `templates/shell.toml.tpl` does not exist, so Quickshell surface roles use fallbacks.
- Quickshell does not consume `fg_muted` / `*_text`.
- Ghostty palette 0 equals the background and palette 8 is faint on several themes (upstream parity).
- GTK/Qt apps get dark/light preference only; accent and font are left to the apps.
- Light-theme Rofi selection renders white rather than `lighter_background` in the headless test, before and after.

## Not present or left alone
- No `special:devterm`; the scratchpad is `special:qconsole`.
- Icons: 364 SVG templates (papercraft, arcade), all with square viewBoxes. They are
  multi-color app icons, not stroke glyphs, so they are unchanged.
- No Qt theme config in the repo.
- Hybrid-GPU cursor and DRM settings are untouched.
