"""Settings window, in pages with a sidebar (the last page shown is remembered):
  General   language, theme, font size, animations, site icons, autostart
  Bar       height (the game window follows live), placement, width and game window (Windows),
            screen, editing the bar's parts, statues
  Guide     zone guide: when it shows, optional rewards, route, mode, bandits
  Links     where links open (PC edition) and your own links (link editor)
  Twitch    the read-only Twitch chat (twitch.py)
  Advanced  game log, path to Client.txt, the config folder, reset everything, version

Every change is saved to config.json at once and applied without a restart.
"""
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import edition, i18n  # noqa: E402
from .i18n import T  # noqa: E402

HEIGHT_MIN, HEIGHT_MAX = 120, 320


class SettingsWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(title=T("PoE Bar – Settings"))
        self.app = app
        self.add_css_class("settings")
        self.set_default_size(880, 600)
        self.pending = None
        if app.win is not None and app.win.get_visible():
            self.set_transient_for(app.win)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in (outer.set_margin_start, outer.set_margin_end, outer.set_margin_top, outer.set_margin_bottom):
            m(18)
        self.set_child(outer)
        title = Gtk.Label(label=T("Settings"), xalign=0)
        title.add_css_class("set-title")
        outer.append(title)
        body = Gtk.Box(spacing=16)
        body.set_vexpand(True)
        outer.append(body)
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)
        self.pages.set_hexpand(True)
        side = Gtk.StackSidebar(stack=self.pages)
        side.add_css_class("set-sidebar")
        side.set_size_request(170, -1)
        body.append(side)
        body.append(self.pages)
        self.grid = None
        self.row = 0

        # ===== General
        self.page("general", T("General"))
        # (pages: see the module docstring)
        # --- language (in both languages, so either reader finds it)
        self.langs = [key for key, _l in i18n.CHOICES]
        self.lang = Gtk.DropDown.new_from_strings([T(label) if key == "auto" else label
                                                   for key, label in i18n.CHOICES])
        want = app.config.get("language", "auto")
        self.lang.set_selected(self.langs.index(want) if want in self.langs else 0)
        self.lang.set_halign(Gtk.Align.START)
        self.lang.connect("notify::selected",
                          lambda dd, _p: self.app.set_language(self.langs[dd.get_selected()], settings=True))
        self.add_row("Sprache / Language" if i18n.LANG == "de" else "Language / Sprache", self.lang,
                     self.hint(T("The bar starts anew in the chosen language.")))

        # --- theme: the marble gallery, or calm (less visual clutter)
        from .app import THEMES
        self.themes = [key for key, _l in THEMES]
        self.theme = Gtk.DropDown.new_from_strings([T(label) for _k, label in THEMES])
        want = app.config.get("theme", "salon")
        self.theme.set_selected(self.themes.index(want) if want in self.themes else 0)
        self.theme.set_halign(Gtk.Align.START)
        self.theme.connect("notify::selected", lambda dd, _p: self.app.set_theme(self.themes[dd.get_selected()]))
        self.add_row(T("Theme"), self.theme,
                     self.hint(T("Calm: no statues, mouldings or marble, flat surfaces and plain type.")))

        # --- type size
        self.sizes = ["auto", "small", "medium", "large"]
        self.fsize = Gtk.DropDown.new_from_strings([T("automatic (small below 160 px height)"), T("small"),
                                                    T("medium"), T("large (bar of 170 px or more)")])
        want = app.config.get("font_size", "auto")
        self.fsize.set_selected(self.sizes.index(want) if want in self.sizes else 0)
        self.fsize.connect("notify::selected", lambda dd, _p: self.app.set_font_size(self.sizes[dd.get_selected()]))
        self.add_row(T("Font size"), self.fsize)

        # --- animations
        self.anim = Gtk.Switch(active=bool(app.config.get("animations", True)))
        self.anim.set_halign(Gtk.Align.START)
        self.anim.connect("notify::active", self.on_anim)
        self.add_row(T("Animations"), self.anim,
                     self.hint(T("Short effects every 16–31 s (≈ 0.5 % of one CPU core). Off: 0 %.")))

        # --- site icons on the link buttons
        self.sicons = Gtk.Switch(active=bool(app.config.get("site_icons", True)))
        self.sicons.set_halign(Gtk.Align.START)
        self.sicons.connect("notify::active", lambda sw, _p: self.app.set_site_icons(sw.get_active()))
        self.add_row(T("Site icons"), self.sicons,
                     self.hint(T("Each site's icon on its link button, fetched once from that site and cached.")))

        # --- start with the desktop (AppImage edition)
        if app.standalone:
            from .autostart import program_path, enabled
            self.autostart = Gtk.Switch(active=enabled())
            self.autostart.set_halign(Gtk.Align.START)
            self.autostart.set_sensitive(bool(program_path()))
            self.autostart.connect("notify::active", lambda sw, _p: self.app.set_autostart(sw.get_active()))
            self.add_row(T("Autostart"), self.autostart,
                         self.hint(T("Starts in the tray when you log in; the bar appears as soon as PoE runs.")))

        # ===== Bar
        self.page("bar", T("Bar"))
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
        self.auto = Gtk.CheckButton(label=T("automatic"))
        self.auto.set_tooltip_text(T("about a ninth of the screen height (160 px at 1440p)"))
        hrow.append(self.scale)
        hrow.append(self.spin)
        hrow.append(self.auto)
        self.size_hint = Gtk.Label(xalign=0, wrap=True)
        self.size_hint.add_css_class("status")
        self.add_row(T("Bar height"), hrow, self.size_hint)
        self.updating = True
        self.scale.set_value(current)
        self.spin.set_value(current)
        self.auto.set_active(auto)
        self.updating = False
        self.update_hint(current)
        self.height_row = hrow
        self.scale.connect("value-changed", lambda s: self.on_height(round(s.get_value())))
        self.spin.connect("value-changed", lambda s: self.on_height(int(s.get_value())))
        self.auto.connect("toggled", self.on_auto)

        # --- placement (Windows build): docked app bar, or a free window moved and resized by hand
        if app.standalone and hasattr(app.layout, "set_free") and sys.platform == "win32":
            prow = Gtk.Box(spacing=10)
            self.placements = ["bottom", "appbar", "free"]
            self.placement = Gtk.DropDown.new_from_strings([T("Bottom edge of the screen, over the taskbar"),
                                                            T("Above the taskbar"),
                                                            T("Free: drag to move, drag the edges to resize")])
            self.placement.set_selected(self.placements.index(app.placement()))
            self.placement.connect("notify::selected", self.on_placement)
            self.reset_pos = Gtk.Button(label=T("Back to the bottom"))
            self.reset_pos.add_css_class("range")
            self.reset_pos.set_tooltip_text(T("Put the free bar back at the bottom of its screen, full width"))
            self.reset_pos.connect("clicked", lambda *_: self.app.reset_placement())
            prow.append(self.placement)
            prow.append(self.reset_pos)
            self.add_row(T("Placement"), prow,
                         self.hint(T("Bottom edge: the bar covers the taskbar while the game runs. Above the "
                                     "taskbar: Windows keeps a strip free for it, so a maximized window ends above "
                                     "both. Free: the bar stays on top where you put it; everything in it grows "
                                     "and shrinks with its size.")))

            # width of the docked bar and where it sits
            wrow = Gtk.Box(spacing=10)
            self.width = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 30, 100, 1)
            self.width.set_hexpand(True)
            self.width.set_size_request(220, -1)
            self.width.set_value(int(app.config.get("bar_width", 100)))
            for mark in (50, 75, 100):
                self.width.add_mark(mark, Gtk.PositionType.BOTTOM, None)
            self.width.set_format_value_func(lambda _s, v: f"{int(v)} %")
            self.width.set_draw_value(True)
            self.width.set_value_pos(Gtk.PositionType.RIGHT)
            self.width_src = None
            self.width.connect("value-changed", self.on_width)
            self.aligns = ["left", "center", "right"]
            self.align = Gtk.DropDown.new_from_strings([T("Left"), T("Centered"), T("Right")])
            want = app.config.get("bar_align", "center")
            self.align.set_selected(self.aligns.index(want) if want in self.aligns else 1)
            self.align.connect("notify::selected",
                               lambda dd, _p: self.app.set_bar_width(align=self.aligns[dd.get_selected()]))
            wrow.append(self.width)
            wrow.append(self.align)
            self.width_row = wrow
            self.add_row(T("Width"), wrow, self.hint(T("Width of the docked bar, in % of the screen.")))

            # the game window above the bar
            self.fitgame = Gtk.Switch(active=bool(app.config.get("fit_game", True)))
            self.fitgame.set_halign(Gtk.Align.START)
            self.fitgame.connect("notify::active", lambda sw, _p: self.app.set_fit_game(sw.get_active()))
            self.add_row(T("Game window"), self.fitgame,
                         self.hint(T("With the bar on the bottom edge: while the game runs, its window becomes "
                                     "borderless, as wide as the screen and ends exactly at the bar. In the game "
                                     "use Display mode: Windowed. Off: the frame comes back.")))
            self.sync_placement()

        # --- monitor (PC edition: where KWin puts game and bar; AppImage: where the bar docks)
        if app.standalone:
            names, self.connectors = [T("Screen of the game (automatic)"), T("Main screen")], ["game", "primary"]
            want = app.config.get("dock_monitor", "game")
        else:
            names, self.connectors = [T("Main screen (automatic)")], ["primary"]
            want = app.config.get("monitor", "primary")
        from .layout.dock import named_monitors
        for name, m in named_monitors():
            g = m.get_geometry()
            self.connectors.append(name)
            names.append(f"{name}  ({g.width} × {g.height})")
        self.monitor = Gtk.DropDown.new_from_strings(names)
        self.monitor.set_selected(self.connectors.index(want) if want in self.connectors else 0)
        self.monitor.connect("notify::selected", self.on_monitor)
        self.add_row(T("Screen"), self.monitor)

        # --- the bar's parts: edit them on the bar itself, or as lists in a window
        lrow = Gtk.Box(spacing=10)
        edit = Gtk.Button(label=T("Edit on the bar"))
        edit.add_css_class("suggested-action")
        edit.set_tooltip_text(T("Drag the parts around on the bar itself"))
        edit.connect("clicked", lambda *_: (self.app.start_edit(), self.close()))
        lst = Gtk.Button(label=T("As lists…"))
        lst.connect("clicked", lambda *_: self.app.open_customize())
        lrow.append(edit)
        lrow.append(lst)
        self.add_row(T("Parts of the bar"), lrow,
                     self.hint(T("Move, hide and resize the parts of the bar and its layers: drag them on the bar, "
                                 "or arrange them as lists.")))
        self.statues_sw = Gtk.Switch(active=bool(app.config.get("statues", True)))
        self.statues_sw.set_halign(Gtk.Align.START)
        self.statues_sw.connect("notify::active", lambda sw, _p: self.app.set_statues(sw.get_active()))
        self.add_row(T("Statues"), self.statues_sw, self.hint(T("Statues at both ends (on wide screens)")))

        # ===== Zone guide
        self.page("guide", T("Zone guide"))
        # --- zone guide (second layer; needs the game log)
        grow = Gtk.Box(spacing=10)
        self.gauto = Gtk.CheckButton(label=T("show by itself in the campaign"),
                                     active=bool(app.config.get("guide_auto", True)))
        self.gauto.connect("toggled", lambda c: self.set_guide("guide_auto", c.get_active()))
        self.gopt = Gtk.CheckButton(label=T("optional rewards"),
                                    active=bool(app.config.get("guide_optionals", True)))
        self.gopt.connect("toggled", lambda c: self.set_guide("guide_optionals", c.get_active()))
        grow.append(self.gauto)
        grow.append(self.gopt)
        self.add_row(T("Zone guide"), grow,
                     self.hint(T("Route, rewards (uncut gems, books, recipes) and speedrun timer per zone. "
                                 "Data: Exile UI and, for PoE 2, domistae's PoE2 Guide (both MIT).")))
        mrow = Gtk.Box(spacing=10)
        self.gmode = Gtk.DropDown.new_from_strings([T("League start (no gear)"), T("Twink (with gear)")])
        self.gmode.set_selected(0 if app.config.get("guide_leaguestart", True) else 1)
        self.gmode.connect("notify::selected",
                           lambda dd, _p: self.set_guide("guide_leaguestart", dd.get_selected() == 0))
        self.bandits = ["none", "alira", "kraityn", "oak"]
        self.gbandit = Gtk.DropDown.new_from_strings([T("Bandits: kill all"), T("Help Alira"),
                                                       T("Help Kraityn"), T("Help Oak")])
        want = app.config.get("guide_bandit", "none")
        self.gbandit.set_selected(self.bandits.index(want) if want in self.bandits else 0)
        self.gbandit.set_tooltip_text(T("PoE 1 only, act 2"))
        self.gbandit.connect("notify::selected",
                             lambda dd, _p: self.set_guide("guide_bandit", self.bandits[dd.get_selected()]))
        self.gsources = ["domistae", "exileui"]
        self.gsource = Gtk.DropDown.new_from_strings([T("PoE 2: checklist with visual cues (domistae)"),
                                                      T("PoE 2: compass route (Exile UI)")])
        want = app.config.get("guide_source_poe2", "domistae")
        self.gsource.set_selected(self.gsources.index(want) if want in self.gsources else 0)
        self.gsource.set_tooltip_text(T("domistae's PoE2 Guide: steps, rewards, tips and the patch's visual cues per zone.\n"
                                        "Exile UI: compass directions per zone. The mode and bandit choice apply to Exile UI."))
        self.gsource.connect("notify::selected",
                             lambda dd, _p: self.set_guide("guide_source_poe2", self.gsources[dd.get_selected()]))
        mrow.append(self.gmode)
        mrow.append(self.gbandit)
        mrow.append(self.gsource)
        self.add_row(T("Guide route"), mrow)

        # ===== Links
        self.page("links", T("Links"))
        # --- where links open (the AppImage always uses the default browser)
        self.browser = Gtk.DropDown.new_from_strings([T("Overlay over the game (own Firefox profile)"),
                                                      T("Default browser")])
        self.browser.set_selected(0 if app.config.get("browser", "overlay") == "overlay" else 1)
        self.browser.connect("notify::selected", self.on_browser)
        if edition.over_game():
            self.add_row(T("Open links in"), self.browser)

        from .linkeditor import LinkEditor
        self.links_editor = LinkEditor(app)
        self.add_wide(T("Your own links"), self.links_editor,
                      self.hint(T("Shown after the bar's own links, per game. Drag a row to change the order.")))

        # ===== Twitch (twitch.py)
        self.page("twitch", T("Twitch"))
        self.build_twitch_page()

        # ===== Advanced
        self.page("advanced", T("Advanced"))
        # --- game log (run panel)
        self.glog = Gtk.Switch(active=bool(app.config.get("game_log", True)))
        self.glog.set_halign(Gtk.Align.START)
        self.glog.connect("notify::active", lambda sw, _p: self.app.set_game_log(sw.get_active()))
        self.add_row(T("Game log"), self.glog,
                     self.hint(T("Area, map timer and deaths from the game's logs/Client.txt. "
                                 "Read only, nothing leaves your PC.")))

        self.build_advanced_page()


        foot = Gtk.Box(spacing=8)
        foot.set_halign(Gtk.Align.END)
        shown = app.config_path.replace(os.path.expanduser("~"), "~", 1)
        path = Gtk.Label(label=T("Saved in {path}", path=shown), xalign=0)
        path.set_ellipsize(2)  # Pango.EllipsizeMode.MIDDLE
        path.set_max_width_chars(48)
        path.set_tooltip_text(app.config_path)
        path.add_css_class("status")
        path.set_hexpand(True)
        close = Gtk.Button(label=T("Close"))
        close.add_css_class("range")
        close.connect("clicked", lambda *_: self.close())
        foot.append(path)
        foot.append(close)
        outer.append(foot)
        want = app.config.get("settings_page", "general")
        if self.pages.get_child_by_name(want) is not None:
            self.pages.set_visible_child_name(want)
        self.pages.connect("notify::visible-child-name", self.on_page)

    # --- pages
    def page(self, name, title):
        """A new page; the rows that follow go into it (it scrolls when it is long)."""
        self.grid = Gtk.Grid(row_spacing=10, column_spacing=18)
        for m in (self.grid.set_margin_start, self.grid.set_margin_end, self.grid.set_margin_bottom):
            m(6)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_child(self.grid)
        sc.set_vexpand(True)
        self.pages.add_titled(sc, name, title)
        self.row = 0

    def on_page(self, stack, _pspec):
        self.app.config["settings_page"] = stack.get_visible_child_name()
        self.app.save_config()

    def add_wide(self, label, widget, hint=None):
        """A row whose widget takes the whole width (under its label)."""
        lbl = Gtk.Label(label=label, xalign=0)
        lbl.add_css_class("set-label")
        self.grid.attach(lbl, 0, self.row, 2, 1)
        self.row += 1
        if hint is not None:
            self.grid.attach(hint, 0, self.row, 2, 1)
            self.row += 1
        widget.set_hexpand(True)
        self.grid.attach(widget, 0, self.row, 2, 1)
        self.row += 1

    def build_twitch_page(self):
        """The read-only Twitch chat: channel, on/off, emote services, time, size, add to the bar."""
        from .twitch import clean_channel
        app = self.app
        self.tw_channel = Gtk.Entry(text=app.config.get("twitch_channel", ""),
                                    placeholder_text=T("channel name or twitch.tv/… link"))
        self.tw_channel.set_hexpand(True)
        self.tw_src = None

        def on_channel(e):
            raw = e.get_text().strip()
            ok = not raw or bool(clean_channel(raw))
            if ok:
                e.remove_css_class("error")
            else:
                e.add_css_class("error")
            if self.tw_src:
                GLib.source_remove(self.tw_src)
            self.tw_src = GLib.timeout_add(700, lambda: (setattr(self, "tw_src", None),
                                                         ok and app.set_twitch("twitch_channel", clean_channel(raw)),
                                                         self.sync_twitch(), False)[-1])

        self.tw_channel.connect("changed", on_channel)
        self.add_row(T("Channel"), self.tw_channel,
                     self.hint(T("Read only and anonymous: no login, no token, nothing is ever sent to the chat.")))
        self.tw_on = Gtk.Switch(active=bool(app.config.get("twitch_enabled", True)))
        self.tw_on.set_halign(Gtk.Align.START)
        self.tw_on.connect("notify::active", lambda sw, _p: app.set_twitch("twitch_enabled", sw.get_active()))
        self.add_row(T("Show the chat"), self.tw_on,
                     self.hint(T("Connects only while the chat is part of the bar and the bar is shown.")))
        erow = Gtk.Box(spacing=12)
        for key, label in (("7tv", "7TV"), ("bttv", "BTTV"), ("ffz", "FFZ")):
            c = Gtk.CheckButton(label=label, active=bool(app.config.get(f"twitch_{key}", True)))
            c.connect("toggled", lambda b, k=key: app.set_twitch(f"twitch_{k}", b.get_active()))
            erow.append(c)
        self.add_row(T("Emotes"), erow,
                     self.hint(T("Besides Twitch's own: channel emotes before global ones, 7TV before BTTV before "
                                 "FFZ. Images are loaded once and kept in the cache folder.")))
        self.tw_time = Gtk.Switch(active=bool(app.config.get("twitch_time", False)))
        self.tw_time.set_halign(Gtk.Align.START)
        self.tw_time.connect("notify::active", lambda sw, _p: app.set_twitch("twitch_time", sw.get_active()))
        self.add_row(T("Time stamps"), self.tw_time)
        self.tw_sizes = ["small", "medium", "large"]
        self.tw_size = Gtk.DropDown.new_from_strings([T("small"), T("medium"), T("large")])
        want = app.config.get("twitch_font", "medium")
        self.tw_size.set_selected(self.tw_sizes.index(want) if want in self.tw_sizes else 1)
        self.tw_size.set_halign(Gtk.Align.START)
        self.tw_size.connect("notify::selected",
                             lambda dd, _p: app.set_twitch("twitch_font", self.tw_sizes[dd.get_selected()]))
        self.add_row(T("Chat text size"), self.tw_size)
        brow = Gtk.Box(spacing=10)
        self.tw_add = Gtk.Button(label=T("Add to the bar"))
        self.tw_add.add_css_class("suggested-action")
        self.tw_add.connect("clicked", lambda *_: (app.add_twitch_to_bar(), self.sync_twitch()))
        self.tw_where = Gtk.Label(xalign=0)
        self.tw_where.add_css_class("status")
        brow.append(self.tw_add)
        brow.append(self.tw_where)
        self.add_row(T("On the bar"), brow)
        self.sync_twitch()

    def sync_twitch(self):
        from .app import LAYERS
        layer = self.app.layer_of("twitch")
        self.tw_add.set_sensitive(layer is None)
        names = dict(LAYERS)
        self.tw_where.set_label(T("in the {layer} layer", layer=T(names[layer])) if layer
                                else T("hidden: add it, or drag it in while editing the bar"))

    def build_advanced_page(self):
        """Path to Client.txt, the config folder, reset everything, version."""
        from . import gamelog
        game = self.app.current_game()
        lrow = Gtk.Box(spacing=8)
        self.logpath = Gtk.Entry()
        self.logpath.set_hexpand(True)
        self.logpath.set_text(self.app.config.get(f"client_log_{game}", ""))
        self.logpath.set_placeholder_text(T("found by itself"))
        self.logpath.connect("changed", lambda e: self.set_log_path(game, e.get_text().strip()))
        pick = Gtk.Button(label=T("Choose…"))
        pick.connect("clicked", lambda *_: self.pick_log(game))
        lrow.append(self.logpath)
        lrow.append(pick)
        self.add_row(T("Client.txt ({game})", game=gamelog.GAME_DIRS.get(game, game) if hasattr(gamelog, "GAME_DIRS") else game),
                     lrow, self.hint(T("Only if the bar does not find the game's log by itself (logs/Client.txt in "
                                       "the game's folder). Empty: found by itself.")))
        frow = Gtk.Box(spacing=8)
        folder = Gtk.Button(label=T("Open the config folder"))
        folder.connect("clicked", lambda *_: self.open_folder())
        reset = Gtk.Button(label=T("Reset all settings…"))
        reset.add_css_class("destructive-action")
        reset.connect("clicked", lambda *_: self.confirm_reset())
        frow.append(folder)
        frow.append(reset)
        self.add_row(T("Settings file"), frow)
        from . import selfupdate
        ver = Gtk.Box(spacing=10)
        ver.append(Gtk.Label(label=f"PoE Bar {selfupdate.current()}", xalign=0))
        if selfupdate.kind():       # the Windows build and the AppImage update themselves
            upd = Gtk.Button(label=T("Check for updates…"))
            upd.connect("clicked", lambda *_: self.app.open_update())
            ver.append(upd)
        site = Gtk.Button(label="github.com/Indiefiction/poe-bar")  # (a text link would take the bar's .link style)
        site.add_css_class("flat")
        site.connect("clicked", lambda *_: self.app.open_external("https://github.com/Indiefiction/poe-bar"))
        ver.append(site)
        self.add_row(T("Version"), ver)

    def set_log_path(self, game, path):
        if path:
            self.app.config[f"client_log_{game}"] = path
        else:
            self.app.config.pop(f"client_log_{game}", None)
        self.app.save_config()

    def pick_log(self, game):
        dlg = Gtk.FileDialog(title=T("Choose the game's Client.txt"))
        flt = Gtk.FileFilter()
        flt.add_pattern("Client.txt")
        flt.add_pattern("*.txt")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(flt)
        dlg.set_filters(store)

        def done(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return
            if f is not None and f.get_path():
                self.logpath.set_text(f.get_path())

        dlg.open(self, None, done)

    def open_folder(self):
        from .config import CONFIG_DIR
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(CONFIG_DIR)  # noqa: S606 (the user's own config folder)
        else:
            Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(CONFIG_DIR, None), None)

    def confirm_reset(self):
        dlg = Gtk.AlertDialog(message=T("Reset all settings?"),
                              detail=T("Every setting, your own links, the layout of the bar and the regex "
                                       "entries go back to the defaults. The bar starts anew."),
                              buttons=[T("Cancel"), T("Reset")], cancel_button=0, default_button=0)

        def done(d, res):
            try:
                if d.choose_finish(res) == 1:
                    self.app.reset_all_settings()
            except GLib.Error:
                pass

        dlg.choose(self, None, done)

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
        if self.app.is_free():
            w, h = self.app.bar_size()
            self.size_hint.set_label(T("The bar is free ({w} × {h} px): drag its edges to resize it, "
                                       "drag an empty spot to move it.", w=w, h=h))
        elif self.app.standalone and sys.platform == "win32" and self.app.placement() == "bottom":
            bw = self.app.bar_size()[0]
            game = (T("the game window becomes {w} × {h} px", w=mw, h=mh - height)
                    if self.app.config.get("fit_game", True) else T("the game window stays as it is"))
            self.size_hint.set_label(T("The bar will be {w} × {h} px on the bottom edge; {game}. "
                                       "Changes apply at once.", w=bw, h=height, game=game))
        elif self.app.standalone:
            self.size_hint.set_label(T("The bar will be {w} × {h} px; a maximized game window "
                                       "ends above it ({w} × {gh} px). Changes apply at once.",
                                       w=mw, h=height, gh=mh - height))
        else:
            self.size_hint.set_label(T("The game window will be {w} × {gh} px, "
                                       "the bar {w} × {h} px. Changes apply at once.",
                                       w=mw, h=height, gh=mh - height))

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

    def on_placement(self, dd, _pspec):
        self.app.set_placement(self.placements[dd.get_selected()])
        self.sync_placement()

    def on_width(self, scale):
        if self.width_src:
            GLib.source_remove(self.width_src)

        def apply():
            self.width_src = None
            self.app.set_bar_width(round(scale.get_value()))
            return False

        self.width_src = GLib.timeout_add(200, apply)

    def sync_placement(self):
        free = self.app.is_free()
        self.reset_pos.set_sensitive(free)
        self.width_row.set_sensitive(not free)
        self.fitgame.set_sensitive(self.app.placement() == "bottom")
        self.height_row.set_sensitive(not free)  # free: the height is the window's own
        self.update_hint(self.app.layout.settings.get("bar_height") or 160)

    def on_monitor(self, dd, _pspec):
        value = self.connectors[dd.get_selected()]
        if self.app.standalone:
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
