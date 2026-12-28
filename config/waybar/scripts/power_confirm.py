"""Sharp Omarchy-style GTK4 power confirmation dialog with 60s auto-confirm countdown."""

import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

STATE_DIR = Path.home() / ".local" / "state" / "omarchy"
COUNTDOWN_SECONDS = 60

ACTIONS: dict[str, tuple[str, list[str]]] = {
    "shutdown": ("Do you want to shut down?", ["systemctl", "poweroff"]),
    "reboot": ("Do you want to restart?", ["systemctl", "reboot"]),
    "suspend": ("Do you want to suspend?", ["systemctl", "suspend"]),
}


def load_theme_colors() -> dict[str, str]:
    defaults = {
        "background": "#1a1b26",
        "foreground": "#c0caf5",
        "accent": "#7aa2f7",
        "red": "#f7768e",
    }
    colors_path = STATE_DIR / "current" / "theme" / "tokens.toml"
    if not colors_path.is_file():
        return defaults
    try:
        with colors_path.open("rb") as fh:
            data = tomllib.load(fh)
        tokens = {"background": "bg_base", "foreground": "fg_primary", "accent": "accent_text", "red": "error_text"}
        for key, token in tokens.items():
            val = data.get(token)
            if isinstance(val, str) and val.startswith("#") and len(val) in (4, 7):
                defaults[key] = val
    except Exception:
        pass
    return defaults


class PowerConfirmDialog(Gtk.Application):
    def __init__(self, action: str, dry_run: bool = False) -> None:
        super().__init__(application_id="org.omarchy.PowerConfirm")
        self.action = action
        self.dry_run = dry_run
        self.message, self.cmd = ACTIONS[action]
        self.remaining = COUNTDOWN_SECONDS
        self.timer_id: Optional[int] = None
        self.finished = False
        self.win: Optional[Gtk.ApplicationWindow] = None
        self.countdown_lbl: Optional[Gtk.Label] = None

    def _stop_timer(self) -> None:
        if self.timer_id is not None:
            GLib.source_remove(self.timer_id)
            self.timer_id = None

    def _confirm(self) -> None:
        if self.finished:
            return
        self.finished = True
        self._stop_timer()
        if self.dry_run:
            print(f"[dry-run] Confirmed '{self.action}' -> would run: {' '.join(self.cmd)}", flush=True)
        else:
            try:
                subprocess.Popen(self.cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as exc:
                print(f"Failed to execute {self.cmd}: {exc}", file=sys.stderr)
        self.quit()

    def _cancel(self) -> None:
        if self.finished:
            return
        self.finished = True
        self._stop_timer()
        if self.dry_run:
            print(f"[dry-run] Cancelled '{self.action}'", flush=True)
        self.quit()

    def _on_tick(self) -> bool:
        self.remaining -= 1
        if self.remaining <= 0:
            if self.countdown_lbl is not None:
                self.countdown_lbl.set_text("Automatically confirming in 0s...")
            self._confirm()
            return False
        if self.countdown_lbl is not None:
            self.countdown_lbl.set_text(f"Automatically confirming in {self.remaining}s...")
        return True

    def _on_key(self, _ctrl: Gtk.EventControllerKey, keyval: int, _keycode: int, _state: Gdk.ModifierType) -> bool:
        key = Gdk.keyval_name(keyval) or ""
        if key in ("Return", "KP_Enter", "y", "Y"):
            self._confirm()
            return True
        if key in ("Escape", "n", "N"):
            self._cancel()
            return True
        return False

    def do_activate(self) -> None:
        # Single-instance guard: focus existing window instead of spawning a duplicate timer
        if self.win is not None:
            self.win.present()
            return

        colors = load_theme_colors()
        bg = colors["background"]
        fg = colors["foreground"]
        acc = colors["accent"]
        red = colors["red"]

        css = f"""
        window.power-confirm {{
            background-color: {bg};
            color: {fg};
            border: 1px solid {acc};
            border-radius: 0px;
            font-family: "JetBrainsMono Nerd Font", monospace;
            font-size: 12px;
        }}
        .pc-title {{
            color: {fg};
            font-size: 15px;
            font-weight: 700;
        }}
        .pc-countdown {{
            color: {fg};
            opacity: 0.72;
            font-size: 12px;
        }}
        button.pc-btn {{
            border-radius: 0px;
            border: 1px solid alpha({fg}, 0.35);
            background-color: transparent;
            color: {fg};
            padding: 6px 20px;
            font-weight: 600;
            box-shadow: none;
            background-image: none;
        }}
        button.pc-btn:hover {{
            background-color: alpha({fg}, 0.12);
        }}
        button.pc-btn-yes {{
            border-color: {acc};
            background-color: {acc};
            color: {bg};
        }}
        button.pc-btn-yes:hover {{
            background-color: alpha({acc}, 0.88);
        }}
        button.pc-btn-no:hover {{
            border-color: {red};
        }}
        """
        prov = Gtk.CssProvider()
        prov.load_from_data(css.encode())
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(display, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        win = Gtk.ApplicationWindow(application=self)
        win.set_title("Omarchy Power Confirm")
        win.set_default_size(420, 180)
        win.set_resizable(False)
        win.set_decorated(False)
        win.add_css_class("power-confirm")
        win.connect("close-request", lambda _w: (self._cancel(), True)[1])
        self.win = win

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(24)
        root.set_margin_bottom(22)
        root.set_margin_start(24)
        root.set_margin_end(24)
        root.set_valign(Gtk.Align.CENTER)

        title = Gtk.Label(label=self.message)
        title.add_css_class("pc-title")
        root.append(title)

        suffix = " (dry-run)" if self.dry_run else ""
        self.countdown_lbl = Gtk.Label(label=f"Automatically confirming in {self.remaining}s...{suffix}")
        self.countdown_lbl.add_css_class("pc-countdown")
        root.append(self.countdown_lbl)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_row.set_margin_top(8)

        yes_btn = Gtk.Button(label="Yes [Enter]")
        yes_btn.add_css_class("pc-btn")
        yes_btn.add_css_class("pc-btn-yes")
        yes_btn.connect("clicked", lambda _b: self._confirm())
        btn_row.append(yes_btn)

        no_btn = Gtk.Button(label="No [Esc]")
        no_btn.add_css_class("pc-btn")
        no_btn.add_css_class("pc-btn-no")
        no_btn.connect("clicked", lambda _b: self._cancel())
        btn_row.append(no_btn)

        root.append(btn_row)
        win.set_child(root)

        key_ctrl = Gtk.EventControllerKey.new()
        key_ctrl.connect("key-pressed", self._on_key)
        win.add_controller(key_ctrl)

        self.timer_id = GLib.timeout_add_seconds(1, self._on_tick)
        win.present()


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry_run = "--dry-run" in sys.argv[1:]
    if len(args) != 1 or args[0] not in ACTIONS:
        print("Usage: omarchy-power-confirm <shutdown|reboot|suspend> [--dry-run]", file=sys.stderr)
        raise SystemExit(1)
    app = PowerConfirmDialog(args[0], dry_run=dry_run)
    raise SystemExit(app.run([]))


if __name__ == "__main__":
    main()
