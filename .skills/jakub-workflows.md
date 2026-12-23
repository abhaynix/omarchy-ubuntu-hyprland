# Jakub Workflows (Upskill / Break / Variant)

Practical verification loop for desktop rices: stress-test edge cases (**Break**), polish rough edges (**Upskill**), and document evaluated alternatives (**Variant**).

## 1. Break (Stress-Test Edge Cases)
- **1080p & Ultrawide scaling:** Check Waybar `modules-left` + `modules-center` + `modules-right` on `1920x1080` so `mpris`, `clock`, `custom/weather`, `custom/reminders`, and `custom/notifications` never overlap or clip.
- **Long titles / missing metadata:** Ensure `mpris` (`dynamic-len: 20`) and `custom/reminders` handle empty/long strings gracefully.
- **Rapid workspace switching:** Verify `workspaces` animation (`<= 1.8`, `snappyOut`) never stalls input.
- **Dual-GPU (Intel UHD 630 + NVIDIA Quadro T2000):** Confirm `AQ_DRM_DEVICES`, `no_hardware_cursors = true`, and `allow_tearing = false` remain untouched and `Hyprland --verify-config` passes.
- **Light & dark themes:** Verify all 24 themes render legible contrast in Waybar, Rofi, Mako, and Ghostty.

## 2. Upskill (Polish & Hardening)
- Replace any hard-coded colors in `hyprbars` / `config.rasi` / `waybar` with theme-sourced variables or clean fallbacks.
- Ensure `.skills/` is never copied into `~/.config/` by `install.sh`.

## 3. Variant (Compare & Pick)
- Document 1–2 evaluated alternatives (e.g., workspace `slide` `1.6` vs `0` instant switch; `0px` architectural corners vs `4px` micro-radius) and why the final choice was kept.
