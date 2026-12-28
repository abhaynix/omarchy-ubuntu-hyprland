# Quickshell 0.3.2 Porting Notes

Staged from `omacom/omarchy` (`quattro` / `shell/`) for Ubuntu 26.04.1 LTS + stock Quickshell `0.3.2` (`/usr/local/bin/quickshell`).

## Patches Applied
- **`services/BackgroundIntro.qml` (line 623):** Renamed `var native` → `var nativeSize` (`native` is a reserved keyword in Qt 6.10 QML/JS strict mode).
- **`plugins/background/Background.qml` (line 516):** Renamed `var native` → `var nativeSize`.
- **`plugins/panels/monitor/Model.js` (line 106):** Renamed `var native` → `var nativeMode`.

## Expected Warnings on Stock Quickshell 0.3.2
- `WARN: Unrecognized pragma "OmarchyLoadPatch"` — upstream uses a patched Quickshell fork for this pragma; harmless on stock `0.3.2`.
- Missing optional upstream binaries (`omarchy-hw-display`, `omarchy-bar-text-color`, `inotifywait`) and `default/splash/ui/Logo.qml` log warnings only and do not prevent `Configuration Loaded`.
- `config/omarchy/shell.json` is deployed alongside this directory to `${OMARCHY_PATH}/config/omarchy/shell.json` and `${OMARCHY_PATH}/shell/` so `firstPartyPluginsDir`, `defaultsPath`, and `scan-plugins` resolve cleanly.

## Fallback
- `bin/omarchy-shell-switch` defaults to `auto`: Quickshell when healthy, else the classic Waybar + Mako + Rofi stack. See "Shell Modes" in the top-level README.
- `OMARCHY_SHELL_DISABLED_PLUGINS` (space-separated ids) turns off plugins whose job an external daemon owns.
