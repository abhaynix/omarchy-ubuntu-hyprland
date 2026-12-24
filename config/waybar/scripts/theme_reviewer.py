"""Full-screen GTK4 theme review / preview picker for all Omarchy themes."""

import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

OMARCHY_PATH = Path(os.environ.get("OMARCHY_PATH", str(Path.home() / ".local" / "share" / "omarchy-ubuntu")))
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))) / "omarchy"
USER_THEMES_DIR = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "omarchy" / "themes"
THEME_SET_BIN = OMARCHY_PATH / "bin" / "omarchy-theme-set"
IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
COLS = 6


@dataclass
class ThemeInfo:
    name: str
    path: Path
    background: str
    foreground: str
    accent: str
    red: str
    green: str
    blue: str
    yellow: str
    wallpaper: Optional[Path]
    preview: Optional[Path]

    @property
    def display_image(self) -> Optional[Path]:
        return self.preview or self.wallpaper

    @property
    def palette(self) -> list[tuple[str, str]]:
        return [
            ("bg", self.background),
            ("fg", self.foreground),
            ("acc", self.accent),
            ("red", self.red),
            ("grn", self.green),
            ("blu", self.blue),
            ("ylw", self.yellow),
        ]


def _normalize_hex(val: object, fallback: str) -> str:
    if not isinstance(val, str):
        return fallback
    s = val.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s.lower()
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return f"#{s.lower()}"
    return fallback


def _find_wallpaper(theme_dir: Path) -> Optional[Path]:
    bg_dir = theme_dir / "backgrounds"
    if not bg_dir.is_dir():
        return None
    imgs = sorted(p for p in bg_dir.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXTS)
    return imgs[0] if imgs else None


def load_theme(theme_dir: Path) -> ThemeInfo:
    data: dict = {}
    colors_file = theme_dir / "colors.toml"
    if colors_file.is_file():
        try:
            with colors_file.open("rb") as fh:
                data = tomllib.load(fh)
        except Exception:
            data = {}

    bg = _normalize_hex(data.get("background") or data.get("color0"), "#1a1b26")
    fg = _normalize_hex(data.get("foreground") or data.get("color7"), "#c0caf5")
    accent = _normalize_hex(data.get("accent") or data.get("blue") or data.get("color4"), "#7aa2f7")
    red = _normalize_hex(data.get("red") or data.get("color1"), "#f7768e")
    green = _normalize_hex(data.get("green") or data.get("color2"), "#9ece6a")
    yellow = _normalize_hex(data.get("yellow") or data.get("color3"), "#e0af68")
    blue = _normalize_hex(data.get("blue") or data.get("color4"), "#7aa2f7")

    prev = theme_dir / "preview.png"
    preview = prev if prev.is_file() else None
    wallpaper = _find_wallpaper(theme_dir)

    return ThemeInfo(
        name=theme_dir.name,
        path=theme_dir,
        background=bg,
        foreground=fg,
        accent=accent,
        red=red,
        green=green,
        blue=blue,
        yellow=yellow,
        wallpaper=wallpaper,
        preview=preview,
    )


def discover_themes() -> list[ThemeInfo]:
    by_name: dict[str, Path] = {}
    for root in (OMARCHY_PATH / "themes", USER_THEMES_DIR):
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            if entry.is_dir() and not entry.name.startswith("."):
                by_name[entry.name] = entry
    return [load_theme(by_name[k]) for k in sorted(by_name)]


def current_theme_name() -> str:
    p = STATE_DIR / "current" / "theme.name"
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def apply_theme(name: str) -> None:
    cmd = str(THEME_SET_BIN) if THEME_SET_BIN.is_file() else "omarchy-theme-set"
    try:
        subprocess.Popen([cmd, name], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def run_check() -> int:
    themes = discover_themes()
    if not themes:
        print("ERROR: no themes found", file=sys.stderr)
        return 1
    active = current_theme_name()
    missing_img = 0
    for t in themes:
        img_status = "img" if t.display_image else "fallback-bg"
        if not t.display_image:
            missing_img += 1
        mark = "*" if t.name == active else " "
        swatches = " ".join(f"{k}={v}" for k, v in t.palette)
        print(f"[{mark}] {t.name:<20} {img_status:<11} {swatches}")
    print(f"OK: loaded {len(themes)} themes ({missing_img} using background-color fallback)")
    return 0


def run_gui() -> int:
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

    themes = discover_themes()
    if not themes:
        print("No themes found.", file=sys.stderr)
        return 1

    original_theme = current_theme_name()
    initial_idx = next((i for i, t in enumerate(themes) if t.name == original_theme), 0)

    def make_picture(path: Optional[Path], fallback_hex: str, width: int, height: int) -> Gtk.Widget:
        if path is not None and path.is_file():
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), width, height, False)
                tex = Gdk.Texture.new_for_pixbuf(pix)
                pic = Gtk.Picture.new_for_paintable(tex)
                pic.set_can_shrink(True)
                pic.set_content_fit(Gtk.ContentFit.COVER)
                pic.set_size_request(width, height)
                return pic
            except Exception:
                pass
        box = Gtk.Box()
        box.set_size_request(width, height)
        prov = Gtk.CssProvider()
        prov.load_from_data(f"box {{ background-color: {fallback_hex}; }}".encode())
        box.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        return box

    def make_swatch(hex_color: str, size: int = 16, width: Optional[int] = None) -> Gtk.Box:
        sw = Gtk.Box()
        sw.set_size_request(width or size, size)
        prov = Gtk.CssProvider()
        prov.load_from_data(
            f"box {{ background-color: {hex_color}; border: 1px solid rgba(255,255,255,0.18); border-radius: 0px; }}".encode()
        )
        sw.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        return sw

    class ThemeReviewer(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(application_id="org.omarchy.ThemeReviewer")
            self.selected_idx = initial_idx
            self.previewed_theme: Optional[str] = None
            self.applied = False
            self.cards: list[Gtk.Box] = []
            self.win: Optional[Gtk.ApplicationWindow] = None
            self.hero_img_holder: Optional[Gtk.Box] = None
            self.hero_name_lbl: Optional[Gtk.Label] = None
            self.hero_badge_lbl: Optional[Gtk.Label] = None
            self.hero_palette_box: Optional[Gtk.Box] = None
            self.hero_status_lbl: Optional[Gtk.Label] = None
            self.dynamic_css = Gtk.CssProvider()
            self.scroll: Optional[Gtk.ScrolledWindow] = None

        def _update_dynamic_theme_css(self, theme: ThemeInfo) -> None:
            css = f"""
            window.reviewer-root {{
                background-color: {theme.background};
                color: {theme.foreground};
                font-family: "JetBrainsMono Nerd Font", monospace;
                font-size: 12px;
                border-radius: 0px;
            }}
            .hero-bar {{
                background-color: {theme.background};
                border-bottom: 1px solid {theme.accent};
                padding: 10px 20px;
            }}
            .hero-title {{
                color: {theme.foreground};
                font-size: 20px;
                font-weight: 700;
            }}
            .hero-badge {{
                color: {theme.background};
                background-color: {theme.accent};
                padding: 2px 8px;
                font-size: 11px;
                font-weight: 700;
                border-radius: 0px;
            }}
            .hero-hint {{
                color: {theme.foreground};
                opacity: 0.72;
                font-size: 11px;
            }}
            .theme-card {{
                background-color: {theme.background};
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 0px;
                padding: 6px;
            }}
            .theme-card.selected {{
                border: 1px solid {theme.accent};
                background-color: alpha({theme.accent}, 0.14);
            }}
            .theme-card.active-theme .card-name {{
                color: {theme.accent};
                font-weight: 700;
            }}
            .card-name {{
                color: {theme.foreground};
                font-size: 12px;
            }}
            .card-active-tag {{
                color: {theme.accent};
                font-size: 10px;
                font-weight: 700;
            }}
            .swatch-hex {{
                color: {theme.foreground};
                opacity: 0.8;
                font-size: 10px;
            }}
            """
            self.dynamic_css.load_from_data(css.encode())

        def _refresh_hero(self) -> None:
            theme = themes[self.selected_idx]
            self._update_dynamic_theme_css(theme)

            assert self.hero_img_holder is not None
            child = self.hero_img_holder.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                self.hero_img_holder.remove(child)
                child = nxt
            img = make_picture(theme.wallpaper or theme.preview, theme.background, 240, 104)
            self.hero_img_holder.append(img)

            assert self.hero_name_lbl is not None
            self.hero_name_lbl.set_text(theme.name)

            assert self.hero_badge_lbl is not None
            if theme.name == original_theme:
                self.hero_badge_lbl.set_text("ACTIVE")
                self.hero_badge_lbl.set_visible(True)
            elif theme.name == self.previewed_theme:
                self.hero_badge_lbl.set_text("PREVIEWING")
                self.hero_badge_lbl.set_visible(True)
            else:
                self.hero_badge_lbl.set_visible(False)

            assert self.hero_palette_box is not None
            child = self.hero_palette_box.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                self.hero_palette_box.remove(child)
                child = nxt
            for role, hex_col in theme.palette:
                col_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                col_box.append(make_swatch(hex_col, size=22, width=54))
                lbl = Gtk.Label(label=hex_col)
                lbl.add_css_class("swatch-hex")
                col_box.append(lbl)
                self.hero_palette_box.append(col_box)

            assert self.hero_status_lbl is not None
            self.hero_status_lbl.set_text(f"{self.selected_idx + 1} / {len(themes)}")

        def _select_idx(self, new_idx: int) -> None:
            new_idx = max(0, min(len(themes) - 1, new_idx))
            if new_idx == self.selected_idx and self.cards:
                return
            if 0 <= self.selected_idx < len(self.cards):
                self.cards[self.selected_idx].remove_css_class("selected")
            self.selected_idx = new_idx
            card = self.cards[self.selected_idx]
            card.add_css_class("selected")
            if self.scroll is not None:
                vadj = self.scroll.get_vadjustment()
                alloc = card.get_allocation()
                if alloc.y < vadj.get_value():
                    vadj.set_value(alloc.y)
                elif alloc.y + alloc.height > vadj.get_value() + vadj.get_page_size():
                    vadj.set_value(alloc.y + alloc.height - vadj.get_page_size())
            self._refresh_hero()

        def _preview_current(self) -> None:
            theme = themes[self.selected_idx]
            self.previewed_theme = theme.name
            apply_theme(theme.name)
            self._refresh_hero()

        def _apply_and_close(self) -> None:
            theme = themes[self.selected_idx]
            self.applied = True
            apply_theme(theme.name)
            self.quit()

        def _cancel_and_close(self) -> None:
            if not self.applied and self.previewed_theme and original_theme and self.previewed_theme != original_theme:
                apply_theme(original_theme)
            self.quit()

        def _on_key(self, _ctrl: Gtk.EventControllerKey, keyval: int, _keycode: int, _state: Gdk.ModifierType) -> bool:
            key = Gdk.keyval_name(keyval) or ""
            if key in ("Escape", "q"):
                self._cancel_and_close()
                return True
            if key in ("Return", "KP_Enter"):
                self._apply_and_close()
                return True
            if key in ("p", "space"):
                self._preview_current()
                return True
            if key in ("h", "Left"):
                self._select_idx(self.selected_idx - 1)
                return True
            if key in ("l", "Right"):
                self._select_idx(self.selected_idx + 1)
                return True
            if key in ("k", "Up"):
                self._select_idx(self.selected_idx - COLS)
                return True
            if key in ("j", "Down"):
                self._select_idx(self.selected_idx + COLS)
                return True
            if key == "Home":
                self._select_idx(0)
                return True
            if key == "End":
                self._select_idx(len(themes) - 1)
                return True
            return False

        def do_activate(self) -> None:
            display = Gdk.Display.get_default()
            if display is not None:
                Gtk.StyleContext.add_provider_for_display(
                    display, self.dynamic_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                )

            win = Gtk.ApplicationWindow(application=self)
            win.set_title("Omarchy Theme Reviewer")
            win.add_css_class("reviewer-root")
            win.set_decorated(False)
            win.fullscreen()
            self.win = win

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            win.set_child(root)

            # Hero preview panel
            hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
            hero.add_css_class("hero-bar")
            self.hero_img_holder = Gtk.Box()
            hero.append(self.hero_img_holder)

            hero_meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            hero_meta.set_hexpand(True)
            hero_meta.set_valign(Gtk.Align.CENTER)

            title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            self.hero_name_lbl = Gtk.Label(xalign=0)
            self.hero_name_lbl.add_css_class("hero-title")
            title_row.append(self.hero_name_lbl)

            self.hero_badge_lbl = Gtk.Label()
            self.hero_badge_lbl.add_css_class("hero-badge")
            title_row.append(self.hero_badge_lbl)

            spacer = Gtk.Box()
            spacer.set_hexpand(True)
            title_row.append(spacer)

            self.hero_status_lbl = Gtk.Label()
            self.hero_status_lbl.add_css_class("hero-hint")
            title_row.append(self.hero_status_lbl)
            hero_meta.append(title_row)

            self.hero_palette_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            hero_meta.append(self.hero_palette_box)

            hint = Gtk.Label(
                label="h/j/k/l or Arrows: navigate   •   p / Space: live preview   •   Enter / Double-click: apply   •   Esc / q: cancel & restore",
                xalign=0,
            )
            hint.add_css_class("hero-hint")
            hero_meta.append(hint)
            hero.append(hero_meta)
            root.append(hero)

            # Scrolled grid of all 24 themes
            scroll = Gtk.ScrolledWindow()
            scroll.set_vexpand(True)
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.scroll = scroll

            grid = Gtk.Grid()
            grid.set_column_spacing(10)
            grid.set_row_spacing(10)
            grid.set_margin_top(12)
            grid.set_margin_bottom(12)
            grid.set_margin_start(20)
            grid.set_margin_end(20)
            grid.set_column_homogeneous(True)
            grid.set_row_homogeneous(True)
            grid.set_vexpand(True)

            self.cards = []
            for idx, theme in enumerate(themes):
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                card.add_css_class("theme-card")
                if theme.name == original_theme:
                    card.add_css_class("active-theme")
                if idx == self.selected_idx:
                    card.add_css_class("selected")

                thumb = make_picture(theme.display_image, theme.background, 160, 96)
                thumb.set_vexpand(True)
                thumb.set_hexpand(True)
                card.append(thumb)

                name_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
                name_lbl = Gtk.Label(label=theme.name, xalign=0)
                name_lbl.set_hexpand(True)
                name_lbl.add_css_class("card-name")
                name_row.append(name_lbl)
                if theme.name == original_theme:
                    tag = Gtk.Label(label="● ACTIVE")
                    tag.add_css_class("card-active-tag")
                    name_row.append(tag)
                card.append(name_row)

                strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
                strip.set_homogeneous(True)
                for _role, hex_col in theme.palette:
                    sw = make_swatch(hex_col, size=10)
                    sw.set_hexpand(True)
                    strip.append(sw)
                card.append(strip)

                click = Gtk.GestureClick.new()

                def on_press(_g: Gtk.GestureClick, n_press: int, _x: float, _y: float, i: int = idx) -> None:
                    self._select_idx(i)
                    if n_press >= 2:
                        self._apply_and_close()

                click.connect("pressed", on_press)
                card.add_controller(click)

                self.cards.append(card)
                grid.attach(card, idx % COLS, idx // COLS, 1, 1)

            scroll.set_child(grid)
            root.append(scroll)

            key_ctrl = Gtk.EventControllerKey.new()
            key_ctrl.connect("key-pressed", self._on_key)
            win.add_controller(key_ctrl)

            self._refresh_hero()
            win.present()

    app = ThemeReviewer()
    return app.run([])


def main() -> None:
    if "--check" in sys.argv[1:]:
        raise SystemExit(run_check())
    raise SystemExit(run_gui())


if __name__ == "__main__":
    main()
