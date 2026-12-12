"""Shared GTK4 theme and popup window helpers for Omarchy Ubuntu shell UI."""

import os
import re
from pathlib import Path
from typing import Dict

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

DEFAULT_COLORS: Dict[str, str] = {
    "background": "#1a1b26",
    "foreground": "#c0caf5",
    "accent": "#7aa2f7",
    "cursor": "#c0caf5",
    "color0": "#15161e",
    "color1": "#f7768e",
    "color2": "#9ece6a",
    "color3": "#e0af68",
    "color4": "#7aa2f7",
    "color5": "#bb9af7",
    "color6": "#7dcfff",
    "color7": "#a9b1d6",
    "color8": "#414868",
}


def state_dir() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))
    return Path(xdg) / "omarchy"


def cache_dir() -> Path:
    xdg = os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))
    p = Path(xdg) / "omarchy"
    p.mkdir(parents=True, exist_ok=True)
    return p


def config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    return Path(xdg)


def load_theme_colors() -> Dict[str, str]:
    """Read active theme colors from ~/.local/state/omarchy/current/theme/colors.toml."""
    colors = dict(DEFAULT_COLORS)
    toml_path = state_dir() / "current" / "theme" / "colors.toml"
    if not toml_path.is_file():
        return colors
    try:
        text = toml_path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            m = re.match(r'^\s*([a-zA-Z0-9_]+)\s*=\s*["\'](#?[0-9a-fA-F]{6,8})["\']', line)
            if m:
                key, val = m.group(1), m.group(2)
                if not val.startswith("#"):
                    val = "#" + val
                colors[key] = val
    except OSError:
        pass
    return colors


def apply_omarchy_css(extra_css: str = "") -> Dict[str, str]:
    """Apply Omarchy theme CSS to the default Gdk.Display and return loaded colors."""
    c = load_theme_colors()
    bg = c["background"]
    fg = c["foreground"]
    accent = c["accent"]
    muted = c["color8"]
    urgent = c["color1"]
    green = c["color2"]
    yellow = c["color3"]
    surface = c["color0"]

    css = f"""
    window.omarchy-popup {{
        background-color: {bg};
        color: {fg};
        border: 2px solid {accent};
        font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", monospace;
    }}
    .omarchy-header {{
        background-color: {surface};
        padding: 8px 12px;
        border-bottom: 1px solid {muted};
    }}
    .omarchy-title {{
        font-weight: bold;
        font-size: 13px;
        color: {accent};
    }}
    .omarchy-subtitle {{
        font-size: 11px;
        color: {muted};
    }}
    .omarchy-card {{
        background-color: {surface};
        border: 1px solid {muted};
        padding: 8px 10px;
        margin: 4px 0;
    }}
    .omarchy-btn {{
        background-color: {surface};
        color: {fg};
        border: 1px solid {muted};
        padding: 4px 10px;
        border-radius: 0px;
    }}
    .omarchy-btn:hover {{
        border-color: {accent};
        color: {accent};
    }}
    .omarchy-btn-accent {{
        background-color: {accent};
        color: {bg};
        font-weight: bold;
        padding: 4px 10px;
        border-radius: 0px;
    }}
    .omarchy-btn-danger {{
        background-color: {surface};
        color: {urgent};
        border: 1px solid {urgent};
        padding: 4px 10px;
        border-radius: 0px;
    }}
    .omarchy-badge-otp {{
        background-color: {yellow};
        color: {bg};
        font-weight: bold;
        font-size: 10px;
        padding: 1px 6px;
    }}
    .omarchy-badge-ok {{
        color: {green};
    }}
    .omarchy-badge-warn {{
        color: {yellow};
    }}
    .omarchy-badge-crit {{
        color: {urgent};
    }}
    progressbar trough {{
        min-height: 8px;
        background-color: {surface};
        border: 1px solid {muted};
    }}
    progressbar progress {{
        min-height: 8px;
        background-color: {accent};
    }}
    {extra_css}
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode("utf-8"))
    display = Gdk.Display.get_default()
    if display is not None:
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
    return c


def setup_popup_window(app: Gtk.Application, title: str, width: int = 420, height: int = 460) -> tuple:
    """Create a themed Omarchy popup window with Esc-to-close and a header bar.

    Returns (window, content_box, header_right_box).
    """
    win = Gtk.ApplicationWindow(application=app, title=title)
    win.add_css_class("omarchy-popup")
    win.set_default_size(width, height)
    win.set_resizable(True)

    # Close on Escape
    key_ctrl = Gtk.EventControllerKey()
    key_ctrl.connect("key-pressed", lambda _c, keyval, _kc, _s: win.close() if keyval == Gdk.KEY_Escape else False)
    win.add_controller(key_ctrl)

    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    win.set_child(root)

    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    header.add_css_class("omarchy-header")
    lbl = Gtk.Label(label=title, xalign=0)
    lbl.add_css_class("omarchy-title")
    lbl.set_hexpand(True)
    header.append(lbl)

    header_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    header.append(header_right)

    close_btn = Gtk.Button(label="✕")
    close_btn.add_css_class("omarchy-btn")
    close_btn.connect("clicked", lambda _b: win.close())
    header.append(close_btn)

    root.append(header)

    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    content.set_margin_top(10)
    content.set_margin_bottom(10)
    content.set_margin_start(12)
    content.set_margin_end(12)
    content.set_vexpand(True)
    root.append(content)

    return win, content, header_right
