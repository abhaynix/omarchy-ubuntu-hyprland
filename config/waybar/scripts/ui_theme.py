"""Shared GTK4 theme and popup window helpers for Omarchy Ubuntu shell UI."""

import os
import re
from pathlib import Path
from typing import Dict

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

# Used only before any theme has been rendered.
DEFAULT_COLORS: Dict[str, str] = {
    "bg_base": "#1a1b26",
    "bg_surface": "#13141c",
    "bg_elevated": "#24283b",
    "border_subtle": "#414868",
    "border_active": "#7aa2f7",
    "fg_primary": "#c0caf5",
    "fg_muted": "#8089b3",
    "accent": "#7aa2f7",
    "accent_alt": "#ad8ee6",
    "success": "#9ece6a",
    "warning": "#e0af68",
    "error": "#f7768e",
    "accent_text": "#7aa2f7",
    "success_text": "#9ece6a",
    "warning_text": "#e0af68",
    "error_text": "#f7768e",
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
    """Read the active theme's design tokens (current/theme/tokens.toml)."""
    colors = dict(DEFAULT_COLORS)
    toml_path = state_dir() / "current" / "theme" / "tokens.toml"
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
    # Short names kept for popup scripts that read the returned dict.
    c.update(background=c["bg_base"], foreground=c["fg_primary"],
             color0=c["bg_surface"], color1=c["error_text"], color2=c["success_text"],
             color3=c["warning_text"], color8=c["fg_muted"])
    bg = c["bg_base"]
    fg = c["fg_primary"]
    accent = c["accent_text"]
    border = c["border_active"]
    subtle = c["border_subtle"]
    muted = c["fg_muted"]
    urgent = c["error_text"]
    green = c["success_text"]
    yellow = c["warning_text"]
    surface = c["bg_surface"]

    css = f"""
    window.omarchy-popup {{
        background-color: {bg};
        color: {fg};
        border: 1px solid {border};
        font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", monospace;
    }}
    .omarchy-header {{
        background-color: {surface};
        padding: 8px 12px;
        border-bottom: 1px solid {subtle};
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
        border: 1px solid {subtle};
        padding: 8px 12px;
        margin: 4px 0;
    }}
    window.omarchy-popup button {{
        background-image: none;
        background-color: {surface};
        color: {fg};
        border: 1px solid {subtle};
        border-radius: 0px;
        box-shadow: none;
    }}
    window.omarchy-popup button:hover {{
        border-color: {accent};
        color: {accent};
    }}
    window.omarchy-popup calendar {{
        background-color: {surface};
        color: {fg};
        border: 1px solid {subtle};
        border-radius: 0px;
    }}
    window.omarchy-popup calendar > grid > label.day-number:selected {{
        background-color: {border};
        color: {bg};
        border-radius: 0px;
    }}
    window.omarchy-popup calendar > grid > label.other-month {{
        color: {muted};
    }}
    .omarchy-btn {{
        background-color: {surface};
        color: {fg};
        border: 1px solid {subtle};
        padding: 4px 12px;
        border-radius: 0px;
    }}
    .omarchy-btn:hover {{
        border-color: {accent};
        color: {accent};
    }}
    window.omarchy-popup button.omarchy-btn-accent,
    .omarchy-btn-accent {{
        background-color: {accent};
        color: {bg};
        font-weight: bold;
        padding: 4px 12px;
        border-radius: 0px;
    }}
    window.omarchy-popup button.omarchy-btn-danger,
    .omarchy-btn-danger {{
        background-color: {surface};
        color: {urgent};
        border: 1px solid {urgent};
        padding: 4px 12px;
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
        border: 1px solid {subtle};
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
