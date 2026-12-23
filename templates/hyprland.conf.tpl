# Generated Hyprland 0.53.3 theme overrides
$activeBorderColor = {{ hypr_conf_border hyprland_active_border accent }}
$inactiveBorderColor = {{ hypr_conf_border hyprland_inactive_border rgba(595959aa) }}

general {
    col.active_border = $activeBorderColor
    col.inactive_border = $inactiveBorderColor
}

group {
    col.border_active = $activeBorderColor
    col.border_inactive = $inactiveBorderColor
}

plugin {
    hyprbars {
        bar_color = rgb({{ background_strip }})
        col.text = rgb({{ foreground_strip }})
    }
}
