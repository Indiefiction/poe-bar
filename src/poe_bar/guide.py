"""Zone guide: the second layer of the bar (route, rewards, zone facts, speedrun timer).

Data: the default leveling guides and area lists of Exile UI by Lailloken
(https://github.com/Lailloken/Exile-UI, MIT license), unchanged copies in
data/exile-ui/ (see SOURCE.md there; tools/update-guides.py refreshes them). The
guide is a list of pages per act; each page says what to do in one zone to get
through it quickly (compass directions, bosses, quests) and which optional
rewards are there (uncut gems, currency, books, trials, crafting recipes).

For PoE 2 there is a second route: the campaign checklist of domistae's PoE2 Guide
(https://github.com/domistae/poe2-leveling, MIT license), unchanged copies of its
act pages in data/poe2-leveling/. It is a list of zone blocks with steps, rewards,
tips, the patch's "visual cues" for finding the way, and league notes. The
Checklist class follows it like the Guide follows Exile UI's pages.

PoE 2 1.0 (11 December 2026) ended the campaign with Acts 5 and 6 and removed the
Interludes. Both sources cover Acts 1-4 for 1.0 but not yet the new acts, so PoE
Bar brings its own data for them in data/poe-bar/ (areas, Exile UI style pages and
checklist pages; see SOURCE.md there for where the facts come from). GuideData puts
them after Act 4, in place of the Interludes of Exile UI's area list.

Nothing here touches the game. The guide follows the zone changes PoE Bar already
reads from the game's log file (gamelog.py); its page and the speedrun timer are
kept in ~/.cache/poe-bar/guide.json. The parser is plain Python without GTK.
"""
import html.parser
import json
import os
import re
from collections import OrderedDict

from .config import CACHE_DIR, load_json, save_json
from .gamelog import area_kind
from .i18n import T

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "exile-ui")
CHECKLIST_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "poe2-leveling")
OWN_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "poe-bar")  # PoE 2 1.0: acts 5-6
STATE_PATH = os.path.join(CACHE_DIR, "guide.json")
FIRST_AREA = {"poe1": "1_1_1", "poe2": "g1_1"}  # a new character starts here
ACT_NAMES = {
    "poe1": [f"Act {i}" for i in range(1, 11)] + ["Endgame"],
    "poe2": ["Act 1", "Act 2", "Act 3", "Act 4", "Act 5", "Act 6", "Endgame"],  # 1.0: no interludes
}
ACT_SHORT = {"poe1": [f"A{i}" for i in range(1, 11)] + ["E"],
             "poe2": ["A1", "A2", "A3", "A4", "A5", "A6", "E"]}
# Exile UI shortens some town names for its overlay; the bar has room for the full ones
FULL_NAMES = {"g1_town": "clearfell encampment", "g2_town": "the ardura caravan", "g3_town": "ziggurat encampment"}
POE2_OLD_ACTS = 4  # acts of Exile UI's PoE 2 lists that are still in the game (its interludes are not)

GEM, CURRENCY, PLACE = "#5fd6c4", "#e9d9a6", "#9fb6cf"
# Exile UI draws small pictures; the bar writes words in the game's colours instead.
ICONS = {
    "waypoint": ("Waypoint", "#7fc8ff"), "checkpoint": ("Checkpoint", PLACE), "portal": ("Portal", "#9db4ff"),
    "quest": ("Quest", "#f2c14e"), "quest_2": ("Quest", "#f2c14e"), "arena": ("Arena", "#e8806e"),
    "town": ("Town", PLACE), "town2": ("Town", PLACE), "hideout": ("Hideout", PLACE),
    "in-out": ("⇄", "#8fe04f"), "in-out2": ("⇄", "#8fe04f"),
    "skill": ("Uncut Skill Gem", GEM), "skill2": ("Uncut Skill Gem", GEM),
    "support": ("Uncut Support Gem", "#7fb2ff"), "support2": ("Uncut Support Gem", "#7fb2ff"),
    "spirit": ("Uncut Spirit Gem", "#e7c66b"), "spirit2": ("Uncut Spirit Gem", "#e7c66b"),
    "exa": ("Exalted Orb", CURRENCY), "regal": ("Regal Orb", CURRENCY), "jeweller": ("Jeweller's Orb", CURRENCY),
    "gcp": ("Gemcutter's Prism", CURRENCY), "artificer": ("Artificer's Orb", CURRENCY),
    "rune": ("Rune", "#8fb8ff"), "b-rune": ("Rune", "#8fb8ff"), "ring": ("Ring", "#e8d27a"),
    "flasks": ("Flasks", "#e08a8a"), "lab": ("Trial", "#d9a35b"), "craft": ("Crafting Recipe", "#b7a4e0"),
    "skip": ("skip", "#8e939a"), "help": ("", None),
}
ARROWS = "↑↗→↘↓↙←↖"  # Exile UI's direction icons 0..7, clockwise from north
REWARD_ICONS = ("skill", "skill2", "support", "support2", "spirit", "spirit2", "exa", "regal", "jeweller",
                "gcp", "artificer", "rune", "b-rune", "ring", "flasks", "lab", "craft")
QUEST_ITEMS = {"book": ("Book: skill points", "#f2c14e"), "buff": ("Permanent buff", "#f2c14e"),
               "ascend": ("Ascendancy trial", "#d9a35b")}
COLOURS = {"red": "#ff6a5a", "aqua": "#4fe0e0", "yellow": "#f2d84e", "lime": "#8fe04f", "white": "#ffffff"}
SMALL_WORDS = {"of", "the", "and", "to", "in", "a", "an", "on", "for", "at", "by"}
ASCENDANCY = {  # PoE 1 ascendancies -> base class (quest rewards are per base class)
    "juggernaut": "marauder", "berserker": "marauder", "chieftain": "marauder",
    "raider": "ranger", "deadeye": "ranger", "pathfinder": "ranger", "warden": "ranger",
    "occultist": "witch", "elementalist": "witch", "necromancer": "witch",
    "slayer": "duelist", "gladiator": "duelist", "champion": "duelist",
    "inquisitor": "templar", "hierophant": "templar", "guardian": "templar",
    "assassin": "shadow", "trickster": "shadow", "saboteur": "shadow",
    "ascendant": "scion", "reliquarian": "scion",
}
TOKEN = re.compile(r"\(img:([^)]+)\)|\(color:([^)]+)\)(\S*)|\(quest:\(?([^()]*)\)?\)|\(lvl:([^)]+)\)"
                   r"|areaid([a-z0-9_]+)|<([^>]+)>|arena:(\S+)|\|\||&&")


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def title(name):
    """'cemetery of eternals' -> 'Cemetery of Eternals' (PoE 2 area names are stored in lower case)."""
    words = name.split()
    return " ".join(w if (w[:1].isupper() or (i and w in SMALL_WORDS)) else w[:1].upper() + w[1:]
                    for i, w in enumerate(words))


def fmt_time(seconds):
    s = int(max(0, seconds))
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_delta(seconds):
    sign = "−" if seconds < 0 else "+"
    s = int(abs(seconds))
    return f"{sign}{s // 60}:{s % 60:02d}"


def _load(name, folder=DATA):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        return json.load(f)


def _poe2(kind):
    """PoE 2 1.0: Exile UI's acts 1-4, then PoE Bar's acts 5-6, then (areas) the endgame.

    Exile UI's lists still end with the interludes, which 1.0 removed, and the guide
    with a closing page; both are left out."""
    exile = _load(f"{kind}-poe2.json")
    own = _load(f"{kind}-poe2-1.0.json", OWN_DATA)
    acts = exile[:POE2_OLD_ACTS]
    if kind == "guide":
        acts = [[p for p in pages if not (isinstance(p, list) and len(p) == 1 and p[0].startswith("<the_act-tracker"))]
                for pages in acts]
        return acts + own
    return acts + own + exile[-1:]


class GuideData:
    """Areas, guide pages and (PoE 1) quest gem rewards of one game."""

    def __init__(self, game):
        self.game = game
        self.areas = {}
        for act, zones in enumerate(_poe2("areas") if game == "poe2" else _load(f"areas-{game}.json")):
            for z in zones:
                rec = z.get("recommendation")
                self.areas[z["id"].lower()] = {
                    "act": act, "name": title(FULL_NAMES.get(z["id"].lower()) or z.get("name", z["id"])), "lvl": z.get("lvl"),
                    "rec": tuple(x.strip() for x in rec.split("|")) if rec else None,
                    "recipe": z.get("crafting_recipe")}
        self.pages = []  # (act, condition or None, lines)
        for act, pages in enumerate(_poe2("guide") if game == "poe2" else _load(f"guide-{game}.json")):
            for p in pages:
                if isinstance(p, dict):
                    self.pages.append((act, p.get("condition"), p.get("lines") or []))
                else:
                    self.pages.append((act, None, p))
        self.quest_gems = {}  # quest -> {"quest": {class: [gem]}, "vendor": {class: [gem]}}
        if game == "poe1":
            for gem, info in _load("gems-poe1.json").items():
                if gem.startswith("_") or not isinstance(info, dict):
                    continue
                for quest, who in (info.get("quests") or {}).items():
                    q = self.quest_gems.setdefault(quest, {"quest": {}, "vendor": {}})
                    for kind in ("quest", "vendor"):
                        for cls in who.get(kind, []):
                            q[kind].setdefault(cls, []).append(title(gem))

    def act_name(self, act):
        names = ACT_NAMES[self.game]
        name = names[act] if 0 <= act < len(names) else f"Act {act + 1}"
        kind, _sp, num = name.partition(" ")
        return T(kind + " {n}", n=num) if num.isdigit() else T(name)

    def area_name(self, code):
        a = self.areas.get(code.lower())
        return a["name"] if a else code


class Guide:
    """The route for the chosen options, the current page, and how to show a page."""

    def __init__(self, data, leaguestart=True, optionals=True, bandit="none"):
        self.data = data
        self.leaguestart, self.optionals, self.bandit = leaguestart, optionals, bandit
        self.pos = 0
        self.synced = False  # True once the page is known to match where the player is
        self.misses = 0      # areas in a row that fit neither the page nor the next pages
        self.build()

    # --- which lines and pages apply
    def hidden(self, line):
        return (("twinkrun:" in line and self.leaguestart) or ("leaguestart:" in line and not self.leaguestart)
                or ("optional:" in line and not self.optionals))

    def lines(self, raw):
        """The lines of a page that apply; a hint follows the line it belongs to."""
        out, parent_hidden = [], False
        for line in raw:
            if "quest-check" in line or "act-tracker" in line:
                continue
            hint = "(hint)_" in line
            hid = self.hidden(line) or (hint and parent_hidden)
            if not hint:
                parent_hidden = hid
            if not hid:
                out.append(line)
        return out

    def applies(self, cond):
        if not cond:
            return True
        kind, value = cond[0], cond[1]
        if kind == "league-start":
            return (value == "yes") == self.leaguestart
        if kind == "bandit":
            return self.bandit in value
        return True

    @staticmethod
    def target(lines):
        last = None
        for line in lines:
            for m in re.finditer(r"areaid([a-z0-9_]+)", line):
                last = m.group(1)
        return last

    def build(self):
        """(Re)build the route; keeps the current page if it still applies."""
        keep = self.route[self.pos] if getattr(self, "route", None) else None
        self.route, self.starts, self.targets = [], [], []
        start = FIRST_AREA[self.data.game]
        for i, (_act, cond, raw) in enumerate(self.data.pages):
            if not self.applies(cond):
                continue
            lines = self.lines(raw)
            if not lines:
                continue
            tgt = self.target(lines)
            self.route.append(i)
            self.starts.append(start)
            self.targets.append(tgt)
            start = tgt or start
        if keep is not None:
            self.set_page(keep)

    def set_page(self, raw_index):
        """Go to a page by its index in the data (the nearest following page that applies)."""
        for pos, i in enumerate(self.route):
            if i >= raw_index:
                self.pos = pos
                return
        self.pos = max(0, len(self.route) - 1)

    def page(self, offset=0):
        p = self.pos + offset
        return self.route[p] if 0 <= p < len(self.route) else None

    # --- progress
    RESYNC_AFTER = 3  # areas in a row that fit nowhere near the page before the guide looks it up anew

    def on_area(self, code, live):
        """The player entered an area. Returns True if the page changed.

        Like Exile UI, entering the page's target area moves on one page; nothing
        else moves it. Zones on the way (waypoint hops, side areas from hints) and
        detours to town or hideout keep the page. Only when the guide has no known
        place yet, or after several areas in a row that fit neither the page nor
        the next one, it looks the area up in the whole route (forward first; live
        also backwards). A new character in the first zone starts over."""
        a = code.lower()
        if not self.route:
            return False
        pos, last = self.pos, len(self.route) - 1
        page_act = self.data.pages[self.route[pos]][0]
        fits = True
        if a == FIRST_AREA[self.data.game] and page_act > 0:
            pos = 0  # a new character (going back there in act 1 keeps the page)
        elif self.targets[pos] == a:
            pos = min(pos + 1, last)
        elif self.starts[pos] == a:
            pass
        elif a.endswith("town") or "hideout" in a or a not in self.data.areas:
            return False  # detour or not a campaign area: neither fits nor counts against the page
        else:
            fits = False
            self.misses += 1
            if not self.synced or self.misses >= self.RESYNC_AFTER:
                ahead = [p for p in range(pos + 1, last + 1) if self.starts[p] == a]
                before = [p for p in range(0, pos) if self.starts[p] == a] if live else []
                if ahead or before:
                    pos, fits = (ahead or before)[0], True
        if fits:
            self.misses, self.synced = 0, True
        changed = pos != self.pos
        self.pos = pos
        return changed

    def step(self, delta):
        self.pos = max(0, min(len(self.route) - 1, self.pos + delta))

    # --- showing a page
    def render(self, raw_index, current_act=None):
        """[(kind, markup)] of a page; kind is step, optional, hint or info."""
        if raw_index is None:
            return []
        act, _cond, raw = self.data.pages[raw_index]
        out = []
        for line in self.lines(raw):
            kind = "hint" if "(hint)_" in line else "optional" if "optional:" in line else \
                "info" if re.search(r"\binfo:|how to:", line) else "step"
            out.append((kind, self.markup(line, act if current_act is None else current_act)))
        return out

    def markup(self, line, act):
        line = line.split(" ;", 1)[0]
        line = re.sub(r"\b(?:optional|leaguestart|twinkrun):\s*", "", line)
        line = re.sub(r"\(hint\)_+\s*(?:-\s*)?", "", line).strip()
        parts, pos = [], 0
        for m in TOKEN.finditer(line):
            parts.append(esc(line[pos:m.start()].replace("_", " ")))
            pos = m.end()
            img, colour, word, quest, lvl, area, angle, arena = m.groups()
            tok = m.group(0)
            if img is not None:
                if img.isdigit() and int(img) < 8:
                    parts.append(f'<span foreground="#ffffff" weight="bold">{ARROWS[int(img)]}</span>')
                else:
                    text, col = ICONS.get(img, (img.replace("_", " "), "#c9ced5"))
                    if text:
                        parts.append(f'<span foreground="{col}">{esc(T(text))}</span>')
            elif colour is not None:
                col = COLOURS.get(colour, "#" + colour if re.fullmatch(r"[0-9a-fA-F]{6}", colour) else "#c9ced5")
                word = word.replace("_", " ").replace("||", "→").strip()
                if word:
                    parts.append(f'<span foreground="{col}">{esc(word)}</span>')
            elif quest is not None:
                label, col = QUEST_ITEMS.get(quest, (quest.replace("_", " "), "#e0b85a"))
                parts.append(f'<span foreground="{col}">{esc(T(label))}</span>')
            elif lvl is not None:
                parts.append(f'<span foreground="#8e939a">(Lv {esc(lvl)})</span>')
            elif area is not None:
                info = self.data.areas.get(area)
                name = info["name"] if info else area
                if info and info["act"] != act:
                    name = f"{self.data.act_name(info['act'])} · {name}"
                parts.append(f'<span foreground="#ffffff" weight="bold">{esc(name)}</span>')
            elif angle is not None:
                parts.append(f'<span foreground="#e0b85a">{esc(title(re.sub(r"[0-9]+$", "", angle.replace("_", " ")).strip()))}</span>')
            elif arena is not None:
                parts.append(f'<span foreground="#e8806e">{esc(title(arena.replace("_", " ")))}</span>')
            elif tok == "||":
                parts.append(" → ")
            else:
                parts.append("&amp;")
        parts.append(esc(line[pos:].replace("_", " ")))
        return re.sub(r"\s{2,}", " ", "".join(parts)).strip()

    def facts(self, raw_index, char_class=None):
        """Rewards, bosses and quests of a page: {"rewards": [(label, colour, n, optional)], "bosses": [...],
        "quests": [(quest, [gems] or None, [vendor gems] or None)]}."""
        if raw_index is None:
            return {"rewards": [], "bosses": [], "quests": []}
        _act, _cond, raw = self.data.pages[raw_index]
        rewards = OrderedDict()
        bosses, quests = [], []
        base = ASCENDANCY.get((char_class or "").lower(), (char_class or "").lower()) or None
        def add(label, col, opt):
            label = T(label)
            n, all_opt, _c = rewards.get(label, (0, True, col))
            rewards[label] = (n + 1, all_opt and opt, col)

        for line in self.lines(raw):
            opt = "optional:" in line
            for img in re.findall(r"\(img:([^)]+)\)", line):
                if img in REWARD_ICONS:
                    add(*ICONS[img], opt)
            for q in re.findall(r"\(quest:\(?([^()]*)\)?\)", line):
                if q in QUEST_ITEMS:
                    add(*QUEST_ITEMS[q], opt)
            for b in re.findall(r"arena:(\S+)", line) + re.findall(r"\bkill (?:\(img:[^)]+\) )*([a-z][\w'-]*)", line):
                name = title(b.replace("_", " "))
                if name not in bosses:
                    bosses.append(name)
            for q in re.findall(r"<([^>]+)>", line):
                key = q.replace("_", " ")
                if key in self.data.quest_gems:
                    g = self.data.quest_gems[key]
                    quests.append((title(re.sub(r"[0-9]+$", "", key).strip()),
                                   g["quest"].get(base) if base else None,
                                   g["vendor"].get(base) if base else None))
        return {"rewards": [(label, col, n, opt) for label, (n, opt, col) in rewards.items()],
                "bosses": bosses, "quests": quests}


# ---------- PoE 2 campaign checklist (domistae/poe2-leveling) ----------

# Notes of the checklist the bar leaves out, as (zone name, note label). The pages stay
# unchanged copies of the source; these are only skipped when shown.
#   Clearfell: the 0.5.5 note on where the Verisium Anvil is unlocked (in Act 4, where
#   the checklist says so again; the Runes of Aldur variant stays, for that league only)
HIDDEN_NOTES = {("clearfell", "0.5.5 verisium anvil")}

# one page per act: domistae's acts 1-4, PoE Bar's acts 5-6 (1.0)
CHECKLIST_FILES = tuple((CHECKLIST_DATA, f"act{i}.html") for i in range(1, 5)) \
    + tuple((OWN_DATA, f"act{i}.html") for i in (5, 6))
# zone names of the checklist that the area list spells differently or files under another act
CHECKLIST_ALIASES = {"trial chaos": ["g3_10_airlock"],  # Exile UI: "temple of chaos"
                     "ziggurat refuge": ["g_endgame_town"]}  # the endgame town, at the end of act 6
SEG_COLOURS = {
    "npc": "#e0b85a", "boss": "#e8806e", "item": "#e9d9a6", "strong": "#ffffff",
    "reward": CURRENCY, "reward-gem": GEM, "reward-perm": "#f2c14e", "reward-craft": "#b7a4e0",
    "reward-asc": "#d9a35b", "reward-optional": "#9fb6cf",
}
REWARD_LABELS = {"reward-gem": "gem", "reward-perm": "permanent", "reward-craft": "recipe",
                 "reward-asc": "ascendancy", "reward-optional": "optional"}


def _norm(name):
    """'The Grelwood (Return)' -> 'grelwood'; 'Cemetery of the Eternals' -> 'cemetery eternals'."""
    n = re.sub(r"\(.*?\)|—.*$", "", name.lower())
    n = re.sub(r"[^a-z' ]", " ", n)
    return " ".join(w for w in n.split() if w not in ("the", "of"))


class _ChecklistParser(html.parser.HTMLParser):
    """Reads the zone blocks out of one act page (inside <main>).

    A block is {"name", "flags": [WAYPOINT, TOWN, …], "lvl", "items": [item]}; an item is
    {"kind": step | optional | tip | cue | warning | change | league, "league": key,
    "label": text, "segs": [(class, text)]}. Segment classes: text, npc, boss, loc, item,
    strong, reward(-gem/-perm/-craft/-asc/-optional)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.stack = []      # one role per open element
        self.in_main = False
        self.item = None     # the step or note being read
        self.head = None     # the zone header being read

    def role(self, tag, cls, attrs):
        if tag == "main":
            return "main"
        if not self.in_main:
            return None
        if tag in ("button", "svg", "script", "style"):
            return "ignore"
        if tag == "div":
            if "zone-header" in cls:
                return "header"
            if "step" in cls and "step-check" not in cls and "step-content" not in cls:
                return "step"
            if "note" in cls:
                return "note"
            if "step-check" in cls:
                return "ignore"
            return None
        if tag == "span":
            for c in ("npc", "boss", "loc", "item", "skip", "label", "cue-title", "lvl", "wp", "frag", "map"):
                if c in cls:
                    return c
            if "reward-tag" in cls:
                sub = [c for c in cls if c in ("gem", "perm", "craft", "asc", "optional")]
                return "reward-" + sub[0] if sub else "reward"
        if tag in ("strong", "b"):
            return "strong"
        return None

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "img", "input", "meta", "link", "hr"):
            return
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        r = self.role(tag, cls, a)
        if r == "main":
            self.in_main = True
        elif r == "header":
            self.head = {"name": "", "flags": [], "lvl": None, "items": []}
        elif r == "step":
            self.item = {"kind": "step", "league": None, "label": "", "segs": []}
        elif r == "note":
            kind = next((c for c in cls if c in ("tip", "cue", "warning", "change", "league")), "tip")
            self.item = {"kind": kind, "league": a.get("data-league"), "label": "", "segs": []}
        self.stack.append(r)

    def handle_endtag(self, tag):
        if tag in ("br", "img", "input", "meta", "link", "hr") or not self.stack:
            return
        r = self.stack.pop()
        if r == "main":
            self.in_main = False
        elif r == "header" and self.head is not None:
            self.head["name"] = re.sub(r"\s+", " ", self.head["name"]).strip(" ⚠")
            self.blocks.append(self.head)
            self.head = None
        elif r in ("step", "note") and self.item is not None:
            if self.item["kind"] == "step" and any(c == "skip" for c, _t in self.item["segs"]):
                self.item["kind"] = "optional"
            self.item["segs"] = [(c, t) for c, t in self.item["segs"] if c != "skip"]
            if self.blocks and (self.item["segs"] or self.item["label"]):
                self.blocks[-1]["items"].append(self.item)
            self.item = None

    def handle_data(self, data):
        if not self.in_main or "ignore" in self.stack:
            return
        if self.head is not None:
            after = self.stack[len(self.stack) - self.stack[::-1].index("header"):]
            inner = next((r for r in reversed(after) if r), None)
            if inner == "lvl":
                self.head["lvl"] = data.strip()
            elif inner in ("wp", "frag", "map"):
                self.head["flags"].append(data.strip())
            elif inner is None:
                self.head["name"] += data
            return
        if self.item is None:
            return
        top = max(i for i, r in enumerate(self.stack) if r in ("step", "note"))
        inner = next((r for r in reversed(self.stack[top + 1:]) if r), "text")
        if inner == "label":
            self.item["label"] += data
            return
        if inner == "cue-title":
            inner = "strong"
        text = re.sub(r"\s+", " ", data)
        if not text:
            return
        segs = self.item["segs"]
        if segs and segs[-1][0] == inner:
            segs[-1] = (inner, segs[-1][1] + text)
        else:
            segs.append((inner, text))


class ChecklistData:
    """The PoE 2 campaign checklist: zone blocks in route order, with the area codes they belong to."""

    def __init__(self, areas):
        self.areas = areas  # GuideData.areas of PoE 2
        by_name = {}
        for code, info in areas.items():
            by_name.setdefault(_norm(info["name"]), []).append(code)
        self.blocks = []
        for act, (folder, fname) in enumerate(CHECKLIST_FILES):
            p = _ChecklistParser()
            with open(os.path.join(folder, fname), encoding="utf-8") as f:
                p.feed(f.read())
            p.close()
            for b in p.blocks:
                key = _norm(b["name"])
                codes = CHECKLIST_ALIASES.get(key) or [c for c in by_name.get(key, []) if areas[c]["act"] == act]
                # zones the block's steps name ("Enter Grim Tangle → take WP → return"): side trips
                mentions = set()
                for it in b["items"]:
                    if it["kind"] in ("step", "optional"):
                        for cls, text in it["segs"]:
                            if cls == "loc":
                                mentions.update(c.lower() for c in by_name.get(_norm(text), [])
                                                if areas[c]["act"] == act)
                b.update(act=act, codes=[c.lower() for c in codes], mentions=mentions,
                         town=any(c.endswith("town") for c in codes))
                self.blocks.append(b)


class Checklist:
    """Where the player is in the checklist, following the zone changes of the game log.

    Entering a zone moves to the next block of that zone (forward); a town only counts
    when its block comes next, so a portal to town for selling keeps the block. Zones
    the checklist does not name (side areas, hideout) keep it too. Only after several
    unknown areas in a row does it look the zone up from the start (live play only).

    Side trips: a zone the current block's steps name (a waypoint to fetch, then back)
    keeps the block. If that zone is also the next block's, the checklist moves on but
    goes back when the player returns to the zone they came from."""

    RESYNC_AFTER = 3

    def __init__(self, data, optionals=True):
        self.data = data
        self.optionals = optionals
        self.pos = 0
        self.synced = False
        self.misses = 0
        self.came_from = None  # block left for a zone it named (to go back on return)
        self.side_done = set()  # blocks already seen on such a trip (skipped as "next")

    def next_coded(self, pos):
        """The next block with a zone, past blocks already seen on a side trip."""
        for p in range(pos + 1, len(self.data.blocks)):
            if self.data.blocks[p]["codes"] and p not in self.side_done:
                return p
        return None

    def on_area(self, code, live):
        a = code.lower()
        blocks = self.data.blocks
        if not blocks:
            return False
        cur = blocks[self.pos]
        new = self.pos
        if a == FIRST_AREA["poe2"] and cur["act"] > 0:
            new = 0  # a new character
        elif a in cur["codes"]:
            pass
        elif not self.synced:
            hit = [p for p, b in enumerate(blocks) if a in b["codes"]]
            if not hit:
                return False
            new = hit[0]
        elif a.endswith("town") and not any(a in b["codes"] and not b["town"] for b in blocks):
            nxt = self.next_coded(self.pos)
            if nxt is None or a not in blocks[nxt]["codes"]:
                return False  # a detour to town: keep the block
            new = nxt
        elif self.came_from is not None and a in blocks[self.came_from]["codes"]:
            self.side_done.add(self.pos)  # back from a side trip
            self.pos, self.came_from, self.misses = self.came_from, None, 0
            return True
        else:
            nxt = self.next_coded(self.pos)
            soon = range(self.pos + 1, (nxt if nxt is not None else self.pos) + 1)
            if a in cur["mentions"] and not any(a in blocks[p]["codes"] for p in soon):
                return False  # a side trip the block's steps name
            ahead = [p for p in range(self.pos + 1, len(blocks)) if a in blocks[p]["codes"]]
            if ahead:
                new = ahead[0]
                if a in cur["mentions"]:
                    self.came_from = self.pos
                    self.misses, self.synced = 0, True
                    changed, self.pos = new != self.pos, new
                    return changed
            else:
                self.misses += 1
                if not (live and self.misses >= self.RESYNC_AFTER):
                    return False
                before = [p for p in range(self.pos) if a in blocks[p]["codes"]]
                if not before:
                    return False
                new = before[-1]
        self.misses, self.synced, self.came_from = 0, True, None
        self.side_done.clear()
        changed = new != self.pos
        self.pos = new
        return changed

    def step(self, delta):
        self.came_from = None
        self.side_done.clear()
        self.pos = max(0, min(len(self.data.blocks) - 1, self.pos + delta))

    def block(self, offset=0):
        p = self.pos + offset
        return self.data.blocks[p] if 0 <= p < len(self.data.blocks) else None

    def zone_code(self, block):
        """The area a block is about (its first code), for the zone card."""
        return block["codes"][0] if block and block["codes"] else None

    @staticmethod
    def segs_markup(segs):
        out = []
        for cls, text in segs:
            t = esc(text)
            if cls == "loc":
                out.append(f'<span foreground="#ffffff" weight="bold">{t}</span>')
            elif cls in SEG_COLOURS:
                out.append(f'<span foreground="{SEG_COLOURS[cls]}">{t}</span>')
            else:
                out.append(t)
        return re.sub(r"\s{2,}", " ", "".join(out)).strip()

    def render(self, block, league=""):
        """[(kind, markup)] of a block: visual cue first, then steps with their tips, notes."""
        if block is None:
            return []
        slug = re.sub(r"[^a-z0-9]+", "-", (league or "").lower()).strip("-")
        zone = (block.get("name") or "").strip().lower()
        cues, rows = [], []
        for it in block["items"]:
            kind = it["kind"]
            if kind == "optional" and not self.optionals:
                continue
            if (zone, (it.get("label") or "").strip().lower()) in HIDDEN_NOTES:
                continue
            mk = self.segs_markup(it["segs"])
            label = esc(it["label"].strip())
            if kind == "cue":
                cues.append(("cue", f'<span foreground="#9fd0e8">{esc(T("Look for:"))}</span> ' + mk))
            elif kind in ("step", "optional"):
                rows.append((kind, mk))
            elif kind == "tip":
                rows.append(("hint", mk))
            elif kind == "league":
                if not it["league"] or it["league"] not in slug:
                    continue  # only for a league that is not the one played
                name = title(it["league"].replace("-", " "))
                rows.append(("info", f'<span foreground="#b7a4e0">{esc(T("{league} only:", league=name))}</span> {mk}'))
            elif kind == "warning":
                rows.append(("info", f'<span foreground="#e8806e">⚠</span> {mk}'))
            else:  # change: what the current patch changed
                rows.append(("info", (f'<span foreground="#e0b85a">{label}:</span> ' if label else "") + mk))
        return cues + rows

    def facts(self, block):
        """{"rewards": [(label, colour, n, optional)], "bosses": [...]} of a block."""
        rewards, bosses = OrderedDict(), []
        if block is None:
            return {"rewards": [], "bosses": []}
        for it in block["items"]:
            if it["kind"] not in ("step", "optional") or (it["kind"] == "optional" and not self.optionals):
                continue
            opt = it["kind"] == "optional"
            for cls, text in it["segs"]:
                text = text.strip()
                if cls.startswith("reward") and text and text != "WP":
                    n, all_opt, col = rewards.get(text, (0, True, SEG_COLOURS.get(cls, CURRENCY)))
                    rewards[text] = (n + 1, all_opt and (opt or cls == "reward-optional"), col)
                elif cls == "boss" and text and text not in bosses:
                    bosses.append(text)
        return {"rewards": [(label, col, n, opt) for label, (n, opt, col) in rewards.items()],
                "bosses": bosses}


class Speedrun:
    """Campaign timer with splits per act.

    Starts when a new character enters the first zone. Going back there during act 1
    keeps the run (a waypoint, a detour); but when a level-up in the log names another
    character while the run is still in act 1, that is a new character: the run starts
    over, counted from its last entry into the first zone. Counts while you are in a
    campaign area and not AFK; pauses in hideouts, maps and between game sessions.
    Each act's time is compared with your best time for that act. reset() clears the
    run by hand (the best times stay)."""

    def __init__(self, data, state):
        self.data = data
        self.s = state  # persisted dict
        self.s.setdefault("best", {})
        if data.game == "poe2" and self.s.get("v", 0) < 1:
            self._to_1_0()
        self.active_since = self.s.get("last") if self.s.get("active") else None

    def _to_1_0(self):
        """PoE 2 1.0 replaced the interludes (acts 5-7 of the timer) with Acts 5 and 6:
        their best times and the campaign total belong to another route. A run that was
        in an interlude goes on in Act 4, where 1.0 put those characters (Kingsmarch)."""
        best = self.s["best"]
        for k in [k for k in best if k == "total" or (k.isdigit() and int(k) >= POE2_OLD_ACTS)]:
            del best[k]
        if self.running() and self.s.get("act", 0) >= POE2_OLD_ACTS:
            acts = self.s.setdefault("acts", {})
            back = sum(acts.pop(k) for k in [k for k in acts if int(k) >= POE2_OLD_ACTS])
            last = str(POE2_OLD_ACTS - 1)
            acts[last] = acts.get(last, 0.0) + back
            self.s["act"] = POE2_OLD_ACTS - 1
        self.s["v"] = 1

    def running(self):
        return bool(self.s.get("start")) and not self.s.get("done")

    def _acc(self, t):
        if self.active_since is not None and self.running():
            d = max(0.0, t - self.active_since)
            self.s["elapsed"] = self.s.get("elapsed", 0.0) + d
            acts = self.s.setdefault("acts", {})
            k = str(self.s.get("act", 0))
            acts[k] = acts.get(k, 0.0) + d
            if self.s.get("redo") and self.s.get("act", 0) == 0:
                self.s["redo"]["elapsed"] += d  # the time since the last entry into the first zone

    def reset(self):
        """Clear the run by hand; the next one starts in the first zone. Best times stay."""
        best, v = self.s.get("best", {}), self.s.get("v")
        self.s.clear()
        self.s["best"] = best
        if v is not None:
            self.s["v"] = v
        self.active_since = None

    def _new_character(self, t, name):
        """Another character levelled up during act 1: start the run over from its entry
        into the first zone (or from now, if that entry is not in the log)."""
        self._acc(t)
        redo = self.s.get("redo") or {"t": t, "elapsed": 0.0}
        self.s.update({"start": redo["t"], "elapsed": redo["elapsed"], "acts": {"0": redo["elapsed"]},
                       "act": 0, "done": False, "char": name, "redo": None})
        if self.active_since is not None:
            self.active_since = t

    def feed(self, ev):
        """One event from gamelog.LogState.events. Returns True if something changed."""
        t = ev[1]
        kind = ev[0]
        if kind == "char":  # read again after a restart it changes nothing: no time check
            name = ev[2]
            if not self.running() or name == self.s.get("char"):
                return False
            if self.s.get("char") is None:
                self.s["char"] = name  # the run's character, from its first level-up
            elif self.s.get("act", 0) == 0:
                self._new_character(t, name)
            else:
                return False  # another character later in the campaign (an alt): not this run
            self.s["active"] = self.active_since is not None
            return True
        if t <= self.s.get("last", 0):
            return False  # already counted (the log is read again after a restart)
        if kind == "session":
            self.active_since = None  # the time between two game sessions does not count
        elif kind == "afk":
            self._acc(t)
            self.active_since = None if ev[2] else (t if self.in_campaign() else None)
        elif kind == "area":
            self._acc(t)
            code = ev[2].lower()
            info = self.data.areas.get(code)
            last_act = len(ACT_NAMES[self.data.game]) - 1
            if code == FIRST_AREA[self.data.game] and not (self.running() and self.s.get("act", 0) == 0):
                # a new character (going back there during act 1 keeps the run)
                self.s.update({"start": t, "elapsed": 0.0, "acts": {}, "act": 0, "done": False, "code": code,
                               "char": None, "redo": None})
            elif code == FIRST_AREA[self.data.game]:
                # back in the first zone during act 1: the same character, or a new one; a
                # level-up of another character will tell (see _new_character)
                self.s["redo"] = {"t": t, "elapsed": 0.0}
            elif self.running() and info is not None and "labyrinth" not in code:
                # (Exile UI lists the Labyrinth's Aspirants' Plaza under act 10; visiting it is no act change)
                act = self.s.get("act", 0)
                if info["act"] > act:
                    self.split(act)
                    self.s["act"] = info["act"]
                    if info["act"] >= last_act:  # endgame reached: the campaign is done
                        self.s["done"] = True
                        tot = self.s.get("elapsed", 0.0)
                        if tot < self.s["best"].get("total", float("inf")):
                            self.s["best"]["total"] = tot
            self.s["code"] = code
            self.active_since = t if (self.campaign_area(code) and self.running()) else None
        self.s["last"] = t
        self.s["active"] = self.active_since is not None
        return True

    def campaign_area(self, code):
        """Campaign zones and towns count; also ones the guide data does not know yet (a new act)."""
        return (code in self.data.areas or area_kind(code) in ("campaign", "town")) \
            and "labyrinth" not in code and not code.endswith("endgame_town")

    def in_campaign(self):
        return self.campaign_area(self.s.get("code", "")) and self.running()

    def split(self, act):
        k = str(act)
        t = self.s.get("acts", {}).get(k)
        if t and t < self.s["best"].get(k, float("inf")):
            self.s["best"][k] = t

    def pause(self, t):
        """The game was closed: count up to now, then stop."""
        self._acc(t)
        self.active_since = None
        self.s["last"] = max(self.s.get("last", 0), t)
        self.s["active"] = False

    def total(self, now):
        extra = now - self.active_since if (self.active_since is not None and self.running()) else 0.0
        return self.s.get("elapsed", 0.0) + max(0.0, extra)

    def act_time(self, now, act=None):
        act = self.s.get("act", 0) if act is None else act
        t = self.s.get("acts", {}).get(str(act), 0.0)
        if act == self.s.get("act", 0) and self.active_since is not None and self.running():
            t += max(0.0, now - self.active_since)
        return t

    def splits(self):
        """[(act, seconds, delta to best or None)] of the finished acts."""
        cur = self.s.get("act", 0)
        out = []
        for k, sec in sorted(self.s.get("acts", {}).items(), key=lambda kv: int(kv[0])):
            a = int(k)
            if a >= cur and not self.s.get("done"):
                continue
            best = self.s["best"].get(k)
            out.append((a, sec, (sec - best) if best is not None and best != sec else None))
        return out


class GuideSession:
    """Guide + speedrun of one game, fed with the events of the game log; keeps the state on disk."""

    def __init__(self, game, settings):
        self.game = game
        self.data = GuideData(game)
        self.all_state = load_json(STATE_PATH, {})
        st = self.all_state.setdefault(game, {})
        self.guide = Guide(self.data, settings.get("guide_leaguestart", True),
                           settings.get("guide_optionals", True), settings.get("guide_bandit", "none"))
        if "page" in st:
            self.guide.set_page(st["page"])
            self.guide.synced = True
        self.guide_last = st.get("guide_last", 0)  # time of the last zone change the guide has handled
        # PoE 2: domistae's campaign checklist, followed alongside Exile UI's pages
        self.checklist = None
        if game == "poe2":
            try:
                self.checklist = Checklist(ChecklistData(self.data.areas), settings.get("guide_optionals", True))
            except (OSError, ValueError):
                self.checklist = None
        if self.checklist is not None and "checklist" in st:
            cs = st["checklist"]
            self.checklist.pos = max(0, min(len(self.checklist.data.blocks) - 1, int(cs.get("pos", 0))))
            self.checklist.synced = bool(cs.get("synced"))
        self.source = settings.get("guide_source_poe2", "domistae")
        self.speedrun = Speedrun(self.data, st.setdefault("timer", {}))
        self.seen = (None, 0)  # (log session id, number of events already handled)

    def feed(self, logstate, live):
        """Handle the log events not seen yet. Returns True if the page or timer changed.

        After a restart the log of the running session is read again; zone changes
        the guide (or the timer) already handled before are skipped by their time."""
        sid, n = self.seen
        if sid != logstate.session_id:
            n = 0
        changed = False
        for ev in logstate.events[n:]:
            if ev[0] == "area" and ev[1] > self.guide_last:
                self.guide.on_area(ev[2], live)
                if self.checklist is not None:
                    self.checklist.on_area(ev[2], live)
                self.guide_last = ev[1]
                changed = True
            changed |= self.speedrun.feed(ev)
        self.seen = (logstate.session_id, len(logstate.events))
        if changed:
            self.save()
        return changed

    def configure(self, settings):
        self.guide.leaguestart = settings.get("guide_leaguestart", True)
        self.guide.optionals = settings.get("guide_optionals", True)
        self.guide.bandit = settings.get("guide_bandit", "none")
        self.guide.build()
        if self.checklist is not None:
            self.checklist.optionals = self.guide.optionals
        self.source = settings.get("guide_source_poe2", "domistae")
        self.save()

    def uses_checklist(self):
        """PoE 2 shows domistae's checklist unless the settings choose Exile UI's route."""
        return self.checklist is not None and self.source != "exileui"

    def step(self, delta):
        if self.uses_checklist():
            self.checklist.step(delta)
        else:
            self.guide.step(delta)
        self.save()

    def pause(self, t):
        self.speedrun.pause(t)
        self.save()

    def reset_speedrun(self):
        self.speedrun.reset()
        self.save()

    def save(self):
        st = self.all_state.setdefault(self.game, {})
        page = self.guide.page()
        if page is not None:
            st["page"] = page
        st["guide_last"] = self.guide_last
        if self.checklist is not None:
            st["checklist"] = {"pos": self.checklist.pos, "synced": self.checklist.synced}
        st["timer"] = self.speedrun.s
        save_json(STATE_PATH, self.all_state)

    def has_area(self, code):
        return code is not None and code.lower() in self.data.areas

    def is_campaign(self, code):
        """Where the guide layer belongs: campaign zones and towns, known to the data or not."""
        return code is not None and self.speedrun.campaign_area(code.lower())
