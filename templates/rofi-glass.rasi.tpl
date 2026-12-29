/* Frosted Glass Rofi overrides (applied when window-glassy toggle is active) */
window {
    background-color: rgba({{ background_rgb }}, 0.75);
    border: 1px;
    border-radius: 0px;
}

inputbar {
    background-color: rgba({{ dark_background_rgb }}, 0.75);
    border-radius: 0px;
}

element selected.normal,
element selected.active,
element selected.urgent {
    background-color: rgba({{ lighter_background_rgb }}, 0.80);
    border-radius: 0px;
}
