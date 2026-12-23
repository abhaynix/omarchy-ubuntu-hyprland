"""GTK4 Reminders manager and Waybar status provider for Omarchy Ubuntu."""

import json
import os
import subprocess
import sys
import time
import uuid

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, setup_popup_window  # noqa: E402

STATE_DIR = os.path.join(
    os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")),
    "omarchy",
)
REMINDERS_FILE = os.path.join(STATE_DIR, "reminders.json")


def load_reminders() -> list[dict]:
    try:
        with open(REMINDERS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_reminders(items: list[dict]) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(REMINDERS_FILE, "w", encoding="utf-8") as fh:
        json.dump(items, fh, indent=2)
    subprocess.run(["pkill", "-RTMIN+12", "-x", "waybar"], check=False)


def schedule_notification(title: str, delay_minutes: int) -> None:
    if delay_minutes <= 0:
        return
    seconds = delay_minutes * 60
    subprocess.Popen(
        [
            "bash",
            "-c",
            f'sleep {seconds} && notify-send -u normal -a "Omarchy Reminder" "Reminder" "$1"',
            "_",
            title,
        ],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def print_status_json() -> None:
    items = [r for r in load_reminders() if not r.get("done", False)]
    if not items:
        print(json.dumps({"text": "", "tooltip": "No active reminders", "class": "empty"}))
        return
    preview = "\n".join(f"• {r.get('title', '')}" for r in items[:6])
    print(
        json.dumps(
            {
                "text": f"󰂚 {len(items)}",
                "tooltip": f"Reminders ({len(items)}):\n{preview}",
                "class": "active",
            }
        )
    )


class RemindersApp(Gtk.Application):
    def __init__(self, start_add: bool = False) -> None:
        super().__init__(application_id="org.omarchy.PopupReminders")
        self.start_add = start_add
        self.list_box: Gtk.Box | None = None
        self.entry: Gtk.Entry | None = None
        self.delay_combo: Gtk.DropDown | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(self, "Reminders", width=380, height=400)

        clear_btn = Gtk.Button(label="Clear")
        clear_btn.add_css_class("omarchy-btn")
        clear_btn.connect("clicked", self._clear_all)
        header_right.append(clear_btn)

        add_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("New reminder...")
        self.entry.set_hexpand(True)
        self.entry.connect("activate", self._add_reminder)
        add_row.append(self.entry)

        self.delay_combo = Gtk.DropDown.new_from_strings(["No timer", "5m", "15m", "30m", "1h"])
        add_row.append(self.delay_combo)

        add_btn = Gtk.Button(label="Add")
        add_btn.add_css_class("omarchy-btn-accent")
        add_btn.connect("clicked", self._add_reminder)
        add_row.append(add_btn)
        content.append(add_row)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scrolled.set_child(self.list_box)
        content.append(scrolled)

        self._refresh()
        win.present()
        if self.start_add and self.entry is not None:
            self.entry.grab_focus()

    def _refresh(self) -> None:
        if self.list_box is None:
            return
        while (child := self.list_box.get_first_child()) is not None:
            self.list_box.remove(child)

        items = load_reminders()
        if not items:
            empty = Gtk.Label(label="No reminders yet. Add one above.", xalign=0)
            empty.add_css_class("omarchy-muted")
            self.list_box.append(empty)
            return

        for item in items:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.add_css_class("omarchy-card")
            lbl = Gtk.Label(label=item.get("title", ""), xalign=0)
            lbl.set_hexpand(True)
            lbl.set_wrap(True)
            row.append(lbl)

            if item.get("delay"):
                tag = Gtk.Label(label=item["delay"])
                tag.add_css_class("omarchy-muted")
                row.append(tag)

            done_btn = Gtk.Button(label="✓")
            done_btn.add_css_class("omarchy-btn")
            rid = item.get("id")
            done_btn.connect("clicked", lambda _b, r_id=rid: self._delete_item(r_id))
            row.append(done_btn)
            self.list_box.append(row)

    def _add_reminder(self, _widget: Gtk.Widget) -> None:
        if self.entry is None:
            return
        text = self.entry.get_text().strip()
        if not text:
            return
        delay_map = {0: (None, 0), 1: ("5m", 5), 2: ("15m", 15), 3: ("30m", 30), 4: ("1h", 60)}
        idx = self.delay_combo.get_selected() if self.delay_combo is not None else 0
        delay_label, delay_mins = delay_map.get(idx, (None, 0))

        items = load_reminders()
        items.insert(
            0,
            {
                "id": str(uuid.uuid4())[:8],
                "title": text,
                "delay": delay_label,
                "created": int(time.time()),
                "done": False,
            },
        )
        save_reminders(items)
        if delay_mins > 0:
            schedule_notification(text, delay_mins)
        self.entry.set_text("")
        self._refresh()

    def _delete_item(self, rid: str | None) -> None:
        items = [r for r in load_reminders() if r.get("id") != rid]
        save_reminders(items)
        self._refresh()

    def _clear_all(self, _btn: Gtk.Button) -> None:
        save_reminders([])
        self._refresh()


def main() -> None:
    if "--json" in sys.argv:
        print_status_json()
        return
    start_add = "--add" in sys.argv
    app = RemindersApp(start_add=start_add)
    app.run([])


if __name__ == "__main__":
    main()
