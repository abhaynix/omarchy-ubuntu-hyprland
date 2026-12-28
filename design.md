# Design tokens and rules

Source of truth: `themes/<name>/colors.toml`, resolved by `bin/omarchy-theme-color`
and rendered to `current/theme/tokens.toml` from `templates/tokens.toml.tpl`.
Waybar, Rofi, Mako, Hyprlock and the other templates render from the same palette.

## Color
| Token | Source |
|---|---|
| `bg_base` / `bg_surface` / `bg_elevated` | `background` / `dark_background` / `lighter_background` |
| `border_subtle` / `border_active` | `muted` / `hyprland_active_border` or `accent` |
| `fg_primary` / `fg_muted` | `foreground` / derived from `dark_foreground` |
| `accent` / `accent_alt` | `accent` / `magenta` |
| `success` / `warning` / `error` | `green` / `yellow` / `red` |
| `*_text` | the same color, adjusted for 4.5:1 on all three backgrounds |

Use plain tokens for borders and fills, `*_text` and `fg_muted` for text.

## Type
JetBrainsMono Nerd Font for the bar, launcher, notifications, popups, lock screen
and terminal. No UI sans is introduced: monospace everywhere is part of the look.
Sizes: 11 caption, 12 bar and body, 13 title, 64 lock clock. Terminal size is a
personal setting.

## Shape and spacing
- Radius: 0 by default; 6 with the rounded-corners toggle; 8 on popped windows.
- Border: 2px for windows, inputs that hold focus and critical alerts; 1px for
  popups, notifications, menus and tooltips.
- Spacing: 4/8px grid (Hyprland keeps upstream gaps 5/10).

## Depth
Blur and shadow are off by default, which is also the fallback for VMs and weak
GPUs. Glass toggles use blur size 4, passes 2, surface alpha 0.75 (0.80 raised).
The launcher dims the backdrop by 0.35.

## Motion
100-220ms, decelerating, no overshoot. Enter 180-200ms, exit 110-140ms,
hover 120ms. Workspace switches stay instant.
