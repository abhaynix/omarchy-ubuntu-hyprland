"""GTK4 bottom app dock for Omarchy Ubuntu."""

import json
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ui_theme import apply_omarchy_css  # noqa: E402

PINNED_APPS = [
    ("󰀻", "Omarchy Menu", ["omarchy-menu"], ""),
    ("", "Terminal", ["omarchy-launch-terminal"], "com.mitchellh.ghostty"),
    ("󰖟", "Browser", ["omarchy-launch-browser"], "brave-browser"),
    ("󰉋", "Files", ["omarchy-launch-files"], "org.gnome.Nautilus"),
    ("󰂚", "Reminders", ["omarchy-reminders"], "org.omarchy.PopupReminders"),
    ("󰍛", "System Monitor", ["omarchy-launch-tui", "btop"], "org.omarchy.btop"),
]


def get_running_clients() -> list[dict]:
    try:
        out = subprocess.check_output(["hyprctl", "clients", "-j"], text=True, timeout=2)
        data = json.loads(out)
        return data if isinstance(data, list) else []
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return []


class DockApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.Dock")
        self.box: Gtk.Box | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        win = Gtk.ApplicationWindow(application=self)
        win.set_title("Omarchy Dock")
        win.set_decorated(False)
        win.set_resizable(False)
        win.add_css_class("omarchy-popup")

        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.box.set_margin_top(6)
        self.box.set_margin_bottom(6)
        self.box.set_margin_start(10)
        self.box.set_margin_end(10)
        win.set_child(self.box)

        self._refresh()
        GLib.timeout_add_seconds(2, self._tick)
        win.present()

    def _tick(self) -> bool:
        self._refresh()
        return True

    def _refresh(self) -> None:
        if self.box is None:
            return
        while (child := self.box.get_first_child()) is not None:
            self.box.remove(child)

        clients = get_running_clients()
        by_class = {c.get("class", ""): c for c in clients if c.get("class")}

        for icon, label, cmd, match_cls in PINNED_APPS:
            running = match_cls and match_cls in by_class
            btn = Gtk.Button(label=f"{icon}" + (" •" if running else ""))
            btn.set_tooltip_text(label)
            btn.add_css_class("omarchy-btn-accent" if running else "omarchy-btn")
            if running:
                addr = by_class[match_cls].get("address", "")
                btn.connect(
                    "clicked",
                    lambda _b, a=addr: subprocess.Popen(["hyprctl", "dispatch", "focuswindow", f"address:{a}"], start_new_session=True),
                )
            else:
                btn.connect(
                    "clicked",
                    lambda _b, c=cmd: subprocess.Popen(c, start_new_session=True),
                )
            self.box.append(btn)


def main() -> None:
    if "--toggle" in sys.argv:
        res = subprocess.run(["pgrep", "-f", "popup_dock|scripts/dock.py"], capture_output=True, text=True, check=False)
        if res.stdout.strip():
            subprocess.run(["pkill", "-f", "scripts/dock.py"], check=False)
            return
    app = DockApp()
    app.run([])


if __name__ == "__main__":
    main()
