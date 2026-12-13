# Imported Omarchy assets

Imported 2026-12-13 from `omarchy-src` commit `f31299defbfaeda0e06c03a07accc4cb18e1b679` and the official background stills repository commit `9296ce85bd77913e15ec20176d72e6d57d698295`.

- `icons/` remains byte-identical to the corresponding Omarchy set (367 files); no duplicate copy was needed.
- `applications/icons/` contains 48 Omarchy application icon PNGs copied from `omarchy-src/applications/icons/`. The current Ubuntu installer does not install these application-specific PNGs.
- `themes/` received 31 source theme files that were absent from the port. Existing Ubuntu `.conf` Hyprland theme adaptations were preserved; upstream `hyprland.lua` files were not imported.
- `themes/<theme>/backgrounds/` contains 101 still wallpapers from [omacom/omarchy-themes-backgrounds](https://github.com/omacom/omarchy-themes-backgrounds), under its MIT license. The repository's license is preserved in `ASSET_LICENSES/omarchy-themes-backgrounds-mit.txt`.
- Omarchy theme/app-icon licensing is preserved in `ASSET_LICENSES/omarchy-mit.txt`.

Animated intro and loop videos are separate upstream repositories and were not imported.
