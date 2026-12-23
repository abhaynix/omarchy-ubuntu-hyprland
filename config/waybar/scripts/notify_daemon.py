"""DBus org.freedesktop.Notifications daemon with stacked GTK4 toast deck,
persistent history, and SMS/OTP code auto-redaction + copy-code action.
"""

import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from otp_redact import scan_and_redact  # noqa: E402
from ui_theme import apply_omarchy_css, state_dir  # noqa: E402

MAX_VISIBLE_TOASTS = 5
MAX_HISTORY = 200

DBUS_INTROSPECTION_XML = """
<node>
  <interface name="org.freedesktop.Notifications">
    <method name="GetCapabilities">
      <arg type="as" name="capabilities" direction="out"/>
    </method>
    <method name="Notify">
      <arg type="s" name="app_name" direction="in"/>
      <arg type="u" name="replaces_id" direction="in"/>
      <arg type="s" name="app_icon" direction="in"/>
      <arg type="s" name="summary" direction="in"/>
      <arg type="s" name="body" direction="in"/>
      <arg type="as" name="actions" direction="in"/>
      <arg type="a{sv}" name="hints" direction="in"/>
      <arg type="i" name="expire_timeout" direction="in"/>
      <arg type="u" name="id" direction="out"/>
    </method>
    <method name="CloseNotification">
      <arg type="u" name="id" direction="in"/>
    </method>
    <method name="GetServerInformation">
      <arg type="s" name="name" direction="out"/>
      <arg type="s" name="vendor" direction="out"/>
      <arg type="s" name="version" direction="out"/>
      <arg type="s" name="spec_version" direction="out"/>
    </method>
    <signal name="NotificationClosed">
      <arg type="u" name="id"/>
      <arg type="u" name="reason"/>
    </signal>
    <signal name="ActionInvoked">
      <arg type="u" name="id"/>
      <arg type="s" name="action_key"/>
    </signal>
  </interface>
  <interface name="org.omarchy.Notifications">
    <method name="DismissLatest"/>
    <method name="DismissAll"/>
    <method name="ClearDeck"/>
    <method name="InvokeLatest"/>
  </interface>
</node>
"""


def notifications_dir() -> Path:
    p = state_dir() / "notifications"
    p.mkdir(parents=True, exist_ok=True)
    return p


def history_path() -> Path:
    return notifications_dir() / "history.json"


def dnd_flag_path() -> Path:
    return state_dir() / "dnd"


def is_dnd_active() -> bool:
    if dnd_flag_path().is_file():
        return True
    if shutil.which("makoctl"):
        res = subprocess.run(["makoctl", "mode"], capture_output=True, text=True, check=False)
        if res.returncode == 0 and "do-not-disturb" in res.stdout.splitlines():
            return True
    return False


def load_history() -> List[Dict[str, Any]]:
    hp = history_path()
    if hp.is_file():
        try:
            data = json.loads(hp.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return []


def save_history(items: List[Dict[str, Any]]) -> None:
    hp = history_path()
    hp.write_text(json.dumps(items[:MAX_HISTORY], indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(hp, 0o600)
    except OSError:
        pass


def copy_to_clipboard(text: str) -> None:
    if shutil.which("wl-copy"):
        subprocess.run(["wl-copy"], input=text, text=True, check=False)


def signal_waybar() -> None:
    subprocess.run(["pkill", "-RTMIN+11", "-x", "waybar"], check=False)


class ToastDeckWindow(Gtk.ApplicationWindow):
    """Floating stacked toast deck displaying up to MAX_VISIBLE_TOASTS cards."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Omarchy Notifications")
        self.add_css_class("omarchy-popup")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(390, -1)

        self.toasts: List[Dict[str, Any]] = []
        self.root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.root_box.set_margin_top(8)
        self.root_box.set_margin_bottom(8)
        self.root_box.set_margin_start(8)
        self.root_box.set_margin_end(8)
        self.set_child(self.root_box)

    def push_toast(self, entry: Dict[str, Any], timeout_ms: int) -> None:
        nid = entry["id"]
        self.toasts = [t for t in self.toasts if t["id"] != nid]
        self.toasts.insert(0, entry)
        self.toasts = self.toasts[:MAX_VISIBLE_TOASTS]
        self._render()
        self.present()

        if timeout_ms > 0:
            GLib.timeout_add(timeout_ms, lambda n=nid: self._expire(n))

    def remove_toast(self, nid: int) -> None:
        self.toasts = [t for t in self.toasts if t["id"] != nid]
        self._render()

    def invoke_action(self, entry: Dict[str, Any], action_key: str) -> None:
        app = self.get_application()
        if app is not None:
            app.invoke_notification_action(entry, action_key)

    def clear_all(self) -> None:
        self.toasts.clear()
        self._render()

    def _expire(self, nid: int) -> bool:
        self.remove_toast(nid)
        return False

    def _render(self) -> None:
        while (child := self.root_box.get_first_child()) is not None:
            self.root_box.remove(child)

        if not self.toasts:
            self.set_visible(False)
            return

        if len(self.toasts) > 1:
            hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            cnt = Gtk.Label(label=f"{len(self.toasts)} notifications", xalign=0)
            cnt.add_css_class("omarchy-subtitle")
            cnt.set_hexpand(True)
            hdr.append(cnt)
            clr = Gtk.Button(label="Dismiss All")
            clr.add_css_class("omarchy-btn")
            clr.connect("clicked", lambda _b: self.clear_all())
            hdr.append(clr)
            self.root_box.append(hdr)

        for t in self.toasts:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.add_css_class("omarchy-card")

            if any(action.get("key") == "default" for action in t.get("actions", [])):
                click = Gtk.GestureClick()
                click.set_button(1)
                click.set_propagation_phase(Gtk.PropagationPhase.BUBBLE)
                click.connect("pressed", lambda *_args, entry=t: self.invoke_action(entry, "default"))
                card.add_controller(click)

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            app_lbl = Gtk.Label(label=t.get("app_name") or "Notification", xalign=0)
            app_lbl.add_css_class("omarchy-subtitle")
            app_lbl.set_hexpand(True)
            top.append(app_lbl)

            if t.get("has_otp"):
                badge = Gtk.Label(label="OTP REDACTED")
                badge.add_css_class("omarchy-badge-otp")
                top.append(badge)

            close_btn = Gtk.Button(label="✕")
            close_btn.add_css_class("omarchy-btn")
            close_btn.connect("clicked", lambda _b, n=t["id"]: self.remove_toast(n))
            top.append(close_btn)
            card.append(top)

            sum_lbl = Gtk.Label(label=t.get("redacted_summary", ""), xalign=0)
            sum_lbl.add_css_class("omarchy-title")
            sum_lbl.set_wrap(True)
            card.append(sum_lbl)

            body_text = t.get("redacted_body", "")
            if body_text:
                body_lbl = Gtk.Label(label=body_text, xalign=0)
                body_lbl.set_wrap(True)
                card.append(body_lbl)

            action_row = None
            for action in t.get("actions", []):
                key = action.get("key")
                if not key or key == "default":
                    continue
                if action_row is None:
                    action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                action_btn = Gtk.Button(label=action.get("label") or key)
                action_btn.add_css_class("omarchy-btn")
                action_btn.connect("clicked", lambda _b, entry=t, action_key=key: self.invoke_action(entry, action_key))
                action_row.append(action_btn)

            if t.get("has_otp") and t.get("primary_code"):
                if action_row is None:
                    action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                copy_btn = Gtk.Button(label=f"󰆏 Copy Code ({len(t['primary_code'])} chars)")
                copy_btn.add_css_class("omarchy-btn-accent")
                copy_btn.connect("clicked", lambda _b, c=t["primary_code"], n=t["id"]: self._copy_and_dismiss(c, n))
                action_row.append(copy_btn)

            if action_row is not None:
                card.append(action_row)

            self.root_box.append(card)

    def _copy_and_dismiss(self, code: str, nid: int) -> None:
        copy_to_clipboard(code)
        self.remove_toast(nid)


class NotifyDaemonApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.NotifyDaemon", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.next_id = 1
        self.deck: ToastDeckWindow | None = None
        self.dbus_conn: Gio.DBusConnection | None = None
        self.node_info = Gio.DBusNodeInfo.new_for_xml(DBUS_INTROSPECTION_XML)

    def do_activate(self) -> None:
        apply_omarchy_css()
        self.deck = ToastDeckWindow(self)
        self.hold()
        Gio.bus_own_name(
            Gio.BusType.SESSION,
            "org.freedesktop.Notifications",
            Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT,
            self._on_bus_acquired,
            None,
            None,
        )

    def _on_bus_acquired(self, conn: Gio.DBusConnection, _name: str) -> None:
        self.dbus_conn = conn
        conn.register_object(
            "/org/freedesktop/Notifications",
            self.node_info.interfaces[0],
            self._handle_method_call,
            None,
            None,
        )
        conn.register_object(
            "/org/omarchy/Notifications",
            self.node_info.interfaces[1],
            self._handle_method_call,
            None,
            None,
        )

    @staticmethod
    def _mark_read(nid: int) -> None:
        items = load_history()
        changed = False
        for item in items:
            if item.get("id") == nid and not item.get("read"):
                item["read"] = True
                changed = True
        if changed:
            save_history(items)
            signal_waybar()

    def _handle_control_method(self, method: str, invocation: Gio.DBusMethodInvocation) -> None:
        deck = self.deck
        if method == "ClearDeck":
            if deck is not None:
                deck.clear_all()
            invocation.return_value(None)
            return
        if method == "DismissLatest":
            if deck is not None and deck.toasts:
                nid = deck.toasts[0]["id"]
                deck.remove_toast(nid)
                self._mark_read(nid)
            invocation.return_value(None)
            return
        if method == "DismissAll":
            if deck is not None:
                deck.clear_all()
            items = load_history()
            if any(not item.get("read") for item in items):
                for item in items:
                    item["read"] = True
                save_history(items)
                signal_waybar()
            invocation.return_value(None)
            return
        if method == "InvokeLatest":
            entry = deck.toasts[0] if deck is not None and deck.toasts else None
            if entry is None:
                hist = load_history()
                if hist:
                    entry = hist[0]
            if entry is not None:
                actions = entry.get("actions", [])
                key = next((a.get("key") for a in actions if a.get("key") == "default"), None)
                if key is None and actions:
                    key = actions[0].get("key")
                if key:
                    self.invoke_notification_action(entry, key)
                elif deck is not None and deck.toasts:
                    deck.remove_toast(entry["id"])
            invocation.return_value(None)
            return
        invocation.return_error_literal(
            "org.freedesktop.DBus.Error.UnknownMethod", f"Unknown control method: {method}"
        )

    def invoke_notification_action(self, entry: Dict[str, Any], action_key: str) -> None:
        if self.dbus_conn is not None:
            self.dbus_conn.emit_signal(
                None,
                "/org/freedesktop/Notifications",
                "org.freedesktop.Notifications",
                "ActionInvoked",
                GLib.Variant("(us)", (entry["id"], action_key)),
            )
            self.dbus_conn.emit_signal(
                None,
                "/org/freedesktop/Notifications",
                "org.freedesktop.Notifications",
                "NotificationClosed",
                GLib.Variant("(uu)", (entry["id"], 2)),
            )
        if self.deck is not None:
            self.deck.remove_toast(entry["id"])

    def _handle_method_call(
        self,
        _conn: Gio.DBusConnection,
        _sender: str,
        _obj_path: str,
        _iface: str,
        method: str,
        params: GLib.Variant,
        invocation: Gio.DBusMethodInvocation,
    ) -> None:
        if _iface == "org.omarchy.Notifications":
            self._handle_control_method(method, invocation)
            return
        if method == "GetCapabilities":
            invocation.return_value(GLib.Variant("(as)", (["body", "body-markup", "actions", "persistence"],)))
        elif method == "GetServerInformation":
            invocation.return_value(GLib.Variant("(ssss)", ("omarchy-notify", "Omarchy", "1.0", "1.2")))
        elif method == "CloseNotification":
            (nid,) = params.unpack()
            if self.deck is not None:
                self.deck.remove_toast(nid)
            invocation.return_value(None)
        elif method == "Notify":
            app_name, replaces_id, app_icon, summary, body, actions, hints, expire_timeout = params.unpack()
            nid = replaces_id if replaces_id > 0 else self.next_id
            if replaces_id == 0:
                self.next_id += 1

            scan = scan_and_redact(summary, body)
            urgency = int(hints.get("urgency", 1))
            entry = {
                "id": nid,
                "ts": time.time(),
                "app_name": app_name,
                "app_icon": app_icon,
                "summary": summary,
                "body": body,
                "redacted_summary": scan["redacted_summary"],
                "redacted_body": scan["redacted_body"],
                "has_otp": scan["has_otp"],
                "primary_code": scan["primary_code"],
                "urgency": urgency,
                "actions": [
                    {"key": str(actions[i]), "label": str(actions[i + 1])}
                    for i in range(0, len(actions) - 1, 2)
                ],
                "read": False,
            }
            hist = load_history()
            hist.insert(0, entry)
            save_history(hist)
            signal_waybar()

            if self.deck is not None and (not is_dnd_active() or urgency == 2):
                if urgency == 2:
                    timeout_ms = 0
                elif expire_timeout > 0:
                    timeout_ms = expire_timeout
                elif urgency == 0:
                    timeout_ms = 5000
                else:
                    timeout_ms = 8000
                self.deck.push_toast(entry, timeout_ms)

            invocation.return_value(GLib.Variant("(u)", (nid,)))


def waybar_status_json() -> Dict[str, str]:
    hist = load_history()
    unread = sum(1 for item in hist if not item.get("read"))
    total = len(hist)
    icon = "󰂚" if unread > 0 else "󰂜"
    cls = "unread" if unread > 0 else "read"
    return {
        "text": f"{icon} {unread}" if unread > 0 else icon,
        "tooltip": f"Notifications: {unread} unread / {total} total\nLeft-click: History | Right-click: Toggle DND",
        "class": cls,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Omarchy Notification Daemon & Waybar status")
    parser.add_argument("--status", action="store_true", help="Print Waybar JSON status")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(waybar_status_json()))
        return 0
    return NotifyDaemonApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
