"""Interactive GTK4 drag-reorder editor and CLI for Waybar modules."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, GObject, Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, config_dir, setup_popup_window, state_dir  # noqa: E402

SECTIONS = ("modules-left", "modules-center", "modules-right")

DEFAULT_LAYOUT: Dict[str, List[str]] = {
    "modules-left": ["custom/omarchy", "hyprland/workspaces"],
    "modules-center": ["clock", "custom/weather", "custom/screenrecording", "custom/voxtype", "custom/dnd", "custom/notifications"],
    "modules-right": [
        "custom/agents",
        "tray",
        "bluetooth",
        "network",
        "pulseaudio",
        "power-profiles-daemon",
        "battery",
        "custom/power",
    ],
}

MODULE_LABELS: Dict[str, str] = {
    "custom/omarchy": "Omarchy Menu",
    "hyprland/workspaces": "Workspaces",
    "clock": "Clock & Calendar",
    "custom/weather": "Weather",
    "custom/screenrecording": "Screen Recording",
    "custom/voxtype": "Voice Dictation",
    "custom/dnd": "Do Not Disturb",
    "custom/notifications": "Notifications",
    "custom/agents": "AI Agents",
    "tray": "System Tray",
    "bluetooth": "Bluetooth",
    "network": "Network",
    "pulseaudio": "Audio",
    "power-profiles-daemon": "Power Profile",
    "battery": "Battery",
    "custom/power": "Power Menu",
}


def waybar_config_path() -> Path:
    return config_dir() / "waybar" / "config.jsonc"


def layout_state_path() -> Path:
    p = state_dir() / "bar-layout.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load_waybar_config() -> dict:
    cfg_path = waybar_config_path()
    if cfg_path.is_file():
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    return dict(DEFAULT_LAYOUT)


def load_layout() -> Dict[str, List[str]]:
    sp = layout_state_path()
    if sp.is_file():
        try:
            data = json.loads(sp.read_text(encoding="utf-8"))
            if all(s in data and isinstance(data[s], list) for s in SECTIONS):
                return {s: list(data[s]) for s in SECTIONS}
        except (OSError, json.JSONDecodeError):
            pass
    cfg = load_waybar_config()
    return {s: list(cfg.get(s, DEFAULT_LAYOUT[s])) for s in SECTIONS}


def save_and_reload(layout: Dict[str, List[str]]) -> None:
    sp = layout_state_path()
    sp.write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")

    cfg_path = waybar_config_path()
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        for sec in SECTIONS:
            cfg[sec] = layout[sec]
        cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    # Live reload Waybar (SIGUSR2 reloads config/style cleanly)
    res = subprocess.run(["pkill", "-SIGUSR2", "-x", "waybar"], check=False)
    if res.returncode != 0 and os.environ.get("WAYLAND_DISPLAY"):
        subprocess.Popen(
            ["waybar"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


class BarReorderApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.BarReorder")
        self.layout = load_layout()
        self.lists: Dict[str, Gtk.ListBox] = {}
        self.status_lbl: Gtk.Label | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(
            self, "Bar Module Layout (Drag to Reorder)", width=740, height=440
        )

        reset_btn = Gtk.Button(label="Reset Defaults")
        reset_btn.add_css_class("omarchy-btn")
        reset_btn.connect("clicked", self._on_reset)
        header_right.append(reset_btn)

        hint = Gtk.Label(
            label="Drag modules within or across Left / Center / Right sections. Changes save & reload Waybar.",
            xalign=0,
        )
        hint.add_css_class("omarchy-subtitle")
        content.append(hint)

        columns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        columns.set_vexpand(True)
        columns.set_homogeneous(True)
        content.append(columns)

        titles = {
            "modules-left": "Left",
            "modules-center": "Center",
            "modules-right": "Right",
        }
        for sec in SECTIONS:
            frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            frame.add_css_class("omarchy-card")
            lbl = Gtk.Label(label=titles[sec], xalign=0)
            lbl.add_css_class("omarchy-title")
            frame.append(lbl)

            sw = Gtk.ScrolledWindow()
            sw.set_vexpand(True)
            lb = Gtk.ListBox()
            lb.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self._attach_drop_target(lb, sec)
            sw.set_child(lb)
            frame.append(sw)

            self.lists[sec] = lb
            columns.append(frame)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.status_lbl = Gtk.Label(label="Ready", xalign=0)
        self.status_lbl.add_css_class("omarchy-subtitle")
        self.status_lbl.set_hexpand(True)
        footer.append(self.status_lbl)

        apply_btn = Gtk.Button(label="Save & Reload Waybar")
        apply_btn.add_css_class("omarchy-btn-accent")
        apply_btn.connect("clicked", lambda _b: self._commit("Saved & reloaded Waybar"))
        footer.append(apply_btn)
        content.append(footer)

        self._rebuild_lists()
        win.present()

    def _rebuild_lists(self) -> None:
        for sec in SECTIONS:
            lb = self.lists[sec]
            while True:
                row = lb.get_row_at_index(0)
                if row is None:
                    break
                lb.remove(row)
            for idx, mod in enumerate(self.layout[sec]):
                lb.append(self._make_row(sec, idx, mod))

    def _make_row(self, sec: str, idx: int, mod: str) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.set_margin_top(4)
        box.set_margin_bottom(4)
        box.set_margin_start(6)
        box.set_margin_end(6)

        grip = Gtk.Label(label="⠿")
        grip.add_css_class("omarchy-subtitle")
        box.append(grip)

        name = MODULE_LABELS.get(mod, mod)
        lbl = Gtk.Label(label=name, xalign=0)
        lbl.set_hexpand(True)
        lbl.set_tooltip_text(mod)
        box.append(lbl)

        up_btn = Gtk.Button(label="↑")
        up_btn.add_css_class("omarchy-btn")
        up_btn.connect("clicked", lambda _b, s=sec, m=mod: self._nudge(s, m, -1))
        box.append(up_btn)

        dn_btn = Gtk.Button(label="↓")
        dn_btn.add_css_class("omarchy-btn")
        dn_btn.connect("clicked", lambda _b, s=sec, m=mod: self._nudge(s, m, 1))
        box.append(dn_btn)

        row.set_child(box)

        drag = Gtk.DragSource()
        drag.set_actions(Gdk.DragAction.MOVE)
        payload = f"{sec}|{mod}"
        drag.connect("prepare", lambda _src, _x, _y, p=payload: Gdk.ContentProvider.new_for_value(p))
        row.add_controller(drag)

        # Allow dropping onto a specific row to insert before it
        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        drop.connect("drop", lambda _dt, val, _x, _y, target_sec=sec, target_idx=idx: self._on_drop(val, target_sec, target_idx))
        row.add_controller(drop)

        return row

    def _attach_drop_target(self, lb: Gtk.ListBox, sec: str) -> None:
        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        drop.connect("drop", lambda _dt, val, _x, _y, target_sec=sec: self._on_drop(val, target_sec, None))
        lb.add_controller(drop)

    def _on_drop(self, val: str, target_sec: str, target_idx: int | None) -> bool:
        if "|" not in val:
            return False
        src_sec, mod = val.split("|", 1)
        if src_sec not in self.layout or mod not in self.layout[src_sec]:
            return False
        src_idx = self.layout[src_sec].index(mod)
        self.layout[src_sec].pop(src_idx)
        if target_idx is None:
            self.layout[target_sec].append(mod)
        else:
            if src_sec == target_sec and src_idx < target_idx:
                target_idx = max(0, target_idx - 1)
            self.layout[target_sec].insert(target_idx, mod)
        self._rebuild_lists()
        self._commit(f"Moved {mod} -> {target_sec}")
        return True

    def _nudge(self, sec: str, mod: str, delta: int) -> None:
        items = self.layout[sec]
        if mod not in items:
            return
        idx = items.index(mod)
        new_idx = max(0, min(len(items) - 1, idx + delta))
        if new_idx == idx:
            return
        items.pop(idx)
        items.insert(new_idx, mod)
        self._rebuild_lists()
        self._commit(f"Reordered {mod}")

    def _on_reset(self, _btn: Gtk.Button) -> None:
        self.layout = {s: list(DEFAULT_LAYOUT[s]) for s in SECTIONS}
        self._rebuild_lists()
        self._commit("Reset to default layout")

    def _commit(self, msg: str) -> None:
        save_and_reload(self.layout)
        if self.status_lbl is not None:
            self.status_lbl.set_text(msg)


def main() -> int:
    parser = argparse.ArgumentParser(description="Omarchy Waybar interactive module reorder")
    parser.add_argument("--move", nargs=3, metavar=("MODULE", "SECTION", "INDEX"), help="Move module to section & index")
    parser.add_argument("--reset", action="store_true", help="Reset bar layout to defaults")
    parser.add_argument("--show", action="store_true", help="Print current bar layout JSON")
    args = parser.parse_args()

    if args.show:
        print(json.dumps(load_layout(), indent=2))
        return 0

    if args.reset:
        layout = {s: list(DEFAULT_LAYOUT[s]) for s in SECTIONS}
        save_and_reload(layout)
        print("Reset bar layout to defaults.")
        return 0

    if args.move:
        mod, sec, idx_str = args.move
        if sec not in SECTIONS:
            print(f"Invalid section {sec}; expected one of {SECTIONS}", file=sys.stderr)
            return 1
        idx = int(idx_str)
        layout = load_layout()
        for s in SECTIONS:
            if mod in layout[s]:
                layout[s].remove(mod)
        idx = max(0, min(len(layout[sec]), idx))
        layout[sec].insert(idx, mod)
        save_and_reload(layout)
        print(f"Moved {mod} to {sec}[{idx}]")
        return 0

    app = BarReorderApp()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
