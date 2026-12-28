"""Run with: python3 -m unittest discover -s tests"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parent.parent / "bin/omarchy-hyprland-workspace-queue"
loader = SourceFileLoader("workspace_queue", str(SCRIPT))
queue = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(queue)


def state(occupied, special_open=(), grouped=()):
    """occupied: {workspace id: monitor}."""
    workspaces = [{"id": w, "name": str(w), "monitor": m} for w, m in occupied.items()]
    workspaces.append({"id": -98, "name": "special:devterm", "monitor": "A"})
    clients = [{"address": f"0x{w:x}", "mapped": True, "workspace": {"id": w},
                "grouped": ["0x1", "0x2"] if w in grouped else []} for w in occupied]
    clients.append({"address": "0xdead", "mapped": True, "workspace": {"id": -98}})
    monitors = [{"name": n, "specialWorkspace": {"id": -98 if n in special_open else 0}}
                for n in sorted(set(occupied.values()))]
    return workspaces, clients, monitors


def plan(occupied, **kwargs):
    extra = {k: kwargs.pop(k) for k in ("special_open", "grouped") if k in kwargs}
    return [(s, d) for s, d, _ in queue.plan_moves(*state(occupied, **extra), **kwargs)]


def on_a(*ids):
    return {i: "A" for i in ids}


class PlanTests(unittest.TestCase):
    def test_middle_emptied(self):
        self.assertEqual(plan(on_a(1, 3, 4)), [(3, 2), (4, 3)])

    def test_multiple_gaps(self):
        self.assertEqual(plan(on_a(1, 4, 6)), [(4, 2), (6, 3)])

    def test_first_emptied(self):
        self.assertEqual(plan(on_a(2, 3)), [(2, 1), (3, 2)])

    def test_already_compact_is_a_no_op(self):
        self.assertEqual(plan(on_a(1, 2, 3)), [])

    def test_special_workspace_untouched(self):
        moves = queue.plan_moves(*state(on_a(1, 3)))
        self.assertNotIn("0xdead", [a for _, _, addresses in moves for a in addresses])
        self.assertTrue(all(s > 0 and d > 0 for s, d, _ in moves))

    def test_open_scratchpad_defers_that_monitor(self):
        self.assertEqual(plan({3: "A", 13: "B"}, special_open=("A",)), [(13, 11)])

    def test_monitors_are_isolated(self):
        occupied = {1: "A", 3: "A", 12: "B", 14: "B"}
        self.assertEqual(plan(occupied, blocks={"A": 0, "B": 1}), [(3, 2), (12, 11), (14, 12)])

    def test_guests_from_unplugged_monitor_stay(self):
        self.assertEqual(plan(on_a(2, 13), blocks={"A": 0}), [(2, 1)])

    def test_pull_prev(self):
        self.assertEqual(plan(on_a(1, 3, 4), mode="pull_prev"), [(1, 2)])
        self.assertEqual(plan(on_a(1, 4, 6), mode="pull_prev"), [(4, 5), (1, 4)])

    def test_kept_ids_are_neither_moved_nor_filled(self):
        self.assertEqual(plan(on_a(3, 4, 5), keep={1, 4}), [(3, 2), (5, 3)])

    def test_grouped_workspace_stays(self):
        self.assertEqual(plan(on_a(3, 5), grouped=(3,)), [(5, 1)])


class EchoTests(unittest.TestCase):
    def test_own_moves_are_ignored_but_real_events_are_not(self):
        echoes = queue.EchoFilter()
        echoes.expect([(3, 2, ["0xabc"])], now=0)
        self.assertFalse(echoes.is_trigger("movewindow>>abc,2", 0.1))
        self.assertFalse(echoes.is_trigger("movewindowv2>>abc,2,2", 0.1))
        self.assertFalse(echoes.is_trigger("destroyworkspace>>3", 0.1))
        self.assertTrue(echoes.is_trigger("closewindow>>abc", 0.1))
        self.assertTrue(echoes.is_trigger("movewindow>>abc,5", 0.2))
        self.assertFalse(echoes.is_trigger("activewindow>>x,y", 0.2))


FAKE_HYPRCTL = r'''#!/usr/bin/env python3
import json, os, sys
path = os.environ["FAKE_STATE"]
s = json.load(open(path))
args = sys.argv[1:]
if args[0] == "-j":
    print(json.dumps(s[args[1]]))
else:
    s["log"].append(args[1:])
    if args[1] == "movetoworkspacesilent":
        wid, address = args[2].split(",address:")
        for c in s["clients"]:
            if c["address"] == address:
                c["workspace"]["id"] = int(wid)
        if int(wid) not in [w["id"] for w in s["workspaces"]]:
            s["workspaces"].append({"id": int(wid), "name": wid, "monitor": "A"})
    json.dump(s, open(path, "w"))
'''


class DaemonTest(unittest.TestCase):
    """Real daemon process against a fake hyprctl and event socket."""

    def test_close_event_compacts_and_keeps_focus(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "hypr/sig").mkdir(parents=True)
            (tmp / "hyprctl").write_text(FAKE_HYPRCTL)
            (tmp / "notify-send").write_text("#!/bin/sh\n")
            for name in ("hyprctl", "notify-send"):
                (tmp / name).chmod(0o755)
            workspaces, clients, monitors = state(on_a(1, 3, 4))
            monitors[0].update(focused=True, activeWorkspace={"id": 3})
            fake = tmp / "state.json"
            fake.write_text(json.dumps({"workspaces": workspaces, "clients": clients, "monitors": monitors,
                                        "activewindow": {"address": "0x3"}, "cursorpos": {"x": 5, "y": 6},
                                        "log": []}))
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", XDG_RUNTIME_DIR=str(tmp),
                       XDG_STATE_HOME=str(tmp), XDG_CONFIG_HOME=str(tmp),
                       HYPRLAND_INSTANCE_SIGNATURE="sig", FAKE_STATE=str(fake))
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(tmp / "hypr/sig/.socket2.sock"))
            server.listen()
            server.settimeout(10)
            proc = subprocess.Popen([sys.executable, str(SCRIPT), "daemon"], env=env)
            try:
                conn, _ = server.accept()
                duplicate = subprocess.run([sys.executable, str(SCRIPT), "daemon"], env=env, timeout=10)
                self.assertEqual(duplicate.returncode, 0)
                conn.sendall(b"closewindow>>2\nclosewindow>>2\n")
                time.sleep(1.0)
                log = json.loads(fake.read_text())["log"]
                self.assertEqual(log, [
                    ["movetoworkspacesilent", "2,address:0x3"],
                    ["movetoworkspacesilent", "3,address:0x4"],
                    ["focusmonitor", "A"], ["workspace", "2"],
                    ["focusmonitor", "A"], ["focuswindow", "address:0x3"],
                    ["movecursor", "5", "6"],
                ])
                conn.close()  # Hyprland exiting
                self.assertEqual(proc.wait(timeout=10), 0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                server.close()


if __name__ == "__main__":
    unittest.main()
