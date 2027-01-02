"""Emotes for the Twitch chat: 7TV, BTTV, FFZ and Twitch's own.

Sets (HTTPS GET, JSON, in a background thread):
  7TV   7tv.io/v3/emote-sets/global, 7tv.io/v3/users/twitch/<room-id>
  BTTV  api.betterttv.net/3/cached/emotes/global, …/3/cached/users/twitch/<room-id>
  FFZ   api.frankerfacez.com/v1/set/global, …/v1/room/id/<room-id>
Images: 7TV 1x.gif (animated) / 1x.png, BTTV /1x (png or gif), FFZ the 1x url, Twitch
static-cdn.jtvnw.net/emoticons/v2/<id>/default/dark/1.0 — formats every gdk-pixbuf reads, also
on Windows. Downloaded once into the cache folder's emotes/ (at most 512 KB per image).

Precedence for the same name: channel emotes before global ones, and 7TV before BTTV before
FFZ; a service can be switched off. names() gives the merged {name: key} for message_parts.
"""
import hashlib
import json
import os
import queue
import threading
import urllib.request

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, GObject  # noqa: E402

from .config import CACHE_DIR, UA  # noqa: E402

EMOTE_DIR = os.path.join(CACHE_DIR, "emotes")
MAX_IMAGE = 512 * 1024
MAX_JSON = 4 * 1024 * 1024
PROVIDERS = ("7tv", "bttv", "ffz")


def _get(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read(limit + 1), r.headers.get("Content-Type", "")


def _json(url):
    body, _ = _get(url, MAX_JSON)
    return json.loads(body.decode("utf-8"))


# --- the sets: {name: (key, url)} per provider and scope
def _seventv(emotes):
    out = {}
    for e in emotes or []:
        d = e.get("data") or {}
        host = (d.get("host") or {}).get("url")
        if not host or not e.get("name"):
            continue
        files = {f.get("name") for f in (d.get("host") or {}).get("files", [])}
        name = "1x.gif" if d.get("animated") and "1x.gif" in files else "1x.png" if "1x.png" in files else None
        if name:
            out[e["name"]] = ("7tv:" + e["id"], "https:" + host + "/" + name)
    return out


def _bttv(emotes):
    return {e["code"]: ("bttv:" + e["id"], f"https://cdn.betterttv.net/emote/{e['id']}/1x")
            for e in emotes or [] if e.get("code") and e.get("id")}


def _ffz(sets):
    out = {}
    for s in (sets or {}).values():
        for e in s.get("emoticons", []):
            url = (e.get("urls") or {}).get("1")
            if url and e.get("name"):
                out[e["name"]] = ("ffz:" + str(e["id"]), url if url.startswith("http") else "https:" + url)
    return out


def fetch_sets(provider, room_id=None):
    """{name: (key, url)} of one provider's global set (room_id None) or a channel's set."""
    try:
        if provider == "7tv":
            if room_id is None:
                return _seventv(_json("https://7tv.io/v3/emote-sets/global").get("emotes"))
            return _seventv((_json(f"https://7tv.io/v3/users/twitch/{room_id}").get("emote_set") or {}).get("emotes"))
        if provider == "bttv":
            if room_id is None:
                return _bttv(_json("https://api.betterttv.net/3/cached/emotes/global"))
            d = _json(f"https://api.betterttv.net/3/cached/users/twitch/{room_id}")
            return _bttv((d.get("channelEmotes") or []) + (d.get("sharedEmotes") or []))
        if provider == "ffz":
            if room_id is None:
                d = _json("https://api.frankerfacez.com/v1/set/global")
                return _ffz({k: v for k, v in d.get("sets", {}).items()
                             if int(k) in d.get("default_sets", [])})
            return _ffz(_json(f"https://api.frankerfacez.com/v1/room/id/{room_id}").get("sets"))
    except Exception:
        return {}  # no channel set at that service (404), or offline: no emotes from it
    return {}


def merge(sets, enabled):
    """{name: key} with precedence: channel before global, 7TV before BTTV before FFZ.

    sets: {(provider, "global" | "channel"): {name: (key, url)}}; enabled: providers switched on."""
    names, urls = {}, {}
    order = [(p, scope) for scope in ("global", "channel") for p in reversed(PROVIDERS)]
    for p, scope in order:  # lowest precedence first, each later one overwrites
        if p not in enabled:
            continue
        for name, (key, url) in sets.get((p, scope), {}).items():
            names[name] = key
            urls[key] = url
    return names, urls


def twitch_url(eid):
    return f"https://static-cdn.jtvnw.net/emoticons/v2/{eid}/default/dark/1.0"


# --- images
class EmotePaintable(GObject.Object, Gdk.Paintable):
    """One emote, static or animated (gdk-pixbuf animation); advance() moves it on."""

    def __init__(self, path):
        super().__init__()
        anim = GdkPixbuf.PixbufAnimation.new_from_file(path)
        self.w, self.h = anim.get_width(), anim.get_height()
        self.animated = not anim.is_static_image()
        self.anim = anim
        self.iter = anim.get_iter(None) if self.animated else None
        pb = self.iter.get_pixbuf() if self.animated else anim.get_static_image()
        self.texture = Gdk.Texture.new_for_pixbuf(pb)

    def advance(self):
        """Next frame if its time has come; True if the picture changed."""
        if not self.animated or not self.iter.advance(None):
            return False
        self.texture = Gdk.Texture.new_for_pixbuf(self.iter.get_pixbuf())
        self.invalidate_contents()
        return True

    def do_snapshot(self, snapshot, width, height):
        self.texture.snapshot(snapshot, width, height)

    def do_get_intrinsic_width(self):
        return self.w

    def do_get_intrinsic_height(self):
        return self.h

    def do_get_flags(self):
        flags = Gdk.PaintableFlags.SIZE
        return flags if self.animated else flags | Gdk.PaintableFlags.CONTENTS


class EmoteStore:
    """Sets per channel and the images, downloaded in the background.

    get(key, url, cb): the paintable now if it is loaded, else None and cb(paintable) later
    (in the GTK thread). Failed downloads are not asked again in this run."""

    def __init__(self):
        self.paintables = {}
        self.waiting = {}
        self.failed = set()
        self.jobs = queue.Queue()
        self.worker = None

    def get(self, key, url, cb):
        p = self.paintables.get(key)
        if p is not None:
            return p
        if key in self.failed or not url:
            return None
        path = self.path(key)
        if os.path.exists(path):
            try:
                p = self.paintables[key] = EmotePaintable(path)
                return p
            except GLib.Error:
                self.failed.add(key)
                return None
        first = key not in self.waiting
        self.waiting.setdefault(key, []).append(cb)
        if first:
            self.jobs.put((key, url))
            if self.worker is None or not self.worker.is_alive():
                self.worker = threading.Thread(target=self.work, name="emotes", daemon=True)
                self.worker.start()
        return None

    @staticmethod
    def path(key):
        return os.path.join(EMOTE_DIR, hashlib.sha1(key.encode()).hexdigest()[:24])

    def work(self):
        while True:
            try:
                key, url = self.jobs.get(timeout=30)
            except queue.Empty:
                return
            ok = False
            try:
                body, ctype = _get(url, MAX_IMAGE)
                if len(body) <= MAX_IMAGE and ctype.split(";")[0].strip() in ("image/png", "image/gif"):
                    os.makedirs(EMOTE_DIR, exist_ok=True)
                    tmp = self.path(key) + ".tmp"
                    with open(tmp, "wb") as f:
                        f.write(body)
                    os.replace(tmp, self.path(key))
                    ok = True
            except Exception:
                pass
            GLib.idle_add(self.loaded, key, ok)

    def loaded(self, key, ok):
        cbs = self.waiting.pop(key, [])
        p = None
        if ok:
            try:
                p = self.paintables[key] = EmotePaintable(self.path(key))
            except GLib.Error:
                p = None
        if p is None:
            self.failed.add(key)
            return False
        for cb in cbs:
            cb(p)
        return False
