"""Settings window: bar height (the game window follows live), monitor, type size, animations, game log,
browser (PC edition) or autostart (AppImage edition).

Every change is saved to config.json at once and applied without a restart.
"""
import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

HEIGHT_MIN, HEIGHT_MAX = 120, 320


class SettingsWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(title="PoE Bar – Einstellungen")
        self.app = app
        self.add_css_class("settings")
        self.set_default_size(620, -1)
        self.set_resizable(False)
        self.pending = None
        if app.win is not None and app.win.get_visible():
            self.set_transient_for(app.win)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for m in (box.set_margin_start, box.set_margin_end, box.set_margin_top, box.set_margin_bottom):
            m(22)
        self.set_child(box)
        title = Gtk.Label(label="Einstellungen", xalign=0)
        title.add_css_class("set-title")
        box.append(title)

        self.grid = Gtk.Grid(row_spacing=10, column_spacing=18)
        box.append(self.grid)
        self.row = 0

        # --- height of the bar = gap below the game
        mw, mh = app.monitor_size()
        current = app.bar_height(mh)
        auto = app.config.get("bar_height", "auto") == "auto"
        hrow = Gtk.Box(spacing=10)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, HEIGHT_MIN, HEIGHT_MAX, 2)
        self.scale.set_draw_value(False)
        self.scale.set_hexpand(True)
        self.scale.set_size_request(260, -1)
        for mark in (136, 160, 200, 240):
            self.scale.add_mark(mark, Gtk.PositionType.BOTTOM, None)
        self.spin = Gtk.SpinButton.new_with_range(HEIGHT_MIN, HEIGHT_MAX, 1)
        self.auto = Gtk.CheckButton(label="automatisch")
        self.auto.set_tooltip_text("etwa ein Neuntel der Bildschirmhöhe (160 px bei 1440p)")
        hrow.append(self.scale)
        hrow.append(self.spin)
        hrow.append(self.auto)
        self.size_hint = Gtk.Label(xalign=0, wrap=True)
        self.size_hint.add_css_class("status")
        self.add_row("Höhe der Leiste", hrow, self.size_hint)
        self.updating = True
        self.scale.set_value(current)
        self.spin.set_value(current)
        self.auto.set_active(auto)
        self.updating = False
        self.update_hint(current)
        self.scale.connect("value-changed", lambda s: self.on_height(round(s.get_value())))
        self.spin.connect("value-changed", lambda s: self.on_height(int(s.get_value())))
        self.auto.connect("toggled", self.on_auto)

        # --- monitor (PC edition: where KWin puts game and bar; AppImage: where the bar docks)
        if app.appimage:
            names, self.connectors = ["Bildschirm von PoE (automatisch)", "Hauptbildschirm"], ["game", "primary"]
            want = app.config.get("dock_monitor", "game")
        else:
            names, self.connectors = ["Hauptbildschirm (automatisch)"], ["primary"]
            want = app.config.get("monitor", "primary")
        monitors = Gdk.Display.get_default().get_monitors()
        for i in range(monitors.get_n_items()):
            m = monitors.get_item(i)
            g = m.get_geometry()
            if m.get_connector():
                self.connectors.append(m.get_connector())
                names.append(f"{m.get_connector()}  ({g.width} × {g.height})")
        self.monitor = Gtk.DropDown.new_from_strings(names)
        self.monitor.set_selected(self.connectors.index(want) if want in self.connectors else 0)
        self.monitor.connect("notify::selected", self.on_monitor)
        self.add_row("Monitor", self.monitor)

        # --- type size
        self.sizes = ["auto", "small", "medium", "large"]
        self.fsize = Gtk.DropDown.new_from_strings(["automatisch (klein unter 160 px Höhe)", "klein", "mittel",
                                                    "groß (ab 170 px Höhe)"])
        want = app.config.get("font_size", "auto")
        self.fsize.set_selected(self.sizes.index(want) if want in self.sizes else 0)
        self.fsize.connect("notify::selected", lambda dd, _p: self.app.set_font_size(self.sizes[dd.get_selected()]))
        self.add_row("Schriftgröße", self.fsize)

        # --- start with the desktop (AppImage edition)
        if app.appimage:
            from .autostart import appimage_path, enabled
            self.autostart = Gtk.Switch(active=enabled())
            self.autostart.set_halign(Gtk.Align.START)
            self.autostart.set_sensitive(bool(appimage_path()))
            self.autostart.connect("notify::active", lambda sw, _p: self.app.set_autostart(sw.get_active()))
            self.add_row("Autostart", self.autostart,
                         self.hint("Startet mit der Anmeldung im Tray; die Leiste erscheint, sobald PoE läuft."))

        # --- animations
        self.anim = Gtk.Switch(active=bool(app.config.get("animations", True)))
        self.anim.set_halign(Gtk.Align.START)
        self.anim.connect("notify::active", self.on_anim)
        self.add_row("Animationen", self.anim,
                     self.hint("Kurze Effekte alle 16–31 s (≈ 0,5 % eines CPU-Kerns). Aus: 0 %."))

        # --- game log (run panel)
        self.glog = Gtk.Switch(active=bool(app.config.get("game_log", True)))
        self.glog.set_halign(Gtk.Align.START)
        self.glog.connect("notify::active", lambda sw, _p: self.app.set_game_log(sw.get_active()))
        self.add_row("Spiel-Log", self.glog,
                     self.hint("Gebiet, Map-Timer und Tode aus logs/Client.txt des Spiels. "
                               "Nur lesen, nichts verlässt den PC."))

        # --- zone guide (second layer; needs the game log)
        grow = Gtk.Box(spacing=10)
        self.gauto = Gtk.CheckButton(label="in der Kampagne automatisch zeigen",
                                     active=bool(app.config.get("guide_auto", True)))
        self.gauto.connect("toggled", lambda c: self.set_guide("guide_auto", c.get_active()))
        self.gopt = Gtk.CheckButton(label="optionale Belohnungen",
                                    active=bool(app.config.get("guide_optionals", True)))
        self.gopt.connect("toggled", lambda c: self.set_guide("guide_optionals", c.get_active()))
        grow.append(self.gauto)
        grow.append(self.gopt)
        self.add_row("Zonen-Guide", grow,
                     self.hint("Route, Belohnungen (Uncut Gems, Bücher, Rezepte) und Speedrun-Timer je Zone. "
                               "Daten: Exile UI (MIT)."))
        mrow = Gtk.Box(spacing=10)
        self.gmode = Gtk.DropDown.new_from_strings(["Ligastart (ohne Ausrüstung)", "Twink (mit Ausrüstung)"])
        self.gmode.set_selected(0 if app.config.get("guide_leaguestart", True) else 1)
        self.gmode.connect("notify::selected",
                           lambda dd, _p: self.set_guide("guide_leaguestart", dd.get_selected() == 0))
        self.bandits = ["none", "alira", "kraityn", "oak"]
        self.gbandit = Gtk.DropDown.new_from_strings(["Banditen: alle töten", "Alira helfen",
                                                       "Kraityn helfen", "Oak helfen"])
        want = app.config.get("guide_bandit", "none")
        self.gbandit.set_selected(self.bandits.index(want) if want in self.bandits else 0)
        self.gbandit.set_tooltip_text("Nur PoE 1, Akt 2")
        self.gbandit.connect("notify::selected",
                             lambda dd, _p: self.set_guide("guide_bandit", self.bandits[dd.get_selected()]))
        mrow.append(self.gmode)
        mrow.append(self.gbandit)
        self.add_row("Guide-Route", mrow)

        # --- where links open (PC edition; the AppImage always uses the default browser)
        self.browser = Gtk.DropDown.new_from_strings(["Overlay über dem Spiel (eigenes Firefox-Profil)",
                                                      "Normaler Standardbrowser"])
        self.browser.set_selected(0 if app.config.get("browser", "overlay") == "overlay" else 1)
        self.browser.connect("notify::selected", self.on_browser)
        if not app.appimage:
            self.add_row("Links öffnen in", self.browser)

        foot = Gtk.Box(spacing=8)
        foot.set_halign(Gtk.Align.END)
        shown = app.config_path.replace(os.path.expanduser("~"), "~", 1)
        path = Gtk.Label(label=f"Gespeichert in {shown}", xalign=0)
        path.set_ellipsize(2)  # Pango.EllipsizeMode.MIDDLE
        path.set_max_width_chars(48)
        path.set_tooltip_text(app.config_path)
        path.add_css_class("status")
        path.set_hexpand(True)
        close = Gtk.Button(label="Schließen")
        close.add_css_class("range")
        close.connect("clicked", lambda *_: self.close())
        foot.append(path)
        foot.append(close)
        box.append(foot)

    # --- layout helpers
    @staticmethod
    def hint(text):
        lbl = Gtk.Label(label=text, xalign=0, wrap=True)
        lbl.add_css_class("status")
        return lbl

    def add_row(self, label, widget, hint=None):
        lbl = Gtk.Label(label=label, xalign=0)
        lbl.add_css_class("set-label")
        lbl.set_valign(Gtk.Align.CENTER)
        self.grid.attach(lbl, 0, self.row, 1, 1)
        self.grid.attach(widget, 1, self.row, 1, 1)
        self.row += 1
        if hint is not None:
            self.grid.attach(hint, 1, self.row, 1, 1)
            self.row += 1

    def update_hint(self, height):
        mw, mh = self.app.monitor_size()
        if self.app.appimage:
            self.size_hint.set_label(f"Die Leiste wird {mw} × {height} px groß; ein maximiertes Spielfenster "
                                     f"endet darüber ({mw} × {mh - height} px). Änderungen gelten sofort.")
        else:
            self.size_hint.set_label(f"Das Spielfenster wird {mw} × {mh - height} px groß, "
                                     f"die Leiste {mw} × {height} px. Änderungen gelten sofort.")

    # --- handlers: save, then apply live (debounced, the game window follows)
    def on_height(self, value):
        if self.updating:
            return
        self.updating = True
        self.scale.set_value(value)
        self.spin.set_value(value)
        self.auto.set_active(False)
        self.updating = False
        self.app.config["bar_height"] = int(value)
        self.update_hint(int(value))
        self.schedule()

    def on_auto(self, chk):
        if self.updating:
            return
        if chk.get_active():
            self.app.config["bar_height"] = "auto"
            h = self.app.bar_height(self.app.monitor_size()[1])
            self.updating = True
            self.scale.set_value(h)
            self.spin.set_value(h)
            self.updating = False
            self.update_hint(h)
        else:
            self.app.config["bar_height"] = int(self.spin.get_value())
        self.schedule()

    def on_monitor(self, dd, _pspec):
        value = self.connectors[dd.get_selected()]
        if self.app.appimage:
            self.app.set_dock_monitor(value)
            return
        self.app.config["monitor"] = value
        self.app.layout.settings["monitor"] = value
        self.schedule()

    def on_anim(self, sw, _pspec):
        self.app.set_animations(sw.get_active())
        self.app.save_config()

    def set_guide(self, key, value):
        self.app.config[key] = value
        self.app.save_config()
        if key == "guide_auto":
            if value:
                self.app.auto_layer()
        else:
            self.app.configure_guide()

    def on_browser(self, dd, _pspec):
        self.app.config["browser"] = "overlay" if dd.get_selected() == 0 else "default"
        self.app.save_config()

    def schedule(self):
        self.app.save_config()
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(250, self.apply)

    def apply(self):
        self.pending = None
        self.app.relayout()
        self.update_hint(self.app.layout.settings["bar_height"])
        return False
