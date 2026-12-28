* {
    bg-col:          {{ background }};
    bg-alt:          {{ dark_background }};
    fg-col:          {{ foreground }};
    fg-bright:       {{ bright_foreground }};
    fg-muted:        {{ fg_muted }};
    border-col:      {{ gradient_start hyprland_active_border accent }};
    accent-col:      {{ accent }};
    accent-text:     {{ accent_text }};
    border-subtle:   {{ muted }};
    sel-bg:          {{ lighter_background }};
    urgent-col:      {{ error_text }};

    background-color: transparent;
    text-color:       @fg-col;
    font:             "JetBrainsMono Nerd Font 11";
}

window {
    transparency:     "real";
    location:         center;
    anchor:           center;
    width:            540px;
    border:           1px;
    border-color:     @border-col;
    border-radius:    0px;
    background-color: @bg-col;
    padding:          12px;
}

mainbox {
    spacing:          8px;
    children:         [ "inputbar", "listview" ];
}

inputbar {
    spacing:          8px;
    padding:          8px 12px;
    border:           1px;
    border-color:     @border-subtle;
    border-radius:    0px;
    background-color: @bg-alt;
    children:         [ "prompt", "entry" ];
}

prompt {
    enabled:          true;
    text-color:       @accent-text;
    padding:          0px 4px 0px 0px;
}

entry {
    placeholder:       "Search...";
    placeholder-color: @fg-muted;
    text-color:        @fg-bright;
    cursor:            text;
}

listview {
    lines:            10;
    columns:          1;
    fixed-height:     false;
    dynamic:          true;
    scrollbar:        false;
    spacing:          4px;
    border:           0px;
}

element {
    padding:          8px 12px;
    spacing:          8px;
    border:           0px;
    border-radius:    0px;
    background-color: transparent;
    text-color:       @fg-col;
    cursor:           pointer;
}

element normal.normal,
element alternate.normal {
    background-color: transparent;
    text-color:       @fg-col;
}

element normal.active,
element alternate.active {
    background-color: transparent;
    text-color:       @accent-text;
}

element normal.urgent,
element alternate.urgent {
    background-color: transparent;
    text-color:       @urgent-col;
}

element selected.normal {
    background-color: @sel-bg;
    text-color:       @accent-text;
    border:           0px 0px 0px 2px;
    border-color:     @accent-col;
}

element selected.active {
    background-color: @sel-bg;
    text-color:       @fg-bright;
    border:           0px 0px 0px 2px;
    border-color:     @accent-col;
}

element selected.urgent {
    background-color: @sel-bg;
    text-color:       @urgent-col;
    border:           0px 0px 0px 2px;
    border-color:     @urgent-col;
}

element-icon {
    size:             20px;
    background-color: transparent;
    vertical-align:   0.5;
}

element-text {
    background-color: inherit;
    text-color:       inherit;
    vertical-align:   0.5;
}
