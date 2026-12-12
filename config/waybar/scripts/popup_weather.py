"""Weather Waybar JSON provider & GTK4 forecast popup."""

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ui_theme import apply_omarchy_css, cache_dir, setup_popup_window, state_dir  # noqa: E402

CACHE_TTL = 900  # 15 minutes


def location_path() -> Path:
    p = state_dir() / "weather.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def weather_cache_path() -> Path:
    return cache_dir() / "weather.json"


def load_location() -> Dict[str, Any]:
    lp = location_path()
    if lp.is_file():
        try:
            data = json.loads(lp.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {"name": "", "latitude": None, "longitude": None, "country": ""}


def wttr_query(loc: Dict[str, Any]) -> str:
    lat, lon = loc.get("latitude"), loc.get("longitude")
    if lat is not None and lon is not None:
        return f"{lat},{lon}"
    name = str(loc.get("name", "")).strip()
    return urllib.parse.quote(name) if name else ""


def condition_icon(desc: str) -> str:
    d = desc.lower()
    if "thunder" in d or "storm" in d:
        return "󰖓"
    if "snow" in d or "sleet" in d or "blizzard" in d:
        return "󰖘"
    if "rain" in d or "drizzle" in d or "shower" in d:
        return "󰖗"
    if "fog" in d or "mist" in d or "haze" in d:
        return "󰖑"
    if "cloud" in d or "overcast" in d:
        return "󰖐"
    if "partly" in d:
        return "󰖕"
    return "󰖙"


def fetch_weather(force: bool = False) -> Dict[str, Any]:
    cp = weather_cache_path()
    if not force and cp.is_file():
        try:
            age = time.time() - cp.stat().st_mtime
            if age < CACHE_TTL:
                return json.loads(cp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass

    loc = load_location()
    q = wttr_query(loc)
    url = f"https://wttr.in/{q}?format=j1"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "omarchy-weather/1.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            cp.write_text(json.dumps(data), encoding="utf-8")
            return data
    except Exception as exc:
        if cp.is_file():
            try:
                return json.loads(cp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                pass
        return {"error": str(exc)}


def format_waybar_json(data: Dict[str, Any]) -> Dict[str, str]:
    if "error" in data or "current_condition" not in data:
        return {"text": "󰖐 --°", "tooltip": f"Weather unavailable ({data.get('error', 'offline')})"}
    cur = data["current_condition"][0]
    temp_c = cur.get("temp_C", "?")
    feels_c = cur.get("FeelsLikeC", "?")
    desc = cur.get("weatherDesc", [{}])[0].get("value", "Unknown")
    humidity = cur.get("humidity", "?")
    wind = cur.get("windspeedKmph", "?")
    area = data.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value", "Local")
    icon = condition_icon(desc)
    tooltip = f"{area}: {desc}\nTemp: {temp_c}°C (Feels {feels_c}°C)\nHumidity: {humidity}% | Wind: {wind} km/h"
    return {"text": f"{icon} {temp_c}°C", "tooltip": tooltip}


class WeatherApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.omarchy.PopupWeather")
        self.body_box: Gtk.Box | None = None
        self.loc_entry: Gtk.Entry | None = None

    def do_activate(self) -> None:
        apply_omarchy_css()
        win, content, header_right = setup_popup_window(self, "Weather", width=420, height=440)

        refresh_btn = Gtk.Button(label="↻")
        refresh_btn.add_css_class("omarchy-btn")
        refresh_btn.set_tooltip_text("Refresh weather")
        refresh_btn.connect("clicked", lambda _b: self._load(force=True))
        header_right.append(refresh_btn)

        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.loc_entry = Gtk.Entry()
        self.loc_entry.set_placeholder_text("City name (blank = auto-detect)...")
        self.loc_entry.set_hexpand(True)
        loc = load_location()
        if loc.get("name"):
            self.loc_entry.set_text(str(loc["name"]))
        self.loc_entry.connect("activate", lambda _e: self._save_location())
        search_row.append(self.loc_entry)

        set_btn = Gtk.Button(label="Set")
        set_btn.add_css_class("omarchy-btn-accent")
        set_btn.connect("clicked", lambda _b: self._save_location())
        search_row.append(set_btn)
        content.append(search_row)

        sw = Gtk.ScrolledWindow()
        sw.set_vexpand(True)
        self.body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sw.set_child(self.body_box)
        content.append(sw)

        self._load(force=False)
        win.present()

    def _save_location(self) -> None:
        if self.loc_entry is None:
            return
        name = self.loc_entry.get_text().strip()
        location_path().write_text(
            json.dumps({"name": name, "latitude": None, "longitude": None, "country": ""}, indent=2) + "\n",
            encoding="utf-8",
        )
        self._load(force=True)

    def _load(self, force: bool) -> None:
        if self.body_box is None:
            return
        while (child := self.body_box.get_first_child()) is not None:
            self.body_box.remove(child)

        data = fetch_weather(force=force)
        if "error" in data or "current_condition" not in data:
            lbl = Gtk.Label(label=f"Weather unavailable: {data.get('error', 'offline')}", xalign=0)
            lbl.set_wrap(True)
            self.body_box.append(lbl)
            return

        cur = data["current_condition"][0]
        area = data.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value", "Local")
        desc = cur.get("weatherDesc", [{}])[0].get("value", "Unknown")
        icon = condition_icon(desc)

        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hero.add_css_class("omarchy-card")
        title = Gtk.Label(label=f"{icon}  {cur.get('temp_C', '?')}°C — {area}", xalign=0)
        title.add_css_class("omarchy-title")
        hero.append(title)
        details = Gtk.Label(
            label=f"{desc} · Feels like {cur.get('FeelsLikeC', '?')}°C\n"
            f"Humidity: {cur.get('humidity', '?')}% · Wind: {cur.get('windspeedKmph', '?')} km/h · UV: {cur.get('uvIndex', '?')}",
            xalign=0,
        )
        details.add_css_class("omarchy-subtitle")
        hero.append(details)
        self.body_box.append(hero)

        for day in data.get("weather", [])[:3]:
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            card.add_css_class("omarchy-card")
            date_lbl = Gtk.Label(label=day.get("date", ""), xalign=0)
            date_lbl.set_hexpand(True)
            card.append(date_lbl)
            hi = day.get("maxtempC", "?")
            lo = day.get("mintempC", "?")
            card.append(Gtk.Label(label=f"{lo}°C / {hi}°C"))
            self.body_box.append(card)


def main() -> int:
    parser = argparse.ArgumentParser(description="Omarchy Weather JSON & GTK4 Popup")
    parser.add_argument("--json", action="store_true", help="Output Waybar JSON")
    parser.add_argument("--refresh", action="store_true", help="Bypass cache")
    args = parser.parse_args()

    if args.json:
        print(json.dumps(format_waybar_json(fetch_weather(force=args.refresh))))
        return 0
    return WeatherApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
