/* Frosted Glass Waybar overrides (applied when window-glassy toggle is active) */
@define-color background rgba({{ background_rgb }}, 0.72);
@define-color dark_background rgba({{ dark_background_rgb }}, 0.72);
@define-color lighter_background rgba({{ lighter_background_rgb }}, 0.78);

window#waybar {
  background-color: @background;
}
