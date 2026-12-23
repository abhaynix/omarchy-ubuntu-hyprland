# Taste Skill (Anti-Slop Visual Hierarchy, Typography & Theme Consistency)

Adapted from `Leonxlnx/taste-skill` and `anti-ui-slop` for Hyprland, Waybar, Rofi, Ghostty, and the 24 Omarchy themes.

## Rules
1. **Zero hard-coded color leaks:**
   - Waybar (`style.css`), Rofi (`config.rasi` + `rofi.rasi.tpl`), Mako (`mako.conf.tpl`), Ghostty (`ghostty.conf.tpl`), and GTK popups (`ui_theme.py`) must derive all foreground, background, accent, border, and urgent colors from the active theme tokens (`@background`, `@foreground`, `@accent`, `@urgent`, `@yellow`, `colors.toml`).
   - Never hard-code stray hex colors (e.g., `#1a1b26` or `#c0caf5`) where theme tokens exist.
2. **Consistent edge & spacing rhythm:**
   - Omarchy's signature is crisp `0px` architectural corners across windows (`rounding = 0`), Waybar, Rofi, Mako, and popups — do not mix rounded-pill slop (`16px`+) on one bar widget with `0px` everywhere else.
   - Waybar modules use consistent horizontal rhythm (`margin: 0 7px`, `padding: 0 4px`) with no clipped Nerd Font glyphs or crammed icons.
   - Long `mpris` or window titles must have explicit `max-length` / `dynamic-len` truncation so center modules never collide with left/right modules on 1080p (`1920x1080`).
3. **Typography (`JetBrainsMono Nerd Font`):**
   - Primary UI/terminal font: `"JetBrainsMono Nerd Font"`, with `"omarchy"` glyph font for brand/workspace icons and `"JetBrains Mono"` fallback.
   - Maintain legible contrast across both dark and light themes (e.g. `tokyo-night`, `catppuccin-latte`, `flexoki-light`, `rose-pine-dawn`).
4. **Ghostty & terminal polish:**
   - Clean padding (`window-padding-x/y`), crisp cursor, zero redundant visual noise.
