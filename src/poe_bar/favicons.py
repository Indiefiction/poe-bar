"""Site icons for the link buttons: fetched once from each site (HTTPS GET only), cached as PNG.

Nothing is bundled: like the currency icons, every site's icon is loaded from that site
the first time its button is shown and kept in the cache folder. A site without a usable
icon is remembered for a week, so it is not asked again on every start.
"""
import hashlib
import html.parser
import os
import struct
import time
import urllib.error
import urllib.parse
import urllib.request

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

from .config import CACHE_DIR, UA  # noqa: E402

FAVICON_DIR = os.path.join(CACHE_DIR, "favicons")
MISS_TTL = 7 * 24 * 3600   # a site without an icon is asked again after a week
SIZE = 64                  # cached size; drawn at 16-20 px, sharp on HiDPI
MAX_PAGE = 256 * 1024      # the <head> is enough
MAX_IMAGE = 1024 * 1024


def _key(url):
    """One icon per site part: host plus the first path segment.

    Trade and Bug Forum (both pathofexile.com) or two github.io projects get their own
    icon; the league in the trade URL or a ?game= query does not matter.
    """
    u = urllib.parse.urlsplit(url)
    first = u.path.strip("/").split("/")[0] if u.path else ""
    return hashlib.sha1(f"{u.hostname}/{first}".encode()).hexdigest()[:20]


def cached(url):
    """Path of the cached icon, False if the site has none (asked recently), None if not fetched yet."""
    k = _key(url)
    path = os.path.join(FAVICON_DIR, k + ".png")
    if os.path.exists(path):
        return path
    miss = os.path.join(FAVICON_DIR, k + ".none")
    try:
        if time.time() - os.path.getmtime(miss) < MISS_TTL:
            return False
    except OSError:
        pass
    return None


class _IconLinks(html.parser.HTMLParser):
    """Collects <link rel="icon" ...> (and apple-touch-icon) from a page's head."""

    def __init__(self):
        super().__init__()
        self.icons = []

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        rel = a.get("rel", "").lower().split()
        if a.get("href") and ("icon" in rel or "apple-touch-icon" in rel):
            self.icons.append(a)


def _get(url, limit):
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        return None, ""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        final = r.geturl()
        if urllib.parse.urlsplit(final).scheme not in ("http", "https"):
            return None, ""
        return r.read(limit), final


def _candidates(page_url, seen_site):
    """Icon URLs from the page (best first), then the page's site root, then /favicon.ico."""
    out = []
    for url in (page_url, urllib.parse.urljoin(page_url, "/")):
        try:
            body, final = _get(url, MAX_PAGE)
            seen_site.append(True)
        except urllib.error.HTTPError:
            seen_site.append(True)
            continue
        except Exception:
            continue
        if not body:
            continue
        p = _IconLinks()
        try:
            p.feed(body.decode("utf-8", "replace"))
        except Exception:
            pass

        def rank(a):
            sizes = [int(s.split("x")[0]) for s in a.get("sizes", "").lower().split()
                     if "x" in s and s.split("x")[0].isdigit()]
            size = max(sizes) if sizes else 0
            touch = "apple-touch-icon" in a.get("rel", "").lower()  # often on a filled square
            png = a.get("type", "").endswith("png") or a["href"].split("?")[0].lower().endswith(".png")
            # 32-96 px PNGs first, then bigger, then unknown sizes, touch icons last
            fit = 0 if 32 <= size <= 96 else 1 if size > 96 else 2
            return (touch, fit, not png, size)

        for a in sorted(p.icons, key=rank):
            out.append(urllib.parse.urljoin(final, a["href"]))
        if out:
            break
    out.append(urllib.parse.urljoin(page_url, "/favicon.ico"))
    seen = set()
    return [u for u in out if not (u in seen or seen.add(u))]


def _ico_png(data):
    """The largest PNG inside an .ico file (for gdk-pixbuf builds without the ico loader)."""
    try:
        _r, kind, count = struct.unpack("<HHH", data[:6])
        if kind != 1:
            return None
        best = None
        for i in range(count):
            w, h, _c, _r2, _p, _b, size, off = struct.unpack("<BBBBHHII", data[6 + 16 * i:22 + 16 * i])
            chunk = data[off:off + size]
            if chunk[:8] == b"\x89PNG\r\n\x1a\n" and (best is None or (w or 256) > best[0]):
                best = ((w or 256), chunk)
        return best[1] if best else None
    except Exception:
        return None


def _decode(data):
    """Image bytes -> pixbuf of at most SIZE px, or None."""
    for blob in (data, _ico_png(data) if data[:4] == b"\x00\x00\x01\x00" else None):
        if not blob:
            continue
        try:
            loader = GdkPixbuf.PixbufLoader()
            loader.write(blob)
            loader.close()
            pb = loader.get_pixbuf()
        except Exception:
            continue
        if pb is None or pb.get_width() < 8:
            continue
        w, h = pb.get_width(), pb.get_height()
        if max(w, h) > SIZE:
            f = SIZE / max(w, h)
            pb = pb.scale_simple(max(1, round(w * f)), max(1, round(h * f)), GdkPixbuf.InterpType.HYPER)
        return pb
    return None


def fetch(url):
    """Find, download and cache the icon of the page at url; returns the PNG path or None.

    Blocking (several HTTPS requests): call it from a worker thread.
    """
    hit = cached(url)
    if hit is not None:
        return hit or None
    k = _key(url)
    os.makedirs(FAVICON_DIR, exist_ok=True)
    seen_site = []  # did the site answer at all? Offline is no reason to remember "no icon"
    for icon_url in _candidates(url, seen_site):
        try:
            data, _final = _get(icon_url, MAX_IMAGE)
            seen_site.append(True)
        except urllib.error.HTTPError:
            seen_site.append(True)
            continue
        except Exception:
            continue
        if not data or data.lstrip()[:1] == b"<" and b"<svg" not in data[:1024]:
            continue  # an HTML error page instead of an image
        pb = _decode(data)
        if pb is None:
            continue
        path = os.path.join(FAVICON_DIR, k + ".png")
        try:
            pb.savev(path + ".tmp", "png", [], [])
            os.replace(path + ".tmp", path)
            return path
        except Exception:
            return None
    if seen_site:
        try:
            with open(os.path.join(FAVICON_DIR, k + ".none"), "w"):
                pass
        except OSError:
            pass
    return None
