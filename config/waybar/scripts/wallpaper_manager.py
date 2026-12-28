"""GTK4 Wallpaper Manager for adding, changing, and replacing all wallpapers of any Omarchy theme."""

import hashlib
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

OMARCHY_PATH = Path(os.environ.get("OMARCHY_PATH", str(Path.home() / ".local" / "share" / "omarchy-ubuntu")))
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))) / "omarchy"
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "omarchy" / "bg-thumbs"
USER_BG_ROOT = CONFIG_HOME / "omarchy" / "backgrounds"
USER_THEMES_DIR = CONFIG_HOME / "omarchy" / "themes"
REPLACE_MARKER = ".replace-defaults"
MANAGE_BIN = OMARCHY_PATH / "bin" / "omarchy-theme-bg-manage"
THEME_SET_BIN = OMARCHY_PATH / "bin" / "omarchy-theme-set"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi", ".gif"}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS
THUMB_COLS = 4


@dataclass
class ThemeEntry:
    name: str
    path: Path
    background: str
    accent: str


@dataclass
class WallpaperEntry:
    path: Path
    source: str  # "user" or "default"
    is_active: bool
    is_video: bool


def _normalize_hex(val: object, fallback: str) -> str:
    if not isinstance(val, str):
        return fallback
    s = val.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s.lower()
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return f"#{s.lower()}"
    return fallback


def _manage_cmd() -> str:
    if MANAGE_BIN.is_file():
        return str(MANAGE_BIN)
    repo_bin = Path(__file__).resolve().parents[3] / "bin" / "omarchy-theme-bg-manage"
    if repo_bin.is_file():
        return str(repo_bin)
    return "omarchy-theme-bg-manage"


def _theme_set_cmd() -> str:
    if THEME_SET_BIN.is_file():
        return str(THEME_SET_BIN)
    return "omarchy-theme-set"


def current_theme_name() -> str:
    try:
        return (STATE_DIR / "current" / "theme.name").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def current_background_for_theme(theme_name: str) -> Optional[Path]:
    if theme_name == current_theme_name():
        link = STATE_DIR / "current" / "background"
        if link.is_symlink() or link.exists():
            try:
                return link.resolve()
            except OSError:
                pass
    remembered = STATE_DIR / "theme-backgrounds" / theme_name
    if remembered.is_file():
        try:
            text = remembered.read_text(encoding="utf-8").strip()
            if text:
                return Path(text)
        except OSError:
            pass
    return None


def discover_themes() -> list[ThemeEntry]:
    by_name: dict[str, Path] = {}
    for root in (OMARCHY_PATH / "themes", USER_THEMES_DIR):
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            if entry.is_dir() and not entry.name.startswith("."):
                by_name[entry.name] = entry

    entries: list[ThemeEntry] = []
    for name in sorted(by_name):
        tdir = by_name[name]
        data: dict = {}
        colors_file = tdir / "colors.toml"
        if colors_file.is_file():
            try:
                with colors_file.open("rb") as fh:
                    data = tomllib.load(fh)
            except Exception:
                data = {}
        bg = _normalize_hex(data.get("background") or data.get("color0"), "#1a1b26")
        accent = _normalize_hex(data.get("accent") or data.get("blue") or data.get("color4"), "#7aa2f7")
        entries.append(ThemeEntry(name=name, path=tdir, background=bg, accent=accent))
    return entries


def _list_media(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        (p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in MEDIA_EXTS),
        key=lambda p: p.name.lower(),
    )


def load_theme_wallpapers(theme: ThemeEntry) -> tuple[list[WallpaperEntry], str]:
    user_dir = USER_BG_ROOT / theme.name
    user_files = _list_media(user_dir)
    replaced = (user_dir / REPLACE_MARKER).is_file() and len(user_files) > 0

    default_files: list[Path] = []
    if not replaced:
        seen_names: set[str] = set()
        for base in (USER_THEMES_DIR / theme.name / "backgrounds", OMARCHY_PATH / "themes" / theme.name / "backgrounds"):
            for f in _list_media(base):
                if f.name not in seen_names:
                    seen_names.add(f.name)
                    default_files.append(f)

    if replaced:
        mode = "custom"
    elif user_files:
        mode = "mixed"
    else:
        mode = "default"

    active_bg = current_background_for_theme(theme.name)
    active_resolved = str(active_bg.resolve()) if active_bg and active_bg.exists() else ""
    active_name = active_bg.name if active_bg else ""
    active_is_current_theme_copy = bool(active_bg and "/current/theme/backgrounds/" in str(active_bg))

    items: list[WallpaperEntry] = []
    for f in user_files:
        is_act = bool(active_resolved and str(f.resolve()) == active_resolved)
        items.append(WallpaperEntry(path=f, source="user", is_active=is_act, is_video=f.suffix.lower() in VIDEO_EXTS))
    for f in default_files:
        is_act = bool(
            (active_resolved and str(f.resolve()) == active_resolved)
            or (active_is_current_theme_copy and f.name == active_name)
        )
        items.append(WallpaperEntry(path=f, source="default", is_active=is_act, is_video=f.suffix.lower() in VIDEO_EXTS))
    return items, mode


def resolve_thumb(path: Path) -> Optional[Path]:
    if path.suffix.lower() in VIDEO_EXTS:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()
        thumb = CACHE_DIR / f"{digest}.png"
        try:
            need_gen = not thumb.is_file() or path.stat().st_mtime > thumb.stat().st_mtime
            if need_gen:
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vframes", "1", "-vf", "scale=320:-1", str(thumb)],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            return thumb if thumb.is_file() else None
        except OSError:
            return None
    return path if path.is_file() else None


def run_manage(*args: str) -> tuple[bool, str]:
    cmd = [_manage_cmd(), *args]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        out = (res.stdout or res.stderr or "").strip()
        return res.returncode == 0, out
    except OSError as exc:
        return False, str(exc)


def run_check() -> int:
    themes = discover_themes()
    if not themes:
        print("ERROR: no themes found", file=sys.stderr)
        return 1
    active = current_theme_name()
    total_bgs = 0
    for t in themes:
        bgs, mode = load_theme_wallpapers(t)
        total_bgs += len(bgs)
        mark = "*" if t.name == active else " "
        print(f"[{mark}] {t.name:<20} {mode:<8} {len(bgs):>2} wallpaper(s)")
    print(f"OK: {len(themes)} themes, {total_bgs} wallpaper(s)")
    return 0


def run_gui(initial_theme: Optional[str] = None) -> int:
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gdk, GdkPixbuf, Gio, Gtk  # noqa: E402

    themes = discover_themes()
    if not themes:
        print("No themes found.", file=sys.stderr)
        return 1

    active_theme = current_theme_name()
    target_name = initial_theme or active_theme
    initial_idx = next((i for i, t in enumerate(themes) if t.name == target_name), 0)

    css = b"""
    window { background-color: #101218; color: #e6e8f0; }
    .sidebar { background-color: #161922; border-right: 1px solid rgba(255,255,255,0.08); }
    .theme-row { padding: 7px 12px; border-radius: 6px; margin: 1px 6px; }
    .theme-row:hover { background-color: rgba(255,255,255,0.06); }
    .theme-row-active { background-color: rgba(122,162,247,0.22); }
    .theme-dot { border-radius: 99px; border: 1px solid rgba(255,255,255,0.2); }
    .header-bar { padding: 14px 18px 10px 18px; border-bottom: 1px solid rgba(255,255,255,0.08); }
    .header-title { font-size: 18px; font-weight: 700; color: #f2f4fa; }
    .mode-badge { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px; background-color: rgba(122,162,247,0.2); color: #9dbbff; }
    .status-lbl { font-size: 12px; color: #9aa0b4; }
    .toolbar { padding: 10px 18px; border-bottom: 1px solid rgba(255,255,255,0.06); }
    .bg-card { background-color: #181b25; border: 2px solid transparent; border-radius: 8px; padding: 6px; }
    .bg-card:hover { background-color: #1f2330; }
    .bg-card-selected { border-color: #7aa2f7; background-color: #212636; }
    .bg-card-name { font-size: 12px; color: #dce0ec; }
    .badge-user { font-size: 10px; font-weight: 700; color: #9ece6a; }
    .badge-default { font-size: 10px; font-weight: 600; color: #7f87a0; }
    .badge-active { font-size: 10px; font-weight: 700; color: #e0af68; }
    .danger-btn { color: #f7768e; }
    """

    def make_media_filter() -> Gtk.FileFilter:
        flt = Gtk.FileFilter()
        flt.set_name("Wallpapers (Images & Videos)")
        for ext in sorted(MEDIA_EXTS):
            flt.add_pattern(f"*{ext}")
            flt.add_pattern(f"*{ext.upper()}")
        return flt

    def make_thumb(entry: WallpaperEntry, bg_hex: str, w: int = 200, h: int = 118) -> Gtk.Widget:
        thumb = resolve_thumb(entry.path)
        if thumb is not None and thumb.is_file():
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(thumb), w, h, True)
                tex = Gdk.Texture.new_for_pixbuf(pix)
                pic = Gtk.Picture.new_for_paintable(tex)
                pic.set_can_shrink(True)
                pic.set_content_fit(Gtk.ContentFit.COVER)
                pic.set_size_request(w, h)
                return pic
            except Exception:
                pass
        box = Gtk.Box()
        box.set_size_request(w, h)
        prov = Gtk.CssProvider()
        prov.load_from_data(f"box {{ background-color: {bg_hex}; border-radius: 4px; }}".encode())
        box.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        return box

    class WallpaperManager(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(application_id="org.omarchy.WallpaperManager")
            self.theme_idx = initial_idx
            self.wallpapers: list[WallpaperEntry] = []
            self.selected_wp_idx = 0
            self.theme_rows: list[Gtk.Box] = []
            self.wp_cards: list[Gtk.Box] = []
            self.win: Optional[Gtk.ApplicationWindow] = None

        def do_activate(self) -> None:
            display = Gdk.Display.get_default()
            if display is not None:
                prov = Gtk.CssProvider()
                prov.load_from_data(css)
                Gtk.StyleContext.add_provider_for_display(display, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

            win = Gtk.ApplicationWindow(application=self)
            win.set_title("Omarchy Wallpaper Manager")
            win.set_default_size(1160, 720)
            self.win = win

            main = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            win.set_child(main)

            # Sidebar: theme list
            sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            sidebar.add_css_class("sidebar")
            sidebar.set_size_request(240, -1)

            sb_title = Gtk.Label(label="Themes", xalign=0)
            sb_title.set_margin_top(14)
            sb_title.set_margin_start(14)
            sb_title.set_margin_end(14)
            sb_title.add_css_class("header-title")
            sidebar.append(sb_title)

            self.search_entry = Gtk.SearchEntry()
            self.search_entry.set_placeholder_text("Filter themes...")
            self.search_entry.set_margin_start(10)
            self.search_entry.set_margin_end(10)
            self.search_entry.connect("search-changed", self._on_filter_changed)
            sidebar.append(self.search_entry)

            sb_scroll = Gtk.ScrolledWindow()
            sb_scroll.set_vexpand(True)
            sb_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.theme_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            self.theme_list_box.set_margin_top(4)
            self.theme_list_box.set_margin_bottom(10)

            for idx, t in enumerate(themes):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                row.add_css_class("theme-row")

                dot = Gtk.Box()
                dot.set_size_request(10, 10)
                dot.set_valign(Gtk.Align.CENTER)
                dot.add_css_class("theme-dot")
                dp = Gtk.CssProvider()
                dp.load_from_data(f"box {{ background-color: {t.accent}; }}".encode())
                dot.get_style_context().add_provider(dp, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
                row.append(dot)

                lbl = Gtk.Label(label=t.name, xalign=0)
                lbl.set_hexpand(True)
                row.append(lbl)

                if t.name == active_theme:
                    act = Gtk.Label(label="●")
                    act.add_css_class("badge-active")
                    row.append(act)

                click = Gtk.GestureClick.new()
                click.connect("pressed", lambda _g, _n, _x, _y, i=idx: self._select_theme(i))
                row.add_controller(click)

                self.theme_rows.append(row)
                self.theme_list_box.append(row)

            sb_scroll.set_child(self.theme_list_box)
            sidebar.append(sb_scroll)
            main.append(sidebar)

            # Right pane
            right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            right.set_hexpand(True)
            right.set_vexpand(True)

            # Header
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            header.add_css_class("header-bar")
            self.title_lbl = Gtk.Label(xalign=0)
            self.title_lbl.add_css_class("header-title")
            header.append(self.title_lbl)

            self.mode_badge = Gtk.Label()
            self.mode_badge.add_css_class("mode-badge")
            header.append(self.mode_badge)

            spacer = Gtk.Box()
            spacer.set_hexpand(True)
            header.append(spacer)

            self.status_lbl = Gtk.Label(xalign=1)
            self.status_lbl.add_css_class("status-lbl")
            header.append(self.status_lbl)
            right.append(header)

            # Action toolbar
            bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            bar.add_css_class("toolbar")

            btn_add = Gtk.Button(label="Add Wallpaper(s)")
            btn_add.connect("clicked", lambda _b: self._action_add())
            bar.append(btn_add)

            btn_replace_all = Gtk.Button(label="Replace All (Files)")
            btn_replace_all.connect("clicked", lambda _b: self._action_replace_all_files())
            bar.append(btn_replace_all)

            btn_replace_dir = Gtk.Button(label="Replace All (Folder)")
            btn_replace_dir.connect("clicked", lambda _b: self._action_replace_all_folder())
            bar.append(btn_replace_dir)

            btn_change = Gtk.Button(label="Change Selected")
            btn_change.connect("clicked", lambda _b: self._action_replace_one())
            bar.append(btn_change)

            btn_set = Gtk.Button(label="Set Active")
            btn_set.connect("clicked", lambda _b: self._action_set_active())
            bar.append(btn_set)

            bar_spacer = Gtk.Box()
            bar_spacer.set_hexpand(True)
            bar.append(bar_spacer)

            btn_remove = Gtk.Button(label="Remove")
            btn_remove.add_css_class("danger-btn")
            btn_remove.connect("clicked", lambda _b: self._action_remove())
            bar.append(btn_remove)

            btn_reset = Gtk.Button(label="Restore Defaults")
            btn_reset.connect("clicked", lambda _b: self._action_reset())
            bar.append(btn_reset)
            right.append(bar)

            # Wallpaper grid
            wp_scroll = Gtk.ScrolledWindow()
            wp_scroll.set_vexpand(True)
            wp_scroll.set_hexpand(True)
            wp_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

            self.grid = Gtk.Grid()
            self.grid.set_column_spacing(12)
            self.grid.set_row_spacing(12)
            self.grid.set_margin_top(14)
            self.grid.set_margin_bottom(14)
            self.grid.set_margin_start(18)
            self.grid.set_margin_end(18)
            self.grid.set_column_homogeneous(True)
            wp_scroll.set_child(self.grid)
            right.append(wp_scroll)

            main.append(right)

            key_ctrl = Gtk.EventControllerKey.new()
            key_ctrl.connect("key-pressed", self._on_key)
            win.add_controller(key_ctrl)

            self._select_theme(self.theme_idx)
            win.present()

        def _current_theme(self) -> ThemeEntry:
            return themes[self.theme_idx]

        def _on_filter_changed(self, entry: Gtk.SearchEntry) -> None:
            q = entry.get_text().strip().lower()
            for t, row in zip(themes, self.theme_rows):
                row.set_visible(not q or q in t.name.lower())

        def _set_status(self, text: str) -> None:
            self.status_lbl.set_text(text)

        def _select_theme(self, idx: int) -> None:
            self.theme_idx = idx
            for i, row in enumerate(self.theme_rows):
                if i == idx:
                    row.add_css_class("theme-row-active")
                else:
                    row.remove_css_class("theme-row-active")
            self.selected_wp_idx = 0
            self._reload_grid()

        def _reload_grid(self) -> None:
            t = self._current_theme()
            self.wallpapers, mode = load_theme_wallpapers(t)
            self.title_lbl.set_text(t.name)
            mode_label = {
                "custom": f"CUSTOM SET • {len(self.wallpapers)}",
                "mixed": f"DEFAULT + USER • {len(self.wallpapers)}",
                "default": f"DEFAULTS • {len(self.wallpapers)}",
            }[mode]
            self.mode_badge.set_text(mode_label)

            # Clear grid children
            child = self.grid.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                self.grid.remove(child)
                child = nxt

            self.wp_cards = []
            if self.selected_wp_idx >= len(self.wallpapers):
                self.selected_wp_idx = max(0, len(self.wallpapers) - 1)

            for idx, wp in enumerate(self.wallpapers):
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                card.add_css_class("bg-card")
                if idx == self.selected_wp_idx:
                    card.add_css_class("bg-card-selected")

                card.append(make_thumb(wp, t.background))

                meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                name_lbl = Gtk.Label(label=wp.path.name, xalign=0)
                name_lbl.set_hexpand(True)
                name_lbl.set_ellipsize(3)  # Pango.EllipsizeMode.END
                name_lbl.add_css_class("bg-card-name")
                meta.append(name_lbl)

                if wp.is_video:
                    vid_lbl = Gtk.Label(label="VIDEO")
                    vid_lbl.add_css_class("badge-default")
                    meta.append(vid_lbl)

                src_lbl = Gtk.Label(label=wp.source.upper())
                src_lbl.add_css_class("badge-user" if wp.source == "user" else "badge-default")
                meta.append(src_lbl)

                if wp.is_active:
                    act_lbl = Gtk.Label(label="● ACTIVE")
                    act_lbl.add_css_class("badge-active")
                    meta.append(act_lbl)

                card.append(meta)

                click = Gtk.GestureClick.new()

                def on_press(_g: Gtk.GestureClick, n_press: int, _x: float, _y: float, i: int = idx) -> None:
                    self._select_wp(i)
                    if n_press >= 2:
                        self._action_set_active()

                click.connect("pressed", on_press)
                card.add_controller(click)

                self.wp_cards.append(card)
                self.grid.attach(card, idx % THUMB_COLS, idx // THUMB_COLS, 1, 1)

        def _select_wp(self, idx: int) -> None:
            self.selected_wp_idx = idx
            for i, card in enumerate(self.wp_cards):
                if i == idx:
                    card.add_css_class("bg-card-selected")
                else:
                    card.remove_css_class("bg-card-selected")

        def _open_files(self, title: str, multiple: bool, on_paths) -> None:
            dialog = Gtk.FileDialog.new()
            dialog.set_title(title)
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(make_media_filter())
            dialog.set_filters(filters)

            if multiple:
                def cb(d, res):
                    try:
                        files = d.open_multiple_finish(res)
                    except Exception:
                        return
                    paths = []
                    for i in range(files.get_n_items()):
                        item = files.get_item(i)
                        if item and item.get_path():
                            paths.append(item.get_path())
                    if paths:
                        on_paths(paths)
                dialog.open_multiple(self.win, None, cb)
            else:
                def cb(d, res):
                    try:
                        f = d.open_finish(res)
                    except Exception:
                        return
                    if f and f.get_path():
                        on_paths([f.get_path()])
                dialog.open(self.win, None, cb)

        def _open_folder(self, title: str, on_folder) -> None:
            dialog = Gtk.FileDialog.new()
            dialog.set_title(title)

            def cb(d, res):
                try:
                    folder = d.select_folder_finish(res)
                except Exception:
                    return
                if folder and folder.get_path():
                    on_folder(folder.get_path())

            dialog.select_folder(self.win, None, cb)

        def _action_add(self) -> None:
            t = self._current_theme()

            def handle(paths: list[str]) -> None:
                ok, msg = run_manage("add", t.name, *paths)
                self._set_status(msg.splitlines()[-1] if msg else ("Added." if ok else "Failed to add."))
                self._reload_grid()

            self._open_files(f"Add Wallpapers to {t.name}", True, handle)

        def _action_replace_all_files(self) -> None:
            t = self._current_theme()

            def handle(paths: list[str]) -> None:
                ok, msg = run_manage("replace-all", t.name, *paths)
                self._set_status(msg.splitlines()[-1] if msg else ("Replaced all." if ok else "Failed."))
                self._reload_grid()

            self._open_files(f"Replace ALL Wallpapers of {t.name}", True, handle)

        def _action_replace_all_folder(self) -> None:
            t = self._current_theme()

            def handle(folder: str) -> None:
                ok, msg = run_manage("replace-all", t.name, folder)
                self._set_status(msg.splitlines()[-1] if msg else ("Replaced all." if ok else "Failed."))
                self._reload_grid()

            self._open_folder(f"Select Wallpaper Folder for {t.name}", handle)

        def _action_replace_one(self) -> None:
            if not self.wallpapers:
                return
            t = self._current_theme()
            wp = self.wallpapers[self.selected_wp_idx]

            def handle(paths: list[str]) -> None:
                ok, msg = run_manage("replace", t.name, wp.path.name, paths[0])
                self._set_status(msg.splitlines()[-1] if msg else ("Replaced." if ok else "Failed."))
                self._reload_grid()

            self._open_files(f"Replace {wp.path.name} in {t.name}", False, handle)

        def _action_remove(self) -> None:
            if not self.wallpapers:
                return
            t = self._current_theme()
            wp = self.wallpapers[self.selected_wp_idx]
            ok, msg = run_manage("remove", t.name, wp.path.name)
            self._set_status(msg.splitlines()[-1] if msg else ("Removed." if ok else "Failed."))
            self._reload_grid()

        def _action_reset(self) -> None:
            t = self._current_theme()
            ok, msg = run_manage("reset", t.name)
            self._set_status(msg.splitlines()[-1] if msg else ("Restored defaults." if ok else "Failed."))
            self._reload_grid()

        def _action_set_active(self) -> None:
            if not self.wallpapers:
                return
            t = self._current_theme()
            wp = self.wallpapers[self.selected_wp_idx]
            ok, msg = run_manage("set", t.name, str(wp.path))
            if ok and t.name != current_theme_name():
                subprocess.Popen(
                    [_theme_set_cmd(), t.name],
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self._set_status(f"Applied {wp.path.name} & switched to {t.name}")
            else:
                self._set_status(msg.splitlines()[-1] if msg else ("Applied." if ok else "Failed."))
            self._reload_grid()

        def _on_key(self, _ctrl, keyval: int, _keycode: int, _state) -> bool:
            if self.search_entry.has_focus():
                if keyval == Gdk.KEY_Escape:
                    self.win.set_focus(None)
                    return True
                return False
            if keyval in (Gdk.KEY_Escape, Gdk.KEY_q):
                self.win.close()
                return True
            if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                self._action_set_active()
                return True
            if keyval == Gdk.KEY_Delete:
                self._action_remove()
                return True
            if keyval == Gdk.KEY_a:
                self._action_add()
                return True
            if keyval == Gdk.KEY_r:
                self._action_reset()
                return True
            return False

    app = WallpaperManager()
    return app.run([])


def main() -> None:
    args = sys.argv[1:]
    if "--check" in args:
        raise SystemExit(run_check())
    initial = args[0] if args else None
    raise SystemExit(run_gui(initial))


if __name__ == "__main__":
    main()
