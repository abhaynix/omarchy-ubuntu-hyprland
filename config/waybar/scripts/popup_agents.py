"""AI Coding Agents Waybar JSON provider & GTK4 status/usage popup."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, setup_popup_window, state_dir  # noqa: E402

KNOWN_CLI_AGENTS = [
    ("claude", "Claude Code", "claude"),
    ("codex", "OpenAI Codex", "codex"),
    ("gemini", "Gemini CLI", "gemini"),
    ("opencode", "OpenCode", "opencode"),
    ("aider", "Aider", "aider"),
    ("ollama", "Ollama", "ollama list"),
]


def usage_dir() -> Path:
    return state_dir() / "agents" / "usage"


def load_agent_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    udir = usage_dir()
    if udir.is_dir():
        for p in sorted(udir.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("name", p.stem.capitalize())
                    data.setdefault("_source", "usage")
                    records.append(data)
            except (OSError, json.JSONDecodeError):
                continue

    known_names = {str(r.get("id", r.get("name", ""))).lower() for r in records}
    for cmd, label, launch_cmd in KNOWN_CLI_AGENTS:
        installed = shutil.which(cmd) is not None
        if installed and cmd not in known_names:
            records.append(
                {
                    "id": cmd,
                    "name": label,
                    "plan": "Installed CLI",
                    "cmd": launch_cmd,
                    "installed": True,
                    "_source": "cli",
                }
            )
    return records


def format_waybar_json(records: List[Dict[str, Any]]) -> Dict[str, str]:
    count = len(records)
    if count == 0:
        return {"text": "󰚩 0", "tooltip": "AI Agents: none configured\nClick to open Agents panel"}
    names = ", ".join(str(r.get("name", "?")) for r in records[:4])
    return {
        "text": f"󰚩 {count}",
        "tooltip": f"AI Agents ({count}): {names}\nClick to open Agents panel",
    }


def launch_agent(cmd: str) -> None:
    term = shutil.which("omarchy-launch-terminal") or shutil.which("ghostty") or shutil.which("x-terminal-emulator")
    if term:
        subprocess.Popen([term, "-e", "bash", "-lc", cmd], start_new_session=True)


class AgentsApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.PopupAgents")
        self.list_box: Gtk.Box | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(self, "AI Coding Agents", width=460, height=440)

        refresh_btn = Gtk.Button(label="↻")
        refresh_btn.add_css_class("omarchy-btn")
        refresh_btn.connect("clicked", lambda _b: self._render())
        header_right.append(refresh_btn)

        sw = Gtk.ScrolledWindow()
        sw.set_vexpand(True)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sw.set_child(self.list_box)
        content.append(sw)

        self._render()
        win.present()

    def _render(self) -> None:
        if self.list_box is None:
            return
        while (child := self.list_box.get_first_child()) is not None:
            self.list_box.remove(child)

        records = load_agent_records()
        if not records:
            empty = Gtk.Label(
                label="No agent usage records or CLI agents found.\n"
                "Install claude, codex, gemini, opencode, aider, or write usage JSON to\n"
                "~/.local/state/omarchy/agents/usage/",
                xalign=0,
            )
            empty.set_wrap(True)
            empty.add_css_class("omarchy-subtitle")
            self.list_box.append(empty)
            return

        for rec in records:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.add_css_class("omarchy-card")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            name = str(rec.get("name", "Agent"))
            plan = str(rec.get("plan", ""))
            title = Gtk.Label(label=f"󰚩  {name}" + (f" · {plan}" if plan else ""), xalign=0)
            title.add_css_class("omarchy-title")
            title.set_hexpand(True)
            top.append(title)

            cmd = str(rec.get("cmd", rec.get("id", ""))).strip()
            if cmd and shutil.which(cmd.split()[0]):
                run_btn = Gtk.Button(label=">_ Launch")
                run_btn.add_css_class("omarchy-btn-accent")
                run_btn.connect("clicked", lambda _b, c=cmd: launch_agent(c))
                top.append(run_btn)
            card.append(top)

            # Render any limit windows if present in usage JSON
            limits = rec.get("limits", [])
            if isinstance(limits, list):
                for lim in limits:
                    if not isinstance(lim, dict):
                        continue
                    pct = float(lim.get("used_percent", lim.get("percent", 0)) or 0)
                    label = str(lim.get("name", "Usage"))
                    resets = str(lim.get("resets_in", lim.get("resets", "")))
                    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    row.append(Gtk.Label(label=f"{label}: {pct:.0f}%", xalign=0))
                    pb = Gtk.ProgressBar()
                    pb.set_fraction(max(0.0, min(1.0, pct / 100.0)))
                    pb.set_hexpand(True)
                    row.append(pb)
                    if resets:
                        rl = Gtk.Label(label=resets)
                        rl.add_css_class("omarchy-subtitle")
                        row.append(rl)
                    card.append(row)

            self.list_box.append(card)


def main() -> int:
    parser = argparse.ArgumentParser(description="Omarchy AI Agents JSON & GTK4 Popup")
    parser.add_argument("--json", action="store_true", help="Output Waybar JSON")
    args = parser.parse_args()

    if args.json:
        print(json.dumps(format_waybar_json(load_agent_records())))
        return 0
    return AgentsApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
