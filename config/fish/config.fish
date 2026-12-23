# Omarchy Fish configuration for Ubuntu 26.04.1 LTS
set -g fish_greeting ""

# Omarchy runtime paths
set -gx OMARCHY_PATH "$HOME/.local/share/omarchy-ubuntu"
fish_add_path -g "$HOME/.local/bin" "$OMARCHY_PATH/bin" "$HOME/.cargo/bin"

# Ensure dpkg, Snap, and Flatpak .desktop entries are discoverable
if not set -q XDG_DATA_DIRS
    set -gx XDG_DATA_DIRS "/usr/local/share:/usr/share:/var/lib/snapd/desktop:$HOME/.local/share/flatpak/exports/share:/var/lib/flatpak/exports/share"
end

if status is-interactive
    if command -q starship
        starship init fish | source
    end
end
