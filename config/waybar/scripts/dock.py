"""GTK4 bottom app dock for Omarchy Ubuntu.

Optimized for instant responsiveness and fast app launching:
- Resolves direct executables once at startup (avoids slow bash/xdg-settings/jq wrappers).
- Focuses running windows directly over Hyprland's IPC socket (.socket.sock) with zero
  subprocess spawn when available (falls back to `hyprctl`).
- Creates buttons once and updates classes/labels in place (no flicker or dropped clicks).
- Uses Hyprland's IPC event socket (.socket2.sock) in a background thread instead of
  blocking the GTK main loop with periodic synchronous `hyprctl` calls.
- Fixes `--toggle` so it never kills its own process.
"""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
from pathlib import Path

OMARCHY_PATH = Path(os.environ.get("OMARCHY_PATH", str(Path.home() / ".local" / "share" / "omarchy-ubuntu")))
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "omarchy"
BROWSER_CACHE = CACHE_DIR / "default-browser"

BROWSER_CLASSES = (
    "brave-browser",
    "google-chrome",
    "chromium",
    "chromium-browser",
    "firefox",
    "zen",
    "org.mozilla.firefox",
)

WINDOW_EVENTS = ("openwindow>>", "closewindow>>", "movewindow>>", "activewindow>>")


def _resolve_browser_cmd() -> list[str]:
    """Return direct browser binary command without running xdg-settings on every click."""
    mimeapps = CONFIG_HOME / "mimeapps.list"
    try:
        if BROWSER_CACHE.is_file() and (
            not mimeapps.is_file() or BROWSER_CACHE.stat().st_mtime >= mimeapps.stat().st_mtime
        ):
            cached = BROWSER_CACHE.read_text(encoding="utf-8").strip()
            if cached and shutil.which(cached):
                return [cached]
    except OSError:
        pass

    for candidate in ("brave-browser", "google-chrome", "chromium", "chromium-browser", "firefox"):
        path = shutil.which(candidate)
        if path:
            return [path]
    return [str(OMARCHY_PATH / "bin" / "omarchy-launch-browser")]


def _build_pinned_apps() -> list[tuple[str, str, list[str], tuple[str, ...]]]:
    ghostty = shutil.which("ghostty")
    nautilus = shutil.which("nautilus")
    reminders_py = CONFIG_HOME / "waybar" / "scripts" / "popup_reminders.py"
    if not reminders_py.is_file():
        reminders_py = Path(__file__).resolve().parent / "popup_reminders.py"

    terminal_cmd = [ghostty] if ghostty else ["omarchy-launch-terminal"]
    files_cmd = [nautilus, "--new-window", str(Path.home())] if nautilus else ["omarchy-launch-files"]
    reminders_cmd = [sys.executable, str(reminders_py)] if reminders_py.is_file() else ["omarchy-reminders"]
    btop_cmd = (
        [ghostty, "--class=org.omarchy.btop", "-e", "btop"]
        if ghostty
        else ["omarchy-launch-terminal", "-e", "btop"]
    )

    return [
        ("󰀻", "Omarchy Menu", ["omarchy-menu"], ()),
        ("", "Terminal", terminal_cmd, ("com.mitchellh.ghostty",)),
        ("󰖟", "Browser", _resolve_browser_cmd(), BROWSER_CLASSES),
        ("󰉋", "Files", files_cmd, ("org.gnome.Nautilus",)),
        ("󰂚", "Reminders", reminders_cmd, ("org.omarchy.PopupReminders",)),
        ("󰍛", "System Monitor", btop_cmd, ("org.omarchy.btop",)),
    ]


def _hypr_socket(name: str) -> Path | None:
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not sig or not runtime:
        return None
    for candidate in (
        Path(runtime) / "hypr" / sig / name,
        Path("/tmp/hypr") / sig / name,
    ):
        if candidate.exists():
            return candidate
    return None


def _hypr_ipc_request(command: str, timeout: float = 0.8) -> str | None:
    """Send a command directly to Hyprland's .socket.sock with no subprocess spawn."""
    sock_path = _hypr_socket(".socket.sock")
    if sock_path is None:
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(sock_path))
            s.sendall(command.encode("utf-8"))
            chunks: list[bytes] = []
            while True:
                data = s.recv(16384)
                if not data:
                    break
                chunks.append(data)
            return b"".join(chunks).decode("utf-8", errors="ignore")
    except OSError:
        return None


def _focus_window(address: str) -> None:
    if _hypr_ipc_request(f"dispatch focuswindow address:{address}") is None:
        _spawn(["hyprctl", "dispatch", "focuswindow", f"address:{address}"])


def get_running_clients() -> list[dict]:
    raw = _hypr_ipc_request("j/clients", timeout=1.0)
    if raw is not None:
        try:
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            pass
    try:
        out = subprocess.check_output(
            ["hyprctl", "clients", "-j"],
            text=True,
            timeout=1.5,
            stderr=subprocess.DEVNULL,
        )
        data = json.loads(out)
        return data if isinstance(data, list) else []
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return []


def _spawn(cmd: list[str]) -> None:
    try:
        subprocess.Popen(
            cmd,
            start_new_session=True,
            close_fds=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass


def _kill_other_docks() -> bool:
    """Stop any already-running dock process without killing ourselves."""
    my_pid = os.getpid()
    parent_pid = os.getppid()
    killed = False
    try:
        res = subprocess.run(
            ["pgrep", "-f", r"popup_dock|scripts/dock\.py"],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line.isdigit():
                continue
            pid = int(line)
            if pid in (my_pid, parent_pid):
                continue
            try:
                os.kill(pid, signal.SIGTERM)
                killed = True
            except ProcessLookupError:
                pass
    except OSError:
        pass
    return killed


def _match_address(match_classes: tuple[str, ...], by_class: dict[str, str]) -> str:
    for cls in match_classes:
        addr = by_class.get(cls)
        if addr:
            return addr
    return ""


def run_gui() -> int:
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk  # noqa: E402

    from ui_theme import apply_omarchy_css  # noqa: E402

    pinned_apps = _build_pinned_apps()

    class DockApp(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(application_id="org.omarchy.Dock")
            self.buttons: list[tuple[Gtk.Button, str, list[str], tuple[str, ...]]] = []
            self.running_addr: dict[str, str] = {}
            self.last_state: dict[str, bool] = {}
            self._stop = threading.Event()
            self._refresh_pending = threading.Event()
            self._refresh_lock = threading.Lock()
            self._debounce_id: int | None = None

        def do_activate(self) -> None:
            apply_omarchy_css()
            win = Gtk.ApplicationWindow(application=self)
            win.set_title("Omarchy Dock")
            win.set_decorated(False)
            win.set_resizable(False)
            win.add_css_class("omarchy-popup")

            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            box.set_margin_top(6)
            box.set_margin_bottom(6)
            box.set_margin_start(10)
            box.set_margin_end(10)
            win.set_child(box)

            self.buttons.clear()
            for icon, label, cmd, match_classes in pinned_apps:
                btn = Gtk.Button(label=icon)
                btn.set_tooltip_text(label)
                btn.add_css_class("omarchy-btn")
                btn.connect(
                    "clicked",
                    lambda _b, c=cmd, m=match_classes: self._on_click(c, m),
                )
                box.append(btn)
                self.buttons.append((btn, icon, cmd, match_classes))

            win.connect("close-request", self._on_close)
            win.present()

            self._schedule_refresh_async()
            self._start_ipc_listener()

        def _on_close(self, _win) -> bool:
            self._stop.set()
            if self._debounce_id is not None:
                GLib.source_remove(self._debounce_id)
                self._debounce_id = None
            return False

        def _on_click(self, cmd: list[str], match_classes: tuple[str, ...]) -> None:
            addr = _match_address(match_classes, self.running_addr) if match_classes else ""
            if addr:
                threading.Thread(target=_focus_window, args=(addr,), daemon=True).start()
            else:
                _spawn(cmd)

        def _apply_clients(self, by_class: dict[str, str]) -> bool:
            self.running_addr = by_class
            for btn, icon, _cmd, match_classes in self.buttons:
                running = bool(match_classes and _match_address(match_classes, by_class))
                key = match_classes[0] if match_classes else icon
                if self.last_state.get(key) is running:
                    continue
                self.last_state[key] = running
                btn.set_label(f"{icon} •" if running else icon)
                if running:
                    btn.remove_css_class("omarchy-btn")
                    btn.add_css_class("omarchy-btn-accent")
                else:
                    btn.remove_css_class("omarchy-btn-accent")
                    btn.add_css_class("omarchy-btn")
            return False

        def _schedule_refresh_async(self) -> None:
            if not self._refresh_lock.acquire(blocking=False):
                self._refresh_pending.set()
                return

            def worker() -> None:
                try:
                    while not self._stop.is_set():
                        self._refresh_pending.clear()
                        clients = get_running_clients()
                        by_class: dict[str, str] = {}
                        for c in clients:
                            cls = c.get("class", "")
                            addr = c.get("address", "")
                            if cls and addr and cls not in by_class:
                                by_class[cls] = addr
                        if not self._stop.is_set():
                            GLib.idle_add(self._apply_clients, by_class)
                        if not self._refresh_pending.is_set():
                            break
                finally:
                    self._refresh_lock.release()

            threading.Thread(target=worker, daemon=True).start()

        def _trigger_debounced(self) -> bool:
            self._debounce_id = None
            if not self._stop.is_set():
                self._schedule_refresh_async()
            return False

        def _queue_event_refresh(self) -> bool:
            if self._debounce_id is not None:
                GLib.source_remove(self._debounce_id)
            self._debounce_id = GLib.timeout_add(80, self._trigger_debounced)
            return False

        def _start_ipc_listener(self) -> None:
            sock_path = _hypr_socket(".socket2.sock")
            if sock_path is None:
                GLib.timeout_add_seconds(3, lambda: (self._schedule_refresh_async(), True)[1])
                return

            def listener() -> None:
                buf = ""
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                        s.connect(str(sock_path))
                        s.settimeout(1.0)
                        while not self._stop.is_set():
                            try:
                                chunk = s.recv(4096)
                            except socket.timeout:
                                continue
                            if not chunk:
                                break
                            buf += chunk.decode("utf-8", errors="ignore")
                            while "\n" in buf:
                                line, buf = buf.split("\n", 1)
                                if line.startswith(WINDOW_EVENTS):
                                    GLib.idle_add(self._queue_event_refresh)
                except OSError:
                    if not self._stop.is_set():
                        GLib.idle_add(
                            lambda: (
                                GLib.timeout_add_seconds(
                                    3,
                                    lambda: (self._schedule_refresh_async(), not self._stop.is_set())[1],
                                ),
                                False,
                            )[1]
                        )

            threading.Thread(target=listener, daemon=True).start()

    app = DockApp()
    return app.run([])


def main() -> None:
    if "sync-glass" in sys.argv:
        return
    if "--check" in sys.argv:
        apps = _build_pinned_apps()
        for _icon, label, cmd, _cls in apps:
            print(f"  {label:<16} -> {' '.join(cmd)}")
        print(f"OK: dock configured with {len(apps)} pinned apps")
        return
    if "--toggle" in sys.argv:
        if _kill_other_docks():
            return
    raise SystemExit(run_gui())


if __name__ == "__main__":
    main()
