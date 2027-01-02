"""The bar's elements: every card, every link and every button is one (no GTK here, tested alone).

An element sits in a layer (main, chart, top, guide) or is hidden; the user moves each one on the
bar (editmode.py) or in the list window (customize.py), into any layer. Kinds:
  card   a section with its own content (run panel, regex clipboard, price cards, chart,
         the guide's columns, the Twitch chat); has a width (a TIERS key) and may stretch
  big    a plaque button (a link, Chart, Browser, Trade tool)
  small  a small button (refresh, settings, hide, quit, guide pages, back to the main layer)
  text   a line of text (when the rates are from)
Buttons of one family (tool, link, nav) that stand next to each other in a layer form one
block on the bar: plaques as a closed rectangle, text under them, small buttons in a row
under them (or, without plaques, in two columns). A button dragged elsewhere is a block of its
own there. Nothing is locked: the bar's right-click menu always offers every layer.

Config "bar_parts": {"market": [ids], "chart": [ids], "top": [ids], "guide": [ids], "hidden": [ids]}.
"""
import hashlib

LINK_IDS = {"Trade": "trade", "poe.ninja": "ninja", "poedb": "db", "poe2db": "db", "pob.cool": "pob",
            "poe.re": "re", "Renly's Tools": "renly", "FilterBlade": "filterblade",
            "Craft of Exile": "craft", "Wealthy Exile": "wealth", "Exiled Wealth": "wealth",
            "Bug Forum": "bug", "Cluster-Calc": "cluster", "Timeless-Calc": "timeless"}
LINK_ORDER = ["trade", "ninja", "db", "pob", "re", "renly", "filterblade", "craft", "wealth", "bug",
              "cluster", "timeless"]

CARDS = {
    "run": {"name": "Game log: area, run timer, deaths", "width": "run"},
    "regex": {"name": "Regex clipboard", "width": "regex"},
    "cinfo": {"name": "Currency card", "width": "c_info"},
    "rates": {"name": "Price cards", "width": "rates"},
    "chart": {"name": "Price chart", "width": "m_chart"},
    "hold": {"name": "Worth holding: crafting and other", "width": "hold"},
    "tops": {"name": "Market: your currencies, what rose, what to hold, search", "width": "market", "flex": True},
    "gzone": {"name": "Guide: zone card", "width": "g_zone"},
    "gnow": {"name": "Guide: now", "width": "g_now", "flex": True},
    "gnext": {"name": "Guide: next zone", "width": "g_next"},
    "ginfo": {"name": "Guide: zone facts", "width": "g_info"},
    "gspeed": {"name": "Guide: speedrun", "width": "g_speed"},
    "twitch": {"name": "Twitch chat", "width": "twitch"},
}
for _m in CARDS.values():
    _m["kind"] = "card"

BUTTONS = {
    "browser": {"name": "Button: browser over the game", "kind": "big", "family": "tool", "pc": True, "scale": 0.5},
    "tradetool": {"name": "Button: trade tool", "kind": "big", "family": "tool", "pc": True, "scale": 0.5},
    "expedition": {"name": "Button: Expedition prices (PoE 2)", "kind": "big", "family": "tool", "pc": True,
                   "scale": 0.6},
    "itemprices": {"name": "Button: prices in the game's windows (PoE 2)", "kind": "big", "family": "tool", "pc": True,
                   "scale": 0.5},
    "go_chart": {"name": "Button: Chart", "kind": "big", "family": "nav", "scale": 0.52},
    "go_rise": {"name": "Button: what rose most", "kind": "big", "family": "nav", "scale": 0.52},
    "go_top": {"name": "Button: Top 30 (PoE 2)", "kind": "big", "family": "nav", "scale": 0.52},
    "status": {"name": "Time of the rates", "kind": "text", "family": "nav"},
    "refresh": {"name": "Button: refresh the rates", "kind": "small", "family": "nav"},
    "settings": {"name": "Button: settings", "kind": "small", "family": "nav"},
    "hide": {"name": "Button: hide the bar", "kind": "small", "family": "nav", "pc": True},
    "quit": {"name": "Button: quit", "kind": "small", "family": "nav"},
    "go_main_c": {"name": "Button: back to the main layer (chart)", "kind": "small", "family": "nav"},
    "refresh_c": {"name": "Button: refresh the rates (chart)", "kind": "small", "family": "nav"},
    "settings_c": {"name": "Button: settings (chart)", "kind": "small", "family": "nav"},
    "go_main_t": {"name": "Button: back to the main layer (Top 30)", "kind": "small", "family": "nav"},
    "refresh_t": {"name": "Button: refresh the prices (Top 30)", "kind": "small", "family": "nav"},
    "guide_prev": {"name": "Button: previous guide page", "kind": "small", "family": "nav"},
    "guide_next": {"name": "Button: next guide page", "kind": "small", "family": "nav"},
    "go_main_g": {"name": "Button: back to the main layer (guide)", "kind": "small", "family": "nav"},
    "settings_g": {"name": "Button: settings (guide)", "kind": "small", "family": "nav"},
    "hide_g": {"name": "Button: hide the bar (guide)", "kind": "small", "family": "nav", "pc": True},
    "quit_g": {"name": "Button: quit (guide)", "kind": "small", "family": "nav"},
}

LAYER_KEYS = ("market", "chart", "top", "guide")
# the market in the main layer: its tiles (your currencies, what rose, what to hold, the search) and the
# chart beside them. What the layers Chart and Top 30 had besides is in them, so it waits among the hidden
MARKET = ["tops", "chart"]
MARKET_HIDDEN = ["rates", "cinfo", "hold", "go_chart", "go_rise", "go_top", "go_main_c", "refresh_c", "settings_c",
                 "go_main_t", "refresh_t"]
DEFAULT = {
    "market": ["browser", "tradetool", "expedition", "itemprices"] + ["link:" + x for x in LINK_ORDER]
              + ["run", "regex"] + MARKET + ["status", "refresh", "settings", "hide", "quit"],
    "chart": [],
    "top": [],
    "guide": ["gzone", "guide_prev", "guide_next", "go_main_g", "settings_g", "hide_g", "quit_g",
              "gnow", "gnext", "ginfo", "gspeed"],
}
DEFAULT_HIDDEN = ["twitch"] + MARKET_HIDDEN
NAV = ("status", "refresh", "settings", "hide", "quit")
VERSION = 2             # 2: the market in the main layer (upgrade)
# the parts of 0.2.0-dev.6 to .8 and what they are made of now
OLD_MODULES = {
    "tools": ["browser", "tradetool"],
    "links": ["link:" + x for x in LINK_ORDER],
    "mnav": ["go_chart", "status", "refresh", "settings", "quit"],
    "cinfo": ["cinfo", "go_main_c", "refresh_c", "settings_c"],
    "gzone": ["gzone", "guide_prev", "guide_next", "go_main_g", "settings_g", "quit_g"],
}


def own_id(url):
    """The element id of one of your own links (from its URL, so it keeps its place)."""
    return "own:" + hashlib.sha1(url.strip().encode()).hexdigest()[:10]


def catalog(links, own_links, standalone):
    """{id: meta} of every element there can be. standalone: without those marked "pc", which need
    windows over the game (edition.over_game(): not in the AppImage).

    links: {game: [(label, url, tip)]} (the bar's own links); own_links: {game: [[name, url]]}."""
    out = {k: dict(v) for k, v in {**CARDS, **BUTTONS}.items() if not (v.get("pc") and standalone)}
    names = {}
    for game in ("poe2", "poe1"):  # a link's name: as PoE 2 calls it, else as PoE 1 does
        for item in links.get(game, []):
            lid = LINK_IDS.get(item[0])
            if lid and lid not in names:
                names[lid] = item[0] if lid != "db" else "poedb / poe2db"
    for lid in LINK_ORDER:
        if lid in names:
            out["link:" + lid] = {"name": names[lid], "kind": "big", "family": "link", "flex": True, "scale": 1.0}
    for game in ("poe1", "poe2"):
        for item in own_links.get(game, []):
            if len(item) >= 2 and item[1]:
                out.setdefault(own_id(item[1]), {"name": item[0], "kind": "big", "family": "link", "flex": True,
                                                 "scale": 1.0, "own": True})
    return out


def migrate(raw):
    """Old module ids (Customize of 0.2.0-dev.6 to .8) -> element ids; "hidden" if it was not kept."""
    if not isinstance(raw, dict):
        return {}
    out = {}
    placed = set()
    for key in LAYER_KEYS:
        ids = raw.get(key)
        if not isinstance(ids, list):
            continue
        lst = []
        for x in ids:
            for e in OLD_MODULES.get(x, [x]):
                lst.append(e)
                placed.add(e)
        out[key] = lst
    if "hidden" in raw and isinstance(raw["hidden"], list):
        out["hidden"] = list(raw["hidden"])
    elif out:  # an old arrangement: what it did not place was hidden
        hidden = []
        for old, parts in OLD_MODULES.items():
            if not any(p in placed for p in parts):
                hidden += parts
        for card in CARDS:
            if card not in placed and card not in hidden:
                hidden.append(card)
        out["hidden"] = hidden
    return out


def upgrade(raw):
    """An arrangement saved before VERSION 2, with the market brought into the main layer: its tiles and
    the chart after the regex card (else after the run card, else before the bar's own buttons), the
    price cards, the currency card, Worth holding and the buttons between the layers hidden.
    Everything else stays where it was. Nothing saved: nothing to do."""
    raw = migrate(raw) if raw else {}
    if not any(isinstance(raw.get(k), list) for k in LAYER_KEYS):
        return raw
    moved = set(MARKET) | set(MARKET_HIDDEN)
    seen = set(moved)

    def keep(ids):       # each once (an old part's id stands for several), the market's left out
        out = [e for e in ids if e not in seen]
        seen.update(out)
        return list(dict.fromkeys(out))
    out = {k: keep(raw[k]) for k in LAYER_KEYS if isinstance(raw.get(k), list)}
    m = out.setdefault("market", [])
    at = next((m.index(x) + 1 for x in ("regex", "run") if x in m), None)
    if at is None:
        at = next((i for i, e in enumerate(m) if e in NAV), len(m))
    m[at:at] = MARKET
    out["hidden"] = keep(raw.get("hidden", [])) + MARKET_HIDDEN
    return out


def repair(raw, known):
    """(layers {key: [ids]}, hidden [ids]): every known element exactly once.

    raw: the saved arrangement (migrated); known: {id: meta}. An element neither placed nor
    hidden is new (a new link, a new button): it goes where the default arrangement has it,
    your own links after the last link."""
    raw = migrate(raw) if raw else {}
    use_default = not any(isinstance(raw.get(k), list) for k in LAYER_KEYS)
    layers, seen = {}, set()
    for key in LAYER_KEYS:
        ids = DEFAULT[key] if use_default else (raw.get(key) or [])
        layers[key] = []
        for e in ids:
            if e in known and e not in seen:
                seen.add(e)
                layers[key].append(e)
    hidden = []
    for e in (DEFAULT_HIDDEN if use_default else raw.get("hidden", [])):
        if e in known and e not in seen:
            seen.add(e)
            hidden.append(e)
    for e in known:
        if e in seen:
            continue
        seen.add(e)
        if e in DEFAULT_HIDDEN:     # new to this arrangement, but what the default hides waits hidden here too
            hidden.append(e)
        else:
            place_new(layers, e, known)
    return layers, hidden


def place_new(layers, e, known):
    """Put a new element where it belongs."""
    if known[e].get("own") or e.startswith("link:"):
        # after the last link, wherever the links are
        for key in LAYER_KEYS:
            for i in range(len(layers[key]) - 1, -1, -1):
                if layers[key][i].startswith(("link:", "own:")):
                    layers[key].insert(i + 1, e)
                    return
    for key in LAYER_KEYS:
        if e in DEFAULT[key]:
            before = DEFAULT[key][:DEFAULT[key].index(e)]
            for b in reversed(before):  # after the nearest one that is still in that layer
                if b in layers[key]:
                    layers[key].insert(layers[key].index(b) + 1, e)
                    return
            layers[key].insert(0, e)
            return
    layers["market"].append(e)


def items(ids, known):
    """The blocks of a layer: [("card", id) | ("block", [ids])], in order."""
    out = []
    for e in ids:
        m = known[e]
        if m["kind"] == "card":
            out.append(("card", e))
        elif out and out[-1][0] == "block" and known[out[-1][1][-1]].get("family") == m.get("family"):
            out[-1][1].append(e)
        else:
            out.append(("block", [e]))
    return out


def plaque_rows(n, compact):
    """Rows of a block's plaques: 1 for one, then two rows while they fit, else three."""
    if n <= 1:
        return 1
    return min(n, 2 if n <= (6 if compact else 8) else 3)
