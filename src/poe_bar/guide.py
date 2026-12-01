"""Zone guide: the second layer of the bar (route, rewards, zone facts, speedrun timer).

Data: the default leveling guides and area lists of Exile UI by Lailloken
(https://github.com/Lailloken/Exile-UI, MIT license), unchanged copies in
data/exile-ui/ (see SOURCE.md there; tools/update-guides.py refreshes them). The
guide is a list of pages per act; each page says what to do in one zone to get
through it quickly (compass directions, bosses, quests) and which optional
rewards are there (uncut gems, currency, books, trials, crafting recipes).

Nothing here touches the game. The guide follows the zone changes PoE Bar already
reads from the game's log file (gamelog.py); its page and the speedrun timer are
kept in ~/.cache/poe-bar/guide.json. The parser is plain Python without GTK.
"""
import json
import os
import re
from collections import OrderedDict

from .config import load_json, save_json
from .gamelog import area_kind

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "exile-ui")
STATE_PATH = os.path.expanduser("~/.cache/poe-bar/guide.json")
FIRST_AREA = {"poe1": "1_1_1", "poe2": "g1_1"}  # a new character starts here
ACT_NAMES = {
    "poe1": [f"Akt {i}" for i in range(1, 11)] + ["Endgame"],
    "poe2": ["Akt 1", "Akt 2", "Akt 3", "Akt 4", "Interlude 1", "Interlude 2", "Interlude 3", "Endgame"],
}
ACT_SHORT = {"poe1": [f"A{i}" for i in range(1, 11)] + ["E"],
             "poe2": ["A1", "A2", "A3", "A4", "I1", "I2", "I3", "E"]}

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
QUEST_ITEMS = {"book": ("Buch: Skill-Punkte", "#f2c14e"), "buff": ("Permanenter Buff", "#f2c14e"),
               "ascend": ("Aufstiegsprüfung", "#d9a35b")}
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


def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


class GuideData:
    """Areas, guide pages and (PoE 1) quest gem rewards of one game."""

    def __init__(self, game):
        self.game = game
        self.areas = {}
        for act, zones in enumerate(_load(f"areas-{game}.json")):
            for z in zones:
                rec = z.get("recommendation")
                self.areas[z["id"].lower()] = {
                    "act": act, "name": title(z.get("name", z["id"])), "lvl": z.get("lvl"),
                    "rec": tuple(x.strip() for x in rec.split("|")) if rec else None,
                    "recipe": z.get("crafting_recipe")}
        self.pages = []  # (act, condition or None, lines)
        for act, pages in enumerate(_load(f"guide-{game}.json")):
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
        return names[act] if 0 <= act < len(names) else f"Akt {act + 1}"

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
                        parts.append(f'<span foreground="{col}">{esc(text)}</span>')
            elif colour is not None:
                col = COLOURS.get(colour, "#" + colour if re.fullmatch(r"[0-9a-fA-F]{6}", colour) else "#c9ced5")
                word = word.replace("_", " ").replace("||", "→").strip()
                if word:
                    parts.append(f'<span foreground="{col}">{esc(word)}</span>')
            elif quest is not None:
                label, col = QUEST_ITEMS.get(quest, (quest.replace("_", " "), "#e0b85a"))
                parts.append(f'<span foreground="{col}">{esc(label)}</span>')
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


class Speedrun:
    """Campaign timer with splits per act.

    Starts when a new character enters the first zone. Counts while you are in a
    campaign area and not AFK; pauses in hideouts, maps and between game sessions.
    Each act's time is compared with your best time for that act."""

    def __init__(self, data, state):
        self.data = data
        self.s = state  # persisted dict
        self.s.setdefault("best", {})
        self.active_since = self.s.get("last") if self.s.get("active") else None

    def running(self):
        return bool(self.s.get("start")) and not self.s.get("done")

    def _acc(self, t):
        if self.active_since is not None and self.running():
            d = max(0.0, t - self.active_since)
            self.s["elapsed"] = self.s.get("elapsed", 0.0) + d
            acts = self.s.setdefault("acts", {})
            k = str(self.s.get("act", 0))
            acts[k] = acts.get(k, 0.0) + d

    def feed(self, ev):
        """One event from gamelog.LogState.events. Returns True if something changed."""
        t = ev[1]
        if t <= self.s.get("last", 0):
            return False  # already counted (the log is read again after a restart)
        kind = ev[0]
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
                self.s.update({"start": t, "elapsed": 0.0, "acts": {}, "act": 0, "done": False, "code": code})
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
        self.save()

    def step(self, delta):
        self.guide.step(delta)
        self.save()

    def pause(self, t):
        self.speedrun.pause(t)
        self.save()

    def save(self):
        st = self.all_state.setdefault(self.game, {})
        page = self.guide.page()
        if page is not None:
            st["page"] = page
        st["guide_last"] = self.guide_last
        st["timer"] = self.speedrun.s
        save_json(STATE_PATH, self.all_state)

    def has_area(self, code):
        return code is not None and code.lower() in self.data.areas

    def is_campaign(self, code):
        """Where the guide layer belongs: campaign zones and towns, known to the data or not."""
        return code is not None and self.speedrun.campaign_area(code.lower())
