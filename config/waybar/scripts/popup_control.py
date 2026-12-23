"""GTK4 inline-style control popups for Audio, Network, Bluetooth, and Power."""

import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, setup_popup_window  # noqa: E402


def run_out(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=4, check=False)
        return res.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


class ControlPopup(Gtk.Application):
    def __init__(self, mode: str) -> None:
        super().__init__(application_id="org.omarchy.PopupControl")
        self.mode = mode
        self.content: Gtk.Box | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        titles = {
            "audio": ("Audio Output", 360, 340),
            "network": ("Network & Wi-Fi", 380, 420),
            "bluetooth": ("Bluetooth", 360, 380),
            "power": ("Power Profile", 320, 260),
        }
        title, w, h = titles.get(self.mode, ("Control", 360, 340))
        win, self.content, header_right = setup_popup_window(self, title, width=w, height=h)

        if self.mode == "audio":
            self._build_audio(header_right)
        elif self.mode == "network":
            self._build_network(header_right)
        elif self.mode == "bluetooth":
            self._build_bluetooth(header_right)
        elif self.mode == "power":
            self._build_power()

        win.present()

    def _build_audio(self, header_right: Gtk.Box) -> None:
        assert self.content is not None
        mixer_btn = Gtk.Button(label="Mixer")
        mixer_btn.add_css_class("omarchy-btn")
        mixer_btn.connect("clicked", lambda _b: subprocess.Popen(["pavucontrol"], start_new_session=True))
        header_right.append(mixer_btn)

        vol_str = run_out(["pamixer", "--get-volume"]) or "50"
        muted = run_out(["pamixer", "--get-mute"]) == "true"

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label=f"Volume: {vol_str}%", xalign=0)
        lbl.set_hexpand(True)
        row.append(lbl)

        mute_btn = Gtk.Button(label="Unmute" if muted else "Mute")
        mute_btn.add_css_class("omarchy-btn")

        def toggle_mute(_b: Gtk.Button) -> None:
            subprocess.run(["pamixer", "-t"], check=False)
            now_muted = run_out(["pamixer", "--get-mute"]) == "true"
            mute_btn.set_label("Unmute" if now_muted else "Mute")

        mute_btn.connect("clicked", toggle_mute)
        row.append(mute_btn)
        self.content.append(row)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        scale.set_value(float(vol_str) if vol_str.isdigit() else 50.0)

        def on_vol(s: Gtk.Scale) -> None:
            v = int(s.get_value())
            lbl.set_text(f"Volume: {v}%")
            subprocess.run(["pamixer", "--set-volume", str(v)], check=False)

        scale.connect("value-changed", on_vol)
        self.content.append(scale)

        hdr = Gtk.Label(label="Output Devices", xalign=0)
        hdr.add_css_class("omarchy-subtitle")
        self.content.append(hdr)

        default_sink = run_out(["pactl", "get-default-sink"])
        sinks_raw = run_out(["pactl", "list", "short", "sinks"])
        for line in sinks_raw.splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            name = parts[1]
            btn = Gtk.Button(label=("● " if name == default_sink else "○ ") + name)
            btn.add_css_class("omarchy-btn-accent" if name == default_sink else "omarchy-btn")
            btn.connect("clicked", lambda _b, s_name=name: subprocess.run(["pactl", "set-default-sink", s_name], check=False))
            self.content.append(btn)

    def _build_network(self, header_right: Gtk.Box) -> None:
        assert self.content is not None
        nm_btn = Gtk.Button(label="Settings")
        nm_btn.add_css_class("omarchy-btn")
        nm_btn.connect("clicked", lambda _b: subprocess.Popen(["nm-connection-editor"], start_new_session=True))
        header_right.append(nm_btn)

        wifi_state = run_out(["nmcli", "radio", "wifi"]) or "enabled"
        toggle_btn = Gtk.Button(label=f"Wi-Fi: {wifi_state.upper()} (Toggle)")
        toggle_btn.add_css_class("omarchy-btn-accent" if wifi_state == "enabled" else "omarchy-btn")

        def toggle_wifi(_b: Gtk.Button) -> None:
            nxt = "off" if run_out(["nmcli", "radio", "wifi"]) == "enabled" else "on"
            subprocess.run(["nmcli", "radio", "wifi", nxt], check=False)
            toggle_btn.set_label(f"Wi-Fi: {'ENABLED' if nxt == 'on' else 'DISABLED'} (Toggle)")

        toggle_btn.connect("clicked", toggle_wifi)
        self.content.append(toggle_btn)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scrolled.set_child(box)
        self.content.append(scrolled)

        nets = run_out(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"])
        seen: set[str] = set()
        for line in nets.splitlines():
            parts = line.split(":")
            if len(parts) < 3:
                continue
            in_use, ssid, signal = parts[0], parts[1], parts[2]
            if not ssid or ssid in seen:
                continue
            seen.add(ssid)
            prefix = "● " if in_use == "*" else ""
            btn = Gtk.Button(label=f"{prefix}{ssid} ({signal}%)")
            btn.add_css_class("omarchy-btn-accent" if in_use == "*" else "omarchy-btn")
            btn.connect(
                "clicked",
                lambda _b, s=ssid: subprocess.Popen(["nmcli", "device", "wifi", "connect", s], start_new_session=True),
            )
            box.append(btn)

    def _build_bluetooth(self, header_right: Gtk.Box) -> None:
        assert self.content is not None
        mgr_btn = Gtk.Button(label="Manager")
        mgr_btn.add_css_class("omarchy-btn")
        mgr_btn.connect("clicked", lambda _b: subprocess.Popen(["blueman-manager"], start_new_session=True))
        header_right.append(mgr_btn)

        powered = "Powered: yes" in run_out(["bluetoothctl", "show"])
        pwr_btn = Gtk.Button(label=f"Bluetooth: {'ON' if powered else 'OFF'} (Toggle)")
        pwr_btn.add_css_class("omarchy-btn-accent" if powered else "omarchy-btn")

        def toggle_bt(_b: Gtk.Button) -> None:
            now_on = "Powered: yes" in run_out(["bluetoothctl", "show"])
            subprocess.run(["bluetoothctl", "power", "off" if now_on else "on"], check=False)
            pwr_btn.set_label(f"Bluetooth: {'OFF' if now_on else 'ON'} (Toggle)")

        pwr_btn.connect("clicked", toggle_bt)
        self.content.append(pwr_btn)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scrolled.set_child(box)
        self.content.append(scrolled)

        devs = run_out(["bluetoothctl", "devices", "Paired"])
        if not devs:
            devs = run_out(["bluetoothctl", "devices"])
        for line in devs.splitlines():
            parts = line.split(" ", 2)
            if len(parts) < 3:
                continue
            mac, name = parts[1], parts[2]
            info = run_out(["bluetoothctl", "info", mac])
            connected = "Connected: yes" in info
            btn = Gtk.Button(label=("● " if connected else "○ ") + name)
            btn.add_css_class("omarchy-btn-accent" if connected else "omarchy-btn")
            action = "disconnect" if connected else "connect"
            btn.connect(
                "clicked",
                lambda _b, a=action, m=mac: subprocess.Popen(["bluetoothctl", a, m], start_new_session=True),
            )
            box.append(btn)

    def _build_power(self) -> None:
        assert self.content is not None
        current = run_out(["powerprofilesctl", "get"]) or "balanced"
        for profile, label in [
            ("performance", " Performance"),
            ("balanced", " Balanced"),
            ("power-saver", " Power Saver"),
        ]:
            btn = Gtk.Button(label=("● " if profile == current else "  ") + label)
            btn.add_css_class("omarchy-btn-accent" if profile == current else "omarchy-btn")
            btn.connect(
                "clicked",
                lambda _b, p=profile: (subprocess.run(["powerprofilesctl", "set", p], check=False), self.quit()),
            )
            self.content.append(btn)


def main() -> None:
    mode = "audio"
    for arg in sys.argv[1:]:
        if arg in ("--audio", "--network", "--bluetooth", "--power"):
            mode = arg.lstrip("-")
    app = ControlPopup(mode)
    app.run([])


if __name__ == "__main__":
    main()
