/* Frosted Glass Rofi overrides (applied when window-glassy toggle is active) */
window {
    background-color: rgba({{ background_rgb }}, 0.78);
}

inputbar {
    background-color: rgba({{ dark_background_rgb }}, 0.72);
}

element selected.normal,
element selected.active,
element selected.urgent {
    background-color: rgba({{ lighter_background_rgb }}, 0.80);
}
