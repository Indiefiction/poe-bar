"""The bar itself: window, links, regex clipboard, rates, game detection, overlay browser."""
import os
import subprocess
import threading
import time
import urllib.parse
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk  # noqa: E402

from .chart import PALETTES, Chart
from .config import (APP_ID, BROWSER_CLASS, BROWSER_PROFILE, CONFIG_PATH, EXIT_POLL_MS,
                     GAME_POLL_SECONDS, REFRESH_SECONDS, load_json, save_json)
from .detect import GAMES, detect_game, pid_alive
from .economy import Economy, fmt
from .gallery import Frieze, Niche, Pilaster
from .gfx import ANIM, DECO, anim_time, grey_icon, marble_texture
from .layout import make_layout
from .settings import HEIGHT_MAX, HEIGHT_MIN, SettingsWindow
from .style import CSS

__version__ = "0.2.0"

LINKS = {
    "poe1": [
        ("Trade", lambda lg: "https://www.pathofexile.com/trade/search/" + urllib.parse.quote(lg), "Offizielle Trade-Seite"),
        ("poe.ninja", lambda lg: "https://poe.ninja/poe1/economy", "Preise, Builds, Charaktere"),
        ("poedb", "https://poedb.tw/us/", "Datenbank: Items, Mods, Skills"),
        ("poe.re", "https://poe.re/", "Regex-Generator (Maps, Händler, Stash)"),
        ("FilterBlade", "https://www.filterblade.xyz/?game=Poe1", "Lootfilter-Editor"),
        ("Craft of Exile", "https://www.craftofexile.com/?game=poe1", "Crafting-Simulator"),
        ("Bug-Forum", "https://www.pathofexile.com/forum/view-forum/bug-reports", "Bug Reports (PoE 1)"),
        ("Cluster-Calc", "https://theodorejbieber.github.io/PoEClusterJewelCalculator/", "Cluster-Jewel-Notable-Rechner"),
        ("Timeless-Calc", "https://vilsol.github.io/timeless-jewels/tree", "Timeless-Jewel-Rechner (Vilsol)"),
    ],
    "poe2": [
        ("Trade", lambda lg: "https://www.pathofexile.com/trade2/search/poe2/" + urllib.parse.quote(lg), "Offizielle Trade-Seite (PoE 2)"),
        ("poe.ninja", lambda lg: "https://poe.ninja/poe2/economy", "Preise, Builds, Charaktere"),
        ("poe2db", "https://poe2db.tw/us/", "Datenbank: Items, Mods, Skills"),
        ("poe2.re", "https://poe2.re/", "Regex-Generator (Waystones, Händler, Stash)"),
        ("FilterBlade", "https://www.filterblade.xyz/?game=Poe2", "Lootfilter-Editor"),
        ("Craft of Exile", "https://www.craftofexile.com/?game=poe2", "Crafting-Simulator"),
        ("Bug-Forum", "https://www.pathofexile.com/forum/view-forum/2214", "Bug Reports (PoE 2)"),
        ("Timeless-Calc", "https://vilsol.github.io/timeless-jewels/tree", "Timeless-Jewel-Rechner (Vilsol)"),
    ],
}


# The bar adapts to the width of the main display (logical pixels, so 4K at 200 %
# counts as 1920). Wider screens get more price cards, narrower ones a compact
# layout; the smallest drop the regex panel and then the statues.
TIERS = (
    # min width, name, sizes in px
    (3200, "wide", {"toggle": 90, "links": 900, "regex": 420, "rates": 790, "rate_cols": 4,
                    "regex_on": True, "niches": True, "compact": False}),
    (2300, "full", {"toggle": 90, "links": 690, "regex": 300, "rates": 590, "rate_cols": 3,
                    "regex_on": True, "niches": True, "compact": False}),
    (1800, "compact", {"toggle": 70, "links": 520, "regex": 200, "rates": 390, "rate_cols": 2,
                       "regex_on": True, "niches": True, "compact": True}),
    (1500, "mini", {"toggle": 70, "links": 480, "regex": 0, "rates": 390, "rate_cols": 2,
                    "regex_on": False, "niches": True, "compact": True}),
    (0, "tiny", {"toggle": 70, "links": 480, "regex": 0, "rates": 390, "rate_cols": 2,
                 "regex_on": False, "niches": False, "compact": True}),
)
RATE_ROWS = 3


def tier_for(width):
    for min_w, name, t in TIERS:
        if width >= min_w:
            return name, t
    return TIERS[-1][1], TIERS[-1][2]


class PoeBar(Gtk.Application):
    def __init__(self, config_path=CONFIG_PATH, demo=None, quit_after=0, layout=None, size=None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.config_path = config_path
        self.config = load_json(config_path, {})
        self.demo = demo              # "poe1" / "poe2": pretend that game runs (for testing and screenshots)
        self.quit_after = quit_after  # seconds, 0 = run until closed
        self.size_override = size     # (width, height) to simulate another monitor (tests, screenshots)
        self.tier, self.rate_cols = None, 3
        self.layout = make_layout({"monitor": self.config.get("monitor", "primary"), "bar_height": 160},
                                  layout or self.config.get("layout", "auto"))
        self.connect("shutdown", lambda *_: self.layout.stop())
        act = Gio.SimpleAction.new("settings", None)
        act.connect("activate", lambda *_: self.open_settings() if self.win else setattr(self, "settings_at_start", True))
        self.add_action(act)
        self.settings_at_start = False
        self.detected = None
        self.exe_seen = False
        self.watch_pids = []
        self.game = self.config.get("last_game", "poe2")
        self.economy = Economy(self.config)
        self.selected_id = None
        self.loading = set()
        self.win = None
        self.anim_src = None

    # --- lifecycle
    def do_activate(self):
        if self.win:
            self.win.present()
            return
        self.hold()
        ANIM["on"] = bool(self.config.get("animations", True))
        self.animated = []
        ANIM["fps"] = max(5, min(60, int(self.config.get("animation_fps", 15))))
        css = CSS
        for key, tex in (("@BG@", "bg"), ("@PLAQUE@", "plaque")):
            try:
                css = css.replace(key, GLib.filename_to_uri(marble_texture(tex), None))
            except Exception:
                css = css.replace(f'url("{key}")', "none")
        # dialogs (settings, regex editor) use the dark variant of the system theme
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
        prov = Gtk.CssProvider()
        prov.load_from_string(css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        mw, mh = self.monitor_size()
        self.layout.settings["bar_height"] = self.bar_height(mh)
        self.layout.start()
        self.win = Gtk.ApplicationWindow(application=self, title="PoE Bar")
        self.win.add_css_class("poebar")
        self.win.set_decorated(False)
        self.win.set_default_size(mw, self.layout.settings["bar_height"])
        self.win.set_resizable(False)
        self.build()
        self.apply_tier(force=True)
        self.watch_monitors()
        if self.settings_at_start:
            GLib.idle_add(lambda: (self.open_settings(), False)[1])
        self.poll_game()
        GLib.timeout_add_seconds(GAME_POLL_SECONDS, self.poll_game)
        GLib.timeout_add(EXIT_POLL_MS, self.watch_exit)
        GLib.timeout_add_seconds(REFRESH_SECONDS, self.refresh_rates)
        self.last_tick = time.monotonic()
        self.kick_anim()
        self.refresh_rates()
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, lambda: (self.quit(), False)[1])  # SIGTERM: unload cleanly
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 2, lambda: (self.quit(), False)[1])   # Ctrl+C
        if self.quit_after:
            GLib.timeout_add_seconds(self.quit_after, lambda: (self.quit(), False)[1])

    def monitor_size(self):
        """Logical size of the main display."""
        if self.size_override:
            return self.size_override
        want = self.layout.output
        monitors = Gdk.Display.get_default().get_monitors()
        first = None
        for i in range(monitors.get_n_items()):
            m = monitors.get_item(i)
            g = m.get_geometry()
            first = first or (g.width, g.height)
            if want and m.get_connector() == want:
                return g.width, g.height
        return first or (2560, 1440)

    def bar_height(self, monitor_height):
        """Configured height, or "auto": about a ninth of the screen (160 px at 1440p)."""
        h = self.config.get("bar_height", "auto")
        if h == "auto":
            return max(136, min(220, round(monitor_height * 0.111)))
        return max(HEIGHT_MIN, min(HEIGHT_MAX, int(h)))

    def save_config(self):
        save_json(self.config_path, self.config)

    def set_animations(self, on):
        self.config["animations"] = bool(on)
        ANIM["on"] = bool(on)
        if on:
            self.kick_anim()
        for wd in self.animated:
            wd.queue_draw()

    def open_settings(self, *_):
        """The settings window (gear button in the bar, or `poe-bar --settings`)."""
        if getattr(self, "settings_win", None) is not None:
            self.settings_win.present()
            return
        self.settings_win = SettingsWindow(self)
        self.settings_win.connect("close-request", lambda *_: setattr(self, "settings_win", None) or False)
        self.settings_win.present()

    def apply_tier(self, force=False):
        """Fit the sections to the width of the main display."""
        width = self.monitor_size()[0]
        name, t = tier_for(width)
        if name == self.tier and not force:
            return
        self.tier, self.rate_cols = name, t["rate_cols"]
        self.tog.set_size_request(t["toggle"], -1)
        self.links.set_size_request(t["links"], -1)
        self.rbox.set_visible(t["regex_on"])
        self.pilasters[2].set_visible(t["regex_on"])
        if t["regex_on"]:
            self.rbox.set_size_request(t["regex"], -1)
        self.rates_box.set_size_request(t["rates"], -1)
        for n in (self.statue_l, self.statue_r):
            n.set_visible(t["niches"])
        if t["compact"]:
            self.win.add_css_class("compact")
        else:
            self.win.remove_css_class("compact")
        self.regex_add.set_label("+ einfügen" if t["compact"] else "+ aus Zwischenablage")
        self.render_game()

    def watch_monitors(self):
        """React to resolution changes and to a different main display."""
        monitors = Gdk.Display.get_default().get_monitors()
        self.watched_monitors = set()

        def hook(*_):
            for i in range(monitors.get_n_items()):
                m = monitors.get_item(i)
                if id(m) not in self.watched_monitors:
                    self.watched_monitors.add(id(m))
                    m.connect("notify::geometry", lambda *_: self.on_monitors_changed())
            self.on_monitors_changed()

        monitors.connect("items-changed", hook)
        hook()

    def on_monitors_changed(self):
        # the compositor reports a mode change in several steps: wait until it settles
        if getattr(self, "monitor_src", None):
            GLib.source_remove(self.monitor_src)
        self.monitor_src = GLib.timeout_add(600, self.relayout)

    def relayout(self):
        self.monitor_src = None
        before = (self.layout.output, self.layout.settings.get("bar_height"))
        self.layout.resolve()
        mw, mh = self.monitor_size()
        self.layout.settings["bar_height"] = self.bar_height(mh)
        if (self.layout.output, self.layout.settings["bar_height"]) != before:
            self.layout.start()  # main display or bar height changed: reload the placement script
        self.win.set_default_size(mw, self.layout.settings["bar_height"])
        self.apply_tier()
        return False

    def kick_anim(self):
        """Wake the animation scheduler now (bar shown, statue hovered)."""
        if not ANIM["on"] or self.win is None:
            return
        if self.anim_src:
            GLib.source_remove(self.anim_src)
        self.anim_src = GLib.idle_add(self.on_anim_tick)

    def on_anim_tick(self):
        """Animation scheduler. Frames are drawn only while a short effect runs
        (a glint, the sheen on the frieze) or a statue is hovered; in between the
        scene stands still and the scheduler sleeps until the next effect is due.
        While the bar is hidden it does not run at all."""
        self.anim_src = None
        if not self.win.get_visible():
            return False
        now = time.monotonic()
        dt, self.last_tick = max(0.0, now - self.last_tick), now
        busy = False
        for wdg in self.animated:
            if wdg.get_visible():
                busy = wdg.tick(dt) or busy
        if busy:
            delay = 1000 // ANIM["fps"]
        else:
            t = anim_time()
            delay = int(min(5.0, max(0.02, min(wdg.until_next(t) for wdg in self.animated))) * 1000)
            self.last_tick = now + delay / 1000  # the pause does not count as animation time
        self.anim_src = GLib.timeout_add(delay, self.on_anim_tick)
        return False

    def build(self):
        # [niche Venus] [frieze over: toggle | links | regex | prices | chart] [niche Diana]
        outer = Gtk.Box()
        outer.add_css_class("barroot")
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        root.set_margin_start(2)
        root.set_margin_end(2)
        root.set_margin_top(10)
        root.set_margin_bottom(9)
        self.statue_l = Niche("venus.png")
        self.statue_r = Niche("diane.png")
        self.pilasters = [Pilaster() for _ in range(4)]
        self.frieze = Frieze(self.pilasters)
        center = Gtk.Overlay()
        center.set_hexpand(True)
        center.set_child(root)
        center.add_overlay(self.frieze)
        outer.append(self.statue_l)
        outer.append(center)
        outer.append(self.statue_r)
        self.win.set_child(outer)

        self.tog = tog = Gtk.Button(label="Browser\n▲ ▼")
        tog.add_css_class("link")
        tog.add_css_class("v2")
        tog.set_tooltip_text("Browser über dem Spiel ein-/ausblenden (Meta+Shift+B)")
        tog.connect("clicked", self.on_browser_toggle)
        root.append(tog)
        root.append(self.pilasters[0])

        # link grid
        self.links = Gtk.Grid(row_spacing=8, column_spacing=8, row_homogeneous=True, column_homogeneous=True)
        root.append(self.links)
        root.append(self.pilasters[1])

        # regex clipboard
        self.rbox = rbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        hl = Gtk.Label(label="Regex · Klick = kopieren · Rechtsklick = bearbeiten", xalign=0)
        hl.add_css_class("status")
        hl.set_hexpand(True)
        hl.set_ellipsize(3)
        self.regex_add = add = Gtk.Button(label="+ aus Zwischenablage")
        add.add_css_class("range")
        add.set_tooltip_text("Regex auf poe.re / poe2.re kopieren, dann hier klicken")
        add.connect("clicked", self.on_regex_add)
        head.append(hl)
        head.append(add)
        self.regex_grid = Gtk.Grid(row_spacing=6, column_spacing=6, row_homogeneous=True,
                                   column_homogeneous=True)
        self.regex_grid.set_vexpand(True)
        rbox.append(head)
        rbox.append(self.regex_grid)
        root.append(rbox)
        root.append(self.pilasters[2])

        # rates column
        self.rates_box = Gtk.Grid(row_spacing=3, column_spacing=4, row_homogeneous=True,
                                  column_homogeneous=True)
        root.append(self.rates_box)
        root.append(self.pilasters[3])

        # chart + ranges
        cbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        cbox.set_hexpand(True)
        self.chart = Chart()
        cbox.append(self.chart)
        rrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        first = None
        for label, days in (("7 T", 7), ("14 T", 14), ("30 T", 30), ("Liga", 0)):
            b = Gtk.ToggleButton(label=label)
            b.add_css_class("range")
            if first:
                b.set_group(first)
            else:
                first = b
            if days == 30:
                b.set_active(True)
            b.connect("toggled", self.on_range, days)
            rrow.append(b)
        self.status = Gtk.Label(label="", xalign=1)
        self.status.set_ellipsize(3)  # Pango.EllipsizeMode.END: never widen the bar
        self.status.add_css_class("status")
        self.status.set_hexpand(True)
        rrow.append(self.status)
        refresh = Gtk.Button(label="⟳")
        refresh.add_css_class("range")
        refresh.set_tooltip_text("Kurse jetzt aktualisieren")
        refresh.connect("clicked", lambda *_: self.refresh_rates(force=True))
        rrow.append(refresh)
        gear = Gtk.Button(label="⚙")
        gear.add_css_class("range")
        gear.set_tooltip_text("Einstellungen: Höhe der Leiste, Monitor, Animationen, Browser")
        gear.connect("clicked", self.open_settings)
        rrow.append(gear)
        cbox.append(rrow)
        root.append(cbox)
        self.animated = [self.statue_l, self.statue_r, self.frieze]
        for n in (self.statue_l, self.statue_r):
            n.kick = self.kick_anim

    # --- game handling
    def current_game(self):
        return self.detected or self.game

    def watch_exit(self):
        """Every 300 ms: are the known game processes still there? Rescan at once if not."""
        if self.watch_pids and not any(pid_alive(p) for p in self.watch_pids):
            self.watch_pids = []
            self.poll_game()
        return True

    def poll_game(self):
        if self.exe_seen and self.watch_pids and any(pid_alive(p) for p in self.watch_pids):
            return True  # game running and watched: nothing to scan
        found, exe, launcher = (self.demo, [os.getpid()], []) if self.demo else detect_game()
        if exe:
            self.exe_seen = True
        elif not launcher:
            self.exe_seen = False  # everything is gone: ready for the next launch
        # The game counts as running while its executable lives. The Steam/Proton
        # wrappers only count during start-up, before the executable appears.
        det = found if (exe or (launcher and not self.exe_seen)) else None
        self.watch_pids = exe or (launcher if det else [])
        changed = det and det != self.detected
        if det is None and self.detected is not None:
            self.close_overlay()  # game closed -> close the overlay browser too
        self.detected = det
        g = self.current_game()
        if g != self.game or changed:
            self.game = g
            self.config["last_game"] = g
            save_json(self.config_path, self.config)
            self.render_game()
            self.refresh_rates()
        visible = self.detected is not None
        if visible != self.win.get_visible():
            self.win.set_visible(visible)
            if visible:
                self.kick_anim()
                self.refresh_rates()  # only fetches if the cached rates are older than 10 min
        return True

    def league_name(self):
        d = self.economy.data.get(self.game) or {}
        return d.get("league") or self.config.get(f"league_{self.game}") or "Standard"

    def render_game(self):
        g = self.game
        for k in GAMES:
            self.win.remove_css_class(f"theme-{k}")
        self.win.add_css_class(f"theme-{g}")
        self.chart.pal = PALETTES[g]
        self.chart.glow = DECO[g]["glow"]
        self.chart.queue_draw()
        for deco_widget in (self.statue_l, self.statue_r, self.frieze):
            deco_widget.deco = DECO[g]
            deco_widget.queue_draw()
        child = self.links.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.links.remove(child)
            child = nxt
        items = LINKS[g] + [tuple(x) for x in self.config.get(f"extra_links_{g}", [])]
        # two rows while the names fit, otherwise three (PoE 1 has 9 links)
        rows = 2 if len(items) <= (6 if self.tier in ("compact", "mini", "tiny") else 8) else 3
        cols = -(-len(items) // rows)
        for i, item in enumerate(items):
            label, url = item[0], item[1]
            tip = item[2] if len(item) > 2 else ""
            b = Gtk.Button()
            lbl = Gtk.Label(label=label)
            lbl.set_ellipsize(3)  # Pango.EllipsizeMode.END: long names never widen the bar
            b.set_child(lbl)
            b.add_css_class("link")
            b.add_css_class(f"v{i % 4}")
            b.set_hexpand(True)
            b.set_vexpand(True)
            if tip:
                b.set_tooltip_text(tip)
            b.connect("clicked", self.on_link, url)
            self.links.attach(b, i % cols, i // cols, 1, 1)
        self.selected_id = None
        self.render_rates()
        self.render_regex()

    def on_link(self, _b, url):
        if callable(url):
            url = url(self.league_name())
        if self.config.get("browser", "overlay") != "overlay":
            try:
                Gio.AppInfo.launch_default_for_uri(url, None)
            except Exception as e:
                self.status.set_label(f"Konnte Link nicht öffnen: {e}")
            return
        self.open_overlay(url)

    # --- overlay browser (own Firefox profile, placed by the KWin script)
    @staticmethod
    def overlay_running():
        needle = BROWSER_PROFILE.encode()
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if needle in f.read():
                        return True
            except Exception:
                continue
        return False

    def open_overlay(self, url):
        os.makedirs(BROWSER_PROFILE, exist_ok=True)
        args = ["firefox", "--profile", BROWSER_PROFILE, "--name", BROWSER_CLASS, "--class", BROWSER_CLASS]
        running = self.overlay_running()
        if not running:
            args.append("--new-instance")  # never hand the URL to the normal Firefox
        args.append(url)
        try:
            subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception as e:
            self.status.set_label(f"Firefox-Start fehlgeschlagen: {e}")
            return
        if running:
            GLib.timeout_add(700, lambda: (self.layout.invoke("show"), False)[1])

    def close_overlay(self):
        if not self.overlay_running():
            return
        self.layout.invoke("close")  # graceful close via the compositor

        def force():
            if self.overlay_running():
                needle = BROWSER_PROFILE.encode()
                for pid in os.listdir("/proc"):
                    if not pid.isdigit():
                        continue
                    try:
                        with open(f"/proc/{pid}/cmdline", "rb") as f:
                            if needle in f.read():
                                os.kill(int(pid), 15)
                    except Exception:
                        continue
            return False

        GLib.timeout_add_seconds(3, force)

    def on_browser_toggle(self, _b):
        if not self.overlay_running():
            return
        self.layout.invoke("toggle")

    # --- regex clipboard
    def regex_items(self):
        return self.config.setdefault(f"regex_{self.game}", [])

    def render_regex(self):
        child = self.regex_grid.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.regex_grid.remove(child)
            child = nxt
        items = self.regex_items()
        if not items:
            site = "poe2.re" if self.game == "poe2" else "poe.re"
            lbl = Gtk.Label(label=f"Noch keine Regex gespeichert.\nAuf {site} kopieren → „+ aus Zwischenablage“.")
            lbl.add_css_class("regex-empty")
            self.regex_grid.attach(lbl, 0, 0, 1, 1)
            return
        cols = 3 if len(items) > 4 else 2 if len(items) > 1 else 1
        for i, it in enumerate(items[:9]):
            b = Gtk.Button(label=it["name"])
            b.add_css_class("regex")
            b.set_hexpand(True)
            b.set_tooltip_text(f"{it['regex']}\n({len(it['regex'])} Zeichen)")
            b.connect("clicked", self.on_regex_copy, i)
            rc = Gtk.GestureClick(button=3)
            rc.connect("pressed", lambda _g, _n, _x, _y, idx=i: self.edit_regex(idx))
            b.add_controller(rc)
            self.regex_grid.attach(b, i % cols, i // cols, 1, 1)

    def on_regex_copy(self, btn, idx):
        items = self.regex_items()
        if idx >= len(items):
            return
        text = items[idx]["regex"]
        val = GObject.Value()
        val.init(GObject.TYPE_STRING)
        val.set_string(text)
        self.win.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(val))
        name = items[idx]["name"]
        btn.set_label("✓ Kopiert")
        btn.add_css_class("copied")

        def restore():
            btn.set_label(name)
            btn.remove_css_class("copied")
            return False

        GLib.timeout_add(1200, restore)

    def on_regex_add(self, _b):
        clip = self.win.get_clipboard()

        def done(c, res):
            try:
                text = c.read_text_finish(res) or ""
            except Exception:
                text = ""
            self.edit_regex(None, text.strip())

        clip.read_text_async(None, done)

    def edit_regex(self, idx=None, prefill=""):
        items = self.regex_items()
        item = items[idx] if idx is not None else {"name": "", "regex": prefill}
        dlg = Gtk.Window(title="Regex bearbeiten", transient_for=self.win, modal=True)
        dlg.set_default_size(760, -1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for m in (box.set_margin_start, box.set_margin_end, box.set_margin_top, box.set_margin_bottom):
            m(14)
        dlg.set_child(box)
        box.append(Gtk.Label(label="Name", xalign=0))
        name = Gtk.Entry(text=item["name"], placeholder_text="z. B. Waystones gut / Händler Movespeed")
        box.append(name)
        box.append(Gtk.Label(label="Regex (von poe.re / poe2.re einfügen)", xalign=0))
        rx = Gtk.Entry(text=item["regex"], placeholder_text="Regex hier einfügen (Strg+V)")
        box.append(rx)
        info = Gtk.Label(xalign=0)
        info.add_css_class("status")
        box.append(info)

        def upd(*_):
            n = len(rx.get_text())
            info.set_label(f"{n} / 250 Zeichen" + ("  – zu lang fürs Suchfeld im Spiel!" if n > 250 else ""))
            if n > 250:
                info.add_css_class("warn")
            else:
                info.remove_css_class("warn")

        rx.connect("changed", upd)
        upd()
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.END)
        if idx is not None:
            dele = Gtk.Button(label="Löschen")
            dele.add_css_class("destructive-action")

            def on_del(*_):
                del items[idx]
                save_json(self.config_path, self.config)
                self.render_regex()
                dlg.close()

            dele.connect("clicked", on_del)
            row.append(dele)
        cancel = Gtk.Button(label="Abbrechen")
        cancel.connect("clicked", lambda *_: dlg.close())
        save = Gtk.Button(label="Speichern")
        save.add_css_class("suggested-action")

        def on_save(*_):
            text = rx.get_text().strip()
            if not text:
                rx.grab_focus()
                return
            nm = name.get_text().strip() or f"Regex {len(items) + (0 if idx is not None else 1)}"
            if idx is None:
                items.append({"name": nm, "regex": text})
            else:
                items[idx] = {"name": nm, "regex": text}
            save_json(self.config_path, self.config)
            self.render_regex()
            dlg.close()

        save.connect("clicked", on_save)
        name.connect("activate", on_save)
        rx.connect("activate", on_save)
        row.append(cancel)
        row.append(save)
        box.append(row)
        dlg.present()
        (name if not item["name"] else rx).grab_focus()

    # --- rates
    def refresh_rates(self, force=False):
        game = self.game
        cached = self.economy.data.get(game)
        if cached and not force and not self.win.get_visible():
            return True  # no game running: no downloads, refresh again once the bar shows
        if cached and not force and time.time() - cached.get("fetched", 0) < REFRESH_SECONDS - 5:
            self.render_rates()
            return True
        self.status.set_label("aktualisiere …")

        def work():
            try:
                self.economy.fetch(game)
                GLib.idle_add(self.on_rates_done, game, None)
            except Exception as e:
                GLib.idle_add(self.on_rates_done, game, str(e))

        threading.Thread(target=work, daemon=True).start()
        return True

    def on_rates_done(self, game, err):
        if game == self.game:
            self.render_rates(err)
        return False

    def render_rates(self, err=None):
        child = self.rates_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.rates_box.remove(child)
            child = nxt
        d = self.economy.data.get(self.game)
        if not d:
            lbl = Gtk.Label(label="Keine Kursdaten" if err else "Lade Kurse …", xalign=0)
            lbl.add_css_class("status")
            self.rates_box.attach(lbl, 0, 0, 1, 1)
            self.chart.set_series(None)
            self.status.set_label(f"Fehler: {err}" if err else "")
            return
        series = d["series"]
        ids = [x.get("id") for x in series]
        if self.selected_id not in ids:
            self.selected_id = ids[0]
        for idx, s in enumerate(series[:self.rate_cols * RATE_ROWS]):
            self.rates_box.attach(self.rate_widget(s), idx // RATE_ROWS, idx % RATE_ROWS, 1, 1)
        sel = series[ids.index(self.selected_id)]
        self.chart.set_series(sel)
        if not sel.get("history"):
            self.load_history(sel)
        when = datetime.fromtimestamp(d.get("fetched", 0)).strftime("%H:%M")
        self.status.set_label(f"offline – {when}" if err else f"Stand {when}")
        self.status.set_tooltip_text(f"Kurse von poe.ninja, Liga {d.get('league', '?')}, abgerufen um {when}\n"
                                     f"Anfragen an poe.ninja seit dem Start: {self.economy.requests}")

    def load_history(self, s):
        """Fetch the daily history of one currency in the background (one request)."""
        game, sid = self.game, s["id"]
        d = self.economy.data.get(game) or {}
        key = (game, sid)
        if key in self.loading:
            return
        self.loading.add(key)
        league, pair, unit = d.get("league"), s.get("pair", "divine"), s.get("unit", "")

        def work():
            try:
                hist, hunit = self.economy.fetch_history(game, league, sid, pair, unit)
                GLib.idle_add(self.on_history, game, sid, hist, hunit)
            except Exception:
                GLib.idle_add(self.on_history, game, sid, None, None)

        threading.Thread(target=work, daemon=True).start()

    def on_history(self, game, sid, hist, unit):
        self.loading.discard((game, sid))
        for s in (self.economy.data.get(game) or {}).get("series", []):
            if s.get("id") == sid and hist:
                s.update(history=hist, hist_unit=unit, hist_fetched=time.time())
                self.economy.save()
                if game == self.game and sid == self.selected_id:
                    self.chart.set_series(s)
        return False

    def rate_widget(self, s):
        selected = s.get("id") == self.selected_id
        btn = Gtk.Button()
        btn.add_css_class("rate")
        if selected:
            btn.add_css_class("selected")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pb = grey_icon(s["icon"], 26, selected, DECO[self.game]["glow"]) if s.get("icon") else None
        if pb is not None:
            img = Gtk.Image.new_from_paintable(Gdk.Texture.new_for_pixbuf(pb))
            img.set_pixel_size(26)
            img.add_css_class("cur-icon")
            box.append(img)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        left.set_hexpand(True)
        t = Gtk.Label(label=s["label"], xalign=0)
        t.set_ellipsize(3)  # Pango.EllipsizeMode.END
        t.set_max_width_chars(18)
        t.add_css_class("rate-title")
        v = Gtk.Label(label=f"{fmt(s['current'])} {s.get('unit', '')}", xalign=0)
        v.add_css_class("rate-value")
        left.append(t)
        left.append(v)
        box.append(left)
        ch = s.get("change7")
        hist = s.get("history") or []
        if ch is None and len(hist) >= 2:
            ref = hist[-8][1] if len(hist) >= 8 else hist[0][1]
            ch = (s["current"] / ref - 1) * 100 if ref else None
        if ch is not None:
            cls = "up" if ch > 0.5 else "down" if ch < -0.5 else "flat"
            c = Gtk.Label(label=f"{ch:+.1f} %")
            c.add_css_class(cls)
            c.set_tooltip_text("Änderung in 7 Tagen")
            box.append(c)
        btn.set_child(box)
        btn.set_tooltip_text(f"{s['label']}: {fmt(s['current'])} {s.get('unit', '')} – im Chart anzeigen")
        btn.connect("clicked", self.on_select_series, s.get("id"))
        return btn

    def on_select_series(self, _b, sid):
        self.selected_id = sid
        self.render_rates()

    def on_range(self, btn, days):
        if btn.get_active():
            self.chart.set_days(days)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="poe-bar", description="Bar under Path of Exile 1/2: links, regex, currency rates.")
    ap.add_argument("--demo", choices=sorted(GAMES), help="show the bar as if this game were running")
    ap.add_argument("--config", default=CONFIG_PATH, help="config file (default: %(default)s)")
    ap.add_argument("--quit-after", type=int, default=0, metavar="SECONDS", help="quit automatically (for tests)")
    ap.add_argument("--layout", choices=["auto", "kwin", "none"], help="window layout backend (default: config or auto)")
    ap.add_argument("--size", metavar="WxH", help="pretend the main display has this size (tests, screenshots)")
    ap.add_argument("--settings", action="store_true", help="open the settings window (in the running bar, if any)")
    ap.add_argument("--version", action="version", version=f"poe-bar {__version__}")
    args = ap.parse_args(argv)
    size = tuple(int(v) for v in args.size.lower().split("x")) if args.size else None
    app = PoeBar(args.config, args.demo, args.quit_after, args.layout, size)
    if args.settings:
        app.register(None)
        if app.get_is_remote():  # the bar already runs: let it open the window
            app.activate_action("settings", None)
            return 0
        app.settings_at_start = True
    return app.run(None)


if __name__ == "__main__":
    main()
