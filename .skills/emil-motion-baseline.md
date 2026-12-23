# Emil's Motion Baseline (Hyprland 0.53.3)

Core physics for desktop motion: crisp, fast, intentional easing with zero floaty overshoot.

## Rules
1. **Use decelerating ease-out curves for entrances and state changes.**
   - Preferred Hyprland bezier: `bezier = snappyOut, 0.22, 1, 0.36, 1` (fast launch, smooth settle, no bounce).
   - Preferred exit curve: `bezier = snappyIn, 0.4, 0, 1, 1` or `almostLinear, 0.5, 0.5, 0.75, 1` (exits should get out of the way faster than entrances).
   - Never use `overshot` / bounce curves (`y > 1.0`) for productivity windows, launchers, or bars.
2. **Keep durations in the 120–260ms band** (Hyprland speed units are 100ms per `1.0`):
   - `windowsIn`: `1.8`–`2.4` (`180–240ms`), `popin 92%` (subtle scale, never `80%` zoom).
   - `windowsOut`: `1.2`–`1.6` (`120–160ms`), `popin 94%`.
   - `windowsMove`: `1.8`–`2.2` (`180–220ms`) for tiling/resize reflow.
   - `border`: `2.0`–`2.5` (`200–250ms`) so focus changes feel immediate.
   - `fade` / `fadeIn` / `fadeOut`: `1.2`–`1.8` (`120–180ms`).
3. **Never let motion block input.** Rapid workspace or window switching must feel instant even mid-animation.
