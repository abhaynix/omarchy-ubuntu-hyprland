# Stage Show (Layer & Window Entry Choreography)

Choreograph entry direction, scale, and timing for newly opened windows, launchers, floating terminals, and notifications so they never clash or pop in flatly.

## Rules
1. **Separate roles by spatial plane:**
   - **Tiled windows:** Subtle `popin 92%` (`2.0`, `snappyOut`) — respects the grid without overlapping neighbors wildly.
   - **Floating/utility windows (popups, Ghostty float, calculator):** Clean `popin 90%` + `fadeIn` (`1.4`) so they emerge in-place over the active surface.
   - **Layer shells (Rofi launcher, SwayOSD, notifications):** `layersIn` `1.6` (`snappyOut`, `fade`) and `layersOut` `1.1` (`almostLinear`, `fade`) — no heavy slide that fights Waybar's top edge.
   - **Special scratchpad (`qconsole`):** `slide top` (`2.2`, `snappyOut`) / `slide bottom` (`1.6`, `snappyOut`).
2. **Avoid double-animation:**
   - Do not combine slow `fade` (`> 2.5`) with slow `windowsIn` (`> 3.0`); keep `fadeIn` shorter than or equal to `windowsIn` so windows never look washed out on arrival.
