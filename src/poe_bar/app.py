"""The bar itself: window, links, run panel, regex clipboard, rates, game detection, overlay browser."""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango  # noqa: E402

from . import autostart, edition, favicons, fonts, gamelog, guide, i18n, screens
from .chart import PALETTES, Chart
from .config import (APP_ID, BROWSER_CLASS, BROWSER_PROFILE, CONFIG_PATH, EXIT_POLL_MS,
                     GAME_POLL_SECONDS, REFRESH_SECONDS, load_json, save_json)
from .detect import GAMES, detect_game, pid_alive
from .economy import HISTORY_KIND, Economy, fmt, rising, wiki_url
from .gallery import Frieze, Niche, Pilaster
from .gfx import ANIM, DECO, anim_time, grey_icon, marble_texture, reads_webp
from .i18n import T
from . import elements
from .layout import make_layout
from .layoutmodel import LayoutModel
from .minitimer import MiniTimer
from .expeditionview import ExpeditionView
from .panelview import PanelView
from .layout.dock import named_monitors
from .settings import HEIGHT_MAX, HEIGHT_MIN, SettingsWindow
from .style import CSS

__version__ = "1.0.0"

# price-check overlay per game: (display name, default command)
TRADE_TOOLS = {
    "poe1": ("Awakened PoE Trade", ["awakened-poe-trade"]),
    "poe2": ("Exiled Exchange 2", ["exiled-exchange-2"]),
}
# Both tools lay a transparent, click-through window over the game. That only works
# under XWayland: started natively on Wayland, the overlay is an ordinary window that
# covers the game and swallows every click. The exiled-exchange-2 launcher already
# passes --ozone-platform=x11; the awakened-poe-trade launcher reads this variable.
TRADE_TOOL_ENV = {"AWAKENED_POE_TRADE_OZONE_PLATFORM": "x11"}
# First in the trade tools' PATH: its xdg-open hands web links (e.g. the "Trade" button
# of a price check) to the bar, which opens them in the overlay browser over the game.
SHIM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shims")

LINKS = {
    "poe1": [
        ("Trade", lambda lg: "https://www.pathofexile.com/trade/search/" + urllib.parse.quote(lg), "Official trade site"),
        ("poe.ninja", lambda lg: "https://poe.ninja/poe1/economy", "Prices, builds, characters"),
        ("poedb", "https://poedb.tw/us/", "Database: items, mods, skills"),
        ("pob.cool", "https://pob.cool/poe1", "Path of Building in the browser (pob.cool)"),
        ("poe.re", "https://poe.re/", "Regex generator (maps, vendors, stash)"),
        ("FilterBlade", "https://www.filterblade.xyz/?game=Poe1", "Loot filter editor"),
        ("Craft of Exile", "https://www.craftofexile.com/?game=poe1", "Crafting simulator"),
        ("Wealthy Exile", "https://wealthyexile.com/stash",
         "Wealth tracker: your stash's worth over time (log in with your PoE account)"),
        ("Bug Forum", "https://www.pathofexile.com/forum/view-forum/bug-reports", "Bug Reports (PoE 1)"),
        ("Cluster-Calc", "https://theodorejbieber.github.io/PoEClusterJewelCalculator/", "Cluster jewel notable calculator"),
        ("Timeless-Calc", "https://vilsol.github.io/timeless-jewels/tree", "Timeless jewel calculator (Vilsol)"),
    ],
    "poe2": [
        ("Trade", lambda lg: "https://www.pathofexile.com/trade2/search/poe2/" + urllib.parse.quote(lg), "Official trade site (PoE 2)"),
        ("poe.ninja", lambda lg: "https://poe.ninja/poe2/economy", "Prices, builds, characters"),
        ("poe2db", "https://poe2db.tw/us/", "Database: items, mods, skills"),
        ("pob.cool", "https://pob.cool/poe2", "Path of Building 2 in the browser (pob.cool)"),
        ("Renly's Tools", "https://renlys.tools/", "Regex workbench: short, in-game-safe search strings (Renly's Tools)"),
        ("FilterBlade", "https://www.filterblade.xyz/?game=Poe2", "Loot filter editor"),
        ("Craft of Exile", "https://www.craftofexile.com/?game=poe2", "Crafting simulator"),
        ("Exiled Wealth", "https://exiledwealth.com/",
         "Wealth tracker for PoE 2: your stash's worth (PoE login and a small Windows scanner;\n"
         "PoE 2 has no stash API yet)"),
        ("Bug Forum", "https://www.pathofexile.com/forum/view-forum/2214", "Bug Reports (PoE 2)"),
    ],
}


# The bar adapts to the width of the main display (logical pixels, so 4K at 200 %
# counts as 1920). Wider screens get more price cards, narrower ones a compact
# layout; the smaller ones drop the statues, the smallest also the regex panel.
# Each tier starts where its minimum width fits (statues 2 x 130, chart 224,
# pilasters 12, spacing 7 px; see the comment at the end of each line).
TIERS = (
    # min width, name, sizes in px. Market layer: "rates" holds rate_cols price cards
    # side by side, "ctl" the column with the chart button, status and refresh; the
    # links take what is left. Chart layer: "c_info" (the currency's card), "c_chart" and
    # "g_now" the least the flexible chart and guide column get. "market" the least the market's
    # tiles get (with "finder", its search), "m_chart" the chart beside them, "icon_unit" a link
    # shown as an icon tile. Every module is described
    # in MODULES; the user may move them to other layers, hide them and resize them.
    (3200, "wide", {"hold": 480, "btn_unit": 225, "small_unit": 38, "twitch": 420, "toggle": 90, "links": 900, "run": 320, "regex": 280, "rates": 920, "rate_cols": 5,
                    "ctl": 96, "regex_on": True, "niches": True, "compact": False,
                    "g_zone": 300, "g_next": 560, "g_info": 480, "g_speed": 300,
                    "c_chart": 220, "g_now": 220, "market": 560, "finder": 280, "m_chart": 440, "icon_unit": 52,
                    "c_info": 320, "c_list": 380}),                                        # needs ~3050
    (2480, "full", {"hold": 420, "btn_unit": 172, "small_unit": 34, "twitch": 380, "toggle": 90, "links": 690, "run": 250, "regex": 190, "rates": 740, "rate_cols": 4,
                    "ctl": 90, "regex_on": True, "niches": True, "compact": False,
                    "g_zone": 250, "g_next": 400, "g_info": 370, "g_speed": 240,
                    "c_chart": 180, "g_now": 200, "market": 500, "finder": 250, "m_chart": 300, "icon_unit": 46,
                    "c_info": 260, "c_list": 300}),                                        # needs ~2480
    (1880, "compact", {"hold": 380, "btn_unit": 146, "small_unit": 32, "twitch": 320, "toggle": 70, "links": 440, "run": 190, "regex": 120, "rates": 530, "rate_cols": 3,
                       "ctl": 84, "regex_on": True, "niches": True, "compact": True,
                       "g_zone": 200, "g_next": 0, "g_info": 330, "g_speed": 210,
                       "c_chart": 140, "g_now": 160, "market": 440, "finder": 220, "m_chart": 240, "icon_unit": 42,
                    "c_info": 220, "c_list": 250}),                                     # needs ~1850
    (1600, "mini", {"hold": 360, "btn_unit": 146, "small_unit": 32, "twitch": 280, "toggle": 70, "links": 440, "run": 190, "regex": 120, "rates": 530, "rate_cols": 3,
                    "ctl": 84, "regex_on": True, "niches": False, "compact": True,
                    "g_zone": 200, "g_next": 0, "g_info": 300, "g_speed": 200,
                    "c_chart": 140, "g_now": 150, "market": 420, "finder": 210, "m_chart": 220, "icon_unit": 40,
                    "c_info": 210, "c_list": 230}),                                        # needs ~1590
    (0, "tiny", {"hold": 320, "btn_unit": 127, "small_unit": 30, "twitch": 240, "toggle": 70, "links": 380, "run": 170, "regex": 0, "rates": 340, "rate_cols": 2,
                 "ctl": 84, "regex_on": False, "niches": False, "compact": True,
                 "g_zone": 180, "g_next": 0, "g_info": 0, "g_speed": 180,
                 "c_chart": 120, "g_now": 130, "market": 400, "finder": 200, "m_chart": 190, "icon_unit": 38,
                    "c_info": 190, "c_list": 0}),                                             # needs ~1170
)
# The bar's modules: every section of every layer. The user arranges them (Customize window):
# order, layer, hidden or shown, size. "width" is the tier key of the module's width; "flex"
# modules also take the room left over; a "locked" module stays in its layer and cannot be
# hidden, so every layer keeps a way to the others and to the settings; "pc" ones only exist
# in the PC edition.
# The bar's elements (cards, links, buttons) and their default arrangement: see elements.py.
# app.MODULES is the catalog for this edition and your own links (refresh_elements).
NO_STRETCH = ("rates",)  # a card that never takes a layer's spare room (see apply_layout)
SIZE_MIN, SIZE_MAX = 0.5, 2.0  # the user's size factor per element
LAYERS = (("market", "Main"), ("chart", "Chart"), ("top", "Top 30"), ("guide", "Guide"))
LAB_LAYOUT = "https://www.poelab.com/"                            # PoE 1 daily Labyrinth layouts
RATE_ROWS = 3
LINK_TILE_ROWS = 3      # links as icon tiles: so many above each other
FULL_TYPE_HEIGHT = 160  # lower bars use the smaller type (class "short"), so three rate rows still fit
# Free placement (Windows: moved and resized by hand; any window that is not docked):
# the layout follows the window instead of the screen. Each tier's widths are scaled
# by width / NEEDED (what the tier needs at scale 1, see the comments in TIERS), and
# the type by height / FULL_TYPE_HEIGHT.
NEEDED = {"wide": 3050, "full": 2480, "compact": 1850, "mini": 1590, "tiny": 1170}
SLACK = 0.92        # requests stay below the window width, so it can always be made narrower
EDGE = 10           # px at the window's edges that resize it
EDGE_CURSORS = {"NORTH_WEST": "nw-resize", "NORTH": "n-resize", "NORTH_EAST": "ne-resize",
                "WEST": "w-resize", "EAST": "e-resize",
                "SOUTH_WEST": "sw-resize", "SOUTH": "s-resize", "SOUTH_EAST": "se-resize"}


SYMBOLS = {"⟳": "refresh", "⚙": "gear", "⏻": "power", "⤓": "hide"}
THEMES = (("salon", "Salon: marble, statues, mouldings"), ("calm", "Calm: less visual clutter"))
QUIT_TIP = "Quit PoE Bar (the game window is maximized again, the overlay browser closes)"
HIDE_TIP = "Hide the bar (the game window keeps its place; the tray icon shows the bar again)"


class SymbolIcon(Gtk.DrawingArea):
    """A small refresh arrow, gear, power sign or hide arrow, drawn in the button's text colour (no font needed)."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.set_content_width(12)
        self.set_content_height(12)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.set_draw_func(self.draw)

    def draw(self, _area, cr, w, h):
        import math
        c = self.get_color() if hasattr(self, "get_color") else None
        cr.set_source_rgba(c.red, c.green, c.blue, c.alpha) if c else cr.set_source_rgb(0.68, 0.70, 0.73)
        s = min(w, h)
        cx, cy, r = w / 2, h / 2, s * 0.36
        cr.set_line_width(max(1.2, s * 0.13))
        if self.kind == "refresh":
            a0, a1 = math.radians(-60), math.radians(250)
            cr.arc(cx, cy, r, a0, a1)
            cr.stroke()
            # arrowhead at the open end, pointing along the arc
            ex, ey = cx + r * math.cos(a1), cy + r * math.sin(a1)
            tx, ty = -math.sin(a1), math.cos(a1)
            k = s * 0.26
            cr.move_to(ex + tx * k, ey + ty * k)
            cr.line_to(ex - ty * k * 0.9, ey + tx * k * 0.9)
            cr.line_to(ex - tx * k * 0.2 + ty * k * 0.9, ey - ty * k * 0.2 - tx * k * 0.9)
            cr.close_path()
            cr.fill()
        elif self.kind == "power":  # ring open at the top, with a bar through the gap
            r = s * 0.40
            cr.arc(cx, cy + s * 0.04, r, math.radians(-55), math.radians(235))
            cr.stroke()
            cr.move_to(cx, cy - s * 0.48)
            cr.line_to(cx, cy + s * 0.02)
            cr.stroke()
        elif self.kind == "hide":  # arrow down onto a line: away to the edge of the screen
            cr.move_to(cx, cy - s * 0.46)
            cr.line_to(cx, cy + s * 0.16)
            cr.move_to(cx - s * 0.26, cy - s * 0.10)
            cr.line_to(cx, cy + s * 0.16)
            cr.line_to(cx + s * 0.26, cy - s * 0.10)
            cr.move_to(cx - s * 0.38, cy + s * 0.42)
            cr.line_to(cx + s * 0.38, cy + s * 0.42)
            cr.stroke()
        else:  # gear: eight teeth around a ring
            teeth, ro, ri = 8, s * 0.48, s * 0.34
            for i in range(teeth * 2):
                a = math.pi * i / teeth
                rr = ro if i % 2 == 0 else ri
                for da in (-0.17, 0.17):
                    x, y = cx + rr * math.cos(a + da), cy + rr * math.sin(a + da)
                    cr.line_to(x, y)
            cr.close_path()
            cr.new_sub_path()
            cr.arc_negative(cx, cy, s * 0.15, 2 * math.pi, 0)
            cr.set_fill_rule(1)  # cairo.FILL_RULE_EVEN_ODD: the hole stays open
            cr.fill()


def json_dumps(obj):
    import json
    return json.dumps(obj, default=list)


def font_rules(css, scale):
    """Only the font sizes of the bar's CSS, multiplied by scale (the settings window keeps its own)."""
    bar = re.sub(r"/\*.*?\*/", "", css.split("/* settings window */")[0], flags=re.S)
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", bar):
        sizes = re.findall(r"font-size:\s*([\d.]+)px", body)
        if sizes:
            px = max(8, round(float(sizes[-1]) * scale))
            out.append(f"{sel.strip()} {{ font-size: {px}px; }}")
    return "\n".join(out)


def change7(s):
    """Change in 7 days in %, from poe.ninja or the history; None if unknown."""
    ch = s.get("change7")
    hist = s.get("history") or []
    if ch is None and len(hist) >= 2:
        ref = hist[-8][1] if len(hist) >= 8 else hist[0][1]
        ch = (s["current"] / ref - 1) * 100 if ref else None
    return ch


def flip_rating(vol, trend):
    """How good a currency is for flipping on the exchange: lots of trade fills orders
    fast, strong movement opens spreads. Returns (rating text, hint) or None."""
    if vol is None:
        return None
    move = abs(trend or 0)
    if vol >= 1000 and move >= 30:
        rating = T("good to flip")
    elif vol >= 200:
        rating = T("flippable")
    else:
        rating = T("little trade, orders fill slowly")
    if trend is not None and trend <= -30:
        hint = T("falling: sell soon, don't hold")
    elif trend is not None and trend >= 30:
        hint = T("rising: buy early, sell into the rise")
    else:
        hint = T("stable: earn the spread between buy and sell orders")
    return rating, hint


def flip_text(s):
    """Flip block of the hover text, from the data poe.ninja already sends."""
    f = s.get("flip")
    if not f or s.get("id") == "divine-orb":
        return None
    esc = GLib.markup_escape_text
    r = flip_rating(f.get("vol"), f.get("trend"))
    if not r:
        return None
    prices = []
    if f.get("in_small") is not None:
        prices.append(f"{fmt(f['in_small'])} {f.get('small_unit', 'Ex')}")
    if f.get("in_chaos") is not None:
        prices.append(f"{fmt(f['in_chaos'])} C")
    head = f"<b>{esc(T('Flip'))}:</b> {esc(r[0])}"
    body = [esc(" = ".join(prices))] if prices else []
    body.append(esc(T("Volume {vol} Div · 7 days {trend}", vol=fmt(f["vol"]),
                      trend="–" if f.get("trend") is None else f"{f['trend']:+.0f} %")))
    body.append(esc(r[1]))
    return head + "\n<small>" + "\n".join(body) + "</small>"


def rate_tooltip(s):
    """Hover text of a price card: what the currency does, then price and usage."""
    esc = GLib.markup_escape_text
    unit = s.get("unit", "")
    lines = [f"<b>{esc(s['label'])}</b>  ·  {esc(fmt(s['current']))} {esc(unit)}"]
    if s.get("category") and s["category"] != "Currency":
        lines[0] += f"  <small>({esc(s['category'])})</small>"
    if s.get("desc"):
        lines.append(esc(s["desc"]))
    if s.get("help"):
        lines.append(f"<small>{esc(s['help'])}</small>")
    flip = flip_text(s)
    if flip:
        lines.append(flip)
    lines.append("<small>Click: chart · Right-click: wiki</small>")
    return "\n".join(lines)


def tier_for(width):
    for min_w, name, t in TIERS:
        if width >= min_w:
            return name, t
    return TIERS[-1][1], TIERS[-1][2]


class SlackLabel(Gtk.Label):
    """A label that asks for a few pixels more than its text.

    GTK measures the engraved small caps of the link buttons a little too narrow; centred
    next to an icon (instead of filling the button) such a label cut off "poe.re" to "poe…".
    """

    def do_measure(self, orientation, for_size):
        mn, nat, mb, nb = Gtk.Label.do_measure(self, orientation, for_size)
        if orientation == Gtk.Orientation.HORIZONTAL:
            return mn, nat + 6, -1, -1  # baselines exist only vertically
        return mn, nat, mb, nb


class ColumnFlow(Gtk.Widget):
    """The rows of a guide column, laid out to fill its space instead of scrolling.

    The bar is wide and low, so a long page is set like a newspaper: the rows run top
    to bottom and on into the next column. It takes the fewest columns (each at least
    MIN_COL wide) in which everything fits; if even the most columns are too few, the
    type gets a step smaller (Pango scale on every row) until it fits or reaches the
    smallest step, where the rest is cut off at the bottom. New content starts again at
    full size (reset_fit). A page too long even then (a long checklist block)
    shows what fits; "▼ +N" says how many rows follow, and the mouse wheel turns on by a
    column's worth of rows (and back) instead of scrolling."""

    MIN_COL = 260
    GAP = 16      # between columns
    SPACING = 1   # between rows
    SCALES = (1.0, 0.92, 0.85, 0.78, 0.72)

    def __init__(self):
        super().__init__()
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.set_vexpand(True)
        self.scale_i = 0
        self.shrinking = False
        self.offset = 0       # first row shown (pages too long for the space)
        self.first_col = 1    # rows in the first column shown: one turn of the wheel
        self.more = Gtk.Label(xalign=1)  # "▼ +N" / "▲" marker, not a row
        self.more.add_css_class("g-hint")
        self.more.set_parent(self)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        wheel.connect("scroll", self.on_wheel)
        self.add_controller(wheel)

    def append(self, child):
        child.insert_before(self, self.more)

    def remove(self, child):
        child.unparent()

    def rows(self):
        out, c = [], self.get_first_child()
        while c:
            if c is not self.more:
                out.append(c)
            c = c.get_next_sibling()
        return out

    def reset_fit(self):
        if self.scale_i:
            self.remove_css_class(f"fit{self.scale_i}")
        self.scale_i = 0
        self.offset = 0

    def on_wheel(self, _ctl, _dx, dy):
        n = len(self.rows())
        if dy > 0 and self.more.get_label().startswith("▼"):
            self.offset = min(n - 1, self.offset + max(1, self.first_col))
        elif dy < 0 and self.offset > 0:
            self.offset = max(0, self.offset - max(1, self.first_col))
        else:
            return False
        self.queue_resize()
        return True

    def do_measure(self, orientation, for_size):
        # never asks for room of its own: the column's width and the bar's height decide
        return (0, self.MIN_COL if orientation == Gtk.Orientation.HORIZONTAL else 0, -1, -1)

    def pack(self, heights, height, k):
        """Row indices per column, in order, or None if they need more than k columns."""
        cols, used = [[]], 0
        for i, h in enumerate(heights):
            need = h if not cols[-1] else used + self.SPACING + h
            if need > height and cols[-1]:
                if len(cols) == k:
                    return None
                cols.append([])
                need = h
            cols[-1].append(i)
            used = need
        return cols

    def fill_columns(self, heights, height, k):
        """Greedy: as many rows as fit into k columns; returns the columns (row indices)."""
        cols, used = [[]], 0
        for i, h in enumerate(heights):
            need = h if not cols[-1] else used + self.SPACING + h
            if need > height and cols[-1]:
                if len(cols) == k:
                    break
                cols.append([])
                need = h
            cols[-1].append(i)
            used = need if need <= height else height  # a row taller than the column fills it (cut off)
        return cols

    def do_size_allocate(self, width, height, baseline):
        allrows = self.rows()
        if not allrows or width <= 0 or height <= 0:
            for r in allrows:
                r.set_child_visible(False)
            self.more.set_child_visible(False)
            return
        self.offset = min(self.offset, len(allrows) - 1)
        rows = allrows[self.offset:]
        kmax = max(1, (width + self.GAP) // (self.MIN_COL + self.GAP))
        plan = None
        if self.offset == 0:
            for k in range(1, kmax + 1):
                cw = max(1, (width - self.GAP * (k - 1)) // k)
                hs = [r.measure(Gtk.Orientation.VERTICAL, cw)[1] for r in rows]
                cols = self.pack(hs, height, k)
                if cols is not None:
                    plan = (cw, hs, cols)
                    break
        if plan is None:  # too long: the most columns, smaller type first, then turn pages
            if self.offset == 0 and self.scale_i < len(self.SCALES) - 1 and not self.shrinking:
                self.shrinking = True
                GLib.idle_add(self.shrink)
            cw = max(1, (width - self.GAP * (kmax - 1)) // kmax)
            hs = [r.measure(Gtk.Orientation.VERTICAL, cw)[1] for r in rows]
            line = self.more.measure(Gtk.Orientation.VERTICAL, cw)[1]
            plan = (cw, hs, self.fill_columns(hs, height - line, kmax))
        cw, hs, cols = plan
        shown = {i for c in cols for i in c}
        for r in allrows[:self.offset]:
            r.set_child_visible(False)
        for i, r in enumerate(rows):
            r.set_child_visible(i in shown)
        for j, idx in enumerate(cols):
            y = 0
            for i in idx:
                a = Gdk.Rectangle()
                a.x, a.y, a.width, a.height = j * (cw + self.GAP), y, cw, min(hs[i], height - y)
                rows[i].size_allocate(a, -1)
                y += hs[i] + self.SPACING
        self.first_col = len(cols[0]) if cols and cols[0] else 1
        rest = len(rows) - len(shown)
        mark = ("▲ " if self.offset else "") + (f"▼ +{rest}" if rest else "")
        self.more.set_label(mark.strip())
        self.more.set_child_visible(bool(mark.strip()))
        if mark.strip():
            mh = self.more.measure(Gtk.Orientation.VERTICAL, cw)[1]
            a = Gdk.Rectangle()
            a.x, a.y, a.width, a.height = width - cw, height - mh, cw, mh
            self.more.size_allocate(a, -1)

    def shrink(self):
        """One step smaller: CSS class fit1 … fit4 (style.FIT_CSS sets the guide's type sizes
        for each step; Pango size attributes and markup do not win over GTK's CSS font)."""
        self.shrinking = False
        if self.scale_i:
            self.remove_css_class(f"fit{self.scale_i}")
        self.scale_i += 1
        self.add_css_class(f"fit{self.scale_i}")
        self.queue_resize()
        return False

    def do_snapshot(self, snapshot):
        for r in self.rows() + [self.more]:
            self.snapshot_child(r, snapshot)

    def do_dispose(self):
        for r in self.rows() + [self.more]:
            r.unparent()
        super().do_dispose()


class PoeBar(Gtk.Application):
    def __init__(self, config_path=CONFIG_PATH, demo=None, quit_after=0, layout=None, size=None):
        self.standalone = edition.is_standalone()
        # own id per edition: the AppImage and a source checkout can run side by side
        super().__init__(application_id=APP_ID + ("" if edition.EDITION == "pc" else "." + edition.EDITION),
                         flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.config_path = config_path
        self.config = load_json(config_path, {})
        if isinstance(self.config.get("layout"), dict):
            # 0.2.0-dev.6 to .8 kept the parts' arrangement under "layout", the key of the window
            # layout backend: the KDE edition then placed nothing. Moved to its own key.
            self.config.setdefault("bar_parts", self.config.pop("layout"))
            save_json(config_path, self.config)
        if self.config.get("bar_parts") and self.config.get("bar_parts_v", 1) < elements.VERSION:
            # saved before the market came to the main layer: bring it there once
            self.config["bar_parts"] = elements.upgrade(self.config["bar_parts"])
            self.config["bar_parts_v"] = elements.VERSION
            save_json(config_path, self.config)
        i18n.setup(self.config.get("language", "auto"))  # before any window is built
        # site icons of the link buttons (favicons.py): shown boxes, fetch queue, worker
        self.site_boxes, self.site_queue, self.site_done = [], [], set()
        self.site_lock, self.site_worker = threading.Lock(), None
        self.demo = demo              # "poe1" / "poe2": pretend that game runs (for testing and screenshots)
        self.quit_after = quit_after  # seconds, 0 = run until closed
        self.size_override = size     # (width, height) to simulate another monitor (tests, screenshots)
        self.tier, self.rate_cols = None, 3
        self.rate_card_w = 190
        if self.standalone:  # docks itself on the game's screen; "monitor" belongs to the PC edition
            self.layout = make_layout({"monitor": self.config.get("dock_monitor", "game"), "bar_height": 160,
                                       "free": edition.WINDOWS and self.placement() == "free",
                                       "free_rect": self.config.get("free_rect"),
                                       "over_taskbar": self.placement() != "appbar",
                                       "width_pct": int(self.config.get("bar_width", 100)),
                                       "align": self.config.get("bar_align", "center"),
                                       "fit_game": bool(self.config.get("fit_game", True))},
                                      layout or "dock")
        else:
            self.layout = make_layout({"monitor": self.config.get("monitor", "primary"), "bar_height": 160},
                                      layout or self.layout_backend_choice())
        self.connect("shutdown", lambda *_: (self.expedition.stop(), self.itemprices.stop(), self.stop_gamelog(),
                                             self.layout.stop(),
                                             self.tray and hasattr(self.tray, "close") and self.tray.close()))
        act = Gio.SimpleAction.new("settings", None)
        act.connect("activate", lambda *_: self.open_settings() if self.win else setattr(self, "settings_at_start", True))
        self.add_action(act)
        # the bar's right-click menu (bar_menu): edit, hide a part, theme, quit
        for name, fn in (("edit", lambda *_: self.start_edit()), ("quit-bar", lambda *_: self.quit())):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", fn)
            self.add_action(act)
        act = Gio.SimpleAction.new("show-layer", GLib.VariantType.new("s"))
        act.connect("activate", lambda _a, v: self.show_layer(v.get_string()))
        self.add_action(act)
        act = Gio.SimpleAction.new("expedition", None)  # hotkey: poe-bar --expedition
        act.connect("activate", lambda *_: self.expedition.toggle())
        self.add_action(act)
        act = Gio.SimpleAction.new("item-prices", None)  # hotkey: poe-bar --prices
        act.connect("activate", lambda *_: self.toggle_item_prices())
        self.add_action(act)
        act = Gio.SimpleAction.new("reset-speedrun", None)
        act.connect("activate", lambda *_: self.reset_speedrun())
        self.add_action(act)
        act = Gio.SimpleAction.new("hide-part", GLib.VariantType.new("s"))
        act.connect("activate", lambda _a, v: self.hide_part(v.get_string()))
        self.add_action(act)
        self.theme_action = Gio.SimpleAction.new_stateful(
            "theme", GLib.VariantType.new("s"), GLib.Variant("s", self.config.get("theme", "salon")))
        self.theme_action.connect("activate", lambda a, v: self.set_theme(v.get_string()))
        self.add_action(self.theme_action)
        # web links from the trade tools (shims/xdg-open): opened like the bar's own link buttons
        act = Gio.SimpleAction.new("open-url", GLib.VariantType.new("s"))
        act.connect("activate", lambda _a, v: self.open_external(v.get_string()))
        self.add_action(act)
        self.settings_at_start = False
        self.detected = None
        self.exe_seen = False
        self.watch_pids = []
        self.game = self.config.get("last_game", "poe2")
        self.economy = Economy(self.config)
        self.selected_id = None
        self.picked = None     # a tile of the Top 30 in the chart instead of a currency
        self.loading = set()
        self.win = None
        self.anim_src = None
        self.runlog = None     # gamelog.LogState of the running game (None: no log found / switched off)
        self.follower = None   # gamelog.Follower reading its Client.txt
        self.run_src = None    # 1 s clock of the run timer, only while a game runs
        self.run_game = None   # game whose log is followed
        self.gsession = None   # guide.GuideSession: zone guide + speedrun of the running game
        self.force_show = False  # AppImage: bar shown from the tray although no game runs
        self.bar_hidden = False  # hidden with its button until the tray shows it again (not in the AppImage)
        self.over = None         # Windows: keeps the windows over the game in their place (winover.Over)
        self.browser_win = None  # Windows: the browser over the game (winbrowser.Browser)
        if edition.WINDOWS:
            try:
                from .winbrowser import Browser
                from .winover import Over
                self.over = Over(self)
                self.browser_win = self.over.browser = Browser(self.over, BROWSER_PROFILE)
            except (OSError, AttributeError, ImportError) as e:
                print(f"poe-bar: no windows over the game: {e!r}", flush=True)
        self.mini = MiniTimer(self)  # the map timer while the bar is hidden
        self.expedition = ExpeditionView(self)  # PoE 2: reward prices, and the hint beside a remnant
        self.itemprices = PanelView(self)  # PoE 2: prices on the items of the game's open windows
        self.tray = None         # AppImage: tray icon (tray.Tray)
        self.update_found = None  # Windows build / AppImage: a newer build on GitHub (selfupdate.py)
        self.update_win = None
        self.screen_src = None   # AppImage: 3 s check of the game's screen while it runs
        self.font_scale = None   # free placement: type scaled to the bar's height (None: CSS as written)
        self.font_prov = None
        self.resize_src = None
        self.rect_src = None     # Windows, free placement: remembers where the user put the bar
        self.cursor_name = None
        self.LAYERS = LAYERS
        self.refresh_elements()  # self.MODULES: the elements of this edition (elements.py)
        self.blocks = []         # [(layer, kind, widget, members)] as apply_layout built them
        self._layout_model = None  # the arrangement while an editor is open (layoutmodel.py)
        self.editing = False       # edit mode on the bar (editmode.py)
        self.edit_forced = False   # the bar was shown only for editing
        self.edit_overlay = self.edit_toolbar = None
        self.game_src = None     # Windows: fits the game window above the bar while it runs
        self.game_hwnd = None    # Windows: the game window PoE Bar made borderless
        self.game_fixes = 0
        self.mode_cfg = None     # the running game's settings file (display mode check)
        self.mode_seen = None    # (mtime, mode) last read from it
        self.mode_warning = None

    # --- lifecycle
    def do_activate(self):
        if self.win:
            if self.bar_hidden:
                self.set_bar_hidden(False)  # started again while hidden: show the bar
            elif self.standalone:
                self.open_settings()  # AppImage opened again: show the settings
            else:
                self.win.present()
            return
        self.hold()
        fonts.register()  # the AppImage brings Noto Serif along; a checkout uses the system's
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
        self.css = css
        prov = Gtk.CssProvider()
        prov.load_from_string(css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.layout.resolve()  # the display is open now: screens are known
        mw, mh = self.monitor_size()
        self.layout.settings["bar_height"] = self.bar_height(mh)
        self.layout.start()
        self.win = Gtk.ApplicationWindow(application=self, title="PoE Bar")
        self.win.add_css_class("poebar")
        self.win.set_decorated(False)
        self.win.set_default_size(mw, self.layout.settings["bar_height"])
        if hasattr(self.layout, "attach"):
            self.layout.attach(self.win)  # dock backend: layer-shell / X11 dock, before the window shows
        self.fit_type()
        # Resizable wherever the bar docks itself: a window GTK may not resize gets its content's
        # natural size, whatever size Windows or the compositor gives it (layer-shell: the whole
        # screen width; not resizable, the bar ended at its content, e.g. 1359 of 1920 px).
        # It has no frame either way
        self.win.set_resizable(self.is_free() or edition.WINDOWS or self.docked_itself())
        self.build()
        self.install_free_handles()
        self.apply_tier(force=True)
        self.fit_type()  # now that the content exists: fit the type to the bar's height
        self.apply_theme()
        self.apply_tier()
        if self.standalone:
            autostart.refresh()
        if not self.demo:  # every edition has a tray icon (tests with --demo leave the tray alone)
            self.start_tray()
            self.start_updates()
        if self.is_free() and hasattr(self.layout, "set_free"):
            self.rect_src = GLib.timeout_add_seconds(1, self.remember_rect)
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
        if hasattr(GLib, "unix_signal_add") and not edition.WINDOWS:
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, lambda: (self.quit(), False)[1])  # SIGTERM: unload cleanly
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 2, lambda: (self.quit(), False)[1])   # Ctrl+C
        if self.quit_after:
            GLib.timeout_add_seconds(self.quit_after, lambda: (self.quit(), False)[1])
        self.step_log = []
        if os.environ.get("POEBAR_SELFTEST_STEPS"):  # tests: change things while the bar runs
            GLib.timeout_add(3000, self.selftest_step, os.environ["POEBAR_SELFTEST_STEPS"].split(","))
        if os.environ.get("POEBAR_SELFTEST"):
            GLib.timeout_add(int(float(os.environ["POEBAR_SELFTEST"]) * 1000), self.selftest)

    def selftest(self):
        """POEBAR_SELFTEST=SECONDS: print the state as one JSON line and quit (tests)."""
        import json
        mon = self.layout.monitor() if hasattr(self.layout, "monitor") else None
        g = mon.get_geometry() if mon else None
        rep = {"edition": edition.EDITION, "layout": self.layout.name,
               "dock_mode": getattr(self.layout, "mode", ""), "output": self.layout.output,
               "game_output": getattr(self.layout, "game_output", ""),
               "monitor_geometry": (g.x, g.y, g.width, g.height) if g else None,
               "detected": self.detected, "bar_visible": self.win.get_visible(),
               "bar_size": (self.win.get_width(), self.win.get_height()),
               "bar_height": self.layout.settings.get("bar_height"), "tier": self.tier,
               "type": [c for c in ("short", "large", "compact") if self.win.has_css_class(c)],
               "trade_column": self.tog.get_parent() is not None,
               "layers": {k: [m for m in v if self.modules[m].get_parent() is not None]
                          for k, v in self.bar_layout().items()},
               "tray": bool(self.tray and self.tray.registered),
               "fonts_bundled": os.path.isdir(fonts.FONT_DIR), "fonts_registered": fonts.REGISTERED,
               "webp": reads_webp(), "log": getattr(self.follower, "path", None),
               "prices": self.itemprices.supported() or "ok", "remnants": self.expedition.supported() or "ok"}
        if os.environ.get("POEBAR_SELFTEST_AUTOSTART"):  # turn autostart on and off again
            on = autostart.enable()
            was = autostart.enabled()
            off = autostart.disable()
            rep["autostart"] = {"enable_error": on, "enabled": was, "disable_error": off,
                                "after_disable": autostart.enabled()}
        dock = getattr(self.layout, "dock", None)
        if dock is not None and getattr(dock, "placed", None):
            rep["appbar"] = dock.placed
        if self.step_log:
            rep["steps"] = self.step_log
        line = "SELFTEST " + json.dumps(rep, ensure_ascii=False)
        if os.environ.get("POEBAR_SELFTEST_OUT"):  # the Windows build has no console
            with open(os.environ["POEBAR_SELFTEST_OUT"], "w", encoding="utf-8") as f:
                f.write(line + "\n")
        if sys.stdout:
            print(line, flush=True)
        self.quit()
        return False

    def selftest_step(self, steps):
        """POEBAR_SELFTEST_STEPS, e.g. "height=220,height=136,free,drag=WEST:100:0": one step
        every 2.5 s; after each, the bar's window and its content go to the report (Windows)."""
        if not steps:
            return False
        step, rest = steps[0], steps[1:]
        name, _, arg = step.partition("=")
        info = {"step": step}
        if name == "height":
            self.set_bar_height(int(arg))
        elif name in ("free", "bottom", "appbar"):
            self.set_placement(name)
        elif name == "width":
            self.set_bar_width(int(arg))
        elif name == "edit":
            self.start_edit()
        elif name == "editdone":
            self.end_edit()
        elif name == "editundo":
            info["undone"] = self.layout_model().undo()
        elif name == "edithide":
            info["ok"] = self.layout_model().hide(arg)
        elif name == "twitchadd":
            self.add_twitch_to_bar()
        elif name == "twitchfake":  # messages into the chat, no network (Twitch emote 25 at 0-4)
            for i in range(3):
                self.chatview.on_event({"kind": "message", "id": f"t{i}", "user": f"Tester{i}", "login": f"tester{i}",
                                        "user_id": str(i), "color": "#1e90ff", "roles": ["mod"] if i == 0 else [],
                                        "text": f"Kappa message {i}", "emotes": [], "action": False,
                                        "ts": time.time()})
            self.chatview.on_event({"kind": "delete", "msg_id": "t1"})
            info["chat_messages"] = len(self.chatview.messages)
        elif name == "editmove":  # mid:layer:index
            mid, layer, index = arg.split(":")
            info["ok"] = self.layout_model().move(mid, layer, int(index))
        elif name == "drag":  # EDGE:dx:dy (EDGE "MOVE" moves); the mouse travels there in 0.6 s
            edge, dx, dy = arg.split(":")
            dock = getattr(self.layout, "dock", None)
            info["before"] = dock.current_rect() if dock else None
            pos, held, n = [0, 0], [True], [0]

            def cursor():
                return pos[0], pos[1]

            self.start_drag(None, 0, 0, None if edge == "MOVE" else edge, cursor, lambda: held[0])

            def move():
                n[0] += 1
                pos[0], pos[1] = int(dx) * n[0] // 40, int(dy) * n[0] // 40
                if n[0] >= 40:
                    GLib.timeout_add(300, lambda: held.__setitem__(0, False))  # let go
                    return False
                return True

            GLib.timeout_add(15, move)

        elif name == "open":            # a page in the browser over the game
            self.on_link(None, arg)
        elif name == "browser":
            self.on_browser_toggle(None)
        elif name == "expedition":
            self.expedition.toggle()
        elif name in ("hide", "show"):
            self.set_bar_hidden(name == "hide")
        elif name == "rising":
            self.toggle_rising()
        elif name == "top":             # what rose most, for so many days, wherever the market is
            self.show_layer(self.layer_of("tops") or "top")
            for b in self.topview.spans:
                if arg and b.days == int(arg):
                    b.set_active(True)
        elif name == "find":            # the search of the layer Top 30: words, or "#tag"
            self.show_layer(self.layer_of("tops") or "top")
            if arg.startswith("#"):
                self.topview.set_tag(arg[1:])
            else:
                self.topview.entry.set_text(arg)
        elif name == "market":          # the market window, and a picture of it
            self.open_market(toggle=False)
            if arg:
                GLib.timeout_add(1500, lambda: (self.picture(arg, self.market_win), False)[1])
        elif name == "widths":          # what each element asks for (finding what widens the bar)
            info["widths"] = {k: w.measure(Gtk.Orientation.HORIZONTAL, -1)[0] for k, w in self.modules.items()
                              if w.get_parent() is not None}
            tv = self.topview
            info["top_parts"] = {"finder": tv.finder.measure(Gtk.Orientation.HORIZONTAL, -1)[0],
                                 "scroll": tv.scroll.measure(Gtk.Orientation.HORIZONTAL, -1)[0],
                                 "grid": tv.grid.measure(Gtk.Orientation.HORIZONTAL, -1)[0]}
        elif name == "mtile":           # the market window's n-th tile clicked
            v = self.market_win.view
            n = int(arg) - 1
            v.grid.get_child_at(n % v.cols, n // v.cols).emit("clicked")
        elif name == "mfind":           # the market window's search
            self.market_win.view.entry.set_text(arg)
        elif name == "tile":            # its n-th tile clicked
            n, cols = int(arg) - 1, self.topview.cols
            self.topview.grid.get_child_at(n % cols, n // cols).emit("clicked")
        elif name == "currency":        # its price card clicked
            self.on_select_series(None, arg)
        elif name == "picture":         # the bar as a PNG
            self.picture(arg)
        elif name == "layer":           # one of the bar's layers (pictures for the README)
            self.show_layer(arg)
        elif name == "theme":
            self.set_theme(arg)
        elif name == "settings":
            self.open_settings(page=arg or None)
        elif name == "winpic":          # which:path, a picture of another window: expedition, settings, market
            which, _, path = arg.partition(":")
            w = {"expedition": getattr(self.expedition, "win", None), "market": getattr(self, "market_win", None),
                 "settings": getattr(self, "settings_win", None)}.get(which)
            if w is not None:
                self.picture(path, w)

        def record():
            dock = getattr(self.layout, "dock", None)
            c = self.win.get_child()
            if self.over is not None:
                info["over"] = self.over.report()
                info["prices_on"] = self.itemprices.on()
                info["panels"] = [{"kind": p["kind"], "sum": p["sum"], "items": [[i["names"][0], i["n"]] for i in p["items"]]}
                                  for p in self.itemprices.panels]
                info["remnant"] = [r["id"] for r in (self.expedition.now or {}).get("rows", [])]
            info.update({"editing": self.editing,
                         "layers": {k: [m for m in v if self.modules[m].get_parent() is not None]
                                    for k, v in self.bar_layout().items()},
                         "rect": dock.current_rect() if dock else None,
                         "screen": dock.screen if dock else None,
                         "bar_height_px": dock.phys_height if dock else None,
                         "bar_size": list(self.bar_size()),
                         "content_min": [c.measure(Gtk.Orientation.HORIZONTAL, -1)[0],
                                         c.measure(Gtk.Orientation.VERTICAL, -1)[0]]})
            self.step_log.append(info)
            print(f"poe-bar: step {json_dumps(info)}", flush=True)
            if rest:
                self.selftest_step(rest)
            return False

        GLib.timeout_add(2500, record)
        return False

    def picture(self, path, win=None):
        """The bar's content (or another window's) as a PNG file (self test)."""
        win = win or self.win
        w, h = win.get_width(), win.get_height()
        snap = Gtk.Snapshot()
        Gtk.WidgetPaintable(widget=win).snapshot(snap, w, h)
        win.get_renderer().render_texture(snap.to_node(), None).save_to_png(path)

    def monitor_size(self):
        """Logical size of the main display."""
        if self.size_override:
            return self.size_override
        want = self.layout.output
        first = None
        for name, m in named_monitors():
            g = m.get_geometry()
            first = first or (g.width, g.height)
            if want and name == want:
                return g.width, g.height
        return first or (2560, 1440)

    def bar_height(self, monitor_height):
        """Configured height, or "auto": about a ninth of the screen (160 px at 1440p)."""
        h = self.config.get("bar_height", "auto")
        if h == "auto":
            return max(136, min(220, round(monitor_height * 0.111)))
        return max(HEIGHT_MIN, min(HEIGHT_MAX, int(h)))

    def is_free(self):
        """The bar is a window the user moves and resizes (Windows free placement, or no layout backend)."""
        return bool(getattr(self.layout, "free", False)) or self.layout.name == "none"

    def bar_size(self):
        """Logical size the layout fits to: the window itself when free, else the screen width × bar height."""
        if self.is_free() and self.win is not None and self.win.get_width() > 1:
            return self.win.get_width(), self.win.get_height()
        width = self.monitor_size()[0]
        dock = getattr(self.layout, "dock", None)
        if dock is not None and dock.mode == "appbar" and not self.size_override:
            width = dock.logical_width()  # Windows: the bar may be narrower than the screen
        return width, self.layout.settings.get("bar_height") or 160

    def docked_itself(self):
        """The bar is a layer-shell surface or an X11 dock window (AppImage edition)."""
        return self.layout.name == "dock" and getattr(self.layout, "mode", "") in ("layer-shell", "x11")

    def layout_backend_choice(self):
        """Config "layout": the window layout backend ("auto", "kwin", "dock", "none")."""
        v = self.config.get("layout", "auto")
        return v if v in ("auto", "kwin", "dock", "none") else "auto"

    def placement(self):
        """Windows: "bottom" (screen's bottom edge, over the taskbar), "appbar" (above the
        taskbar) or "free" (moved and resized by hand)."""
        p = self.config.get("placement", "bottom")
        return p if p in ("bottom", "appbar", "free") else "bottom"

    def save_config(self):
        save_json(self.config_path, self.config)

    def set_language(self, value, settings=False):
        """Menu "Language / Sprache": "auto", "en" or "de". Saved, then the bar starts anew,
        because every window is built with the words of one language (settings=True: with
        the settings window open again)."""
        if value == self.config.get("language", "auto"):
            return
        self.config["language"] = value
        self.save_config()
        GLib.idle_add(self.restart, settings)

    def restart(self, settings=False):
        """Run PoE Bar anew in this process (same pid). The KWin layout script stays loaded
        and is reloaded by the new start, so the game window does not jump; the tray icon,
        the overlay browser and the game are not touched."""
        args = [a for a in sys.argv[1:] if a != "--settings"] + (["--settings"] if settings else [])
        prog = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, sys.argv[0]]
        for view in (self.expedition, self.itemprices):     # else their processes would run on beside the new ones
            view.stop(wait=True)
        sys.stdout and sys.stdout.flush()
        os.execv(prog[0], prog + args)

    def set_animations(self, on):
        self.config["animations"] = bool(on)
        ANIM["on"] = bool(on)
        if on:
            self.kick_anim()
        for wd in self.animated:
            wd.queue_draw()

    def open_settings(self, *_, page=None):
        """The settings window (gear button in the bar, or `poe-bar --settings`); page: one to show."""
        if page:
            self.config["settings_page"] = page
        if getattr(self, "settings_win", None) is not None:
            if page:
                self.settings_win.pages.set_visible_child_name(page)
            self.settings_win.present()
            return
        self.settings_win = SettingsWindow(self)

        def closed(w):
            if getattr(w, "links_editor", None) is not None:
                w.links_editor.flush()
            self.settings_win = None
            return False

        self.settings_win.connect("close-request", closed)
        self.settings_win.present()

    def open_customize(self, *_):
        """The Customize window: arrange, hide and resize the bar's modules."""
        if getattr(self, "customize_win", None) is not None:
            self.customize_win.present()
            return
        from .customize import CustomizeWindow
        self.customize_win = CustomizeWindow(self)

        def closed(*_):
            self.customize_win = None
            self.release_layout_model()
            return False

        self.customize_win.connect("close-request", closed)
        self.customize_win.present()

    # --- editing the arrangement: one LayoutModel for the list window and the edit mode
    def layout_model(self):
        if self._layout_model is None:
            self._layout_model = LayoutModel(
                self.MODULES, LAYERS, elements.DEFAULT, *self.arrangement(),
                {m: self.module_size(m) for m in self.MODULES}, self.config.get("statues", True),
                standalone=not edition.over_game(), size_min=SIZE_MIN, size_max=SIZE_MAX,
                on_apply=self.apply_layout_model)
        return self._layout_model

    def release_layout_model(self):
        """No editor open any more: the next one starts from the saved arrangement."""
        if not self.editing and getattr(self, "customize_win", None) is None:
            self._layout_model = None

    def set_statues(self, on):
        """Settings: statues at both ends (through the model, so an open editor follows)."""
        if self._layout_model is not None:
            self._layout_model.set_statues(on)
        else:
            self.config["statues"] = bool(on)
            self.save_config()
            self.tier_key = None
            self.apply_tier(force=True)

    def reset_all_settings(self):
        """Settings → Advanced: back to the defaults (the old file is kept as config.json.bak),
        then the bar starts anew."""
        try:
            if os.path.isfile(self.config_path):
                os.replace(self.config_path, self.config_path + ".bak")
        except OSError:
            pass
        lang = self.config.get("language")
        self.config.clear()
        if lang:
            self.config["language"] = lang  # the reader keeps their language
        self.save_config()
        GLib.idle_add(self.restart, False)

    def reset_speedrun(self):
        """Right-click on the speedrun card: clear the run; the next starts in the first zone."""
        if self.gsession is not None:
            self.gsession.reset_speedrun()
            self.tick_guide()

    def hide_part(self, mid):
        self.layout_model().hide(mid)
        self.release_layout_model()

    def on_bar_right_click(self, g, _n, x, y):
        """Right-click on a free spot or a part of the bar (not while editing; price cards and
        regex entries keep their own right-click)."""
        if self.editing:
            return
        w = self.layers.pick(x, y, Gtk.PickFlags.DEFAULT)
        mid = None
        parts = {id(v): k for k, v in self.modules.items()}
        while w is not None and w is not self.layers:
            if w.has_css_class("rate") or w.has_css_class("regex"):
                return
            if id(w) in parts:
                mid = parts[id(w)]
                break
            w = w.get_parent()
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        self.bar_menu(self.layers, x, y, mid)

    def bar_menu(self, widget, x, y, mid):
        """Right-click on the bar: edit, hide this part, theme, settings, quit."""
        menu = Gio.Menu()
        top = Gio.Menu()
        top.append(T("Edit the bar…"), "app.edit")
        if mid and self.layout_model().can_move(mid, "hidden"):
            top.append(T("Hide “{part}”", part=T(self.MODULES[mid]["name"])), f"app.hide-part::{mid}")
        if mid == "gspeed" and self.gsession is not None and self.gsession.speedrun.s.get("start"):
            top.append(T("Reset the speedrun"), "app.reset-speedrun")
        menu.append_section(None, top)
        layers = Gio.Menu()  # every layer, also when no button leads to it any more
        for key, label in LAYERS:
            layers.append(T(label), f"app.show-layer::{key}")
        menu.append_submenu(T("Show layer"), layers)
        look = Gio.Menu()
        for key, label in THEMES:
            look.append(T(label), f"app.theme::{key}")
        menu.append_submenu(T("Theme"), look)
        end = Gio.Menu()
        end.append(T("Settings…"), "app.settings")
        end.append(T("Quit"), "app.quit-bar")
        menu.append_section(None, end)
        pop = Gtk.PopoverMenu.new_from_model(menu)
        pop.set_parent(widget)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
        pop.set_pointing_to(rect)
        pop.set_has_arrow(False)

        def closed(p):
            GLib.idle_add(lambda: (p.unparent(), False)[1])
            if not self.editing:
                self.release_layout_model()

        pop.connect("closed", closed)
        pop.popup()

    def apply_layout_model(self, model):
        self.set_bar_layout(model.layers_only(), model.sizes, model.statues, hidden=model.lay.get("hidden", []))
        if self.editing:
            self.edit_toolbar.sync()
            self.edit_overlay.queue_draw()
            for ms in (60, 320):  # the modules move once GTK has laid them out
                GLib.timeout_add(ms, lambda: (self.edit_overlay.queue_draw(), False)[1])

    def module_base_width(self, mid):
        """A module's automatic width now (logical px, at 100 %), for the width handle."""
        t, f = getattr(self, "tier_t", None), getattr(self, "tier_f", 1.0)
        if t is None:
            return self.modules[mid].get_width() or 100
        m = self.MODULES.get(mid, {})
        if m.get("kind") != "card":
            return self.modules[mid].get_width() or 100
        return max(1, round(t.get(m["width"], 0) * f))

    def start_edit(self, *_):
        """Edit mode on the bar. Without a game the bar is shown for it, and hidden again after."""
        if self.editing:
            return
        if self.bar_hidden:  # back with its game; without one it is shown for editing only (below)
            self.bar_hidden = False
            self.update_visible()
        self.editing = True
        if not self.win.get_visible():
            self.edit_forced = True
            self.force_show = True
            self.poll_game()
        model = self.layout_model()
        if self.edit_toolbar.sync not in model.listeners:
            model.listeners.append(self.edit_toolbar.sync)
        self.show_rising(self.rising)       # (the links are seen while they can be moved)
        self.edit_overlay.set_visible(True)
        self.edit_toolbar.set_visible(True)
        self.edit_toolbar.sync()
        self.edit_overlay.queue_draw()
        self.win.present()
        self.update_tray()

    def end_edit(self, *_):
        if not self.editing:
            return
        self.editing = False
        if self.edit_overlay.drag:
            self.edit_overlay.finish(0, 0)
        model = self._layout_model
        if model is not None and self.edit_toolbar.sync in model.listeners:
            model.listeners.remove(self.edit_toolbar.sync)
        self.edit_overlay.set_visible(False)
        self.edit_toolbar.set_visible(False)
        if self.edit_forced:
            self.edit_forced = False
            self.force_show = False
            self.poll_game()
        self.release_layout_model()
        self.show_rising(self.rising)
        self.update_tray()

    def on_edit_key(self, _c, keyval, _code, state):
        if not self.editing:
            return False
        if keyval == Gdk.KEY_Escape:
            self.end_edit()
            return True
        if keyval in (Gdk.KEY_z, Gdk.KEY_Z) and state & Gdk.ModifierType.CONTROL_MASK:
            self.layout_model().undo()
            return True
        return False

    def apply_tier(self, force=False):
        """Fit the sections to the width of the main display, or of the bar itself when it is free."""
        width, height = self.bar_size()
        free = self.is_free()
        name, t = tier_for(width)
        fh = max(0.6, min(1.6, height / FULL_TYPE_HEIGHT)) if free else 1.0
        key = (name, width, height, free)
        if key == getattr(self, "tier_key", None) and not force:
            return
        self.tier_key = key
        if not free:
            self.set_tier(name, t, 1.0, 1.0, force)
            child = self.win.get_child()
            if child is None or child.measure(Gtk.Orientation.HORIZONTAL, -1)[0] <= width:
                return
            force = False  # docked, but the content is wider than the screen (other fonts, small
            #                screen): shrink it like a free bar, or the window sticks out at the side
        # free: every section grows and shrinks with the window. The widths are minimums, so
        # they must stay below the window (SLACK), or it could never be made narrower again:
        # measure what the bar really needs and scale down, or take the next smaller tier.
        goal = width * SLACK if free else width - 4  # (widths are rounded: it may end a pixel beside the goal)
        names = [n for _w, n, _t in TIERS]
        for i, (tn, tt) in enumerate([(n, tt) for _w, n, tt in TIERS][names.index(name):]):
            f = max(0.5, goal / NEEDED[tn])
            if not free:
                f = min(1.0, f) if i else 1.0 - 0.05  # docked: only ever smaller than designed
            for _ in range(4):
                scaled = self.set_tier(tn, tt, f, fh, force)
                force = False
                need = self.win.get_child().measure(Gtk.Orientation.HORIZONTAL, -1)[0]
                if need <= goal or scaled <= 0:
                    break
                f = max(0.5, f * max(0.2, 1 - (need - goal) / scaled))
            if need <= width:
                return

    def set_tier(self, name, t, f, fh, force=False):
        """Apply tier `t` with its widths scaled by f (statues also by the height factor fh).
        Returns the sum of the scaled widths (what f can still shrink)."""
        tier_changed = name != self.tier
        self.tier_t, self.tier_f = t, f  # (module_base_width: the edit mode's width handle)
        self.tier, self.rate_cols = name, t["rate_cols"]
        free = f != 1.0 or fh != 1.0
        total = 0

        def req(widget, v):
            nonlocal total
            v = max(0, round(v * f))
            total += v
            widget.set_size_request(v, -1)
            return v

        lay = self.bar_layout()
        shown = {mid for ids in lay.values() for mid in ids if self.available(mid, t)}
        structure = (repr(lay), tuple(sorted(shown)), name in ("compact", "mini", "tiny"))
        if structure != self.structure:  # build the layers first: the blocks get sized below
            self.structure = structure
            self.apply_layout(lay, shown)
        sums = {}
        for layer, kind, w, members in self.blocks:
            if kind == "card":
                mid = members[0]
                v = max(0, round(t.get(self.MODULES[mid]["width"], 0) * f * self.module_size(mid)))
            else:
                v = self.block_width(members, t, f)
            w.set_size_request(v, -1)
            sums[layer] = sums.get(layer, 0) + v
        total = max(sums.values(), default=0)
        rates = self.rates_scroll.get_size_request()[0]
        self.rate_card_w = max(60, (rates - 4 * (t["rate_cols"] - 1)) // t["rate_cols"])
        self.topview.fit(round(t["finder"] * f))
        for n in (self.statue_l, self.statue_r):
            n.set_visible(t["niches"] and bool(self.config.get("statues", True)) and not self.calm())
            n.set_size_request(round(n.WIDTH * min(f, fh)) if free else n.WIDTH, -1)
        if t["compact"]:
            self.win.add_css_class("compact")
        else:
            self.win.remove_css_class("compact")
        if tier_changed or force:
            self.render_game()
        else:  # same tier, other size: resize the price cards in place
            self.fit_cards()
        return total

    # --- the bar's elements (elements.py): arranged by the user, see editmode.py / customize.py
    def refresh_elements(self):
        """The catalog: cards, the links of both games, your own links, the buttons."""
        own = {g: self.config.get(f"extra_links_{g}", []) for g in GAMES}
        self.MODULES = elements.catalog(LINKS, own, not edition.over_game())

    def arrangement(self):
        return elements.repair(self.config.get("bar_parts"), self.MODULES)

    def bar_layout(self):
        """{layer: [element ids, left to right]}: the saved arrangement, every element once."""
        return self.arrangement()[0]

    def hidden_modules(self):
        return self.arrangement()[1]

    def module_size(self, mid):
        try:
            v = float((self.config.get("module_size") or {}).get(mid, 1.0))
        except (TypeError, ValueError):
            v = 1.0
        return max(SIZE_MIN, min(SIZE_MAX, v))

    def game_links(self, game=None):
        """{element id: (label, url, tip)} of the bar's links and your own for this game."""
        g = game or self.game
        out = {}
        for item in LINKS[g]:
            lid = elements.LINK_IDS.get(item[0])
            if lid:
                out["link:" + lid] = (item[0], item[1], item[2] if len(item) > 2 else "")
        for item in self.config.get(f"extra_links_{g}", []):
            if len(item) >= 2 and item[1]:
                out[elements.own_id(item[1])] = (item[0], item[1], item[2] if len(item) > 2 else "")
        return out

    def available(self, mid, t):
        """Shown at this size, in this game and with these settings (the arrangement decides the rest)."""
        if mid not in self.MODULES:
            return False
        if mid.startswith(("link:", "own:")):
            return mid in self.game_links()
        if mid in ("browser", "tradetool"):
            return edition.over_game()
        if mid in ("expedition", "itemprices"):
            return edition.over_game() and self.game == "poe2"
        if mid == "go_top":
            return self.game == "poe2"
        if mid == "go_rise":  # it trades places with the links: without them there is no place for it
            return any(e in self.game_links() for ids in self.bar_layout().values() for e in ids)
        if mid == "run":
            return bool(self.config.get("game_log", True))
        if mid == "regex":
            return bool(t["regex_on"])
        if mid in ("gnext", "ginfo"):
            return t["g_next" if mid == "gnext" else "g_info"] > 0
        return True

    def layer_of(self, *mids):
        """The layer the first of these elements is in (None: all hidden)."""
        lay = self.bar_layout()
        for mid in mids:
            for layer, ids in lay.items():
                if mid in ids:
                    return layer
        return None

    def apply_layout(self, lay, shown):
        """Put the elements into their layers: cards alone, neighbouring buttons of one family
        as a block; a pilaster between neighbours."""
        for box in self.layer_boxes.values():
            child = box.get_first_child()
            while child:
                nxt = child.get_next_sibling()
                box.remove(child)
                child = nxt
        for w in self.modules.values():  # (a hidden element may still sit in an old block)
            parent = w.get_parent()
            if parent is not None:
                parent.remove(w)
        compact = (self.tier or "full") in ("compact", "mini", "tiny")
        used = 0
        self.blocks = []
        old = self.rise_scroll.get_parent()
        if old is not None:
            old.remove(self.rise_scroll)
        self.link_stack = None
        links = [[e for e in v if e.startswith(("link:", "own:"))] for ids in lay.values()
                 for kind, v in elements.items([e for e in ids if e in shown], self.MODULES) if kind == "block"]
        most = max(links, key=len, default=[])      # the block that what rose most takes the place of
        for layer, ids in lay.items():
            box = self.layer_boxes[layer]
            parts = elements.items([e for e in ids if e in shown], self.MODULES)
            flexible = any(self.MODULES[x].get("flex") for kind, v in parts
                           for x in ([v] if kind == "card" else v))
            # a layer without a stretching element: its last card takes the rest (not the price
            # cards, which would show a cut-off column)
            stretch = None if flexible else next((v for kind, v in reversed(parts)
                                                  if kind == "card" and v not in NO_STRETCH), None)
            for i, (kind, v) in enumerate(parts):
                if i:
                    if used == len(self.pilaster_pool):
                        self.pilaster_pool.append(Pilaster())
                    self.pilaster_pool[used].set_visible(not self.calm())
                    box.append(self.pilaster_pool[used])
                    used += 1
                if kind == "card":
                    w = self.modules[v]
                    if not self.MODULES[v].get("flex") and v not in NO_STRETCH:
                        w.set_hexpand(v == stretch)
                    box.append(w)
                    self.blocks.append((layer, "card", w, [v]))
                else:
                    w = self.make_block(v, compact)
                    if most and most[0] in v:
                        w = self.swap_block(w)
                        self.link_layer = layer
                    box.append(w)
                    self.blocks.append((layer, "block", w, v))
        self.frieze.pilasters = self.pilaster_pool[:used]
        self.frieze.queue_draw()
        self.chatview.update()  # the chat connects only while it is part of the bar

    def swap_block(self, block):
        """The links' block and, in the same place, the currencies that rose most: one of them is seen."""
        self.link_stack = st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220)
        st.set_hexpand(block.get_hexpand())
        st.add_named(block, "links")
        st.add_named(self.rise_scroll, "rise")
        self.show_rising(self.rising)
        return st

    def show_rising(self, on):
        """What rose most in the place of the links, or the links again; the rest of the layer stays."""
        self.rising = on
        self.rise_label.set_label(T("Links") if on else T("Rising"))
        self.rise_btn.set_tooltip_text(T("Back to the links") if on else
                                       T("The currencies that rose most in the last three days, in place of the links"))
        if self.link_stack is not None:
            self.link_stack.set_visible_child_name("rise" if on and not self.editing else "links")

    def toggle_rising(self, *_):
        self.show_rising(not self.rising)
        self.show_layer(self.link_layer)

    def render_rising(self):
        """Fill it: cards like the price cards, the change of three days on them, the most first."""
        child = self.rise_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.rise_box.remove(child)
            child = nxt
        series = (self.economy.data.get(self.game) or {}).get("series", [])
        top = rising(self.game, series)
        for i, s in enumerate(top):
            self.rise_box.attach(self.rate_widget(s, s["change3"], T(
                "Change in 3 days, measured in {unit}", unit="Chaos" if self.game == "poe1" else "Divine")),
                i // RATE_ROWS, i % RATE_ROWS, 1, 1)
        if not top:
            lbl = Gtk.Label(label=T("Nothing rose in the last three days") if series else T("Loading rates…"))
            lbl.add_css_class("status")
            self.rise_box.attach(lbl, 0, 0, 1, 1)

    def make_block(self, ids, compact):
        """Neighbouring buttons as one block: plaques as a closed rectangle (rows spread evenly),
        text under them, small buttons in a row under them; small ones alone in two columns."""
        block = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        block.add_css_class("btn-block")
        bigs = [e for e in ids if self.MODULES[e]["kind"] == "big"]
        texts = [e for e in ids if self.MODULES[e]["kind"] == "text"]
        smalls = [e for e in ids if self.MODULES[e]["kind"] == "small"]
        tiles = self.link_tiles(bigs)
        block.set_hexpand(not tiles and any(self.MODULES[e].get("flex") for e in ids))
        if tiles:
            block.add_css_class("link-tiles")
            grid = Gtk.Grid(row_spacing=4, column_spacing=4, row_homogeneous=True, column_homogeneous=True)
            grid.set_vexpand(True)
            rows = LINK_TILE_ROWS
            for i, e in enumerate(bigs):
                w = self.modules[e]
                w.set_hexpand(True)
                w.set_vexpand(True)
                grid.attach(w, i // rows, i % rows, 1, 1)
            block.append(grid)
        elif bigs:
            rows = elements.plaque_rows(len(bigs), compact)
            grid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, homogeneous=True)
            grid.set_vexpand(True)
            per_row = [len(bigs) // rows + (1 if r < len(bigs) % rows else 0) for r in range(rows)]
            k = 0
            for n in per_row:
                row = Gtk.Box(spacing=8, homogeneous=True)
                for e in bigs[k:k + n]:
                    w = self.modules[e]
                    w.set_hexpand(True)
                    w.set_vexpand(True)
                    row.append(w)
                k += n
                grid.append(row)
            block.append(grid)
        for e in texts:
            block.append(self.modules[e])
        if smalls:
            if bigs:
                row = Gtk.Box(spacing=2, homogeneous=True)
                for e in smalls:
                    self.modules[e].set_vexpand(False)
                    row.append(self.modules[e])
                block.append(row)
            else:  # only small buttons (and the time of the rates above): two columns filling the bar's height
                grid = Gtk.Grid(row_spacing=3, column_spacing=3, row_homogeneous=True, column_homogeneous=True)
                grid.set_vexpand(True)
                cols = 1 if len(smalls) <= 2 else 2
                for i, e in enumerate(smalls):
                    w = self.modules[e]
                    w.set_vexpand(True)
                    grid.attach(w, i % cols, i // cols, 1, 1)
                block.append(grid)
        return block

    def link_tiles(self, bigs):
        """Links shown as small tiles with only their site's icon (setting "link_icons", on by default)."""
        return bool(bigs) and self.config.get("link_icons", True) and \
            all(self.MODULES[e].get("family") == "link" for e in bigs)

    def block_width(self, ids, t, f):
        """A block's width from the tier's units: plaque columns, or the small buttons."""
        bigs = [e for e in ids if self.MODULES[e]["kind"] == "big"]
        smalls = [e for e in ids if self.MODULES[e]["kind"] == "small"]
        texts = [e for e in ids if self.MODULES[e]["kind"] == "text"]
        compact = (self.tier or "full") in ("compact", "mini", "tiny")
        w = 0
        if self.link_tiles(bigs):
            cols = -(-len(bigs) // LINK_TILE_ROWS)
            w = cols * t["icon_unit"] + (cols - 1) * 4
        elif bigs:
            rows = elements.plaque_rows(len(bigs), compact)
            cols = -(-len(bigs) // rows)
            scale = max(self.MODULES[e].get("scale", 1.0) for e in bigs)
            w = cols * t["btn_unit"] * scale + (cols - 1) * 8
        if smalls:
            if bigs:
                w = max(w, len(smalls) * t["small_unit"])
            else:
                w = max(w, (1 if len(smalls) <= 2 else 2) * t["small_unit"] + 3)
        if texts:
            w = max(w, t["small_unit"] * 2.4)
        factor = max(self.module_size(e) for e in ids)
        return max(0, round(w * f * factor))

    def calm(self):
        """Theme "calm": less visual clutter (no statues, frieze, pilasters, marble or glow)."""
        return self.config.get("theme", "salon") == "calm"

    def apply_theme(self):
        """Show the chosen theme: the CSS class "calm" on the window, the drawn decorations
        (frieze, pilasters, statues) hidden or shown again."""
        calm = self.calm()
        if calm:
            self.win.add_css_class("calm")
        else:
            self.win.remove_css_class("calm")
        self.frieze.set_visible(False)  # not shown in either theme
        for p in self.pilaster_pool:
            p.set_visible(not calm)

    def set_theme(self, value):
        """Menu / settings: "salon" (marble gallery) or "calm"."""
        if value == self.config.get("theme", "salon"):
            return
        self.config["theme"] = value
        self.save_config()
        self.theme_action.set_state(GLib.Variant("s", value))
        self.apply_theme()
        self.tier_key = None
        self.apply_tier(force=True)  # statues and the room they take
        self.update_tray()

    def set_bar_layout(self, lay, sizes=None, statues=None, hidden=None):
        """From the editors: the new arrangement, applied at once and saved."""
        if hidden is None:
            hidden = self.hidden_modules()
        self.config["bar_parts"] = {**{k: list(v) for k, v in lay.items()}, "hidden": list(hidden)}
        self.config["bar_parts_v"] = elements.VERSION
        if sizes is not None:
            self.config["module_size"] = {k: round(float(v), 2) for k, v in sizes.items()
                                          if abs(float(v) - 1.0) > 0.001}
        if statues is not None:
            self.config["statues"] = bool(statues)
        self.save_config()
        self.tier_key = None
        self.apply_tier(force=True)
        self.settle()

    def fit_cards(self):
        """Price cards exactly side by side in the scroller. A card whose content needs more than
        the computed width (long values, "+140.6 %") would push the last column out of sight:
        then show one column fewer, with wider cards."""
        cards = []
        child = self.rates_box.get_first_child()
        while child:
            if isinstance(child, Gtk.Button):
                cards.append(child)
            child = child.get_next_sibling()
        room = self.rates_scroll.get_size_request()[0]
        w, cols = self.rate_card_w, self.rate_cols
        for c in cards:
            c.set_size_request(w, -1)
        need = max((c.measure(Gtk.Orientation.HORIZONTAL, -1)[0] for c in cards), default=0)
        while need > w and cols > 1:
            cols -= 1
            w = (room - 4 * (cols - 1)) // cols
        if w != self.rate_card_w:
            self.rate_card_w = w
            for c in cards:
                c.set_size_request(w, -1)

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
        changed = (self.layout.output, self.layout.settings["bar_height"]) != before
        # the content first: placed at the new height while it is still taller, the window
        # would stick out below the screen's edge
        self.fit_type()
        self.apply_tier()
        if not self.is_free() and not (edition.WINDOWS and self.win.get_mapped()):
            self.win.set_default_size(self.bar_size()[0], self.layout.settings["bar_height"])
        if changed:
            self.layout.start()  # main display or bar height changed: place the bar again
        GLib.timeout_add(200, self.settle)
        self.update_tray()
        return False

    def settle(self, tries=4):
        """After a change: fit the content and place the bar again. New type sizes only take effect
        with the next frame, so a measurement right after a change can be stale: check again a few
        frames later until the content really fits (else the window is wider or taller than its
        place and sticks out of the screen)."""
        self.tier_key = None
        self.fit_type()
        self.apply_tier()
        if self.layout.name == "dock":  # (KWin: start() reloads its script, only on real changes)
            self.layout.start()
        if tries:
            GLib.timeout_add(300, self.check_fit, tries - 1)
        return False

    def check_fit(self, tries):
        child = self.win.get_child()
        if child is None or not self.win.get_visible():
            return False
        w, h = self.bar_size()
        need_w = child.measure(Gtk.Orientation.HORIZONTAL, -1)[0]
        need_h = child.measure(Gtk.Orientation.VERTICAL, -1)[0]
        if need_w > w or need_h > h:
            print(f"poe-bar: content {need_w} x {need_h} does not fit {w} x {h} yet, fitting again", flush=True)
            self.settle(tries)
        elif self.layout.name == "dock" and not self.is_free():
            # it fits now: place it once more, a window that grew while it did not fit shrinks back
            self.layout.start()
        return False

    def fit_type(self):
        """Type size: config "font_size" small / medium / large, or "auto":
        bars lower than FULL_TYPE_HEIGHT get the smaller type."""
        size = self.config.get("font_size", "auto")
        free = self.is_free()
        # free: "auto" scales the type smoothly with the bar's height instead of switching classes
        small = size == "small" or (size == "auto" and not free
                                    and self.layout.settings["bar_height"] < FULL_TYPE_HEIGHT)
        for cls, on in (("short", small), ("large", size == "large")):
            if on:
                self.win.add_css_class(cls)
            else:
                self.win.remove_css_class(cls)
        scale = None
        if free:
            height = self.bar_size()[1]
            scale = max(0.65, min(1.6, height / FULL_TYPE_HEIGHT))
            if size != "auto":
                scale = max(0.85, min(1.25, scale))  # a fixed choice moves only a little with the size
            # like the widths, the content must stay a little lower than the window, or it could
            # never be made lower again: shrink the type until it fits (lowest bar about 110 px)
            if getattr(self, "barbox", None) is None:  # not built yet: apply_tier comes later
                self.set_font_scale(round(scale, 2))
                return
            self.barbox.set_margin_top(7)
            self.barbox.set_margin_bottom(6)
            goal = height * 0.95  # 5 % room: a fast drag can shrink it that much per refit
            for _ in range(5):
                self.set_font_scale(round(scale, 2))
                need = self.win.get_child().measure(Gtk.Orientation.VERTICAL, -1)[0] if self.win.get_child() else 0
                if need <= goal or scale <= 0.5:
                    break
                scale = max(0.5, scale * max(0.8, goal / need))
            return
        if getattr(self, "barbox", None) is not None:
            self.barbox.set_margin_top(10)
            self.barbox.set_margin_bottom(9)
        self.set_font_scale(None)
        # docked: if the type is taller than the strip (other fonts), shrink it until it fits
        child = self.win.get_child() if self.win is not None else None
        height = self.layout.settings.get("bar_height") or 160
        scale = 1.0
        for _ in range(5):
            if child is None or child.measure(Gtk.Orientation.VERTICAL, -1)[0] <= height or scale <= 0.6:
                break
            scale = max(0.6, scale * max(0.8, height / child.measure(Gtk.Orientation.VERTICAL, -1)[0]))
            self.set_font_scale(round(scale, 2))

    def set_font_scale(self, scale):
        """Multiply every font size of the bar (None: the CSS as written)."""
        if scale == self.font_scale:
            return
        self.font_scale = scale
        disp = Gdk.Display.get_default()
        if self.font_prov is not None:
            Gtk.StyleContext.remove_provider_for_display(disp, self.font_prov)
            self.font_prov = None
        if scale is not None and abs(scale - 1) > 0.01:
            self.font_prov = Gtk.CssProvider()
            self.font_prov.load_from_string(font_rules(self.css, scale))
            Gtk.StyleContext.add_provider_for_display(disp, self.font_prov,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

    # --- free placement: drag to move, drag an edge to resize, the content follows the size
    def install_free_handles(self):
        """Edges resize the bar, empty areas move it, both only while it is free.
        Buttons keep their clicks (they claim the press before it reaches the window)."""
        def edge_at(x, y):
            w, h = self.win.get_width(), self.win.get_height()
            ns = "NORTH" if y < EDGE else "SOUTH" if y > h - EDGE else ""
            we = "WEST" if x < EDGE else "EAST" if x > w - EDGE else ""
            return "_".join(p for p in (ns, we) if p) or None

        def set_cursor(name):
            if name != self.cursor_name:
                self.cursor_name = name
                self.win.set_cursor_from_name(name)

        motion = Gtk.EventControllerMotion()
        motion.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        motion.connect("motion", lambda _c, x, y: set_cursor(EDGE_CURSORS.get(edge_at(x, y))
                                                             if self.is_free() else None))
        motion.connect("leave", lambda *_: set_cursor(None))
        self.win.add_controller(motion)

        def on_button(x, y):
            """Is there a button (link, price card, regex, range, scrollbar) under the pointer?"""
            w = self.win.pick(x, y, Gtk.PickFlags.DEFAULT)
            while w is not None and w is not self.win:
                if isinstance(w, (Gtk.Button, Gtk.Scrollbar, Gtk.DropDown, Gtk.Scale)):
                    return True
                w = w.get_parent()
            return False

        def on_press(g, _n, x, y):
            if not self.is_free() or self.editing:
                return
            edge = edge_at(x, y)
            if not edge and on_button(x, y):
                return  # the button keeps its click
            g.set_state(Gtk.EventSequenceState.CLAIMED)
            try:
                self.start_drag(g, x, y, edge)
            except Exception as e:  # never lose a click to a failed drag
                print(f"poe-bar: drag failed: {e!r}", flush=True)

        # capture phase: the bar decides before any child sees the press
        press = Gtk.GestureClick(button=1)
        press.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        press.connect("pressed", on_press)
        self.win.add_controller(press)
        self.win.connect("realize", lambda *_: self.win.get_surface().connect("layout", self.on_bar_layout))
        if self.win.get_realized():
            self.win.get_surface().connect("layout", self.on_bar_layout)

    def start_drag(self, g, x, y, edge, cursor=None, button=None):
        """Move (edge None) or resize the free bar while the mouse button is held.
        Windows: tracked here with the cursor position (win32.Drag), independent of GTK's
        Windows backend. Elsewhere: the compositor's own move and resize."""
        dock = getattr(self.layout, "dock", None)
        hwnd = dock.appbar.hwnd if dock is not None and dock.appbar else None
        if edition.WINDOWS and hwnd:
            from . import win32
            scale = self.win.get_scale_factor() or 1
            surf = self.win.get_surface()
            if surf is not None and hasattr(surf, "get_scale"):
                scale = surf.get_scale() or scale

            def min_size():
                c = self.win.get_child()
                return (round(c.measure(Gtk.Orientation.HORIZONTAL, -1)[0] * scale),
                        round(c.measure(Gtk.Orientation.VERTICAL, -1)[0] * scale))

            drag = win32.Drag(hwnd, edge, min_size, cursor, button)
            print(f"poe-bar: {'resize ' + edge if edge else 'move'} from {drag.rect}", flush=True)

            def step():
                if drag.step():
                    return True
                print(f"poe-bar: {'resized' if edge else 'moved'} to {win32.window_rect(hwnd)}", flush=True)
                self.remember_rect(force=True)
                return False

            GLib.timeout_add(15, step)
            return
        if g is None:
            return
        surf = self.win.get_surface()
        if surf is None or not hasattr(surf, "begin_move"):
            print("poe-bar: this window cannot be moved by the program", flush=True)
            return
        dev, t = g.get_device(), g.get_current_event_time()
        if edge:
            surf.begin_resize(getattr(Gdk.SurfaceEdge, edge), dev, 1, x, y, t)
        else:
            surf.begin_move(dev, 1, x, y, t)

    def on_bar_layout(self, _surface, _w, _h):
        """The window got a new size: fit the content. Throttled, not debounced: while a drag
        sends a new size every few ms, the content must keep up (its minimum size limits how far
        the window can shrink), so it is refitted at most every 30 ms but never postponed."""
        if not self.is_free() or self.resize_src:
            return
        self.resize_src = GLib.timeout_add(30, self.on_bar_resized)

    def on_bar_resized(self, again=True):
        self.resize_src = None
        self.fit_type()  # type first: the widths are measured with it
        self.apply_tier()
        self.remember_rect()
        if again:  # new type sizes take effect with the next frame: check once more then
            GLib.timeout_add(120, self.refit)
        return False

    def refit(self):
        child = self.win.get_child()
        w, h = self.bar_size()
        if child is not None and (child.measure(Gtk.Orientation.VERTICAL, -1)[0] > h - 2
                                  or child.measure(Gtk.Orientation.HORIZONTAL, -1)[0] > w - 2):
            self.tier_key = None
            self.on_bar_resized(again=False)
        return False

    def remember_rect(self, force=False):
        """Windows, free placement: save where the bar is, so it comes back there.
        Not in the first seconds after it is shown: Windows may still move it then."""
        dock = getattr(self.layout, "dock", None)
        if not self.is_free() or dock is None or not self.win.get_visible():
            return True
        if not force and not dock.settled:
            return True
        rect = dock.current_rect()
        if rect and rect[2] > 0 and list(rect) != self.config.get("free_rect"):
            dock.free_rect = tuple(rect)
            self.config["free_rect"] = list(rect)
            self.save_config()
        return True

    def set_placement(self, value):
        """Windows: "bottom", "appbar" or "free" (see placement())."""
        if not hasattr(self.layout, "set_free"):
            return
        free = value == "free"
        self.config["placement"] = value
        if not free:
            self.layout.set_dock_layout(over_taskbar=value != "appbar")
        self.layout.set_free(free, self.config.get("free_rect") if free else None)
        self.win.set_resizable(free or edition.WINDOWS or self.docked_itself())
        if free and self.rect_src is None:
            self.rect_src = GLib.timeout_add_seconds(1, self.remember_rect)
        elif not free and self.rect_src is not None:
            GLib.source_remove(self.rect_src)
            self.rect_src = None
        self.save_config()
        self.relayout()
        self.apply_tier(force=True)
        self.fit_game_window()
        self.update_tray()

    def set_bar_width(self, pct=None, align=None):
        """Windows: width of the docked bar in % of the screen, and where it sits."""
        if pct is not None:
            self.config["bar_width"] = max(30, min(100, int(pct)))
        if align is not None:
            self.config["bar_align"] = align
        self.save_config()
        if hasattr(self.layout, "set_dock_layout"):
            self.layout.set_dock_layout(width_pct=self.config.get("bar_width"), align=align)
        if not self.is_free() and not (edition.WINDOWS and self.win.get_mapped()):
            self.win.set_default_size(*self.bar_size())
        self.fit_type()
        self.apply_tier()
        self.layout.start()
        GLib.timeout_add(200, self.settle)
        self.update_tray()

    def set_fit_game(self, on):
        self.config["fit_game"] = bool(on)
        self.save_config()
        self.fit_game_window()
        self.update_tray()

    # --- Windows: the game window above the bar
    def fitting_game(self):
        dock = getattr(self.layout, "dock", None)
        return (edition.WINDOWS and dock is not None and dock.mode == "appbar" and not dock.free
                and dock.over_taskbar and bool(self.config.get("fit_game", True)))

    def fit_game_window(self):
        """While the game runs (every 2 s): its window borderless, full screen width, from the top
        of the bar's screen down to the bar. Gives up when the game keeps changing it back."""
        if not edition.WINDOWS:
            return False
        from . import win32
        if not self.detected:
            self.game_src = None
            return False
        if not self.fitting_game():
            if self.game_hwnd:  # switched off or another placement: the frame comes back
                win32.restore_game(self.game_hwnd)
                print("poe-bar: game window frame restored", flush=True)
                self.game_hwnd = None
            return True
        dock = self.layout.dock
        if not dock.screen or not dock.phys_height or not self.win.get_visible():
            return True
        hwnd, rect = win32.game_window([p for p in self.watch_pids if p != os.getpid()])
        if not hwnd:
            return True
        screen = win32.screen_of(hwnd)
        if not screen or tuple(screen) != tuple(dock.screen):
            return True  # the game is on another screen than the bar
        l, t, r, b = screen
        target = (l, t, r - l, b - t - dock.phys_height)
        if tuple(rect) == target and not win32.has_frame(hwnd):
            self.game_fixes = 0
            return True
        self.game_fixes += 1
        if self.game_fixes > 5:
            if self.game_fixes == 6:
                print(f"poe-bar: the game keeps changing its window ({rect}); not fitting it any more "
                      "until it restarts. In the game use Display mode: Windowed.", flush=True)
            return True
        print(f"poe-bar: game window {rect} -> {target}, borderless", flush=True)
        win32.fit_game(hwnd, *target)
        self.game_hwnd = hwnd
        return True

    def reset_placement(self):
        """Free bar back to the bottom of its screen, full width."""
        self.config.pop("free_rect", None)
        dock = getattr(self.layout, "dock", None)
        if dock is not None:
            dock.free_rect = None
        self.save_config()
        if dock is not None and self.win.get_mapped():
            dock._win_apply()

    # --- AppImage edition: the game's screen, the tray icon and its menu
    def track_game_screen(self):
        """Dock on the screen the game window is on; runs every 3 s while the game runs."""
        if self.detected is None or self.layout.name != "dock":
            self.screen_src = None
            return False
        name, _how = screens.game_output(self.watch_pids)
        if name and name != self.layout.game_output:
            self.layout.game_output = name
            self.relayout()
        return True

    def start_tray(self):
        from .tray import icon_pixmaps
        if edition.WINDOWS:
            from .tray_win import Tray
        else:
            from .tray import Tray
        from .gfx import draw_app_icon
        try:
            self.tray = Tray("poe-bar", "PoE Bar", icon_pixmaps(draw_app_icon), self.tray_menu(),
                             on_activate=self.on_tray_click, tooltip=self.tray_status())
        except Exception as e:  # GLib.Error (Linux) or a Windows API failure: the settings stand in
            print(f"poe-bar: no tray icon: {getattr(e, 'message', None) or e!r}", flush=True)
            self.tray = None

        def check():  # no tray on this desktop: the settings window is the way in (and out)
            if self.standalone and (self.tray is None or not self.tray.registered):
                self.open_settings()
            return False

        # Windows: the tray retries for a minute after login before the settings stand in for it
        GLib.timeout_add_seconds(62 if edition.WINDOWS else 4, check)

    # --- self-update (Windows build, AppImage) ------------------------------------------------------
    def start_updates(self):
        """Tidy up after an update; look once a day if that is allowed (off until you switch it on)."""
        from . import selfupdate
        if not selfupdate.kind():
            return
        threading.Thread(target=selfupdate.tidy, daemon=True).start()
        if self.config.get("update_check") and time.time() - self.config.get("update_last", 0) > selfupdate.DAY:
            GLib.timeout_add_seconds(30, self.check_updates_quietly)

    def check_updates_quietly(self):
        from . import selfupdate
        tests = bool(self.config.get("update_tests", True))

        def work():
            try:
                found, newer = selfupdate.check(tests)
            except Exception as e:
                print(f"poe-bar: update check: {e}", flush=True)
                return
            GLib.idle_add(done, found if newer else None)

        def done(found):
            self.config["update_last"] = int(time.time())
            self.save_config()
            self.update_found = found
            self.update_tray()
            if found and self.tray and hasattr(self.tray, "notify"):
                self.tray.notify(T("PoE Bar {version} is ready: tray menu → Updates", version=found["version"]))
            return False

        threading.Thread(target=work, daemon=True).start()
        return False

    def open_update(self, *_):
        from .updatewindow import UpdateWindow
        if self.update_win is not None:
            self.update_win.present()
            return
        self.update_win = UpdateWindow(self, self.update_found)
        self.update_win.connect("close-request", lambda w: (setattr(self, "update_win", None), False)[1])
        self.update_win.present()

    def set_update_check(self, on):
        self.config["update_check"] = on
        self.save_config()
        self.update_tray()
        if on:
            self.check_updates_quietly()

    def update_menu(self):
        from . import selfupdate
        if not selfupdate.kind():
            return []
        f = self.update_found
        return [{"label": T("Updates"), "children": [
            {"label": T("Update to {version}…", version=f["version"]) if f else T("Check for updates…"),
             "on": lambda e: self.open_update()},
            {"separator": True},
            {"label": T("Look once a day"), "check": True, "state": bool(self.config.get("update_check")),
             "on": lambda e: self.set_update_check(not self.config.get("update_check"))},
            {"label": T("Offer test builds too"), "check": True, "state": bool(self.config.get("update_tests", True)),
             "on": lambda e: (self.config.__setitem__("update_tests", not self.config.get("update_tests", True)),
                              self.save_config(), self.update_tray())},
            {"label": T("This build: {version}", version=selfupdate.current()), "enabled": False},
        ]}]

    def tray_status(self):
        if self.detected:
            return T("{game} is running", game=GAMES[self.detected]['name'])
        return T("waiting for Path of Exile")

    def update_tray(self):
        if self.tray:
            self.tray.set_tooltip(self.tray_status())
            self.tray.set_menu(self.tray_menu())

    def tray_menu(self):
        h = self.config.get("bar_height", "auto")
        heights = [{"label": T("Automatic ({px} px)", px=self.bar_height(self.monitor_size()[1]))
                    if h == "auto" else T("Automatic"), "radio": True, "state": h == "auto",
                    "on": lambda e: self.set_bar_height("auto")}]
        for v in (120, 140, 160, 180, 200, 240):
            heights.append({"label": f"{v} px", "radio": True, "state": h == v,
                            "on": lambda e, v=v: self.set_bar_height(v)})
        if h != "auto" and h not in (120, 140, 160, 180, 200, 240):
            heights.append({"label": T("{px} px (settings)", px=h), "radio": True, "state": True})
        if self.standalone:  # the bar docks on the game's screen, or on a fixed one
            want = self.layout.settings.get("monitor", "game")
            game_screen = getattr(self.layout, "game_output", "") or "–"
            screens_menu = [
                {"label": T("Screen of the game ({screen})", screen=game_screen), "radio": True,
                 "state": want == "game", "on": lambda e: self.set_dock_monitor("game")},
                {"label": T("Main screen"), "radio": True, "state": want == "primary",
                 "on": lambda e: self.set_dock_monitor("primary")},
                {"separator": True},
            ]
        else:  # PC edition: KWin puts game and bar on the main screen, or on a fixed one
            want = self.config.get("monitor", "primary")
            screens_menu = [
                {"label": T("Main screen (automatic)"), "radio": True, "state": want == "primary",
                 "on": lambda e: self.set_monitor("primary")},
                {"separator": True},
            ]
        for c, m in named_monitors():
            g = m.get_geometry()
            screens_menu.append({"label": f"{c}  ({g.width} × {g.height})", "radio": True, "state": want == c,
                                 "on": lambda e, c=c: self.set_dock_monitor(c) if self.standalone else self.set_monitor(c)})
        size = self.config.get("font_size", "auto")
        sizes = [{"label": T(label), "radio": True, "state": size == key, "on": lambda e, k=key: self.set_font_size(k)}
                 for key, label in (("auto", "Automatic"), ("small", "Small"), ("medium", "Medium"),
                                    ("large", "Large (bar of 170 px or more)"))]
        lang = self.config.get("language", "auto")
        languages = [{"label": T(label) if key == "auto" else label, "radio": True, "state": lang == key,
                      "on": lambda e, k=key: self.set_language(k)} for key, label in i18n.CHOICES]
        windows_menus = []
        if edition.WINDOWS and hasattr(self.layout, "set_free"):
            windows_menus = [{"label": T("Placement"), "children": [
                {"label": T("Bottom edge of the screen, over the taskbar"), "radio": True,
                 "state": self.placement() == "bottom", "on": lambda e: self.set_placement("bottom")},
                {"label": T("Above the taskbar"), "radio": True,
                 "state": self.placement() == "appbar", "on": lambda e: self.set_placement("appbar")},
                {"label": T("Free: drag to move, drag the edges to resize"), "radio": True,
                 "state": self.placement() == "free", "on": lambda e: self.set_placement("free")},
                {"separator": True},
                {"label": T("Fit the game window above the bar"), "check": True,
                 "state": bool(self.config.get("fit_game", True)),
                 "enabled": self.placement() == "bottom", "on": lambda e: self.set_fit_game(
                     not self.config.get("fit_game", True))},
                {"label": T("Back to the bottom of the screen"), "enabled": self.is_free(),
                 "on": lambda e: self.reset_placement()},
            ]}, {"label": T("Width"), "children": [
                {"label": f"{v} %", "radio": True, "state": int(self.config.get("bar_width", 100)) == v,
                 "enabled": not self.is_free(), "on": lambda e, v=v: self.set_bar_width(v)}
                for v in (100, 90, 80, 70, 60, 50)
            ] + [{"separator": True}] + [
                {"label": T(label), "radio": True, "state": self.config.get("bar_align", "center") == key,
                 "enabled": not self.is_free(), "on": lambda e, k=key: self.set_bar_width(align=k)}
                for key, label in (("left", "Left"), ("center", "Centered"), ("right", "Right"))
            ]}]
        themes = [{"label": T(label), "radio": True, "state": self.config.get("theme", "salon") == key,
                   "on": lambda e, k=key: self.set_theme(k)} for key, label in THEMES]
        # top: what you do while playing; then how it looks and where it sits; settings and quit last
        return [
            {"label": self.tray_status(), "enabled": False},
            {"separator": True},
            *([{"label": T("Show the bar again") if self.bar_hidden else T("Hide the bar (the game keeps its place)"),
                "enabled": self.bar_hidden or self.win.get_visible(),
                "on": lambda e: self.set_bar_hidden(not self.bar_hidden)},
               {"label": T("Map timer while the bar is hidden"), "check": True,
                "state": bool(self.config.get("mini_timer", True)),
                "on": lambda e: self.set_mini_timer(not self.config.get("mini_timer", True))}]
              if edition.over_game() else []),
            {"label": T("Show the bar without the game"), "check": True, "state": self.force_show,
             "on": lambda e: self.toggle_show()},
            {"label": T("Finish editing") if self.editing else T("Edit the bar…"),
             "on": lambda e: self.end_edit() if self.editing else self.start_edit()},
            *([{"label": T("Prices in the game (PoE 2)"), "check": True, "state": self.itemprices.on(),
                "on": lambda e: self.toggle_item_prices()},
               {"label": T("Button for the prices over the game"), "check": True,
                "state": bool(self.config.get("price_switch", True)),
                "on": lambda e: self.set_price_switch(not self.config.get("price_switch", True))},
               {"label": T("Ritual: show what to defer (PoE 2)"), "check": True, "state": self.itemprices.advising(),
                "on": lambda e: self.set_ritual_plan(not self.itemprices.advising())}]
              if not self.itemprices.supported() else []),
            *self.tray_extra_items(),
            *([{"label": T("Browser over the game: show / hide"),
                "on": lambda e: self.on_browser_toggle(None)}] if edition.over_game() else []),
            {"separator": True},
            {"label": T("Appearance"), "children": [
                {"label": T("Theme"), "children": themes},
                {"label": T("Font size"), "children": sizes},
                {"label": T("Height"), "children": heights},
            ]},
            {"label": T("Screen"), "children": screens_menu},
            *windows_menus,
            {"label": T("Language / Sprache"), "children": languages},
            *self.update_menu(),
            {"separator": True},
            {"label": T("Start with login"), "check": True, "state": autostart.enabled(),
             "enabled": bool(autostart.program_path()), "on": lambda e: self.set_autostart(not autostart.enabled())},
            {"label": T("Settings…"), "on": lambda e: self.open_settings()},
            {"label": T("Quit"), "on": lambda e: self.quit()},
        ]

    def tray_extra_items(self):
        """Entries for optional parts: the Twitch chat's switch, once a channel is set."""
        if not self.config.get("twitch_channel"):
            return []
        return [{"label": T("Twitch chat"), "check": True, "state": bool(self.config.get("twitch_enabled", True)),
                 "on": lambda e: self.set_twitch("twitch_enabled", not self.config.get("twitch_enabled", True))}]

    def set_twitch(self, key, value):
        """Settings → Twitch and the tray: save, then the chat follows."""
        self.config[key] = value
        self.save_config()
        self.chatview.configure()
        self.chatview.update()
        self.update_tray()

    def add_twitch_to_bar(self):
        """Settings → Twitch: "Add to the bar" (at the end of the main layer, if it is hidden)."""
        model = self.layout_model()
        if model.key_of("twitch") == "hidden":
            model.move("twitch", "market", None)
        self.release_layout_model()

    def toggle_show(self):
        self.force_show = not self.force_show
        if self.force_show:
            self.bar_hidden = False
        self.poll_game()
        self.update_visible()  # (poll_game stops early while a game runs)
        self.update_tray()

    def on_tray_click(self):
        """Left click on the tray icon: a hidden bar comes back, else the bar without the game."""
        if self.bar_hidden:
            self.set_bar_hidden(False)
        else:
            self.toggle_show()

    def set_bar_hidden(self, hidden):
        """Hide only the bar (not in the AppImage). PoE Bar and its KWin script keep running, so the game
        window stays where it is (quitting would maximize it). Not saved: a new start shows the bar."""
        if hidden and not (self.tray and self.tray.registered):
            self.status.set_label(T("No tray icon: the bar stays"))  # nothing could bring it back
            return
        if hidden:
            self.end_edit()
        elif self.detected is None:
            self.force_show = True  # the game has ended meanwhile: show the bar all the same
        self.bar_hidden = hidden
        self.update_visible()
        self.update_tray()

    def set_mini_timer(self, on):
        """Tray: show the map timer in a small window while the bar is hidden, or not."""
        self.config["mini_timer"] = bool(on)
        self.save_config()
        self.mini.update()
        self.update_tray()

    def set_bar_height(self, value):
        self.config["bar_height"] = value
        self.save_config()
        self.relayout()

    def set_monitor(self, value):
        """PC edition (tray menu): the screen KWin puts game and bar on ("primary" or a connector)."""
        self.config["monitor"] = value
        self.layout.settings["monitor"] = value
        self.save_config()
        self.relayout()
        self.update_tray()

    def set_dock_monitor(self, value):
        self.config["dock_monitor"] = value
        self.layout.settings["monitor"] = value
        self.save_config()
        self.relayout()

    def set_font_size(self, value):
        self.config["font_size"] = value
        self.save_config()
        self.fit_type()
        self.update_tray()

    def set_autostart(self, on):
        err = autostart.enable() if on else autostart.disable()
        if err:
            self.status.set_label(T("Autostart: {error}", error=err))
        self.update_tray()
        return err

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
        # [niche Venus] [the shown layer's modules, pilasters between them] [niche Diana]
        outer = Gtk.Box()
        outer.add_css_class("barroot")
        self.barbox = root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        root.set_margin_start(2)
        root.set_margin_end(2)
        root.set_margin_top(10)
        root.set_margin_bottom(9)
        self.statue_l = Niche("venus.png")
        self.statue_r = Niche("diane.png")
        self.pilaster_pool = []  # pilasters between modules, made as the layout needs them
        self.modules = {}        # element id -> widget (elements.py)
        self.frieze = Frieze([])
        center = Gtk.Overlay()
        center.set_hexpand(True)
        center.set_child(root)
        # (the frieze along the top, with its running Greek key, is no longer shown: the object
        # stays for the code that tells it about pilasters and the game, it is just not in the bar)
        from .editmode import EditOverlay, EditToolbar
        self.edit_overlay = EditOverlay(self)
        center.add_overlay(self.edit_overlay)
        self.edit_toolbar = EditToolbar(self, self.edit_overlay)
        center.add_overlay(self.edit_toolbar)
        rclick = Gtk.GestureClick(button=3)  # bubble phase: the parts' own right-clicks come first
        rclick.connect("pressed", self.on_bar_right_click)
        self.layers_rclick = rclick
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_edit_key)
        self.win.add_controller(keys)
        outer.append(self.statue_l)
        outer.append(center)
        outer.append(self.statue_r)
        self.win.set_child(outer)

        self.tog = tog = Gtk.Button(label=T("Browser\n▲ ▼"))
        tog.add_css_class("link")
        tog.add_css_class("v2")
        tog.set_tooltip_text(T("Show or hide the browser over the game (Meta+Shift+B)"))
        tog.connect("clicked", self.on_browser_toggle)
        tog.set_vexpand(True)
        self.trade_btn = trade = Gtk.Button(label=T("Trade\nTool"))
        trade.add_css_class("link")
        trade.add_css_class("v3")
        trade.set_vexpand(True)
        trade.connect("clicked", self.on_trade_tool)
        exped = Gtk.Button(label=T("Expedition"))
        exped.add_css_class("link")
        exped.add_css_class("v0")
        exped.set_vexpand(True)
        exped.set_tooltip_text(T("What are the rewards of a remnant worth? All of them with live prices"))
        exped.connect("clicked", lambda *_: self.expedition.toggle())
        self.prices_btn = pbtn = Gtk.Button(label=T("Prices"))
        pbtn.add_css_class("link")
        pbtn.add_css_class("v1")
        pbtn.set_vexpand(True)
        pbtn.connect("clicked", lambda *_: self.toggle_item_prices())
        self.show_item_prices()

        # three layers in the same place, they cross-fade: "market" (links, run panel, regex,
        # prices), "guide" (the zone guide of the campaign) and "chart" (price history)
        self.layers = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220)
        self.layers.set_hexpand(True)
        market = Gtk.Box(spacing=7)
        self.layer_boxes = {"market": market, "guide": self.build_guide(), "chart": self.build_chart(),
                            "top": Gtk.Box(spacing=7)}
        for name, box in self.layer_boxes.items():
            self.layers.add_named(box, name)
        root.append(self.layers)
        self.layers.add_controller(self.layers_rclick)

        # the link plaques: one element each (filled per game by render_game)
        self.link_buttons = {}
        for lid in elements.LINK_ORDER:
            self.link_button("link:" + lid)

        # run panel: area, run timer, deaths, session, links for the area (from the game's Client.txt)
        self.runbox = rb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        rb.add_css_class("runcard")
        rb.set_hexpand(False)
        top = Gtk.Box(spacing=6)
        self.run_zone = Gtk.Label(xalign=0)
        self.run_zone.add_css_class("run-zone")
        self.run_zone.set_ellipsize(3)
        self.run_zone.set_hexpand(True)
        self.run_level = Gtk.Label(xalign=1)
        self.run_level.add_css_class("run-level")
        top.append(self.run_zone)
        top.append(self.run_level)
        mid = Gtk.Box(spacing=6)
        mid.set_vexpand(True)
        self.run_time = Gtk.Label(xalign=0)
        self.run_time.add_css_class("run-time")
        self.run_time.set_hexpand(True)
        self.run_deaths = Gtk.Label(xalign=1)
        self.run_deaths.add_css_class("run-deaths")
        mid.append(self.run_time)
        mid.append(self.run_deaths)
        self.run_info = Gtk.Label(xalign=0)
        self.run_info.add_css_class("status")
        self.run_info.set_ellipsize(3)
        self.run_actions = Gtk.Box(spacing=4)
        for w in (top, mid, self.run_info, self.run_actions):
            rb.append(w)
        market.append(rb)

        # regex clipboard (narrow: header with "+", up to nine entries)
        self.rbox = rbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rbox.set_hexpand(False)
        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        hl = Gtk.Label(label="Regex", xalign=0)
        hl.add_css_class("status")
        hl.set_hexpand(True)
        hl.set_tooltip_text(T("Click an entry to copy it, right-click to edit or delete it"))
        self.regex_add = add = Gtk.Button(label=T("+ paste"))
        add.add_css_class("range")
        add.set_tooltip_text(T("Copy a regex on {site}, then click here", site=self.regex_site()))
        add.connect("clicked", self.on_regex_add)
        head.append(hl)
        head.append(add)
        self.regex_grid = Gtk.Grid(row_spacing=5, column_spacing=5, row_homogeneous=True,
                                   column_homogeneous=True)
        self.regex_grid.set_vexpand(True)
        rbox.append(head)
        rbox.append(self.regex_grid)
        market.append(rbox)

        # rates column
        # all currencies: a grid of RATE_ROWS rows that scrolls sideways (wheel scrolls too)
        self.rates_box = Gtk.Grid(row_spacing=3, column_spacing=4, row_homogeneous=True,
                                  column_homogeneous=True)
        self.rates_scroll = sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        sc.set_propagate_natural_width(False)  # exactly rate_cols cards wide, no cut-off column
        sc.set_hexpand(False)  # the cards' stretching labels must not make the scroller take spare room
        sc.set_child(self.rates_box)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        wheel.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def on_wheel(_c, _dx, dy):
            adj = sc.get_hadjustment()
            adj.set_value(adj.get_value() + dy * self.rate_card_w)
            return True

        wheel.connect("scroll", on_wheel)
        sc.add_controller(wheel)
        market.append(sc)

        # what rose most: sideways like the price cards; it asks for no width of its own, it takes the links'
        self.rising, self.link_stack, self.link_layer = False, None, "market"
        self.rise_box = Gtk.Grid(row_spacing=3, column_spacing=4, row_homogeneous=True, column_homogeneous=True)
        self.rise_scroll = rs = Gtk.ScrolledWindow()
        rs.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        rs.set_propagate_natural_width(False)
        rs.set_child(self.rise_box)
        side = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        side.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def on_side(_c, _dx, dy):
            adj = rs.get_hadjustment()
            adj.set_value(adj.get_value() + dy * self.rate_card_w)
            return True

        side.connect("scroll", on_side)
        rs.add_controller(side)
        self.rise_btn = Gtk.Button()
        self.rise_label = Gtk.Label(justify=Gtk.Justification.CENTER)
        self.rise_btn.set_child(self.rise_label)
        self.rise_btn.add_css_class("link")
        self.rise_btn.add_css_class("v1")
        self.rise_btn.set_vexpand(True)
        self.rise_btn.connect("clicked", self.toggle_rising)
        self.show_rising(False)

        # the buttons, one element each: Chart, what rose most, the rates' time, refresh, settings, hide, quit
        chart_btn = Gtk.Button()
        chart_lbl = Gtk.Label(label=T("Chart\n▸"), justify=Gtk.Justification.CENTER)
        chart_btn.set_child(chart_lbl)
        chart_btn.add_css_class("link")
        chart_btn.add_css_class("v1")
        chart_btn.set_vexpand(True)
        chart_btn.set_tooltip_text(T("Price history of the selected currency (or click a price card)"))
        chart_btn.connect("clicked", lambda *_: self.show_layer(self.layer_of("chart", "rates") or "chart"))
        top_btn = Gtk.Button()
        top_btn.set_child(Gtk.Label(label=T("Top 30"), justify=Gtk.Justification.CENTER))
        top_btn.add_css_class("link")
        top_btn.add_css_class("v1")
        top_btn.set_vexpand(True)
        top_btn.set_tooltip_text(T("Price histories of the 30 items that rose most in 1, 3, 7 or 10 days"))
        top_btn.connect("clicked", lambda *_: self.show_layer(self.layer_of("tops") or "top"))
        self.status = Gtk.Label(label="", xalign=0.5, justify=Gtk.Justification.CENTER)
        self.status.set_wrap(True)
        self.status.set_wrap_mode(2)  # Pango.WrapMode.WORD_CHAR
        self.status.set_lines(2)
        self.status.set_ellipsize(3)  # never widen the bar
        self.status.set_max_width_chars(8)
        self.status.add_css_class("status")
        sb = self.small_button
        refresh = lambda *_: (self.refresh_rates(force=True), self.topview.refresh())  # noqa: E731
        main = lambda *_: self.show_layer("market")  # noqa: E731
        buttons = {
            "browser": tog, "tradetool": trade, "expedition": exped, "itemprices": pbtn,
            "go_chart": chart_btn, "go_rise": self.rise_btn, "go_top": top_btn, "status": self.status,
            "refresh": sb("⟳", T("Refresh the rates now"), refresh),
            "settings": sb("⚙", T("Settings: bar height, screen, font size, animations"), self.open_settings),
            "hide": sb("⤓", T(HIDE_TIP), lambda *_: self.set_bar_hidden(True)),
            "quit": sb("⏻", T(QUIT_TIP), lambda *_: self.quit()),
            "go_main_c": sb(T("◂ Main"), T("Back to the main layer"), main),
            "refresh_c": sb("⟳", T("Refresh the rates now"), refresh),
            "settings_c": sb("⚙", T("Settings"), self.open_settings),
            "go_main_t": sb(T("◂ Main"), T("Back to the main layer"), main),
            "refresh_t": sb("⟳", T("Refresh the prices now"), lambda *_: self.topview.load(force=True)),
            "guide_prev": sb("◀", T("Previous guide page"), lambda *_: self.guide_step(-1)),
            "guide_next": sb("▶", T("Next guide page"), lambda *_: self.guide_step(1)),
            "go_main_g": sb(T("Main"), T("Back to the main layer"), main),
            "settings_g": sb("⚙", T("Settings: zone guide, height, screen…"), self.open_settings),
            "hide_g": sb("⤓", T(HIDE_TIP), lambda *_: self.set_bar_hidden(True)),
            "quit_g": sb("⏻", T(QUIT_TIP), lambda *_: self.quit()),
        }
        for k in ("browser", "tradetool", "expedition", "itemprices"):
            buttons[k].add_css_class("tool")    # smaller type than the plaques of old: the market needs the room
        from .chatview import ChatView
        self.chatview = ChatView(self)
        from .topview import TopView
        self.topview = TopView(self)
        # every element by id (elements.py); apply_layout() puts them into their layers
        self.modules.update({"run": rb, "regex": rbox, "cinfo": self.cinfo, "rates": sc, "chart": self.chartbox,
                             "gzone": self.gzone, "gnow": self.g_now, "gnext": self.g_next,
                             "ginfo": self.g_info, "gspeed": self.gspeed, "twitch": self.chatview,
                             "tops": self.topview, "hold": self.topview.hold})
        self.modules.update(buttons)
        self.structure = None
        self.animated = [self.statue_l, self.statue_r]
        for n in (self.statue_l, self.statue_r):
            n.kick = self.kick_anim

    def link_button(self, eid):
        """The plaque of one link element (made once, filled by render_game)."""
        b = self.modules.get(eid)
        if b is None:
            b = Gtk.Button()
            b.add_css_class("link")
            b.set_hexpand(True)
            b.set_vexpand(True)
            b.link_url = None
            b.connect("clicked", lambda btn: btn.link_url and self.on_link(btn, btn.link_url))
            self.modules[eid] = b
        return b

    @staticmethod
    def small_button(label, tip, cb):
        b = Gtk.Button()
        # refresh and settings are drawn: the bundled Noto Serif has neither symbol, and on
        # Windows the font fallback does not find them either (empty boxes)
        b.set_child(SymbolIcon(SYMBOLS[label]) if label in SYMBOLS else Gtk.Label(label=label))
        b.add_css_class("range")
        b.set_tooltip_text(tip)
        b.connect("clicked", cb)
        return b

    def build_chart(self):
        """The chart layer: [currency card] | [price cards] | [chart] [ranges] (see DEFAULT_LAYOUT)."""
        box = Gtk.Box(spacing=7)

        # the selected currency: name, value, change, low/high in the shown range; back, refresh, settings
        c = self.cinfo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        c.add_css_class("runcard")
        c.set_hexpand(False)
        self.c_head = Gtk.Label(xalign=0)
        self.c_head.add_css_class("g-head")
        self.c_head.set_ellipsize(3)
        self.c_name = Gtk.Label(xalign=0)
        self.c_name.add_css_class("run-zone")
        self.c_name.set_ellipsize(3)
        vrow = Gtk.Box(spacing=6)
        vrow.set_vexpand(True)
        self.c_value = Gtk.Label(xalign=0)
        self.c_value.add_css_class("run-time")
        self.c_value.set_ellipsize(3)
        self.c_value.set_hexpand(True)
        self.c_change = Gtk.Label(xalign=1)
        vrow.append(self.c_value)
        vrow.append(self.c_change)
        self.c_range = Gtk.Label(xalign=0)
        self.c_range.add_css_class("run-level")
        self.c_range.set_ellipsize(3)
        for w in (self.c_head, self.c_name, vrow, self.c_range):  # (its buttons are elements of their own)
            c.append(w)
        box.append(c)

        # the chart, and the ranges beside it
        self.chartbox = cb = Gtk.Box(spacing=6)
        cb.set_hexpand(True)
        self.chart = Chart()
        cb.append(self.chart)
        ranges = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, homogeneous=True)
        first = None
        for label, days in (("3 d", 3), ("7 d", 7), ("14 d", 14), ("30 d", 30), ("All", 0)):
            b = Gtk.ToggleButton(label=T(label))
            b.add_css_class("range")
            b.set_tooltip_text(T("the whole league") if days == 0 else T("the last {days} days", days=days))
            if first:
                b.set_group(first)
            else:
                first = b
            if days == 30:
                b.set_active(True)
            b.connect("toggled", self.on_range, days)
            ranges.append(b)
        cb.append(ranges)
        box.append(cb)
        return box

    def build_guide(self):
        """The guide layer: [zone] | [now: route of this zone] | [next] | [zone facts] | [speedrun]."""
        box = Gtk.Box(spacing=7)

        def column(title_lbl):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.add_css_class("gcol")
            col.append(title_lbl)
            body = ColumnFlow()  # long pages fill the column side by side instead of scrolling
            col.append(body)
            col.body = body
            return col

        def head(text=""):
            lbl = Gtk.Label(label=text, xalign=0)
            lbl.add_css_class("g-head")
            lbl.set_ellipsize(3)
            return lbl

        small_button = self.small_button

        # zone card: act and page, zone, levels, zone timer, page buttons
        z = self.gzone = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        z.add_css_class("runcard")
        self.g_act = head()
        self.g_zone = Gtk.Label(xalign=0)
        self.g_zone.add_css_class("run-zone")
        self.g_zone.set_ellipsize(3)
        self.g_level = Gtk.Label(xalign=0)
        self.g_level.add_css_class("run-level")
        self.g_level.set_ellipsize(3)
        trow = Gtk.Box(spacing=6)
        trow.set_vexpand(True)
        self.g_time = Gtk.Label(xalign=0)
        self.g_time.add_css_class("run-time")
        self.g_time.set_hexpand(True)
        self.g_deaths = Gtk.Label(xalign=1)
        self.g_deaths.add_css_class("run-deaths")
        trow.append(self.g_time)
        trow.append(self.g_deaths)
        for w in (self.g_act, self.g_zone, self.g_level, trow):  # (its buttons are elements of their own)
            z.append(w)
        z.set_hexpand(False)  # the stretching "Market" button must not widen the card
        box.append(z)

        self.g_now = column(head(T("Now")))
        self.g_now.set_hexpand(True)
        self.g_now_head = self.g_now.get_first_child()
        box.append(self.g_now)
        self.g_next = column(head(T("Next")))
        self.g_next.add_css_class("g-dim")
        self.g_next_head = self.g_next.get_first_child()
        box.append(self.g_next)
        self.g_info = column(head(T("Zone")))
        self.g_info_head = self.g_info.get_first_child()
        box.append(self.g_info)

        # speedrun: campaign time, act time, splits
        s = self.gspeed = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        s.add_css_class("runcard")
        s.append(head(T("Speedrun · Campaign")))
        self.g_total = Gtk.Label(xalign=0)
        self.g_total.add_css_class("run-time")
        self.g_actline = Gtk.Label(xalign=0)
        self.g_actline.add_css_class("run-level")
        self.g_actline.set_ellipsize(3)
        self.g_splits = Gtk.Label(xalign=0, wrap=True)
        self.g_splits.add_css_class("status")
        self.g_splits.set_vexpand(True)
        self.g_splits.set_valign(Gtk.Align.START)
        for w in (self.g_total, self.g_actline, self.g_splits):
            s.append(w)
        s.set_hexpand(False)
        s.set_tooltip_text(T("Starts by itself when a new character enters the first zone. "
                             "Right-click: reset the speedrun"))
        box.append(s)
        return box

    # --- guide layer (data: Exile UI, see guide.py)
    def show_layer(self, name):
        if self.layers.get_visible_child_name() == name:
            return
        self.layers.set_visible_child_name(name)
        if name == self.layer_of("tops"):
            self.topview.open()
        if name == "guide":
            self.render_guide()
        elif name == "chart":
            self.render_chart_info()
        # the frieze puts its rosettes over the pilasters of the visible layer
        GLib.timeout_add(260, lambda: (self.frieze.queue_draw(), False)[1])
        if self.editing:
            self.edit_toolbar.sync()
            GLib.timeout_add(260, lambda: (self.edit_overlay.queue_draw(), False)[1])

    def guide_step(self, delta):
        if self.gsession is not None:
            self.gsession.step(delta)
            self.render_guide()

    def configure_guide(self):
        """Settings changed (mode, optional rewards, bandit)."""
        if self.gsession is not None:
            self.gsession.configure(self.config)
            self.render_guide()

    def auto_layer(self):
        """In the campaign the guide comes to the front, in hideout and maps the market."""
        if not self.config.get("guide_auto", True) or self.gsession is None or self.runlog is None:
            return
        area = self.runlog.area
        if area is None or self.layers.get_visible_child_name() in ("chart", "top") or self.editing:
            return  # chart and Top 30 stay until the user leaves it; the editor keeps its layer
        self.show_layer("guide" if self.gsession.is_campaign(area[0]) else "market")

    @staticmethod
    def fill(box, rows):
        """rows: [(kind, markup)] -> labels in box (old ones removed)."""
        if hasattr(box, "reset_fit"):
            box.reset_fit()  # new content: full type size again, first rows
        for child in (box.rows() if hasattr(box, "rows") else []):
            box.remove(child)
        child = None if hasattr(box, "rows") else box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt
        bullets = {"step": "◆ ", "optional": "+ ", "info": "i  ", "hint": "", "fact": "", "cue": ""}
        for kind, mk in rows:
            lbl = Gtk.Label(xalign=0, wrap=True)
            lbl.set_wrap_mode(2)  # Pango.WrapMode.WORD_CHAR
            b = bullets.get(kind, "")
            lbl.set_markup((f'<span foreground="#7d838b">{b}</span>' if b else "") + mk)
            lbl.add_css_class(f"g-{kind}")
            if kind == "hint":
                lbl.set_margin_start(14)
            box.append(lbl)

    def render_guide(self):
        """Fill the guide layer for the current page."""
        gs = self.gsession
        if gs is None:
            self.g_act.set_label(T("Zone guide"))
            self.g_zone.set_label(T("waiting for the game log"))
            self.g_level.set_label("")
            self.fill(self.g_now.body, [("info", T("The guide follows the zone changes in logs/Client.txt."))])
            for col in (self.g_next, self.g_info):
                self.fill(col.body, [])
            self.tick_guide()
            return
        if gs.uses_checklist():
            self.render_checklist(gs)
            return
        g, d = gs.guide, gs.data
        st = self.runlog
        page = g.page()
        here = st.area[0].lower() if st is not None and st.area else None
        act = d.pages[page][0] if page is not None else 0
        self.g_act.set_label(T("{act} · page {n}/{total}", act=d.act_name(act), n=g.pos + 1, total=len(g.route)))
        start = g.starts[g.pos] if g.route else None
        info = self.guide_zone_card(gs, here, start)
        # now / next
        target = g.targets[g.pos] if g.route else None
        self.g_now_head.set_label(T("Now · {zone}", zone=d.area_name(start)) if start else T("Now"))
        rows = g.render(page, act)
        if here and here not in d.areas and gs.is_campaign(here):
            rows = [("info", T("The guide does not know this zone yet (new game version?). "
                               "It shows the last known page."))] + rows
        self.fill(self.g_now.body, rows)
        nxt = g.page(1)
        self.g_next_head.set_label(T("Next · {zone}", zone=d.area_name(target)) if target else T("Next"))
        self.fill(self.g_next.body, g.render(nxt, act) if nxt is not None else [])
        # zone facts
        char_class = st.char_class if st is not None else None
        f = g.facts(page, char_class)
        rows = self.reward_rows(f)
        for quest, gems, vendor in f["quests"]:
            if gems:
                rows.append(("fact", f'<span foreground="#8e939a">{GLib.markup_escape_text(quest)}</span>  '
                             f'<span foreground="{guide.GEM}">{T("{n} gems to choose from", n=len(gems))}</span>'
                             + (f' · <span foreground="#9fb6cf">{T("{n} at the vendor", n=len(vendor))}</span>' if vendor else "")))
            else:
                rows.append(("fact", f'<span foreground="#8e939a">{GLib.markup_escape_text(quest)}</span>  '
                             + GLib.markup_escape_text(T("gem reward (class known after the first level-up)"))))
        self.finish_zone_facts(info, rows)
        tips = [f"{q}: " + ", ".join(gems) for q, gems, _v in f["quests"] if gems]
        self.g_info.set_tooltip_text("\n".join(tips) if tips else None)
        self.tick_guide()

    def render_checklist(self, gs):
        """The guide layer from domistae's PoE 2 checklist: one zone block per page."""
        cl, d = gs.checklist, gs.data
        st = self.runlog
        here = st.area[0].lower() if st is not None and st.area else None
        block, nxt = cl.block(), cl.block(1)
        act = block["act"] if block else 0
        self.g_act.set_label(T("{act} · zone {n}/{total}", act=d.act_name(act), n=cl.pos + 1, total=len(cl.data.blocks)))
        # inside the block's zones (a block can have several) the card shows where you are
        info = self.guide_zone_card(gs, here, here if block and here in block["codes"] else cl.zone_code(block))
        league = self.league_name()
        self.g_now_head.set_label(T("Now · {zone}", zone=block['name']) if block else T("Now"))
        rows = cl.render(block, league)
        if block and block["lvl"]:
            names = {"WAYPOINT": "Waypoint", "TOWN": "Town", "HUB TOWN": "Hub town", "MAP": "Map"}
            flags = " · ".join(T(names[f]) if f in names else f for f in block["flags"] if "?" not in f)
            rows.append(("hint", GLib.markup_escape_text(block["lvl"] + (f" · {flags}" if flags else ""))))
        self.fill(self.g_now.body, rows)
        self.g_next_head.set_label(T("Next · {zone}", zone=nxt['name']) if nxt else T("Next"))
        self.fill(self.g_next.body, cl.render(nxt, league) if nxt else [])
        rows = self.reward_rows(cl.facts(block))
        self.finish_zone_facts(info, rows)
        self.g_info.set_tooltip_text(T("Route: domistae's PoE2 Guide (poe2-leveling, MIT) for Acts 1–4, PoE Bar's own pages for Acts 5–6 (1.0).\n"
                                       "Settings → Guide route switches to Exile UI's compass route."))
        self.tick_guide()

    @staticmethod
    def reward_rows(f):
        rows = []
        if f["rewards"]:
            chips = [f'<span foreground="{col}">{GLib.markup_escape_text(label)}{" ×" + str(n) if n > 1 else ""}</span>'
                     + (f' <span foreground="#7d838b">{T("(opt.)")}</span>' if opt else "")
                     for label, col, n, opt in f["rewards"]]
            rows.append(("fact", f'<span foreground="#8e939a">{T("Rewards")}</span>  ' + " · ".join(chips)))
        if f["bosses"]:
            rows.append(("fact", f'<span foreground="#8e939a">{T("Bosses")}</span>  <span foreground="#e8806e">'
                         + GLib.markup_escape_text(", ".join(f["bosses"])) + "</span>"))
        return rows

    def finish_zone_facts(self, info, rows):
        recipe = info.get("recipe")
        if recipe:
            rows.append(("fact", f'<span foreground="#8e939a">{T("Crafting")}</span>  <span foreground="#b7a4e0">'
                         f'{GLib.markup_escape_text(recipe)}</span>'))
        if not rows:
            rows.append(("fact", f'<span foreground="#7d838b">{T("no special rewards on this page")}</span>'))
        self.fill(self.g_info.body, rows)
        self.g_info_head.set_label(T("Zone · {act}", act=self.gsession.data.act_name(info['act'])) if info else T("Zone"))

    def guide_zone_card(self, gs, here, start):
        """Zone name and levels on the guide's zone card; returns the zone's area info."""
        d, st = gs.data, self.runlog
        zone_code = here if here in d.areas else start
        info = d.areas.get(zone_code or "", {})
        self.g_zone.set_label(info.get("name") or (st.zone if st is not None and st.zone else "–"))
        if here and start and here != start and here in d.areas:
            self.g_zone.set_tooltip_text(T("The guide is at {zone}. ◀ ▶ turn the pages by hand.",
                                           zone=d.area_name(start)))
        else:
            self.g_zone.set_tooltip_text(None)
        # levels: area level, recommendation (enter | you | leave), experience range in PoE 1
        lvl = st.area[1] if st is not None and st.area and st.area[0].lower() == zone_code else info.get("lvl")
        me = st.level if st is not None else None
        parts, cls = [], None
        if lvl:
            parts.append(T("Level {lvl}", lvl=lvl))
        if info.get("rec"):
            lo, hi = info["rec"][0], info["rec"][-1]
            parts.append(T("rec. {lo} | {me} | {hi}", lo=lo, me=me or "?", hi=hi))
            try:
                if me is not None:
                    cls = "xp-ok" if float(lo.rstrip("+")) - 1 <= me else "xp-off"
            except ValueError:
                pass
        elif lvl and me and gs.game == "poe1":
            cls = "xp-ok" if abs(lvl - me) <= gamelog.xp_range(me) else "xp-off"
            parts.append(T("you {me}", me=me))
        self.g_level.set_label(" · ".join(parts))
        for c in ("xp-ok", "xp-off"):
            self.g_level.remove_css_class(c)
        if cls:
            self.g_level.add_css_class(cls)
        return info

    def tick_guide(self):
        """Every second while the guide is shown: zone timer and speedrun."""
        st, gs = self.runlog, self.gsession
        now = time.time()
        run = st.run if st is not None else None
        self.g_time.set_label(gamelog.fmt_duration(run.total(now)) if run else "––:––")
        self.show_deaths(self.g_deaths)
        if gs is None:
            self.g_total.set_label("––:––")
            self.g_actline.set_label("")
            self.g_splits.set_label("")
            return
        sr, d = gs.speedrun, gs.data
        if not sr.s.get("start"):
            self.g_total.set_label("––:––")
            self.g_actline.set_label(T("starts with a new character"))
            self.g_splits.set_label(T("in {zone}", zone=d.area_name(guide.FIRST_AREA[gs.game])))
            return
        self.g_total.set_label(guide.fmt_time(sr.total(now)))
        act = sr.s.get("act", 0)
        best = sr.s.get("best", {}).get(str(act))
        line = f"{d.act_name(act)} · {guide.fmt_time(sr.act_time(now))}"
        if sr.s.get("done"):
            line = T("Campaign done")
        elif best:
            line += T("  (Best {t})", t=guide.fmt_time(best))
        self.g_actline.set_label(line)
        if sr.active_since is None and not sr.s.get("done"):
            self.g_actline.set_label(line + T(" · paused"))
        names = guide.ACT_SHORT[gs.game]
        splits = [f"{names[a] if a < len(names) else a + 1} {guide.fmt_time(sec)}"
                  + (f" ({guide.fmt_delta(dl)})" if dl is not None else "") for a, sec, dl in sr.splits()]
        self.g_splits.set_label(" · ".join(splits[-6:]))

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
        # demo: pretend the game runs (POEBAR_DEMO_PID: an X11 test window that stands in for it)
        demo_pid = int(os.environ.get("POEBAR_DEMO_PID") or os.getpid())
        found, exe, launcher = (self.demo, [demo_pid], []) if self.demo else detect_game()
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
        if det != self.detected:
            self.start_gamelog(det, exe)  # follow this game's Client.txt (or stop following)
        started = det is not None and self.detected is None
        self.detected = det
        if started and edition.WINDOWS and not self.game_src:
            self.game_fixes = 0
            GLib.timeout_add(1500, lambda: (self.fit_game_window(), False)[1])  # once the bar is placed
            self.game_src = GLib.timeout_add_seconds(2, self.fit_game_window)
        if started and self.layout.name == "dock" and not self.screen_src:
            self.track_game_screen()  # dock on the game's screen, and follow it while it runs
            self.screen_src = GLib.timeout_add_seconds(3, self.track_game_screen)
        g = self.current_game()
        if g != self.game or changed:
            self.game = g
            self.config["last_game"] = g
            save_json(self.config_path, self.config)
            self.render_game()
            self.refresh_rates()
        if self.tray and (det is not None) != getattr(self, "tray_game", None):
            self.tray_game = det is not None
            self.update_tray()
        self.update_visible()
        return True

    def update_visible(self):
        """Show the bar while a game runs (or when asked to from the tray), unless it is hidden."""
        visible = (self.detected is not None or self.force_show) and not self.bar_hidden
        if visible != self.win.get_visible():
            self.win.set_visible(visible)
            self.chatview.update()
            if visible:
                self.kick_anim()
                self.refresh_rates()  # only fetches if the cached rates are older than 10 min
            self.update_tray()  # its hide / show entry
        self.mini.update()
        self.expedition.update()
        self.itemprices.update()

    def toggle_item_prices(self):
        """The price check (the game's windows, a remnant's list) on or off: button over the game or in
        the bar, tray, hotkey."""
        self.itemprices.toggle()
        self.expedition.switched()
        self.show_item_prices()
        self.update_tray()

    def set_ritual_plan(self, on):
        """The advice in a Ritual window: what to defer, what to buy (ritualplan.py)."""
        self.config["ritual_plan"] = bool(on)
        self.save_config()
        self.itemprices.refresh()
        self.update_tray()

    def set_price_switch(self, on):
        """Tray: the button over the game that starts and stops the price check, shown or not."""
        self.config["price_switch"] = bool(on)
        self.save_config()
        self.itemprices.update()
        self.update_tray()

    def show_item_prices(self):
        """The button says whether they are on."""
        why = self.itemprices.supported()
        on = self.itemprices.on() and not why
        (self.prices_btn.remove_css_class if on else self.prices_btn.add_css_class)("off")
        self.prices_btn.set_tooltip_text(
            T("Not available here: {what} is missing", what=why) if why else
            T("Prices in the stash, inventory, Ritual, at merchants and beside a remnant: on. Click: switch off") if on else
            T("Prices in the stash, inventory, Ritual, at merchants and beside a remnant: off. Click: switch on"))

    def regex_site(self):
        """Where the regex clipboard's searches come from: poe.re for PoE 1, Renly's Tools for PoE 2."""
        return "renlys.tools" if self.game == "poe2" else "poe.re"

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
        # the link plaques of this game, and your own links (new ones get their element)
        before = set(self.MODULES)
        self.refresh_elements()
        for i, (eid, (label, url, tip)) in enumerate(self.game_links(g).items()):
            b = self.link_button(eid)
            tiles = self.config.get("link_icons", True)
            b.set_child(self.site_label(label, url, icon_only=tiles))
            for v in range(4):
                b.remove_css_class(f"v{v}")
            b.add_css_class(f"v{i % 4}")
            (b.add_css_class if tiles else b.remove_css_class)("link-tile")
            b.link_url = url
            b.set_tooltip_text((label + ("\n" + tip if tip else "")) if tiles else (tip or None))
        if set(self.MODULES) != before and self.win is not None:
            self.structure = None  # an own link more or less: place the elements again
            GLib.idle_add(lambda: (self.apply_tier(force=False), False)[1])
        name = TRADE_TOOLS[g][0]
        self.trade_btn.set_tooltip_text(T("Start {name} (price check overlay for {game})", name=name, game=GAMES[g]['name']))
        self.selected_id = self.picked = None
        if g != "poe2" and self.layers.get_visible_child_name() == "top":
            self.show_layer("market")
        self.render_rates()
        self.render_regex()

    def site_label(self, label, url, icon_only=False):
        """Button content: the site's icon (once it is cached) and the name; icon_only: the icon alone,
        the name's first letters until the icon is there.

        Icons that are not cached yet are fetched in the background; site_icons_arrived
        then puts them into the buttons that are still shown.
        """
        box = Gtk.Box(spacing=6)
        box.set_halign(Gtk.Align.CENTER)
        box.icon_only = icon_only
        short = "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", label))[:3] or label[:2]
        lbl = SlackLabel(label=short if icon_only else label)
        lbl.set_ellipsize(3)  # Pango.EllipsizeMode.END: long names never widen the bar
        box.append(lbl)
        if self.config.get("site_icons", True):
            self.site_boxes = [(bx, u) for bx, u in self.site_boxes if bx.get_parent() is not None]
            self.site_boxes.append((box, url))
            self.put_site_icon(box, url)
        return box

    def put_site_icon(self, box, url):
        if isinstance(box.get_first_child(), Gtk.Image):
            return
        if callable(url):
            url = url(self.league_name())
        path = favicons.cached(url)
        if path is None:
            self.fetch_site_icon(url)
            return
        if not path:
            return
        try:
            tex = Gdk.Texture.new_for_pixbuf(GdkPixbuf.Pixbuf.new_from_file(path))
        except Exception:
            return
        img = Gtk.Image.new_from_paintable(tex)
        img.add_css_class("site-icon")
        img.set_valign(Gtk.Align.CENTER)
        if getattr(box, "icon_only", False):    # the letters give way to the icon
            while (child := box.get_first_child()) is not None:
                box.remove(child)
        box.prepend(img)

    def fetch_site_icon(self, url):
        """Queue url for the icon worker (one thread, one site after the other)."""
        def work():
            while True:
                with self.site_lock:
                    todo = [u for u in self.site_queue if u not in self.site_done]
                    if not todo:
                        self.site_worker = None
                        return
                    u = todo[0]
                    self.site_done.add(u)
                if favicons.fetch(u):
                    GLib.idle_add(self.site_icons_arrived)

        with self.site_lock:
            if url in self.site_queue:
                return
            self.site_queue.append(url)
            if self.site_worker is None:
                self.site_worker = threading.Thread(target=work, daemon=True)
                self.site_worker.start()

    def site_icons_arrived(self):
        self.site_boxes = [(bx, u) for bx, u in self.site_boxes if bx.get_parent() is not None]
        for box, url in self.site_boxes:
            self.put_site_icon(box, url)
        return False

    def set_site_icons(self, on):
        self.config["site_icons"] = bool(on)
        self.save_config()
        self.site_boxes = []
        if self.win is not None:  # AppImage: the settings may be open while no game runs
            self.render_game()
            self.render_run()

    def on_link(self, _b, url):
        if callable(url):
            url = url(self.league_name())
        if (not edition.over_game() or self.config.get("browser", "overlay") != "overlay"
                or edition.WINDOWS and not (self.browser_win and self.detected and self.open_overlay(url))):
            try:
                Gio.AppInfo.launch_default_for_uri(url, None)
            except Exception as e:
                self.status.set_label(T("Could not open the link: {error}", error=e))
            return
        if not edition.WINDOWS:
            self.open_overlay(url)

    def open_external(self, url):
        """A web link handed over by a trade tool: open it like a link button of the bar."""
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            return
        if self.win is None:  # not set up yet: no overlay to put it in
            try:
                Gio.AppInfo.launch_default_for_uri(url, None)
            except Exception:
                pass
            return
        self.on_link(None, url)

    def on_trade_tool(self, _b):
        """Start the game's trade tool; config "trade_tool_poe1"/"trade_tool_poe2" overrides the command."""
        name, default = TRADE_TOOLS[self.game]
        if edition.WINDOWS and not self.config.get(f"trade_tool_{self.game}"):
            self.start_installed(name)
            return
        cmd = self.config.get(f"trade_tool_{self.game}") or default
        args = cmd.split() if isinstance(cmd, str) else list(cmd)
        exe = os.path.basename(args[0])
        if not edition.WINDOWS and subprocess.run(["pgrep", "-x", exe[:15]],
                                                  stdout=subprocess.DEVNULL).returncode == 0:
            self.status.set_label(T("{name} is already running", name=name))
            return
        try:
            subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True,
                             env={**os.environ, **TRADE_TOOL_ENV,
                                  "PATH": SHIM_DIR + os.pathsep + os.environ.get("PATH", "")})
            self.status.set_label(T("{name} started", name=name))
        except FileNotFoundError:
            self.status.set_label(T("{name} is not installed ({cmd})", name=name, cmd=args[0]))
        except Exception as e:
            self.status.set_label(T("Could not start {name}: {error}", name=name, error=e))

    def start_installed(self, name):
        """Windows: start a program by its entry in the start menu, wherever it was installed."""
        from . import win32
        if any(exe.lower() == name.lower() + ".exe" for _pid, exe in win32.processes()):
            self.status.set_label(T("{name} is already running", name=name))
            return
        link = win32.start_menu_entry(name)
        if link is None:
            self.status.set_label(T("{name} is not installed ({cmd})", name=name, cmd=T("start menu")))
            return
        try:
            os.startfile(link)
            self.status.set_label(T("{name} started", name=name))
        except OSError as e:
            self.status.set_label(T("Could not start {name}: {error}", name=name, error=e))

    # --- overlay browser (own Firefox profile, placed by the KWin script; Windows: winbrowser.py)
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
        if edition.WINDOWS:
            try:
                return self.browser_win.open(url)
            except OSError as e:
                print(f"poe-bar: browser over the game: {e}", flush=True)
                return False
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
            self.status.set_label(T("Could not start Firefox: {error}", error=e))
            return
        if running:
            GLib.timeout_add(700, lambda: (self.layout.invoke("show"), False)[1])

    def close_overlay(self):
        if edition.WINDOWS:
            if self.browser_win is not None and self.browser_win.pids:
                self.browser_win.close()
                GLib.timeout_add_seconds(3, lambda: (self.browser_win.end(), False)[1])
            return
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
        if edition.WINDOWS:
            if self.browser_win is not None:
                self.browser_win.toggle()
            return
        if not self.overlay_running():
            return
        self.layout.invoke("toggle")

    # --- run panel (the game's own log file, read only; see gamelog.py)
    def start_gamelog(self, game, pids=()):
        """Follow Client.txt of this game; game None (or the setting off) stops following."""
        if self.gsession is not None and game != self.gsession.game:
            self.gsession.pause(time.time())  # the game was closed: the speedrun timer stops here
        self.stop_gamelog()
        if game and self.config.get("game_log", True):
            path = gamelog.find_log(game, pids, self.config.get(f"client_log_{game}"))
            self.mode_cfg = gamelog.game_config(game, path)
            self.mode_seen = None
            self.check_display_mode()
            if path:
                try:
                    self.gsession = guide.GuideSession(game, self.config)
                except Exception as e:
                    print(f"poe-bar: zone guide not available: {e}")
                    self.gsession = None
                self.runlog = gamelog.LogState(game)
                self.follower = gamelog.Follower(path, self.runlog, self.on_gamelog)
                try:
                    self.follower.start()
                except Exception as e:
                    print(f"poe-bar: cannot read {path}: {e}")
                    self.follower = self.runlog = self.gsession = None
            self.run_src = GLib.timeout_add_seconds(1, self.tick_run)
        self.run_game = game
        if self.win is not None:
            self.render_run()
            self.render_guide()
            if game is None:
                self.show_layer("market")
            else:
                self.auto_layer()

    def check_display_mode(self):
        """Fullscreen and borderless fullscreen make the game cover the bar: say so in the run panel.

        Read from the game's own settings file (read only) when it changes; called at the
        game's start and every second with the run timer."""
        path = self.mode_cfg if self.detected else None
        try:
            mtime = os.path.getmtime(path) if path else None
        except OSError:
            mtime = None
        if self.mode_seen is not None and self.mode_seen[0] == mtime:
            return
        mode = gamelog.display_mode(path) if mtime else None
        self.mode_seen = (mtime, mode)
        names = {"fullscreen": "Fullscreen", "borderless": "Windowed Fullscreen"}
        self.mode_warning = names.get(mode)
        if self.win is not None:
            self.run_info.set_tooltip_text(
                T("The game's display mode is {mode}, so the game covers the bar.\n"
                  "In the game: Options → Graphics → Display Mode: Windowed. PoE Bar then puts the game "
                  "above the bar, without a border.", mode=self.mode_warning) if self.mode_warning else None)
            if self.mode_warning:
                self.run_info.add_css_class("warn")
            else:
                self.run_info.remove_css_class("warn")

    def stop_gamelog(self):
        if self.follower is not None:
            self.follower.stop()
        if self.run_src:
            GLib.source_remove(self.run_src)
        self.follower = self.runlog = self.run_src = self.gsession = None

    def set_game_log(self, on):
        """Settings switch: read the game log or not."""
        self.config["game_log"] = bool(on)
        self.save_config()
        self.apply_tier(force=True)
        self.start_gamelog(self.detected, self.watch_pids)

    def on_gamelog(self, changes, replay):
        if self.gsession is not None and self.runlog is not None:
            self.gsession.feed(self.runlog, live=not replay)
        if self.win is None:
            return
        self.render_run()
        if changes & {"area", "zone", "level", "session"}:
            self.render_guide()
        if "area" in changes and not replay:
            self.auto_layer()

    def render_run(self):
        """Rebuild the run panel after something changed in the log."""
        st = self.runlog
        game = getattr(self, "run_game", None) or self.game
        for lbl in (self.run_level, self.run_time):
            for c in ("xp-ok", "xp-off", "paused"):
                lbl.remove_css_class(c)
        child = self.run_actions.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.run_actions.remove(child)
            child = nxt
        self.runbox.set_tooltip_text(None)
        if st is None:
            self.mini.update()  # nothing to time any more
            self.run_zone.set_label(T("Game log"))
            self.run_level.set_label("")
            self.run_time.set_label("––:––")
            self.run_deaths.set_label("")
            self.run_info.set_label(T("Client.txt not found") if self.detected else T("waiting for the game"))
            self.runbox.set_tooltip_text(
                "Area, map timer and deaths come from logs/Client.txt in the game folder.\n"
                f"If the game is elsewhere, set \"client_log_{game}\" in config.json.")
            return
        area = st.area
        if area is None:
            self.run_zone.set_label(T("Waiting for an area change"))
            self.run_level.set_label("")
        else:
            code, lvl, kind = area
            name = st.zone or (self.gsession.data.area_name(code) if self.gsession is not None else code)
            self.run_zone.set_label(name)
            self.run_zone.set_tooltip_text(f"{name}  ({code})")
            self.run_level.set_label(T("Level {lvl}", lvl=lvl))
            tip = T("Area level {lvl}", lvl=lvl)
            if st.level:
                tip += "\n" + T("{me} ({cls}): Level {lvl}", me=st.me, cls=st.char_class, lvl=st.level)
                if game == "poe1" and kind not in ("town", "hideout"):
                    r = gamelog.xp_range(st.level)
                    ok = abs(lvl - st.level) <= r
                    self.run_level.add_css_class("xp-ok" if ok else "xp-off")
                    tip += "\n" + (T("full experience within ±{r} levels", r=r) if ok else
                                    T("more than ±{r} levels apart: less experience", r=r))
            self.run_level.set_tooltip_text(tip)
        self.show_deaths(self.run_deaths)
        self.tick_run()
        # the guide layer, then links for this area
        if self.gsession is not None:
            b = Gtk.Button(label=T("Guide ▸"))
            b.add_css_class("range")
            b.set_tooltip_text(T("Zone guide: route, rewards and speedrun timer for the campaign"))
            b.connect("clicked", lambda *_: self.show_layer("guide"))
            self.run_actions.append(b)
        if area is not None and area[2] not in ("town", "hideout"):
            links = [("Wiki", gamelog.wiki_url(game, st.zone or area[0]), T("This area in the wiki"))]
            if game == "poe1" and area[2] == "lab":
                links.append((T("Lab layout"), LAB_LAYOUT, T("Today's Labyrinth layout (poelab)")))
            for label, url, tip in links:
                b = Gtk.Button()
                b.set_child(self.site_label(label, url))
                b.add_css_class("range")
                b.set_tooltip_text(tip)
                b.connect("clicked", self.on_link, url)
                self.run_actions.append(b)

    def show_deaths(self, label):
        """The ☠ beside a run timer. In a map: the deaths in this map. In the campaign (and
        anywhere else) the session's deaths, because every zone is a run of its own there and
        a per-zone count would drop back to 0 at the next zone."""
        st = self.runlog
        run = st.run if st is not None else None
        if st is None or (run is None and not st.deaths):
            label.set_label("")
            label.set_tooltip_text(None)
            label.remove_css_class("dead")
            return
        per_map = run is not None and run.kind == "map"
        n = run.deaths if per_map else st.deaths
        label.set_label(f"☠ {n}")
        label.set_tooltip_text(T("Deaths in this map: {run} · this session: {session}", run=run.deaths, session=st.deaths)
                               if per_map else T("Deaths this session: {n}", n=st.deaths))
        if n:
            label.add_css_class("dead")
        else:
            label.remove_css_class("dead")

    def tick_run(self):
        """Once a second while a game runs: run timer and session line."""
        st = self.runlog
        if self.win is not None:
            self.expedition.update()  # also without a log: its watcher may have to start again
            self.itemprices.update()
        if st is None or self.win is None:
            return True
        now = time.time()
        run = st.run
        if run is None:
            self.run_time.set_label("––:––")
        else:
            self.run_time.set_label(gamelog.fmt_duration(run.total(now)))
            if run.active_since is None:
                self.run_time.add_css_class("paused")
            else:
                self.run_time.remove_css_class("paused")
        parts = []
        if st.session_start:
            mins = int(now - st.session_start) // 60
            parts.append(T("Session {h}:{m} h", h=mins // 60, m=f"{mins % 60:02d}") if mins >= 60
                         else T("Session {m} min", m=mins))
        n, avg = st.maps()
        if n:
            parts.append(T("{n} Maps" if n != 1 else "{n} Map", n=n) + (f" · Ø {gamelog.fmt_duration(avg)}" if avg else ""))
        if st.deaths:
            parts.append(f"☠ {st.deaths}")
        if run is not None and run.active_since is None and st.area and st.area[2] in ("town", "hideout"):
            parts.insert(0, T("paused"))
        self.check_display_mode()
        if self.mode_warning:  # the warning takes the line, the deaths stay
            parts = [T("⚠ Game in {mode}: set Display Mode to Windowed", mode=self.mode_warning)] + \
                    ([f"☠ {st.deaths}"] if st.deaths else [])
        self.run_info.set_label(" · ".join(parts))
        self.mini.update()
        if self.layers.get_visible_child_name() == "guide":
            self.tick_guide()
        return True

    def copy_text(self, text):
        val = GObject.Value()
        val.init(GObject.TYPE_STRING)
        val.set_string(text)
        self.win.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(val))

    # --- regex clipboard
    def regex_items(self):
        return self.config.setdefault(f"regex_{self.game}", [])

    def render_regex(self):
        self.regex_add.set_tooltip_text(T("Copy a regex on {site}, then click here", site=self.regex_site()))
        child = self.regex_grid.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.regex_grid.remove(child)
            child = nxt
        items = self.regex_items()
        if not items:
            site = self.regex_site()
            lbl = Gtk.Label(label=T("Empty.\nCopy a regex on {site},\nthen “+ paste”.", site=site))
            lbl.add_css_class("regex-empty")
            self.regex_grid.attach(lbl, 0, 0, 1, 1)
            return
        cols = 3 if len(items) > 6 else 2 if len(items) > 2 else 1
        for i, it in enumerate(items[:9]):
            b = Gtk.Button()
            lbl = Gtk.Label(label=it["name"])
            lbl.set_ellipsize(3)  # Pango.EllipsizeMode.END: long names never widen the panel
            b.set_child(lbl)
            b.add_css_class("regex")
            b.set_hexpand(True)
            b.set_tooltip_text(T("{regex}\n({n} characters)", regex=it['regex'], n=len(it['regex'])))
            b.connect("clicked", self.on_regex_copy, i)
            rc = Gtk.GestureClick(button=3)
            rc.connect("pressed", lambda _g, _n, _x, _y, idx=i: self.edit_regex(idx))
            b.add_controller(rc)
            self.regex_grid.attach(b, i % cols, i // cols, 1, 1)

    def on_regex_copy(self, btn, idx):
        items = self.regex_items()
        if idx >= len(items):
            return
        self.copy_text(items[idx]["regex"])
        name = items[idx]["name"]
        btn.get_child().set_label(T("✓ Copied"))
        btn.add_css_class("copied")

        def restore():
            btn.get_child().set_label(name)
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
        dlg = Gtk.Window(title=T("Edit regex"), transient_for=self.win, modal=True)
        dlg.set_default_size(760, -1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for m in (box.set_margin_start, box.set_margin_end, box.set_margin_top, box.set_margin_bottom):
            m(14)
        dlg.set_child(box)
        box.append(Gtk.Label(label=T("Name"), xalign=0))
        name = Gtk.Entry(text=item["name"], placeholder_text=T("e.g. good waystones / vendor movement speed"))
        box.append(name)
        box.append(Gtk.Label(label=T("Regex (paste from {site})", site=self.regex_site()), xalign=0))
        rx = Gtk.Entry(text=item["regex"], placeholder_text=T("Paste the regex here (Ctrl+V)"))
        box.append(rx)
        info = Gtk.Label(xalign=0)
        info.add_css_class("status")
        box.append(info)

        def upd(*_):
            n = len(rx.get_text())
            info.set_label(T("{n} / 250 characters", n=n) + (T("  – too long for the in-game search!") if n > 250 else ""))
            if n > 250:
                info.add_css_class("warn")
            else:
                info.remove_css_class("warn")

        rx.connect("changed", upd)
        upd()
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.END)
        if idx is not None:
            dele = Gtk.Button(label=T("Delete"))
            dele.add_css_class("destructive-action")

            def on_del(*_):
                del items[idx]
                save_json(self.config_path, self.config)
                self.render_regex()
                dlg.close()

            dele.connect("clicked", on_del)
            row.append(dele)
        cancel = Gtk.Button(label=T("Cancel"))
        cancel.connect("clicked", lambda *_: dlg.close())
        save = Gtk.Button(label=T("Save"))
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
        if cached and any("change3" not in s for s in cached.get("series", [])):
            force = self.win.get_visible()      # kept by an older version
        if cached and not force and not self.win.get_visible():
            return True  # no game running: no downloads, refresh again once the bar shows
        if cached and not force and time.time() - cached.get("fetched", 0) < REFRESH_SECONDS - 5:
            self.render_rates()
            return True
        self.status.set_label(T("updating…"))

        def work():
            try:
                self.economy.fetch(game)
                GLib.idle_add(self.on_rates_done, game, None)
            except Exception as e:
                err = str(e)
                if "CERTIFICATE_VERIFY_FAILED" in err:
                    err = "no CA certificates on this system (install ca-certificates)"
                GLib.idle_add(self.on_rates_done, game, err)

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
            lbl = Gtk.Label(label=T("No rates") if err else T("Loading rates…"), xalign=0)
            lbl.add_css_class("status")
            self.rates_box.attach(lbl, 0, 0, 1, 1)
            self.chart.set_series(None)
            self.status.set_label(T("Error: {error}", error=err) if err else "")
            self.render_chart_info()
            self.topview.rates_changed(err)
            return
        series = d["series"]
        ids = [x.get("id") for x in series]
        if self.selected_id not in ids:
            self.selected_id = ids[0]
        for idx, s in enumerate(series):
            self.rates_box.attach(self.rate_widget(s), idx // RATE_ROWS, idx % RATE_ROWS, 1, 1)
        self.fit_cards()
        self.render_rising()
        sel = self.picked or series[ids.index(self.selected_id)]
        self.chart.set_series(sel)
        if self.picked is None and (not sel.get("history") or sel.get("hist_kind") != HISTORY_KIND):
            self.load_history(sel)
        when = datetime.fromtimestamp(d.get("fetched", 0)).strftime("%H:%M")
        self.status.set_label(T("offline – {when}", when=when) if err else T("as of {when}", when=when))
        self.status.set_tooltip_text(T("Rates from poe.ninja, league {league}, fetched at {when}\n"
                                       "Requests to poe.ninja since start: {n}",
                                       league=d.get('league', '?'), when=when, n=self.economy.requests))
        self.rates_when = (f"offline – {when}" if err else f"as of {when}", d.get("league", ""))
        self.render_chart_info()
        self.topview.rates_changed()

    def load_history(self, s):
        """Fetch the history of one currency in the background: its days, and its hours if there are any."""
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
                try:
                    fine = self.economy.fetch_hourly(game, league, s["label"], unit, s["current"])
                except Exception:
                    fine = None  # the days are enough for a chart
                GLib.idle_add(self.on_history, game, sid, hist, unit if fine else hunit, fine)
            except Exception:
                GLib.idle_add(self.on_history, game, sid, None, None)

        threading.Thread(target=work, daemon=True).start()

    def on_history(self, game, sid, hist, unit, fine=None):
        self.loading.discard((game, sid))
        for s in (self.economy.data.get(game) or {}).get("series", []):
            if s.get("id") == sid and hist:
                s.update(history=hist, fine=fine, hist_kind=HISTORY_KIND, hist_unit=unit, hist_fetched=time.time())
                self.economy.save()
                if game == self.game and sid == self.selected_id and self.picked is None:
                    self.chart.set_series(s)
                    self.render_chart_info()
        return False

    def rate_widget(self, s, change=None, tip=None, on_click=None):
        """A price card; change and tip: another change than that of 7 days; on_click(s) instead of the bar's chart."""
        selected = s.get("id") == self.selected_id and self.picked is None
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
        ch = change7(s) if change is None else change
        if ch is not None:
            cls = "up" if ch > 0.5 else "down" if ch < -0.5 else "flat"
            c = Gtk.Label(label=f"{ch:+.1f} %")
            c.add_css_class(cls)
            c.set_tooltip_text(tip or T("Change in 7 days"))
            box.append(c)
        btn.set_child(box)
        btn.set_size_request(self.rate_card_w, -1)
        btn.set_tooltip_markup(rate_tooltip(s))
        if on_click:
            btn.connect("clicked", lambda *_a: on_click(s))
        else:
            btn.connect("clicked", self.on_select_series, s.get("id"))
        rc = Gtk.GestureClick(button=3)
        rc.connect("pressed", lambda *_a, name=s["label"]: self.on_link(None, wiki_url(self.game, name)))
        btn.add_controller(rc)
        return btn

    def on_select_series(self, _b, sid):
        """A price card: that currency in the chart, and the chart's layer to the front."""
        self.selected_id, self.picked = sid, None
        self.render_rates()
        layer = self.layer_of("chart", "cinfo")
        if layer:
            self.show_layer(layer)

    def open_market(self, toggle=True):
        """The market window over the game: made once, then shown again; the button closes it again too."""
        from .marketwindow import MarketWindow
        if getattr(self, "market_win", None) is None:
            self.market_win = MarketWindow(self)
        elif toggle and self.market_win.get_visible():
            self.market_win.hide()
            return
        self.market_win.open()

    def show_good(self, good, _g=None):
        """A tile of the Top 30: its history in the chart; a currency of the price cards with all it has."""
        for s in (self.economy.data.get(self.game) or {}).get("series", []):
            if s["label"] == good["label"]:
                self.on_select_series(None, s["id"])
                return
        self.picked = good
        self.render_rates()
        layer = self.layer_of("chart", "cinfo")
        if layer:
            self.show_layer(layer)

    def open_wiki(self, name):
        self.on_link(None, wiki_url(self.game, name))

    def on_range(self, btn, days):
        if btn.get_active():
            self.chart.set_days(days)
            self.render_chart_info()

    def selected_series(self):
        if self.picked is not None:
            return self.picked
        for s in (self.economy.data.get(self.game) or {}).get("series", []):
            if s.get("id") == self.selected_id:
                return s
        return None

    def render_chart_info(self):
        """The chart layer's card: the selected currency, its change, low and high in the shown range."""
        s = self.selected_series()
        when, league = getattr(self, "rates_when", ("", ""))
        self.c_head.set_label(" · ".join(x for x in (T("Price history"), league) if x))
        for cls in ("up", "down", "flat"):
            self.c_change.remove_css_class(cls)
        if s is None:
            self.c_name.set_label("–")
            self.c_value.set_label("")
            self.c_change.set_label("")
            self.c_range.set_label(when or T("Loading rates…"))
            return
        self.c_name.set_label(s["label"])
        self.c_name.set_tooltip_text(s["label"])
        self.c_value.set_label(f"{fmt(s['current'])} {s.get('unit', '')}")
        ch = change7(s)
        if ch is None:
            self.c_change.set_label("")
        else:
            self.c_change.set_label(f"{ch:+.1f} %")
            self.c_change.add_css_class("up" if ch > 0.5 else "down" if ch < -0.5 else "flat")
            self.c_change.set_tooltip_text(T("Change in 7 days"))
        pts = [p[1] for p in self.chart.points() if p and p[1] is not None]
        span = f"{self.chart.days} d" if self.chart.days else "league"
        if len(pts) >= 2:
            self.c_range.set_label(T("{span}: low {low} · high {high}", span=span, low=fmt(min(pts)), high=fmt(max(pts)))
                                  + (f"  ·  {when}" if when else ""))
        else:
            self.c_range.set_label((T("loading history…") if s.get("id") else "") + (f"  ·  {when}" if when else ""))


def full_kde():
    """The AppImage on KDE Plasma with X11 for the game (XWayland): KWin can place windows over the game.
    Off with "appimage_full": false in the config or POEBAR_APPIMAGE_FULL=0."""
    if os.environ.get("POEBAR_APPIMAGE_FULL") == "0" or not os.environ.get("DISPLAY"):
        return False
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            if json.load(f).get("appimage_full") is False:
                return False
    except (OSError, ValueError):
        pass
    from .layout.kwin import KWinLayout
    try:
        return KWinLayout.available()
    except Exception:
        return False


def reexec_for_dock():
    """Wayland without layer-shell (GNOME): start again through XWayland, where the
    bar can be an X11 dock window. Only once (POEBAR_REEXEC)."""
    import sys
    from .dock import backend, layer_shell
    if os.environ.get("POEBAR_REEXEC") or not os.environ.get("DISPLAY") or not Gtk.init_check():
        return
    if backend() == "wayland" and layer_shell() is None:
        env = dict(os.environ, GDK_BACKEND="x11", POEBAR_REEXEC="1")
        os.execve(sys.executable, [sys.executable] + sys.argv, env)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="poe-bar", description="Bar under Path of Exile 1/2: links, regex, currency rates.")
    ap.add_argument("--demo", choices=sorted(GAMES), help="show the bar as if this game were running")
    ap.add_argument("--config", default=CONFIG_PATH, help="config file (default: %(default)s)")
    ap.add_argument("--quit-after", type=int, default=0, metavar="SECONDS", help="quit automatically (for tests)")
    ap.add_argument("--layout", choices=["auto", "kwin", "dock", "none"],
                    help="window layout backend (default: config or auto; the AppImage edition: dock)")
    ap.add_argument("--edition", choices=["pc", "appimage", "windows"],
                    help="pc: KWin, overlay browser, trade tool; appimage: docks itself, tray icon; "
                         "windows: the same as an app bar (default: pc, appimage inside the AppImage, "
                         "windows on Windows)")
    ap.add_argument("--size", metavar="WxH", help="pretend the main display has this size (tests, screenshots)")
    ap.add_argument("--settings", action="store_true", help="open the settings window (in the running bar, if any)")
    ap.add_argument("--expedition", action="store_true",
                    help="show or hide the Expedition price list (bind it to a hotkey)")
    ap.add_argument("--prices", action="store_true",
                    help="PoE 2: start or stop the price check in the game (bind it to a hotkey)")
    ap.add_argument("--version", action="version", version=f"poe-bar {__version__}")
    args = ap.parse_args(argv)
    if args.edition:
        edition.set_edition(args.edition)
    if edition.is_appimage() and not edition.WINDOWS:
        if not args.edition and full_kde():
            # KDE Plasma: the AppImage runs like the source edition (KWin places bar, game and the windows
            # over the game: prices, Expedition, browser, trade tool, map timer); elsewhere it docks itself
            edition.set_edition("pc")
            print("poe-bar: KDE Plasma found: the AppImage runs with everything over the game", flush=True)
        else:
            reexec_for_dock()
    size = tuple(int(v) for v in args.size.lower().split("x")) if args.size else None
    app = PoeBar(args.config, args.demo, args.quit_after, args.layout, size)
    if args.expedition or args.prices:
        app.register(None)
        if app.get_is_remote():
            app.activate_action("expedition" if args.expedition else "item-prices", None)
            return 0
        print("poe-bar: start the bar first, then press the hotkey")
        return 1
    if args.settings:
        app.register(None)
        if app.get_is_remote():  # the bar already runs: let it open the window
            app.activate_action("settings", None)
            return 0
        app.settings_at_start = True
    return app.run(None)


if __name__ == "__main__":
    main()
