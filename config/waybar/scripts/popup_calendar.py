"""GTK4 Calendar popup with ISO week numbers and quick Elsewhen link."""

import datetime
import subprocess

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, setup_popup_window  # noqa: E402


class CalendarApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.PopupCalendar")
        self.time_lbl: Gtk.Label | None = None
        self.date_lbl: Gtk.Label | None = None
        self.cal: Gtk.Calendar | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(self, "Calendar", width=340, height=360)

        tz_btn = Gtk.Button(label="Elsewhen 󰥔")
        tz_btn.add_css_class("omarchy-btn")
        tz_btn.set_tooltip_text("Open Timezone Converter")
        tz_btn.connect("clicked", lambda _b: subprocess.Popen(["omarchy-popup-elsewhen"], start_new_session=True))
        header_right.append(tz_btn)

        now = datetime.datetime.now()
        self.time_lbl = Gtk.Label(label=now.strftime("%I:%M:%S %p"), xalign=0)
        self.time_lbl.add_css_class("omarchy-title")
        content.append(self.time_lbl)

        self.date_lbl = Gtk.Label(label=now.strftime("%A, %B %d, %Y (W%V)"), xalign=0)
        self.date_lbl.add_css_class("omarchy-subtitle")
        content.append(self.date_lbl)

        self.cal = Gtk.Calendar()
        self.cal.set_show_week_numbers(True)
        self.cal.set_show_day_names(True)
        self.cal.set_show_heading(True)
        self.cal.set_vexpand(True)
        content.append(self.cal)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        today_btn = Gtk.Button(label="Today")
        today_btn.add_css_class("omarchy-btn-accent")
        today_btn.connect("clicked", self._jump_today)
        footer.append(today_btn)
        content.append(footer)

        GLib.timeout_add_seconds(1, self._tick)
        win.present()

    def _tick(self) -> bool:
        now = datetime.datetime.now()
        if self.time_lbl is not None:
            self.time_lbl.set_text(now.strftime("%I:%M:%S %p"))
        if self.date_lbl is not None:
            self.date_lbl.set_text(now.strftime("%A, %B %d, %Y (W%V)"))
        return True

    def _jump_today(self, _btn: Gtk.Button) -> None:
        if self.cal is not None:
            self.cal.select_day(GLib.DateTime.new_now_local())


def main() -> int:
    return CalendarApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
