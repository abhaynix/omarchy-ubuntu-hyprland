"""GTK4 persistent notification history UI with search, OTP reveal/copy, and DND toggle."""

import datetime
import shutil
import subprocess
from typing import Any, Dict, List

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from notify_daemon import copy_to_clipboard, is_dnd_active, load_history, save_history, signal_waybar  # noqa: E402
from ui_theme import apply_omarchy_css, setup_popup_window  # noqa: E402


class NotifyHistoryApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.NotifyHistory")
        self.list_box: Gtk.Box | None = None
        self.search_entry: Gtk.Entry | None = None
        self.dnd_btn: Gtk.Button | None = None
        self.revealed: set[int] = set()

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(self, "Notification History", width=500, height=560)

        self.dnd_btn = Gtk.Button(label=self._dnd_label())
        self.dnd_btn.add_css_class("omarchy-btn")
        self.dnd_btn.connect("clicked", self._toggle_dnd)
        header_right.append(self.dnd_btn)

        clr_btn = Gtk.Button(label="Clear All")
        clr_btn.add_css_class("omarchy-btn-danger")
        clr_btn.connect("clicked", self._clear_all)
        header_right.append(clr_btn)

        self.search_entry = Gtk.Entry()
        self.search_entry.set_placeholder_text("Filter notifications...")
        self.search_entry.connect("changed", lambda _e: self._render())
        content.append(self.search_entry)

        sw = Gtk.ScrolledWindow()
        sw.set_vexpand(True)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sw.set_child(self.list_box)
        content.append(sw)

        self._mark_all_read()
        self._render()
        win.present()

    def _dnd_label(self) -> str:
        return "󰂛 DND: ON" if is_dnd_active() else "󰂚 DND: OFF"

    def _toggle_dnd(self, _btn: Gtk.Button) -> None:
        if shutil.which("omarchy-toggle-dnd"):
            subprocess.run(["omarchy-toggle-dnd"], check=False)
        if self.dnd_btn is not None:
            self.dnd_btn.set_label(self._dnd_label())

    def _mark_all_read(self) -> None:
        items = load_history()
        changed = False
        for item in items:
            if not item.get("read"):
                item["read"] = True
                changed = True
        if changed:
            save_history(items)
            signal_waybar()

    def _clear_all(self, _btn: Gtk.Button) -> None:
        save_history([])
        signal_waybar()
        self._render()

    def _delete_one(self, idx: int) -> None:
        items = load_history()
        if 0 <= idx < len(items):
            items.pop(idx)
            save_history(items)
            signal_waybar()
            self._render()

    def _toggle_reveal(self, idx: int) -> None:
        if idx in self.revealed:
            self.revealed.remove(idx)
        else:
            self.revealed.add(idx)
        self._render()

    def _render(self) -> None:
        if self.list_box is None:
            return
        while (child := self.list_box.get_first_child()) is not None:
            self.list_box.remove(child)

        query = self.search_entry.get_text().strip().lower() if self.search_entry else ""
        items: List[Dict[str, Any]] = load_history()

        shown = 0
        for idx, item in enumerate(items):
            app = str(item.get("app_name", "Notification"))
            is_rev = idx in self.revealed
            summary = str(item.get("summary" if is_rev else "redacted_summary", item.get("summary", "")))
            body = str(item.get("body" if is_rev else "redacted_body", item.get("body", "")))
            if query and query not in app.lower() and query not in summary.lower() and query not in body.lower():
                continue
            shown += 1

            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.add_css_class("omarchy-card")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            ts = datetime.datetime.fromtimestamp(float(item.get("ts", 0))).strftime("%m-%d %I:%M %p")
            meta = Gtk.Label(label=f"{app} · {ts}", xalign=0)
            meta.add_css_class("omarchy-subtitle")
            meta.set_hexpand(True)
            top.append(meta)

            if item.get("has_otp"):
                badge = Gtk.Label(label="OTP")
                badge.add_css_class("omarchy-badge-otp")
                top.append(badge)

            del_btn = Gtk.Button(label="✕")
            del_btn.add_css_class("omarchy-btn")
            del_btn.connect("clicked", lambda _b, i=idx: self._delete_one(i))
            top.append(del_btn)
            card.append(top)

            sum_lbl = Gtk.Label(label=summary, xalign=0)
            sum_lbl.add_css_class("omarchy-title")
            sum_lbl.set_wrap(True)
            card.append(sum_lbl)

            if body:
                body_lbl = Gtk.Label(label=body, xalign=0)
                body_lbl.set_wrap(True)
                card.append(body_lbl)

            if item.get("has_otp") and item.get("primary_code"):
                act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                copy_btn = Gtk.Button(label="󰆏 Copy Code")
                copy_btn.add_css_class("omarchy-btn-accent")
                copy_btn.connect("clicked", lambda _b, c=item["primary_code"]: copy_to_clipboard(c))
                act.append(copy_btn)

                rev_btn = Gtk.Button(label="Hide" if is_rev else "Reveal")
                rev_btn.add_css_class("omarchy-btn")
                rev_btn.connect("clicked", lambda _b, i=idx: self._toggle_reveal(i))
                act.append(rev_btn)
                card.append(act)

            self.list_box.append(card)

        if shown == 0:
            empty = Gtk.Label(label="No notifications in history.", xalign=0)
            empty.add_css_class("omarchy-subtitle")
            self.list_box.append(empty)


def main() -> int:
    return NotifyHistoryApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
