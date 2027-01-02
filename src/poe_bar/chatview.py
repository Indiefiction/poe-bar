"""The Twitch chat module (MODULES "twitch"): a read-only chat with 7TV, BTTV, FFZ and Twitch emotes.

A header (channel, connection) over a non-editable TextView. Per message: the time (optional),
role marks (● broadcaster, ◆ mod, ✦ vip, ★ sub), the name in its Twitch colour (lightened if too
dark for the dark ground) and the text, emotes as pictures in the line, sized to the text.
At most MAX_MESSAGES; deleted messages go, a timeout or ban takes that user's messages away.
It follows new messages; scrolled up, it stays there and shows "▼ new messages".
Animated emotes move on a shared clock while the chat is shown and animations are on (and not
in the calm theme); otherwise their first frame stands.
"""
import colorsys
import time
from collections import deque

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from . import emotes, twitch  # noqa: E402
from .gfx import ANIM  # noqa: E402
from .i18n import T  # noqa: E402

MAX_MESSAGES = 150
ROLE_MARKS = {"broadcaster": ("●", "#e05a5a"), "mod": ("◆", "#5fbf5f"), "vip": ("✦", "#e07ad8"),
              "sub": ("★", "#b39ddb")}
FALLBACK_COLOURS = ("#ff7f50", "#9acd32", "#1e90ff", "#daa520", "#ff69b4", "#5f9ea0", "#b22222", "#2e8b57")
EMOTE_PX = {"small": 20, "medium": 24, "large": 28}


def readable(hex_colour, login):
    """A name colour that reads on the dark ground: Twitch's, lightened if too dark."""
    c = (hex_colour or "").lstrip("#")
    if len(c) != 6:
        c = FALLBACK_COLOURS[sum(map(ord, login or "?")) % len(FALLBACK_COLOURS)].lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, lum, s = colorsys.rgb_to_hls(r, g, b)
    if lum < 0.55:
        lum = 0.55 + (lum * 0.25)
    r, g, b = colorsys.hls_to_rgb(h, lum, min(s, 0.9))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


class ChatView(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.app = app
        self.add_css_class("twitch-card")
        self.client = None
        self.channel = ""
        self.room_id = None
        self.store = emotes.EmoteStore()
        self.sets = {}        # {(provider, "global" | "channel"): {name: (key, url)}}
        self.names, self.urls = {}, {}
        self.messages = deque()  # {"id", "user_id", "login", "start", "end"}
        self.animated = set()    # EmotePaintables shown at the moment
        self.tick_src = None
        self.following = True    # at the newest message; only the user's own scrolling ends it
        self.auto_scroll = False

        head = Gtk.Box(spacing=6)
        self.title = Gtk.Label(xalign=0)
        self.title.add_css_class("twitch-title")
        self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.set_hexpand(True)
        self.state = Gtk.Label(xalign=1)
        self.state.add_css_class("twitch-state")
        self.state.set_ellipsize(Pango.EllipsizeMode.END)
        head.append(self.title)
        head.append(self.state)
        self.append(head)

        self.stack = Gtk.Stack()
        self.stack.set_vexpand(True)
        self.append(self.stack)
        # no channel yet: a hint and the way to the settings
        empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        empty.set_valign(Gtk.Align.CENTER)
        hint = Gtk.Label(label=T("No Twitch channel set."), wrap=True)
        hint.add_css_class("status")
        go = Gtk.Button(label=T("Set a channel…"))
        go.add_css_class("range")
        go.set_halign(Gtk.Align.CENTER)
        go.connect("clicked", lambda *_: self.app.open_settings(page="twitch"))
        empty.append(hint)
        empty.append(go)
        self.stack.add_named(empty, "empty")

        over = Gtk.Overlay()
        self.view = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.view.add_css_class("twitch-chat")
        self.view.set_left_margin(4)
        self.view.set_right_margin(4)
        self.view.set_pixels_below_lines(2)
        self.buf = self.view.get_buffer()
        self.buf.create_tag("time", foreground="#6c7178", scale=0.85)
        self.buf.create_tag("action", style=Pango.Style.ITALIC)
        self.buf.create_tag("text", foreground="#d7dbe0")
        self.buf.create_tag("name", weight=Pango.Weight.BOLD)
        self.colour_tags = {}
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_child(self.view)
        self.scroll.get_vadjustment().connect("value-changed", self.on_scrolled)
        over.set_child(self.scroll)
        self.more = Gtk.Button(label=T("▼ new messages"))
        self.more.add_css_class("twitch-more")
        self.more.set_halign(Gtk.Align.CENTER)
        self.more.set_valign(Gtk.Align.END)
        self.more.set_visible(False)
        self.more.connect("clicked", lambda *_: self.to_end())
        over.add_overlay(self.more)
        self.stack.add_named(over, "chat")
        self.connect("map", lambda *_: self.start_ticks())
        self.connect("unmap", lambda *_: self.stop_ticks())
        self.configure()

    # --- settings and connection
    def cfg(self, key, default=None):
        return self.app.config.get(key, default)

    def configure(self):
        """Channel, size and switches from the config (settings changed or start)."""
        for cls in ("twitch-small", "twitch-medium", "twitch-large"):
            self.view.remove_css_class(cls)
        self.view.add_css_class("twitch-" + self.size())
        channel = twitch.clean_channel(self.cfg("twitch_channel", ""))
        if channel != self.channel:
            self.channel = channel
            self.clear()
            self.room_id = None
            self.sets = {k: v for k, v in self.sets.items() if k[1] == "global"}
            self.rebuild_names()
        self.title.set_label(f"#{channel}" if channel else T("Twitch chat"))
        self.stack.set_visible_child_name("chat" if channel else "empty")
        self.rebuild_names()

    def size(self):
        s = self.cfg("twitch_font", "medium")
        return s if s in EMOTE_PX else "medium"

    def enabled_providers(self):
        return [p for p in emotes.PROVIDERS if self.cfg(f"twitch_{p}", True)]

    def should_run(self):
        return bool(self.channel) and bool(self.cfg("twitch_enabled", True)) and self.get_parent() is not None \
            and self.app.win.get_visible()

    def update(self):
        """Connect or disconnect as settings, layout and the bar's visibility say."""
        if self.should_run():
            if self.client is None or self.client.channel != self.channel:
                self.disconnect_chat()
                self.state.set_label(T("connecting…"))
                self.client = twitch.TwitchChat(self.channel, self.on_event, self.on_status, GLib.idle_add).start()
                self.load_sets(None)
        else:
            self.disconnect_chat()
            self.state.set_label(T("off") if self.channel else "")

    def disconnect_chat(self):
        if self.client is not None:
            self.client.stop()
            self.client = None

    def on_status(self, text):
        labels = {"connecting": T("connecting…"), "connected": T("live")}
        if text.startswith("offline"):
            self.state.set_label(T("offline, trying again"))
            self.state.set_tooltip_text(text)
        else:
            self.state.set_label(labels.get(text, text))
        return False

    # --- emote sets
    def load_sets(self, room_id):
        scope = "global" if room_id is None else "channel"
        if scope == "global" and any(k[1] == "global" for k in self.sets):
            return
        providers = list(emotes.PROVIDERS)

        def work():
            got = {(p, scope): emotes.fetch_sets(p, room_id) for p in providers}
            GLib.idle_add(self.sets_loaded, got, room_id)

        import threading
        threading.Thread(target=work, name="emote-sets", daemon=True).start()

    def sets_loaded(self, got, room_id):
        if room_id is not None and room_id != self.room_id:
            return False  # another channel by now
        self.sets.update(got)
        self.rebuild_names()
        return False

    def rebuild_names(self):
        self.names, self.urls = emotes.merge(self.sets, self.enabled_providers())

    # --- events
    def on_event(self, ev):
        k = ev["kind"]
        if k == "message":
            self.add_message(ev)
        elif k == "room":
            if ev["room_id"] != self.room_id:
                self.room_id = ev["room_id"]
                self.load_sets(self.room_id)
        elif k == "delete":
            self.remove(lambda m: m["id"] == ev["msg_id"])
        elif k == "clear_user":
            self.remove(lambda m: (ev["user_id"] and m["user_id"] == ev["user_id"]) or m["login"] == ev["login"])
        elif k == "clear":
            self.clear()
        return False

    def at_end(self):
        adj = self.scroll.get_vadjustment()
        return adj.get_value() >= adj.get_upper() - adj.get_page_size() - 8

    def add_message(self, ev):
        follow = self.following
        buf = self.buf
        end = buf.get_end_iter()
        start_mark = buf.create_mark(None, end, True)
        if self.cfg("twitch_time", False):
            buf.insert_with_tags_by_name(end, time.strftime("%H:%M ", time.localtime(ev["ts"])), "time")
        for role in ev["roles"]:
            mark, colour = ROLE_MARKS[role]
            buf.insert_with_tags(buf.get_end_iter(), mark + " ", self.colour_tag(colour))
        name_tag = self.colour_tag(readable(ev["color"], ev["login"]))
        buf.insert_with_tags(buf.get_end_iter(), ev["user"], name_tag, buf.get_tag_table().lookup("name"))
        buf.insert_with_tags_by_name(buf.get_end_iter(), " " if ev["action"] else ": ", "text")
        text_tags = [name_tag, buf.get_tag_table().lookup("action")] if ev["action"] \
            else [buf.get_tag_table().lookup("text")]
        for part in twitch.message_parts(ev["text"], ev["emotes"], self.names):
            if part[0] == "text":
                buf.insert_with_tags(buf.get_end_iter(), part[1], *text_tags)
            else:
                self.insert_emote(part[1], part[2])
        buf.insert(buf.get_end_iter(), "\n")
        end_mark = buf.create_mark(None, buf.get_end_iter(), True)
        self.messages.append({"id": ev["id"], "user_id": ev["user_id"], "login": ev["login"],
                              "start": start_mark, "end": end_mark})
        while len(self.messages) > MAX_MESSAGES:
            self.drop(self.messages.popleft())
        if follow:
            GLib.idle_add(self.to_end)
        else:
            self.more.set_visible(True)

    def insert_emote(self, key, name):
        url = self.urls.get(key) or (emotes.twitch_url(key[7:]) if key.startswith("twitch:") else None)
        px = EMOTE_PX[self.size()]
        pic = Gtk.Picture()
        pic.set_can_shrink(True)
        pic.set_content_fit(Gtk.ContentFit.CONTAIN)
        pic.set_tooltip_text(name)
        pic.set_size_request(px, px)

        def show(p):
            pic.set_paintable(p)
            pic.set_size_request(max(8, round(px * p.w / max(1, p.h))), px)
            if p.animated:
                self.animated.add(p)
                if self.get_mapped():
                    self.start_ticks()

        anchor = self.buf.create_child_anchor(self.buf.get_end_iter())
        self.view.add_child_at_anchor(pic, anchor)
        p = self.store.get(key, url, show)
        if p is not None:
            show(p)

    def colour_tag(self, colour):
        tag = self.colour_tags.get(colour)
        if tag is None:
            tag = self.colour_tags[colour] = self.buf.create_tag(None, foreground=colour)
        return tag

    def drop(self, m):
        a, b = self.buf.get_iter_at_mark(m["start"]), self.buf.get_iter_at_mark(m["end"])
        self.buf.delete(a, b)
        self.buf.delete_mark(m["start"])
        self.buf.delete_mark(m["end"])

    def remove(self, match):
        keep = deque()
        for m in self.messages:
            if match(m):
                self.drop(m)
            else:
                keep.append(m)
        self.messages = keep

    def clear(self):
        self.following = True
        while self.messages:
            self.drop(self.messages.popleft())
        self.buf.set_text("")
        self.animated.clear()

    # --- scrolling
    def to_end(self):
        adj = self.scroll.get_vadjustment()
        self.auto_scroll = True
        adj.set_value(adj.get_upper() - adj.get_page_size())
        self.auto_scroll = False
        self.following = True
        self.more.set_visible(False)
        return False

    def on_scrolled(self, _adj):
        if self.auto_scroll:
            return
        self.following = self.at_end()  # the user scrolled: up stops following, back down resumes
        if self.following:
            self.more.set_visible(False)

    # --- animated emotes: one clock for all of them, only while the chat is shown
    def moving(self):
        return bool(ANIM.get("on")) and not self.app.calm()

    def start_ticks(self):
        if self.tick_src is None and self.animated and self.moving():
            self.tick_src = GLib.timeout_add(40, self.tick)

    def stop_ticks(self):
        if self.tick_src is not None:
            GLib.source_remove(self.tick_src)
            self.tick_src = None

    def tick(self):
        if not self.get_mapped() or not self.animated or not self.moving():
            self.tick_src = None  # nothing to move: no clock (started again when needed)
            return False
        for p in list(self.animated):
            p.advance()
        return True
