"""GTK4 Elsewhen timezone converter popup."""

import datetime
import json
import zoneinfo
from pathlib import Path
from typing import Dict, List

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, setup_popup_window, state_dir  # noqa: E402

DEFAULT_ZONES: List[Dict[str, str]] = [
    {"label": "UTC", "tz": "UTC"},
    {"label": "New York", "tz": "America/New_York"},
    {"label": "San Francisco", "tz": "America/Los_Angeles"},
    {"label": "London", "tz": "Europe/London"},
    {"label": "Tokyo", "tz": "Asia/Tokyo"},
]


def zones_path() -> Path:
    p = state_dir() / "elsewhen.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load_zones() -> List[Dict[str, str]]:
    zp = zones_path()
    if zp.is_file():
        try:
            data = json.loads(zp.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return list(DEFAULT_ZONES)


def save_zones(zones: List[Dict[str, str]]) -> None:
    zones_path().write_text(json.dumps(zones, indent=2) + "\n", encoding="utf-8")


class ElsewhenApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.PopupElsewhen")
        self.zones = load_zones()
        self.offset_minutes = 0
        self.list_box: Gtk.Box | None = None
        self.offset_lbl: Gtk.Label | None = None
        self.scale: Gtk.Scale | None = None
        self.tz_entry: Gtk.Entry | None = None
        self.all_tz = sorted(zoneinfo.available_timezones())

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(self, "Elsewhen — Timezones", width=480, height=500)

        now_btn = Gtk.Button(label="Now")
        now_btn.add_css_class("omarchy-btn-accent")
        now_btn.connect("clicked", self._reset_offset)
        header_right.append(now_btn)

        # Scrub slider (-12h .. +12h)
        scrub_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        scrub_box.add_css_class("omarchy-card")
        self.offset_lbl = Gtk.Label(label="Offset: Now (0h)", xalign=0)
        self.offset_lbl.add_css_class("omarchy-title")
        scrub_box.append(self.offset_lbl)

        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -720, 720, 30)
        self.scale.set_value(0)
        self.scale.set_draw_value(False)
        self.scale.connect("value-changed", self._on_offset_changed)
        scrub_box.append(self.scale)
        content.append(scrub_box)

        # Add timezone bar
        add_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.tz_entry = Gtk.Entry()
        self.tz_entry.set_placeholder_text("Add IANA timezone (e.g. Europe/Paris, Asia/Seoul)...")
        self.tz_entry.set_hexpand(True)
        self.tz_entry.connect("activate", lambda _e: self._add_zone())
        add_row.append(self.tz_entry)

        add_btn = Gtk.Button(label="+ Add")
        add_btn.add_css_class("omarchy-btn")
        add_btn.connect("clicked", lambda _b: self._add_zone())
        add_row.append(add_btn)
        content.append(add_row)

        sw = Gtk.ScrolledWindow()
        sw.set_vexpand(True)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sw.set_child(self.list_box)
        content.append(sw)

        self._render()
        GLib.timeout_add_seconds(30, self._tick)
        win.present()

    def _tick(self) -> bool:
        self._render()
        return True

    def _reset_offset(self, _btn: Gtk.Button) -> None:
        self.offset_minutes = 0
        if self.scale is not None:
            self.scale.set_value(0)
        self._render()

    def _on_offset_changed(self, scale: Gtk.Scale) -> None:
        self.offset_minutes = int(scale.get_value())
        self._render()

    def _add_zone(self) -> None:
        if self.tz_entry is None:
            return
        raw = self.tz_entry.get_text().strip()
        if not raw:
            return
        match = None
        if raw in self.all_tz:
            match = raw
        else:
            low = raw.lower()
            for tz in self.all_tz:
                if low in tz.lower():
                    match = tz
                    break
        if match is None:
            self.tz_entry.set_text("")
            self.tz_entry.set_placeholder_text(f"Unknown timezone: {raw}")
            return
        label = match.split("/")[-1].replace("_", " ")
        self.zones.append({"label": label, "tz": match})
        save_zones(self.zones)
        self.tz_entry.set_text("")
        self._render()

    def _remove_zone(self, idx: int) -> None:
        if 0 <= idx < len(self.zones):
            self.zones.pop(idx)
            save_zones(self.zones)
            self._render()

    def _render(self) -> None:
        if self.list_box is None:
            return
        if self.offset_lbl is not None:
            if self.offset_minutes == 0:
                self.offset_lbl.set_text("Offset: Now (0h)")
            else:
                sign = "+" if self.offset_minutes > 0 else "-"
                mins = abs(self.offset_minutes)
                self.offset_lbl.set_text(f"Offset: {sign}{mins // 60}h {mins % 60:02d}m")

        while (child := self.list_box.get_first_child()) is not None:
            self.list_box.remove(child)

        base_utc = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=self.offset_minutes)
        local_dt = base_utc.astimezone()
        self._append_row("Local", str(local_dt.tzinfo or "Local"), local_dt, removable_idx=None)

        for idx, z in enumerate(self.zones):
            try:
                zi = zoneinfo.ZoneInfo(z["tz"])
                dt = base_utc.astimezone(zi)
                self._append_row(z.get("label", z["tz"]), z["tz"], dt, removable_idx=idx)
            except Exception:
                continue

    def _append_row(self, label: str, tz_name: str, dt: datetime.datetime, removable_idx: int | None) -> None:
        assert self.list_box is not None
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        card.add_css_class("omarchy-card")

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        left.set_hexpand(True)
        name_lbl = Gtk.Label(label=f"{label}  ({dt.strftime('%Z %z')})", xalign=0)
        name_lbl.add_css_class("omarchy-title")
        left.append(name_lbl)

        sub_lbl = Gtk.Label(label=f"{tz_name} · {dt.strftime('%a %b %d')}", xalign=0)
        sub_lbl.add_css_class("omarchy-subtitle")
        left.append(sub_lbl)
        card.append(left)

        hour = dt.hour
        day_icon = "󰖙" if 7 <= hour < 19 else "󰖔"
        time_lbl = Gtk.Label(label=f"{day_icon} {dt.strftime('%I:%M %p')}", xalign=1)
        time_lbl.add_css_class("omarchy-title")
        card.append(time_lbl)

        if removable_idx is not None:
            rm_btn = Gtk.Button(label="✕")
            rm_btn.add_css_class("omarchy-btn")
            rm_btn.connect("clicked", lambda _b, i=removable_idx: self._remove_zone(i))
            card.append(rm_btn)

        self.list_box.append(card)


def main() -> int:
    return ElsewhenApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
