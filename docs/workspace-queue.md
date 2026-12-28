# Queue-style workspaces

When a numbered workspace empties, the occupied ones shift to close the gap.

| Action | Command |
|---|---|
| Toggle | `SUPER + CTRL + Q` or `omarchy-hyprland-workspace-queue --toggle` |
| Check state | `omarchy-hyprland-workspace-queue --status` |
| Preview | `omarchy-hyprland-workspace-queue --dry-run` |
| Compact once | `omarchy-hyprland-workspace-queue --once` |

Settings (optional), in `~/.config/hypr/workspace-queue.conf`:

    MODE=compact_down   # or pull_prev
    KEEP=9,10           # never moved or filled

Behaviour to expect:
- Each monitor compacts within its own block (1-10, 11-20, ...).
- Moving a window to a far workspace pulls it back to the first free slot. Add
  that id to `KEEP` to park windows there.
- `pull_prev` packs toward the highest occupied workspace.
- A monitor showing a scratchpad waits until the scratchpad is closed.
- Workspaces holding window groups stay where they are.
- Moved windows are re-tiled, so custom split sizes may change.
- Per-workspace layout choices stay with the workspace number, not the windows.

Needs only `python3` and `hyprctl`, both already required by the installer.
