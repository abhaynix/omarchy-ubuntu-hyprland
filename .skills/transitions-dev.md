# Transitions.dev (Cohesive State & Workspace Transitions)

Unify window, workspace, layer-shell (Waybar/Rofi/Mako/SwayOSD), and theme-switch transitions into one coherent system.

## Rules
1. **Unified directional language:**
   - Standard workspaces (`workspaces`): `slide` with `1.8` (`180ms`) `snappyOut` (or `fade` if zero-distraction is preferred) — avoid jarring `0`-duration teleports when adjacent workspaces share context, or keep `1.6` (`160ms`) subtle `slide`/`fade` so spatial orientation is preserved without lag.
   - Special workspaces (`specialWorkspaceIn` / `specialWorkspaceOut`): `slidevert` / `slide top` (`2.2`) and `slide bottom` (`1.6`) so scratchpads feel distinct from horizontal workspace switching.
   - Layer shells (`layersIn` / `layersOut`): `fade` + `1.6` (`160ms`) `snappyOut` / `1.1` (`110ms`) `snappyIn` so Rofi, SwayOSD, and Mako feel part of the same compositor rhythm.
2. **Theme-switch synchronization:**
   - `omarchy-theme-set` must update Hyprland (`hyprctl reload`), Waybar (`SIGUSR2`), Mako (`makoctl reload`), Ghostty (`SIGUSR2`), btop (`SIGUSR2`), and GTK3/4 `settings.ini` in a single pass without touching GNOME `gsettings` unless `OMARCHY_SYNC_GNOME=1`.
3. **Preserve GPU & cursor invariants:**
   - Never alter `AQ_DRM_DEVICES`, `no_hardware_cursors = true`, or `allow_tearing = false` during visual/motion tuning.
