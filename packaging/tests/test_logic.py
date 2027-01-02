#!/usr/bin/env python3
"""Logic tests without a window: the bar's layout model, the Twitch parser, the elements, the campaign timer,
prices and picture recognition for PoE 2's windows.

    python3 packaging/tests/test_logic.py
"""
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))

from poe_bar.layoutmodel import HIDDEN, UNDO_MAX, LayoutModel  # noqa: E402

MODULES = {
    "tools": {"pc": True},
    "links": {"flex": True},
    "run": {},
    "regex": {},
    "mnav": {"locked": "market"},
    "cinfo": {"locked": "chart"},
    "rates": {},
    "chart": {"flex": True},
    "gzone": {"locked": "guide"},
    "gnow": {"flex": True},
    "twitch": {},
}
LAYERS = (("market", "Main"), ("chart", "Chart"), ("guide", "Guide"))
DEFAULT = {"market": ["tools", "links", "run", "regex", "mnav"], "chart": ["cinfo", "rates", "chart"],
           "guide": ["gzone", "gnow"]}


def model(standalone=True, applied=None):
    lay = {"market": ["links", "run", "regex", "mnav"], "chart": ["cinfo", "rates", "chart"],
           "guide": ["gzone", "gnow"]}
    return LayoutModel(MODULES, LAYERS, DEFAULT, lay, ["twitch"], {"run": 1.5}, True,
                       standalone=standalone,
                       on_apply=(lambda m: applied.append(m.layers_only())) if applied is not None else None)


class LayoutModelTest(unittest.TestCase):
    def test_move_within_layer(self):
        m = model()
        self.assertTrue(m.move("regex", "market", 0))
        self.assertEqual(m.lay["market"], ["regex", "links", "run", "mnav"])
        # to its own place: no change
        self.assertFalse(m.move("regex", "market", 0))
        self.assertFalse(m.move("regex", "market", 1))  # (index counted before taking it out)

    def test_move_right_counts_before_removal(self):
        m = model()
        self.assertTrue(m.move("links", "market", 3))  # before mnav
        self.assertEqual(m.lay["market"], ["run", "regex", "links", "mnav"])

    def test_move_to_other_layer_and_hidden(self):
        m = model()
        self.assertTrue(m.move("regex", "chart", 1))
        self.assertEqual(m.lay["chart"], ["cinfo", "regex", "rates", "chart"])
        self.assertTrue(m.hide("rates"))
        self.assertIn("rates", m.lay[HIDDEN])
        self.assertTrue(m.move("twitch", "guide", None))
        self.assertEqual(m.lay["guide"][-1], "twitch")
        self.assertNotIn("twitch", m.lay[HIDDEN])

    def test_locked_rules(self):
        m = model()
        self.assertFalse(m.move("mnav", "chart", 0))
        self.assertFalse(m.hide("cinfo"))
        self.assertTrue(m.move("mnav", "market", 0))  # within its own layer it may move
        self.assertEqual(m.lay["market"][0], "mnav")

    def test_pc_only_module(self):
        self.assertNotIn("tools", [x for ids in model(standalone=True).lay.values() for x in ids])
        m = model(standalone=True)
        self.assertFalse(m.move("tools", "market", 0))
        pc = LayoutModel(MODULES, LAYERS, DEFAULT, DEFAULT, [], {}, True, standalone=False)
        self.assertEqual(pc.lay["market"][0], "tools")

    def test_sizes_snap_and_clamp(self):
        m = model()
        self.assertEqual(m.sizes["run"], 1.5)
        m.set_size("run", 1.234)
        self.assertEqual(m.sizes["run"], 1.25)
        m.set_size("run", 9)
        self.assertEqual(m.sizes["run"], 2.0)
        m.set_size("run", 0.1)
        self.assertEqual(m.sizes["run"], 0.5)
        self.assertFalse(m.set_size("run", 0.51))  # snaps to the same 0.5

    def test_undo(self):
        m = model()
        before = m.state()
        m.move("regex", "chart", 0)
        m.set_size("run", 1.0)
        m.set_statues(False)
        self.assertTrue(m.undo())
        self.assertTrue(m.statues)
        self.assertTrue(m.undo())
        self.assertEqual(m.sizes["run"], 1.5)
        self.assertTrue(m.undo())
        self.assertEqual(m.state(), before)
        self.assertFalse(m.undo())

    def test_undo_is_bounded(self):
        m = model()
        for _ in range(UNDO_MAX + 10):
            m.shift("run", 1)
            m.shift("run", -1)
        self.assertEqual(len(m.undo_stack), UNDO_MAX)

    def test_reset(self):
        m = model()
        m.move("regex", "chart", 0)
        m.set_size("run", 2)
        m.reset()
        self.assertEqual(m.lay["market"], ["links", "run", "regex", "mnav"])  # no "tools" (standalone)
        self.assertEqual(m.sizes["run"], 1.0)
        self.assertIn("twitch", m.lay[HIDDEN])
        self.assertTrue(m.undo())
        self.assertEqual(m.lay["chart"][0], "regex")

    def test_apply_and_listeners(self):
        applied, heard = [], []
        m = model(applied=applied)
        m.listeners.append(lambda mm: heard.append(1))
        m.shift("run", 1)
        self.assertEqual(applied[-1]["market"], ["links", "regex", "run", "mnav"])
        self.assertEqual(len(heard), 1)
        m.set_size("run", 1.2, record=True, notify=False)  # live preview: no apply yet
        self.assertEqual(len(applied), 1)


from poe_bar import twitch  # noqa: E402


class TwitchParserTest(unittest.TestCase):
    LINE = ("@badge-info=subscriber/12;badges=moderator/1,subscriber/12;color=#0000FF;display-name=Some\\sOne;"
            "emotes=25:0-4,12-16/1902:6-10;id=abc-1;room-id=123;tmi-sent-ts=1700000000000;user-id=42 "
            ":someone!someone@someone.tmi.twitch.tv PRIVMSG #chan :Kappa Keepo Kappa")

    def test_privmsg(self):
        m = twitch.parse(self.LINE)
        self.assertEqual(m["command"], "PRIVMSG")
        self.assertEqual(m["params"], ["#chan"])
        self.assertEqual(m["nick"], "someone")
        self.assertEqual(m["tags"]["display-name"], "Some One")  # \s is an escaped space
        ev = twitch.event_of(m)
        self.assertEqual(ev["kind"], "message")
        self.assertEqual(ev["text"], "Kappa Keepo Kappa")
        self.assertEqual(ev["roles"], ["mod", "sub"])
        self.assertEqual(ev["emotes"], [(0, 4, "25"), (6, 10, "1902"), (12, 16, "25")])
        self.assertEqual(ev["id"], "abc-1")
        self.assertAlmostEqual(ev["ts"], 1700000000.0)

    def test_tag_escapes(self):
        m = twitch.parse("@display-name=a\\sb\\:c;x=\\\\ :n!n@n PRIVMSG #c :hi")
        self.assertEqual(m["tags"]["display-name"], "a b;c")
        self.assertEqual(m["tags"]["x"], "\\")

    def test_action(self):
        ev = twitch.event_of(twitch.parse(":n!n@n PRIVMSG #c :\x01ACTION waves\x01"))
        self.assertTrue(ev["action"])
        self.assertEqual(ev["text"], "waves")

    def test_clear_and_room(self):
        ev = twitch.event_of(twitch.parse("@target-msg-id=abc-1 :tmi.twitch.tv CLEARMSG #chan :Kappa"))
        self.assertEqual(ev, {"kind": "delete", "msg_id": "abc-1"})
        ev = twitch.event_of(twitch.parse("@target-user-id=42 :tmi.twitch.tv CLEARCHAT #chan :someone"))
        self.assertEqual(ev, {"kind": "clear_user", "user_id": "42", "login": "someone"})
        self.assertEqual(twitch.event_of(twitch.parse(":tmi.twitch.tv CLEARCHAT #chan")), {"kind": "clear"})
        ev = twitch.event_of(twitch.parse("@emote-only=0;room-id=123;slow=0 :tmi.twitch.tv ROOMSTATE #chan"))
        self.assertEqual(ev, {"kind": "room", "room_id": "123"})
        self.assertIsNone(twitch.event_of(twitch.parse(":tmi.twitch.tv 001 justinfan1 :Welcome")))

    def test_channel_names(self):
        self.assertEqual(twitch.clean_channel("#SomeOne "), "someone")
        self.assertEqual(twitch.clean_channel("https://www.twitch.tv/zizaran/"), "zizaran")
        self.assertEqual(twitch.clean_channel("no spaces please"), "")
        self.assertEqual(twitch.clean_channel("ab"), "")

    def test_message_parts(self):
        text = "Kappa hi OMEGALUL there Kappa!"
        parts = twitch.message_parts(text, [(0, 4, "25")], {"OMEGALUL": "7tv:1"})
        self.assertEqual(parts, [("emote", "twitch:25", "Kappa"), ("text", " hi "), ("emote", "7tv:1", "OMEGALUL"),
                                 ("text", " there Kappa!")])
        # an emote range past the end of the text is ignored
        self.assertEqual(twitch.message_parts("hi", [(0, 9, "1")], {}), [("text", "hi")])
        # code points, not bytes: an emote after an emoji
        parts = twitch.message_parts("😀 Kappa", [(2, 6, "25")], {})
        self.assertEqual(parts, [("text", "😀 "), ("emote", "twitch:25", "Kappa")])


class EmotePrecedenceTest(unittest.TestCase):
    def test_merge(self):
        from poe_bar import emotes
        sets = {("ffz", "global"): {"LUL": ("ffz:1", "u1"), "FFZonly": ("ffz:2", "u2")},
                ("bttv", "global"): {"LUL": ("bttv:1", "u3")},
                ("7tv", "global"): {"LUL": ("7tv:1", "u4"), "Clap": ("7tv:2", "u5")},
                ("ffz", "channel"): {"Clap": ("ffz:9", "u6")}}
        names, urls = emotes.merge(sets, ["7tv", "bttv", "ffz"])
        self.assertEqual(names["LUL"], "7tv:1")      # 7TV before BTTV before FFZ
        self.assertEqual(names["Clap"], "ffz:9")     # a channel emote before any global one
        self.assertEqual(names["FFZonly"], "ffz:2")
        self.assertEqual(urls["7tv:1"], "u4")
        names, _ = emotes.merge(sets, ["bttv", "ffz"])  # 7TV switched off
        self.assertEqual(names["LUL"], "bttv:1")


from poe_bar import elements  # noqa: E402

LINKS_T = {"poe1": [("Trade", "u", ""), ("poedb", "u", ""), ("Cluster-Calc", "u", "")],
           "poe2": [("Trade", "u", ""), ("poe2db", "u", ""), ("Renly's Tools", "u", "")]}


class ElementsTest(unittest.TestCase):
    def known(self, own=None, standalone=True):
        return elements.catalog(LINKS_T, own or {}, standalone)

    def test_catalog(self):
        k = self.known()
        self.assertIn("link:trade", k)
        self.assertEqual(k["link:db"]["name"], "poedb / poe2db")
        self.assertIn("link:cluster", k)   # PoE 1 only, still known
        self.assertNotIn("browser", k)     # PC edition only
        self.assertIn("browser", self.known(standalone=False))
        own = self.known({"poe2": [["Mobalytics", "https://mobalytics.gg"]]})
        oid = elements.own_id("https://mobalytics.gg")
        self.assertEqual(own[oid]["name"], "Mobalytics")
        self.assertEqual(own[oid]["family"], "link")

    def test_default(self):
        layers, hidden = elements.repair(None, self.known())
        self.assertEqual(layers["market"][:3], ["link:trade", "link:db", "link:renly"])
        i = layers["market"].index("regex")
        self.assertEqual(layers["market"][i:i + 4], ["regex", "tops", "chart", "status"])   # the market in Main
        self.assertEqual((layers["chart"], layers["top"]), ([], []))
        self.assertEqual(hidden, [e for e in elements.DEFAULT_HIDDEN if e in self.known()])
        self.assertIn("go_chart", hidden)
        self.assertEqual(sorted(x for ids in layers.values() for x in ids) + hidden,
                         sorted(x for ids in layers.values() for x in ids) + hidden)

    def test_old_arrangement(self):
        old = {"market": ["tools", "links", "run", "regex", "mnav"], "chart": ["cinfo", "rates", "chart"],
               "guide": ["gzone", "gnow", "gnext", "ginfo", "gspeed"]}
        layers, hidden = elements.repair(old, self.known())
        m = layers["market"]
        self.assertEqual(m[0], "link:trade")
        self.assertEqual(m[-5:], ["go_chart", "status", "refresh", "settings", "quit"])
        self.assertIn("go_top", hidden)     # new to it, and hidden in the default: hidden here too
        self.assertEqual(layers["chart"][:4], ["cinfo", "go_main_c", "refresh_c", "settings_c"])
        self.assertEqual(layers["guide"][1:3], ["guide_prev", "guide_next"])
        self.assertIn("twitch", hidden)    # it was not placed

    def test_hide_button_joins_a_saved_arrangement(self):
        saved = {"market": ["run", "go_chart", "status", "refresh", "settings", "quit"], "chart": ["cinfo"],
                 "guide": ["gzone", "go_main_g", "settings_g", "quit_g", "gnow"], "hidden": ["twitch"]}
        layers, hidden = elements.repair(saved, self.known(standalone=False))
        self.assertEqual(layers["market"][-3:], ["settings", "hide", "quit"])
        i = layers["guide"].index("settings_g")
        self.assertEqual(layers["guide"][i:i + 3], ["settings_g", "hide_g", "quit_g"])
        self.assertNotIn("hide", hidden)
        k = self.known()                   # the AppImage and Windows builds dock themselves: hidden,
        self.assertNotIn("hide", k)        # the bar would give its strip back to the game
        self.assertNotIn("hide_g", k)

    def test_removed_part_is_forgotten(self):
        """The Market Ratio card of the test builds is gone; what was saved with it still works."""
        from poe_bar import elements
        k = self.known(standalone=False)
        self.assertNotIn("ratio", k)
        layers, hidden = elements.repair({"market": ["run", "ratio", "regex"], "chart": [], "guide": [], "hidden": []}, k)
        self.assertNotIn("ratio", sum(layers.values(), hidden))
        i = layers["market"].index("run")
        self.assertEqual(layers["market"][i + 1], "regex")
        self.assertNotIn("ratio", sum(elements.repair({"market": ["run"], "hidden": ["ratio"]}, k)[0].values(), []))

    def test_old_hidden_part_stays_hidden(self):
        old = {"market": ["links", "run", "mnav"], "chart": ["cinfo", "rates", "chart"],
               "guide": ["gzone", "gnow", "gnext", "ginfo", "gspeed"]}
        layers, hidden = elements.repair(old, self.known())
        self.assertIn("regex", hidden)

    def test_every_element_once(self):
        k = self.known({"poe1": [["X", "https://x.example"]]})
        saved = {"market": ["link:trade", "link:trade", "nonsense", "run"], "chart": [], "guide": [],
                 "hidden": ["run", "twitch"]}
        layers, hidden = elements.repair(saved, k)
        placed = [x for ids in layers.values() for x in ids] + hidden
        self.assertEqual(len(placed), len(set(placed)))
        self.assertEqual(set(placed), set(k))

    def test_new_own_link_after_the_links(self):
        saved = {"market": ["run", "link:trade", "link:db", "go_chart"], "chart": ["cinfo"], "guide": ["gzone"],
                 "hidden": []}
        k = self.known({"poe2": [["Mobalytics", "https://mobalytics.gg"]]})
        layers, _ = elements.repair(saved, k)
        oid = elements.own_id("https://mobalytics.gg")
        m = layers["market"]
        i = m.index(oid)
        self.assertTrue(m[i - 1].startswith("link:"))     # right after a link …
        self.assertGreater(i, m.index("link:db"))
        self.assertFalse(any(x.startswith("link:") for x in m[i + 1:]))  # … the last one

    def test_the_market_comes_to_the_main_layer(self):
        """An arrangement saved before version 2: tiles and chart after the regex card, the rest of the
        layers Chart and Top 30 hidden, everything else where it was, every element once."""
        k = self.known()
        links = ["link:trade", "link:db", "link:renly", "link:cluster"]
        old = {"market": links + ["run", "regex", "go_chart", "status", "refresh", "quit"],
               "chart": ["cinfo", "go_main_c", "refresh_c", "settings_c", "rates", "chart"],
               "top": ["go_main_t", "refresh_t", "hold", "tops"], "guide": ["gzone", "gnow"], "hidden": ["twitch"]}
        up = elements.upgrade(old)
        layers, hidden = elements.repair(up, k)
        self.assertEqual(layers["market"], links + ["run", "regex", "tops", "chart", "status", "refresh", "settings", "quit"])
        self.assertEqual((layers["chart"], layers["top"]), ([], []))
        for e in ("rates", "cinfo", "hold", "go_chart", "go_top", "go_main_c", "twitch"):
            self.assertIn(e, hidden)
        self.assertEqual(layers["guide"][:2], ["gzone", "guide_prev"])
        placed = [x for ids in up.values() for x in ids]
        self.assertEqual(len(placed), len(set(placed)))
        self.assertEqual(elements.upgrade(up), up)                  # once is enough
        no_regex = elements.upgrade({"market": ["link:trade", "run", "status"], "chart": ["chart"], "hidden": []})
        self.assertEqual(no_regex["market"], ["link:trade", "run", "tops", "chart", "status"])
        self.assertEqual(elements.upgrade(None), {})                # nothing saved: the default has it

    def test_blocks(self):
        k = self.known()
        parts = elements.items(["link:trade", "link:db", "run", "go_chart", "status", "refresh", "link:renly"], k)
        self.assertEqual(parts, [("block", ["link:trade", "link:db"]), ("card", "run"),
                                 ("block", ["go_chart", "status", "refresh"]), ("block", ["link:renly"])])
        self.assertEqual(elements.plaque_rows(1, False), 1)
        self.assertEqual(elements.plaque_rows(2, False), 2)
        self.assertEqual(elements.plaque_rows(11, False), 3)
        self.assertEqual(elements.plaque_rows(7, True), 3)


class MiniTimerTest(unittest.TestCase):
    def test_only_while_the_bar_is_hidden_in_a_game(self):
        try:
            from poe_bar.minitimer import wanted
        except (ImportError, ValueError):
            self.skipTest("no GTK here")
        self.assertTrue(wanted(True, "poe2", True, {}))                       # on by default
        self.assertFalse(wanted(False, "poe2", True, {}))                     # the bar shows it itself
        self.assertFalse(wanted(True, None, True, {}))                        # no game
        self.assertFalse(wanted(True, "poe2", False, {}))                     # no Client.txt to read
        self.assertFalse(wanted(True, "poe2", True, {"mini_timer": False}))   # turned off


class SpeedrunTest(unittest.TestCase):
    """The campaign timer (guide.Speedrun): new characters, going back, reset."""

    class Data:
        game = "poe2"
        areas = {"g1_1": {"act": 0}, "g1_2": {"act": 0}, "g2_1": {"act": 1}}

    def run_events(self, events, state=None):
        from poe_bar.guide import Speedrun
        sr = Speedrun(self.Data(), state if state is not None else {})
        for ev in events:
            sr.feed(ev)
        return sr

    def test_new_character_in_act_one_starts_over(self):
        sr = self.run_events([("area", 1000, "G1_1", 1), ("char", 1010, "Alpha", 2), ("area", 1100, "G1_2", 2),
                              ("area", 1200, "G1_1", 1), ("char", 1230, "Beta", 2)])
        self.assertEqual(sr.s["start"], 1200)
        self.assertEqual(sr.s["char"], "Beta")
        self.assertAlmostEqual(sr.total(1260), 60)  # counted from Beta's entry into the first zone

    def test_same_character_going_back_keeps_the_run(self):
        sr = self.run_events([("area", 1000, "G1_1", 1), ("char", 1010, "Alpha", 2), ("area", 1100, "G1_2", 2),
                              ("area", 1200, "G1_1", 1), ("char", 1230, "Alpha", 3)])
        self.assertEqual(sr.s["start"], 1000)
        self.assertAlmostEqual(sr.total(1260), 260)

    def test_another_character_later_in_the_campaign_is_not_this_run(self):
        sr = self.run_events([("area", 1000, "G1_1", 1), ("char", 1010, "Alpha", 2), ("area", 1100, "G2_1", 15),
                              ("char", 1150, "Alt", 40)])
        self.assertEqual(sr.s["char"], "Alpha")
        self.assertEqual(sr.s["start"], 1000)

    def test_new_character_later_in_the_campaign_starts_in_the_first_zone(self):
        sr = self.run_events([("area", 1000, "G1_1", 1), ("char", 1010, "Alpha", 2), ("area", 1100, "G2_1", 15),
                              ("area", 1500, "G1_1", 1), ("char", 1520, "Beta", 2)])
        self.assertEqual(sr.s["start"], 1500)
        self.assertEqual(sr.s["char"], "Beta")

    def test_reset_keeps_the_best_times(self):
        sr = self.run_events([("area", 1000, "G1_1", 1), ("char", 1010, "Alpha", 2)], {"best": {"total": 5.0}, "v": 1})
        sr.reset()
        self.assertFalse(sr.s.get("start"))
        self.assertEqual(sr.s["best"], {"total": 5.0})
        self.assertAlmostEqual(sr.total(1050), 0)
        sr.feed(("area", 1300, "G1_1", 1))  # the next character starts it again
        self.assertEqual(sr.s["start"], 1300)

    def test_log_names_the_character_but_not_party_members(self):
        from poe_bar.gamelog import LogState
        st = LogState("poe2")
        for line in ('2026/12/11 10:00:00 1 a [INFO Client 1] : Bob has joined the area.',
                     '2026/12/11 10:00:05 1 a [INFO Client 1] : Bob (Ranger) is now level 5',
                     '2026/12/11 10:00:09 1 a [INFO Client 1] : Alpha (Witch) is now level 2'):
            st.feed(line)
        self.assertEqual([e[2] for e in st.events if e[0] == "char"], ["Alpha"])

    def test_interlude_state_moves_to_1_0(self):
        """Best times of the removed interludes and the old total go; a run in an interlude goes on in act 4."""
        from poe_bar.guide import Speedrun
        sr = Speedrun(self.Data(), {"best": {"0": 100.0, "3": 300.0, "4": 50.0, "6": 70.0, "total": 900.0},
                                    "start": 1000, "act": 5, "acts": {"3": 10.0, "4": 20.0, "5": 5.0}})
        self.assertEqual(sr.s["best"], {"0": 100.0, "3": 300.0})
        self.assertEqual((sr.s["act"], sr.s["acts"], sr.s["v"]), (3, {"3": 35.0}, 1))
        sr = Speedrun(self.Data(), {"best": {"4": 42.0}, "v": 1})  # already 1.0: Act 5's best stays
        self.assertEqual(sr.s["best"], {"4": 42.0})


class Poe2CampaignTest(unittest.TestCase):
    """PoE 2 1.0: acts 1-4 from Exile UI / domistae, acts 5-6 from data/poe-bar, no interludes."""

    @classmethod
    def setUpClass(cls):
        from poe_bar import guide
        cls.g = guide
        cls.data = guide.GuideData("poe2")

    def test_acts(self):
        acts = {code: a["act"] for code, a in self.data.areas.items()}
        self.assertEqual(len(self.g.ACT_NAMES["poe2"]), 7)
        self.assertEqual((acts["g4_town"], acts["g5_1"], acts["g6_6_2"], acts["g_endgame_town"]), (3, 4, 5, 6))
        self.assertFalse([c for c in acts if c.startswith("p")])  # the interludes are gone
        self.assertEqual(self.data.area_name("G1_town"), "Clearfell Encampment")

    def test_guide_walks_through_act_5_and_6(self):
        gd = self.g.Guide(self.data)
        route = [t for t in gd.targets if t and (t.startswith("g5") or t.startswith("g6") or t.startswith("g_"))]
        self.assertEqual(route[0], "g5_1")
        self.assertEqual(route[-1], "g_endgame_town")
        gd.set_page(gd.route[gd.targets.index("g5_1")])
        for code in route:
            gd.on_area(code, True)
        self.assertEqual(gd.pos, len(gd.route) - 1)  # the last page: the campaign is done

    def test_checklist_follows_act_5(self):
        cl = self.g.Checklist(self.g.ChecklistData(self.data.areas))
        for code in ("g5_1", "g5_town", "g5_2", "g5_3_1", "g5_5"):
            cl.on_area(code, True)
        self.assertEqual(cl.block()["name"], "Plaza of Patrons")
        self.assertEqual(cl.block()["act"], 4)
        last = cl.data.blocks[-1]
        self.assertEqual((last["name"], last["codes"]), ("The Ziggurat Refuge", ["g_endgame_town"]))

    def test_timer_done_in_the_endgame_town(self):
        sr = self.g.Speedrun(self.data, {})
        for i, code in enumerate(("G1_1", "G2_1", "G5_1", "G6_1", "G_Endgame_Town")):
            sr.feed(("area", 1000 + 100 * i, code, 1))
        self.assertTrue(sr.s["done"])
        self.assertEqual(sorted(sr.s["acts"]), ["0", "1", "4", "5"])


class Runeshapes(unittest.TestCase):
    """PoE 2 Expedition: the text of a remnant's row finds its reward, and the reward its price."""

    @classmethod
    def setUpClass(cls):
        from poe_bar import runeshapes
        cls.r = runeshapes

    def test_every_reward_finds_itself(self):
        for e in self.r.load():
            hit = self.r.match(self.r.label(e))
            self.assertIsNotNone(hit, self.r.label(e))
            self.assertEqual(self.r.label(hit), self.r.label(e))

    def test_text_as_tesseract_reads_it(self):
        for text, want in (("3x Greater Exalted Orb {l", "3x Greater Exalted Orb"),
                           ("1X Greater Exalted Orb i", "1x Greater Exalted Orb"),
                           ("2x Exalted Orb |", "2x Exalted Orb"),
                           ("1x Lesser Jeweller's Orb J", "1x Lesser Jeweller's Orb"),
                           ("Skill Level 20: Rain of Blades", "Rain of Blades (Level 20)"),
                           ("1ox Divine Orb", "10x Divine Orb")):
            self.assertEqual(self.r.label(self.r.match(text)), want)
        self.assertIsNone(self.r.match("SNSRI AR S TN PGy NS Eaa"))

    def test_price_of_the_whole_reward(self):
        p = self.r.Prices(None)
        p.data = {"v": 1, "exalted": 300, "items": {"Greater Exalted Orb": [0.02, 500], "Divine Orb": [1.0, None]}}
        entries = [self.r.match(t) for t in ("Unique Bow", "1x Greater Exalted Orb", "3x Greater Exalted Orb",
                                             "2x Divine Orb")]
        ranked = p.rank(entries)
        self.assertEqual([self.r.label(e) for e, _v, _g in ranked],
                         ["2x Divine Orb", "3x Greater Exalted Orb", "1x Greater Exalted Orb", "Unique Bow"])
        self.assertAlmostEqual(ranked[1][1], 0.06)
        self.assertEqual(p.text(ranked[1][1]), "18 Ex")


class PriceSwitch(unittest.TestCase):
    """One switch for the whole price check; the remnant's own setting stays as it is."""

    def setUp(self):
        from types import SimpleNamespace
        try:
            from poe_bar.expeditionview import ExpeditionView
            from poe_bar.panelview import PanelView
        except (ImportError, ValueError):
            self.skipTest("no GTK here")
        self.app = app = SimpleNamespace(config={}, detected="poe2", demo=None, economy=None, runlog=None,
                                         over=None, layout=SimpleNamespace(name="kwin"))
        self.items, self.remnant = PanelView(app), ExpeditionView(app)
        app.itemprices = self.items
        self.items.missing = self.remnant.missing = ""      # as if everything needed was installed

    def state(self):
        return self.items.wanted(), self.remnant.wanted(), self.items.switch_wanted()

    @unittest.skipIf(sys.platform == "win32", "KDE only")
    def test_stops_and_starts_both(self):
        self.assertEqual(self.state(), (True, True, True))
        self.app.config["item_prices"] = False
        self.assertEqual(self.state(), (False, False, True))    # the button stays: the way back
        self.app.config.update(item_prices=True, remnant_hint=False)
        self.assertEqual(self.state(), (True, False, True))

    def test_button_only_with_poe2_and_if_wanted(self):
        self.app.config["price_switch"] = False
        self.assertFalse(self.items.switch_wanted())
        self.app.config["price_switch"] = True
        for game in ("poe1", None):
            self.app.detected = game
            self.assertFalse(self.items.switch_wanted())

    def test_hint_beside_a_remnant(self):
        """Placed and painted in the game window's pixels, half the size on a screen scaled to 200 %."""
        import cairo
        from poe_bar import runeshapes
        shown = []
        self.remnant.prices.data = {}
        self.remnant.prices.rank = lambda l: [(e, 2.0 / (i + 1), False) for i, e in enumerate(l)]
        self.remnant.prices.text = lambda v: f"{v:.1f} Div"
        self.remnant.load_prices = self.remnant.fill = lambda *_: None

        class Hint:
            show = staticmethod(lambda *a: shown.append(a))
            clear = staticmethod(lambda: shown.append(None))
        self.remnant.hint = Hint
        ids = [e["id"] for e in runeshapes.load() if not e["boon"]][:3]
        rows = [{"id": x, "text": "", "box": [200, 300 + 60 * i, 800, 350 + 60 * i]} for i, x in enumerate(ids)]
        for width in (2560, 1280):
            self.app.monitor_size = lambda w=width: (w, w // 2)
            self.remnant.on_rows({"open": True, "win": [2560, 1280], "rows": rows})
            x, y, w, h, draw = shown[-1]
            self.assertEqual((x, y), (800 * width // 2560, 300 * width // 2560))
            self.assertTrue(40 < w < 400 and h > 120 * width / 2560, (w, h))
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            draw(cairo.Context(surf), w, h)
            surf.flush()
            self.assertTrue(any(bytes(surf.get_data())))
        self.remnant.on_rows(None)
        self.assertIsNone(shown[-1])

    def test_kwin_script_knows_the_titles(self):
        from poe_bar import panelview
        path = os.path.join(os.path.dirname(panelview.__file__), "kwin", "poe-layout.js")
        with open(path, encoding="utf-8") as f:
            self.assertIn(f'w.caption === "{panelview.SWITCH}"', f.read())


class StandaloneEditions(unittest.TestCase):
    """The AppImage shows nothing that needs windows over the game; source on KDE and Windows have them."""
    ONLY_PC = {"browser", "tradetool", "expedition", "itemprices", "hide", "hide_g"}

    def test_catalog(self):
        from poe_bar import elements
        pc, alone = (set(elements.catalog({}, {}, s)) for s in (False, True))
        self.assertEqual(pc - alone, self.ONLY_PC)
        self.assertTrue({"run", "regex", "rates", "settings", "quit"} <= alone)

    def test_editions(self):
        from poe_bar import edition
        old = edition.EDITION
        try:
            for name, over in (("pc", True), ("windows", True), ("appimage", False)):
                edition.EDITION = name
                self.assertEqual(edition.over_game(), over, name)
        finally:
            edition.EDITION = old

    def test_watchers_start_from_the_windows_build(self):
        from unittest import mock
        from poe_bar import overlay
        self.assertEqual(overlay.command("gamewatch")[1:], ["-m", "poe_bar.gamewatch"])
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(overlay.command("gamewatch"), [sys.executable, "--watch", "gamewatch"])

    def test_a_watcher_ends_before_a_new_start(self):
        """The bar starts anew in the same process: a watcher left behind would go on looking at the game."""
        import subprocess
        from poe_bar import overlay
        gone = []
        w = overlay.Watcher("gamewatch", lambda m: None, lambda: gone.append(1))
        w.proc = p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        w.stop(wait=True)
        self.assertIsNotNone(p.returncode)
        self.assertEqual((w.proc, gone), (None, [1]))
        w.stop(wait=True)                   # nothing to stop
        self.assertEqual(gone, [1])

    def test_webp_is_read(self):
        from poe_bar import gfx
        self.assertTrue(gfx.reads_webp())


class CurrencyIcons(unittest.TestCase):
    """The icons of the price grid: loaded once, only from the two known hosts. Nothing is sent here."""

    def setUp(self):
        from poe_bar import economy
        self.e, self.asked = economy, []
        self.tmp = tempfile.TemporaryDirectory()
        self.old = economy.ICON_DIR, economy.urllib.request.urlopen
        economy.ICON_DIR = self.tmp.name

        class Answer:
            headers = {"Content-Type": "image/webp"}
            read = staticmethod(lambda _n: b"picture")
            __enter__ = lambda s: s  # noqa: E731
            __exit__ = lambda *_: False  # noqa: E731

        def urlopen(req, timeout=None):
            self.asked.append(req.full_url)
            return Answer()
        economy.urllib.request.urlopen = urlopen

    def tearDown(self):
        self.e.ICON_DIR, self.e.urllib.request.urlopen = self.old
        self.tmp.cleanup()

    def test_path_on_the_official_cdn(self):
        f = self.e.Economy.icon_file("poe1", "divine-orb", "/gen/image/abc/Divine.png")
        self.assertEqual(os.path.basename(f), "poe1-divine-orb.png")
        self.assertEqual(self.asked, ["https://web.poecdn.com/gen/image/abc/Divine.png"])

    def test_address_on_poe_ninjas_own_host(self):
        image = "https://assets.poe.ninja/poe2/items/stackablecurrency/divine.webp"
        for _ in range(2):                  # the second time it is there already
            f = self.e.Economy.icon_file("poe2", "divine-orb", image)
            self.assertEqual(os.path.basename(f), "poe2-divine-orb.webp")
        self.assertEqual(self.asked, [image])

    def test_icon_from_before_stays_in_use(self):
        with open(os.path.join(self.tmp.name, "poe2-chaos-orb.png"), "wb") as f:
            f.write(b"old")
        f = self.e.Economy.icon_file("poe2", "chaos-orb", "https://assets.poe.ninja/poe2/items/chaos.webp")
        self.assertEqual((os.path.basename(f), self.asked), ("poe2-chaos-orb.png", []))

    def test_nothing_from_other_hosts(self):
        for image in (None, "", "/other/path.png", "https://example.org/a.png", "https://assets.poe.ninja.example.org/a.webp",
                      "http://assets.poe.ninja/a.webp", "file:///etc/hostname"):
            self.assertIsNone(self.e.Economy.icon_file("poe2", "x", image), image)
        self.assertEqual(self.asked, [])


@unittest.skipUnless(importlib.util.find_spec("PIL"), "needs Pillow")
class Pricebook(unittest.TestCase):
    """PoE 2: prices of what lies in the game's windows."""

    def setUp(self):
        from poe_bar import pricebook
        self.p = pricebook
        self.b = b = pricebook.Book()
        b.data = {"v": 1, "exalted": 400, "goods": [
            {"name": "Divine Orb", "group": "Currency", "image": "", "div": 1.0, "traded": None, "trend": None},
            {"name": "Exalted Orb", "group": "Currency", "image": "", "div": 0.0025, "traded": 900, "trend": -12},
            {"name": "Rare Thing", "group": "Ritual", "image": "", "div": 0.5, "traded": 0.2, "trend": 40},
            {"name": "Old Coat", "group": "UniqueArmours", "image": "", "div": 0.01, "offers": 40, "trend": 3},
            {"name": "Old Coat", "group": "UniqueArmours", "image": "", "div": 0.2, "offers": 9, "trend": 3}]}
        b.index()

    def test_numeral_tells_goods_with_the_same_picture_apart(self):
        orbs = ["Regal Orb", "Greater Regal Orb", "Perfect Regal Orb"]
        self.assertEqual([self.p.pick(orbs, t) for t in (0, 2, 3)], [[n] for n in orbs])
        gems = ["Uncut Skill Gem (Level 19)", "Uncut Skill Gem (Level 20)"]
        self.assertEqual(self.p.pick(gems, 20), [gems[1]])
        self.assertEqual(self.p.pick(gems, 0), [])          # the level was not read: say nothing
        self.assertEqual(self.p.pick(["Omen of Whittling"], 0), ["Omen of Whittling"])

    def test_stack_and_piece(self):
        panel = {"items": [{"names": ["Exalted Orb"], "n": 40, "box": None}, {"names": ["Rare Thing"], "n": 1, "box": None},
                           {"names": ["Waystone"], "n": 1, "box": None}, {"names": ["Divine Orb"], "n": 0, "box": None}]}
        w = self.p.worth(self.b, [panel])[0]
        self.assertEqual([i["names"][0] for i in w["items"]], ["Rare Thing", "Exalted Orb", "Divine Orb"])
        self.assertAlmostEqual(w["sum"], 0.6)
        self.assertEqual((w["items"][2]["div"], w["items"][2]["one"]), (0, 1.0))    # in a list, but not owned
        self.assertEqual([i["guess"] for i in w["items"]], [True, False, False])
        self.assertIs(w["best"], w["items"][0])

    def test_unique_with_two_prices_counts_as_the_cheaper_one(self):
        w = self.p.worth(self.b, [{"items": [{"names": ["Old Coat"], "n": 1, "box": None}]}])[0]
        self.assertEqual((w["sum"], w["items"][0]["guess"]), (0.01, True))

    def test_unique_from_the_anvil_does_not_set_the_price(self):
        """Runeforged and runemastered ones cost more: they count only if the tooltip says so."""
        self.b.data["goods"] += [
            {"name": "Hat", "base": "Runemastered Cap", "group": "UniqueArmours", "image": "", "div": 0.001, "offers": 9,
             "trend": 0, "mods": ["+(1-2) to Strength", "+(3-4) to Dexterity"]},
            {"name": "Hat", "base": "Cap", "group": "UniqueArmours", "image": "", "div": 0.3, "offers": 90, "trend": 0,
             "mods": ["+(1-2) to Strength"]}]
        self.b.index()
        items = [{"names": ["Hat"], "n": 1, "box": None}, {"names": ["Hat"], "n": 1, "box": None, "base": "Runemastered Cap"},
                 {"names": ["Hat"], "n": 1, "box": None, "base": "Something Else"}]
        w = self.p.worth(self.b, [{"items": items}])[0]["items"]
        self.assertEqual([i["div"] for i in w], [0.3, 0.3, 0.001])
        self.assertEqual([(i["guess"], i["vary"]) for i in w], [(False, True)] * 3)
        self.assertEqual(len(self.b.mods(["Hat"], "Runemastered Cap")), 2)

    def test_uniques_of_poe_ninja(self):
        line = {"name": "Hat", "baseType": "Cap", "icon": "x", "primaryValue": 0.1, "listingCount": 9, "corrupted": False,
                "explicitModifiers": [{"text": "+(80-120) to [Life|maximum Life]"}, {"text": "[Onslaught]"},
                                      {"text": "Minions have (5-9)% more Life\nand never sleep"}]}
        got = self.p.Book.uniques("UniqueArmours", {"lines": [
            line, dict(line, corrupted=True, primaryValue=9), dict(line, name="Heart", corrupted=True)]})
        self.assertEqual([(g["name"], g["div"]) for g in got], [("Hat", 0.1), ("Heart", 0.1)])  # Heart is always corrupted
        self.assertEqual(got[0]["mods"], ["+(80-120) to maximum Life", "Minions have (5-9)% more Life"])

    def test_size_from_the_address_of_the_picture(self):
        import base64
        code = base64.urlsafe_b64encode(json.dumps([25, 14, {"f": "2DItems/Staff", "w": 2, "h": 4}]).encode()).decode()
        url = "https://web.poecdn.com/gen/image/{}/0123456789/Staff.png"
        self.assertEqual(self.p.size(url.format(code.rstrip("=")), (47, 189)), (2, 4))      # drawn only one cell wide
        self.assertEqual(self.p.size(url.format("bm9uc2Vuc2U"), (94, 141)), (2, 3))
        self.assertEqual(self.p.size("https://assets.poe.ninja/a.webp", (108, 216)), (1, 2))

    def test_short_text(self):
        for div, want in ((1, ("1", "div")), (12.34, ("12", "div")), (0.5, ("200", "ex")), (0.0002, ("<0.1", "ex")),
                          (1.26, ("1.3", "div")), (0.997, ("1", "div")), (4321, ("4.3k", "div"))):
            self.assertEqual(self.p.tag_text(div, 400), want)

    def test_pictures_only_from_known_hosts(self):
        self.b.data["goods"][0]["image"] = "https://example.org/a.png"
        self.b.data["goods"][1]["image"] = "https://assets.poe.ninja/a.webp"
        self.assertEqual(self.b.missing(), ["https://assets.poe.ninja/a.webp"])


class SelfUpdate(unittest.TestCase):
    from pathlib import Path as _P
    """The Windows build and the AppImage update themselves from GitHub's releases (selfupdate.py)."""

    def rel(self, tag, files, pre=True, draft=False):
        return {"tag_name": tag, "prerelease": pre, "draft": draft, "html_url": f"https://x/{tag}", "body": "new",
                "assets": [{"name": f, "browser_download_url": "https://dl/" + f, "size": 7} for f in files]}

    def test_versions_in_order(self):
        from poe_bar.selfupdate import version_key as k
        self.assertGreater(k("0.2.0-dev.15"), k("0.2.0-dev.9"))
        self.assertGreater(k("0.2.0"), k("0.2.0-dev.15"))
        self.assertGreater(k("0.2.0-dev.1"), k("0.2.0-dev"))     # a local build is older than every numbered one
        self.assertGreater(k("0.3.0-dev.1"), k("0.2.9"))
        self.assertLess(k("nonsense"), k("0.0.1"))

    def test_picks_the_newest_build_of_the_edition(self):
        from poe_bar.selfupdate import pick
        win = lambda v: [f"PoE-Bar-{v}-windows-x64.zip", f"PoE-Bar-{v}-windows-x64.zip.sha256"]
        app = lambda v: [f"PoE-Bar-{v}-x86_64.AppImage", f"PoE-Bar-{v}-x86_64.AppImage.sha256"]
        rels = [self.rel("v0.2.0-dev.15", win("0.2.0-dev.15")),
                self.rel("v0.2.0-dev.16", ["PoE-Bar-0.2.0-dev.16-windows-x64.zip"]),      # no checksum: skipped
                self.rel("v0.2.0-dev.17", win("0.2.0-dev.17"), draft=True),
                self.rel("v0.2.0-dev.14", win("0.2.0-dev.14") + app("0.2.0-dev.14")),
                self.rel("v0.1.9", win("0.1.9"), pre=False)]
        self.assertEqual(pick(rels)["version"], "0.2.0-dev.15")
        self.assertTrue(pick(rels)["zip"].endswith("0.2.0-dev.15-windows-x64.zip"))
        self.assertEqual(pick(rels, tests=False)["version"], "0.1.9")
        self.assertEqual(pick(rels, edition="appimage")["version"], "0.2.0-dev.14")
        self.assertIsNone(pick([], edition="appimage"))

    def test_checksum_line(self):
        from poe_bar.selfupdate import sha_of
        h = "ab" * 32
        self.assertEqual(sha_of(f"{h}  PoE-Bar-1-windows-x64.zip\n", "PoE-Bar-1-windows-x64.zip"), h)
        self.assertEqual(sha_of(f"{h.upper()} *PoE-Bar-1-windows-x64.zip", "PoE-Bar-1-windows-x64.zip"), h)
        with self.assertRaises(ValueError):
            sha_of(f"{h}  other.zip", "PoE-Bar-1-windows-x64.zip")

    def test_unpack_wants_the_program_and_no_odd_paths(self):
        import tempfile
        import zipfile
        from poe_bar.selfupdate import unpack
        with tempfile.TemporaryDirectory() as d:
            d = self._P(d)
            good = d / "good.zip"
            with zipfile.ZipFile(good, "w") as z:
                z.writestr("PoE-Bar/PoE-Bar.exe", b"MZ")
                z.writestr("PoE-Bar/_internal/a.txt", b"a")
            new = unpack(good, d)
            self.assertTrue((new / "PoE-Bar.exe").is_file())
            self.assertEqual(new.name, "PoE-Bar.new")
            bad = d / "bad.zip"
            with zipfile.ZipFile(bad, "w") as z:
                z.writestr("../evil.txt", b"x")
            with self.assertRaises(ValueError):
                unpack(bad, d)
            empty = d / "empty.zip"
            with zipfile.ZipFile(empty, "w") as z:
                z.writestr("Other/readme.txt", b"x")
            with self.assertRaises(ValueError):
                unpack(empty, d)

    def test_appimage_takes_the_old_name(self):
        import tempfile
        from unittest import mock
        from poe_bar import selfupdate
        with tempfile.TemporaryDirectory() as d:
            d = self._P(d)
            old, new = d / "PoE-Bar-0.2.0-dev.14-x86_64.AppImage", d / "PoE-Bar-0.2.0-dev.16-x86_64.AppImage"
            old.write_bytes(b"\x7fELF old")
            new.write_bytes(b"\x7fELF new")
            with mock.patch.dict(os.environ, {"APPIMAGE": str(old)}):
                self.assertEqual(selfupdate.kind(), "appimage")
                selfupdate.install_appimage(new, start=False)
            self.assertEqual(old.read_bytes(), b"\x7fELF new")
            self.assertTrue(os.access(old, os.X_OK))
            self.assertEqual((d / (old.name + ".old")).read_bytes(), b"\x7fELF old")
            self.assertFalse(new.exists())
            bad = d / "bad.AppImage"
            bad.write_bytes(b"<html>")
            with mock.patch.dict(os.environ, {"APPIMAGE": str(old)}), self.assertRaises(ValueError):
                selfupdate.install_appimage(bad, start=False)


class AreaKind(unittest.TestCase):
    def test_hideout_maps_are_maps(self):
        """PoE 2's maps named after a hideout ("Canal Hideout") are maps: prices and the run timer work there."""
        from poe_bar.gamelog import area_kind
        self.assertEqual(area_kind("MapHideoutCanal_Claimable"), "map")
        self.assertEqual(area_kind("MapWorldsCrimsonTownship"), "map")
        self.assertEqual(area_kind("HideoutFelled"), "hideout")
        self.assertEqual(area_kind("G1_town"), "town")


class WikiInfo(unittest.TestCase):
    def test_clean(self):
        from poe_bar import wikiinfo
        self.assertEqual(wikiinfo.clean("Upgrades a [[Magic]] item&lt;br&gt;[[Martial Weapons|Weapon]]: +1"),
                         "Upgrades a Magic item\nWeapon: +1")
        self.assertEqual(wikiinfo.clean(None), "")
        e = {"desc": "a\nb", "stats": "c", "flavour": "f", "class": "Omen"}
        self.assertEqual(wikiinfo.lines(e), ["a", "b", "c"])
        self.assertEqual(wikiinfo.lines(None), [])


class Finder(unittest.TestCase):
    """PoE 2: the search of the layer Top 30 finds anything the price book has, by words and by tags."""

    GOODS = [
        {"name": "Omen of Light", "group": "Ritual", "image": "", "div": 20.0, "traded": 50, "trend": 4},
        {"name": "Uhtred's Omen", "group": "Ritual", "image": "", "div": 12.0, "traded": 9, "trend": -3},
        {"name": "Medved's Saga", "group": "Ritual", "image": "", "div": 0.5, "traded": 2, "trend": 1},
        {"name": "Essence of Haste", "group": "Essences", "image": "", "div": 0.1, "traded": 30, "trend": 0},
        {"name": "The Wanderer", "group": "UniqueArmours", "kind": "Body Armour", "base": "Soldier Cuirass",
         "image": "", "div": 11.0, "offers": 40, "trend": 30},
        {"name": "The Wanderer", "group": "UniqueArmours", "kind": "Body Armour", "base": "Runeforged Soldier Cuirass",
         "image": "", "div": 30.0, "offers": 5, "trend": 2},
        {"name": "Greymake", "group": "UniqueArmours", "base": "Felt Cap", "div": 0.4, "offers": 60, "trend": 5,
         # a price book from before the kind was kept: the picture's folder says it
         "image": "https://web.poecdn.com/gen/image/WzI1LDE0LHsiZiI6IjJESXRlbXMvQXJtb3Vycy9IZWxtZXRzL1VuaXF1ZXMv"
                  "R3JleW1ha2UiLCJ3IjoyLCJoIjoyLCJzY2FsZSI6MSwicmVhbG0iOiJwb2UyIn1d/0/Greymake.png"},
        {"name": "Nothing Worth", "group": "Currency", "image": "", "div": 0, "traded": 0, "trend": None}]

    def setUp(self):
        from poe_bar import finder, i18n
        self.f, self.i18n, self.lang = finder, i18n, i18n.LANG

    def tearDown(self):
        self.i18n.LANG = self.lang

    def names(self, text="", tag=None):
        found, _n = self.f.find(self.GOODS, text, tag)
        return [g["name"] for g in found]

    def test_words_find_names_kinds_and_tags(self):
        self.assertEqual(self.names("omen"), ["Omen of Light", "Uhtred's Omen"])       # not the Saga
        self.assertEqual(self.names("body armour"), ["The Wanderer"])
        self.assertEqual(self.names("CUIRASS"), ["The Wanderer"])                    # the base, any case
        self.assertEqual(self.names("helmet"), ["Greymake"])
        self.assertEqual(self.names(""), [])                                         # nothing asked, nothing shown

    def test_tags(self):
        self.assertEqual(self.names("saga"), ["Medved's Saga"])
        self.assertEqual(self.names(tag="omens"), ["Omen of Light", "Uhtred's Omen"])
        self.assertEqual(self.names("light", tag="omens"), ["Omen of Light"])
        self.assertEqual(self.names(tag="body"), ["The Wanderer"])
        self.assertEqual(self.names(tag="helmets"), ["Greymake"])
        self.assertEqual(self.names(tag="uniques"), ["The Wanderer", "Greymake"])
        self.assertEqual(self.names(tag="currency"), [])                             # no price, no tile
        self.assertEqual({t[0] for t in self.f.TAGS}, set(self.f.BY_ID))
        self.assertLessEqual(len(self.f.TAGS), 25)                          # five rows of five beside the tiles
        self.assertLessEqual(set(self.f.TIPS), set(self.f.BY_ID))

    def test_german_words(self):
        self.i18n.LANG = "de"
        self.assertEqual(self.names("körperrüstung"), ["The Wanderer"])
        self.assertEqual(self.names("essenz"), ["Essence of Haste"])

    def test_variants_make_one_tile(self):
        found, n = self.f.find(self.GOODS, "wanderer")
        self.assertEqual(n, 1)
        self.assertEqual(found[0]["div"], 11.0)                 # the ordinary one, not the one made at the anvil
        self.assertEqual([v["div"] for v in found[0]["variants"]], [30.0])

    def test_most(self):
        found, n = self.f.find(self.GOODS, tag="uniques", most=1)
        self.assertEqual((len(found), n), (1, 2))

    def test_kind_from_poe_ninja(self):
        from poe_bar import pricebook
        d = {"lines": [{"name": "Crown", "primaryValue": 1, "category": "[TowerShield|Tower Shield]"}]}
        self.assertEqual(pricebook.Book.uniques("UniqueArmours", d)[0]["kind"], "Tower Shield")
        self.assertEqual(self.f.tags_of(dict(pricebook.Book.uniques("UniqueArmours", d)[0])), ["uniques", "offhands"])


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "needs numpy and Pillow")
class GameGrid(unittest.TestCase):
    """PoE 2: goods, numbers and grids are found in a picture. All pictures are drawn here."""

    @classmethod
    def setUpClass(cls):
        import numpy as np
        from PIL import Image, ImageDraw
        from poe_bar import gamegrid
        cls.np, cls.g, cls.Image, cls.Draw = np, gamegrid, Image, ImageDraw
        cls.tmp = tempfile.TemporaryDirectory()
        rnd = np.random.default_rng(7)
        cls.goods = []
        for i in range(12):                 # coloured patches, each its own
            a = np.asarray(Image.fromarray(rnd.integers(40, 255, (6, 6, 3), np.uint8)).resize((108, 108), Image.BICUBIC))
            alpha = Image.new("L", (108, 108), 0)
            ImageDraw.Draw(alpha).ellipse((12, 12, 96, 96), fill=255)
            im = Image.fromarray(a).convert("RGBA")
            im.putalpha(alpha)
            path = os.path.join(cls.tmp.name, f"{i}.png")
            im.save(path)
            cls.goods.append({"key": str(i), "image": path, "w": 1, "h": 1, "names": [f"Thing {i}"]})
        cls.reader = gamegrid.Reader(cls.goods)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_full_memory_keeps_the_cells_in_view(self):
        """The oldest cell remembered is in view again together with a new one."""
        cells, self.reader.cells = self.reader.cells, type(self.reader.cells)()
        try:
            img = self.np.zeros((54, 108, 3), self.np.uint8)
            img[:, 54:] = 9
            old, new = (0, 0, 54, 54), (54, 0, 108, 54)
            first = self.reader.one_cell(img, [old])
            for i in range(2999):
                self.reader.cells[i] = (None, None, 0, False)
            self.assertEqual(len(self.reader.cells), 3000)
            self.assertEqual(self.reader.one_cell(img, [old, new])[0], first[0])
            self.assertEqual(len(self.reader.cells), 3000)
        finally:
            self.reader.cells = cells

    def write(self, img, text, x, y, k):
        """The game's own way of writing a number, from the same characters."""
        with open(self.g.GLYPHS, encoding="utf-8") as f:
            d = json.load(f)
        for c in text:
            if c == ".":
                img.paste((255, 255, 255), (round(x + 2 * k), round(y + 20 * k), round(x + 5 * k), round(y + 23 * k)))
                x += 7 * k
                continue
            a, b = d["span"][c]
            pic = self.Image.fromarray(self.np.array(d["digits"][c], self.np.uint8)[:, max(0, a - 1):b + 1])
            pic = pic.resize((round(pic.width * k), round(pic.height * k)), self.Image.BICUBIC)
            img.paste(self.Image.merge("RGB", (pic, pic, pic)), (round(x), round(y)))
            x += pic.width
        return img

    def test_numbers(self):
        read = self.g.Labels()
        for text, want in (("7", 7), ("23", 23), ("619", 619), ("4096", 4096), ("17.9K", 17900), ("22.1K", 22100), ("10.1K", 10100),
                           ("123K", 123000)):
            cell = self.write(self.Image.new("RGB", (111, 111), (12, 12, 40)), text, 12, 6, 1)
            self.assertEqual(read.count(self.np.asarray(cell)), want, text)
        self.assertIsNone(read.count(self.np.asarray(self.Image.new("RGB", (111, 111), (12, 12, 40)))))

    def test_goods_in_a_grid(self):
        u, g = 62, self.g.Grid(100, 200, 62, 12, 5)
        img = self.Image.new("RGB", (1000, 640), (16, 16, 16))
        draw = self.Draw.Draw(img)
        want = {(0, 0): "3", (4, 1): "7", (11, 4): "11"}
        for (c, r), key in want.items():
            x, y = 100 + c * u, 200 + r * u
            draw.rectangle((x, y, x + u, y + u), fill=(12, 12, 46))
            pic = self.Image.open(self.goods[int(key)]["image"]).resize((u, u), self.Image.BICUBIC)
            img.paste(pic, (x, y), pic)
        for i in range(13):
            draw.line((100 + i * u, 200, 100 + i * u, 200 + 5 * u), fill=(70, 58, 40))
        for i in range(6):
            draw.line((100, 200 + i * u, 100 + 12 * u, 200 + i * u), fill=(70, 58, 40))
        a = self.np.asarray(img)
        self.assertGreater(self.g.stands(a, g), 1.3)
        self.assertEqual(self.g.stands(a, self.g.Grid(131, 231, 62, 11, 4)), 0)      # half a cell off
        found = {(round((i["box"][0] - 100) / u), round((i["box"][1] - 200) / u)): i["key"] for i in self.reader.grid(a, g)}
        self.assertEqual(found, want)

    def gem_tab(self, rows_at=0.0):
        """The stash's Gems tab in a window 1440 pixels high: smaller cells, scrolled so far that its rows
        start rows_at of a cell below the list's upper edge. -> (picture, plate, {(column, row): key})"""
        np, H = self.np, 1440
        u = H / self.g.CELLS
        step = self.g.GEM_CELL * u
        plate = (260, 68, 530, 100)
        img = self.Image.new("RGB", (1400, H), (3, 3, 25))
        draw = self.Draw.Draw(img)
        x0, y0 = 35.0, 230.0 - rows_at * step
        want = {(0, 0): "2", (5, 3): "9", (10, 7): "4"}
        for (c, r), key in want.items():
            x, y = round(x0 + c * step), round(y0 + r * step)
            pic = self.Image.open(self.goods[int(key)]["image"]).resize((round(step), round(step)), self.Image.BICUBIC)
            img.paste(pic, (x, y), pic)
        for (c, r) in ((2, 1), (7, 5)):     # gems without a price: no picture of them is known
            x, y = round(x0 + c * step), round(y0 + r * step)
            noise = np.random.default_rng(c).integers(40, 255, (5, 5, 3), np.uint8)
            img.paste(self.Image.fromarray(noise).resize((round(step) - 8, round(step) - 8)), (x + 4, y + 4))
        for i in range(15):
            draw.line((round(x0 + i * step), 226, round(x0 + i * step), 886), fill=(38, 38, 36), width=2)
        for i in range(12):
            if 226 <= y0 + i * step <= 886:
                draw.line((35, round(y0 + i * step), 830, round(y0 + i * step)), fill=(38, 38, 36), width=2)
        draw.rectangle((0, 0, 1400, 225), fill=(30, 26, 20))          # the buttons above the list hide what scrolled up
        return np.asarray(img), plate, want

    def test_gems_tab(self):
        """The Gems tab's priced gems are found wherever its list is scrolled to; others stay unknown."""
        reader = self.g.Reader(self.goods)
        reader.gem_keys = {g["key"] for g in self.goods}
        for rows_at in (0.0, 0.4):
            img, plate, want = self.gem_tab(rows_at)
            g, found = reader.gems(img, plate)
            self.assertIsNotNone(g)
            self.assertAlmostEqual(g.u, self.g.GEM_CELL * 1440 / self.g.CELLS, places=3)
            at = {(round((i["box"][0] - g.x) / g.u), round((i["box"][1] - g.y) / g.u)): i["key"] for i in found}
            first = 0 if rows_at == 0 else 1            # the row cut off at the top is not read
            self.assertEqual(at, {(c, r - first): k for (c, r), k in want.items() if r >= first})

    def test_gems_tab_not_in_other_windows(self):
        """A stash tab's own grid is no Gems tab."""
        H = 1440
        u = H / self.g.CELLS
        img = self.Image.new("RGB", (1400, H), (16, 16, 16))
        draw = self.Draw.Draw(img)
        for i in range(13):
            draw.line((round(20 + i * u), 170, round(20 + i * u), round(170 + 12 * u)), fill=(70, 58, 40))
            draw.line((20, round(170 + i * u), round(20 + 12 * u), round(170 + i * u)), fill=(70, 58, 40))
        self.assertIsNone(self.g.gem_list(self.np.asarray(img), (260, 68, 530, 100)))

    def ritual(self, green=()):
        """A window whose lines shine through its items, as in the Ritual window: a narrow staff on
        2 x 4 cells and a piece of ordinary gear. -> (picture, grid, reader)"""
        np, u, g = self.np, 62, self.g.Grid(100, 200, 62, 12, 10)
        rnd, goods = np.random.default_rng(3), list(self.goods)
        for i in range(6):
            size = (47, 188) if i < 3 else (94, 188)
            a = np.asarray(self.Image.fromarray(rnd.integers(40, 255, (12, 4, 3), np.uint8)).resize(size, self.Image.BICUBIC))
            path = os.path.join(self.tmp.name, f"large{i}.png")
            self.Image.fromarray(a).convert("RGBA").save(path)
            goods.append({"key": f"large{i}", "image": path, "w": 2, "h": 4, "names": [f"Large {i}"]})
        img = self.Image.new("RGB", (1000, 1000), (16, 16, 16))
        draw = self.Draw.Draw(img)
        for c, r, name in ((2, 1, "large1"), (4, 1, None)):
            x, y = 100 + c * u, 200 + r * u
            draw.rectangle((x, y, x + 2 * u, y + 4 * u), fill=(14, 48, 16) if name in green else (12, 12, 46))
            noise = rnd.integers(40, 255, (9, 5, 3), np.uint8)
            pic = self.Image.open(os.path.join(self.tmp.name, name + ".png")).resize((62, 248)) if name else \
                self.Image.fromarray(noise).resize((90, 240), self.Image.BICUBIC).convert("RGBA")
            img.paste(pic, (x + (2 * u - pic.width) // 2, y), pic)
        lines = self.Image.new("L", img.size, 0)
        draw = self.Draw.Draw(lines)
        for i in range(13):
            draw.line((100 + i * u, 200, 100 + i * u, 200 + 10 * u), fill=110)
        for i in range(11):
            draw.line((100, 200 + i * u, 100 + 12 * u, 200 + i * u), fill=110)
        img.paste((150, 130, 100), (0, 0), lines)
        return np.asarray(img), g, self.g.Reader(goods)

    def test_large_item_with_lines_shining_through(self):
        img, g, reader = self.ritual(green=("large1",))
        self.assertEqual([(i["key"], i["cell"]) for i in reader.grid(img, g)], [("large1", (2, 1, 2, 4))])
        self.assertEqual(reader.under, (2, 1, 2, 4))        # the mouse is on it
        self.assertEqual(set(reader.left), {(c, r) for c in (4, 5) for r in (1, 2, 3, 4)})

    def test_unknown_things_become_blocks(self):
        from poe_bar import gamewatch
        staff, row = [(4, r) for r in range(1, 5)], [(c, 9) for c in range(5)]
        self.assertEqual(gamewatch.blocks(staff), [(4, 1, 1, 4)])
        self.assertEqual(gamewatch.blocks(row), [(c, 9, 1, 1) for c in range(5)])   # no item is five wide

    def test_tooltip_stays_with_its_item(self):
        """What a tooltip said is shown on the item afterwards, and forgotten with a new offer."""
        from poe_bar import gamewatch
        w = gamewatch.Watch.__new__(gamewatch.Watch)
        g = self.g.Grid(0, 0, 40, 12, 10)
        rnd = self.np.random.default_rng(5)
        img = self.np.asarray(self.Image.fromarray(rnd.integers(0, 255, (20, 24, 3), self.np.uint8)).resize((480, 400)))
        items = [{"names": [f"Thing {i}"], "n": 1, "box": [i * 40, 0, i * 40 + 40, 40], "cell": (i, 0, 1, 1)} for i in range(4)]
        p = {"id": "a", "kind": "ritual", "tab": None, "box": [0, 0, 480, 400], "grid": g, "items": items, "left": [(6, 2)]}
        said = {"names": ["Thing 1"], "base": "Cap", "identified": True, "rolls": [{"text": "x", "at": 0.5}, {"text": "y", "at": 1}]}
        w.told = {"a": {(1, 0, 1, 1): dict(said, was=["Thing 1"], look=None, time=time.time()),
                        (2, 0, 1, 1): dict(said, was=["Another"], look=None, time=time.time()),
                        (6, 2, 1, 1): dict(names=["Omen"], was=None, look=gamewatch.face(img, g.box(6, 2)), time=time.time())}}
        w.layout, w.unknown, w.back, w.heads, w.pool = {}, {}, {}, {}, None
        p["at"] = "a"
        w.settle(p, img)
        out = w.public(p, img)
        self.assertEqual([i["names"] for i in out["items"]], [[f"Thing {i}"] for i in range(4)] + [["Omen"]])
        self.assertEqual([i.get("at") for i in out["items"]], [None, 0.75, None, None, None])
        self.assertEqual(out["unknown"], [])                # it has a name now
        self.assertNotIn("cell", out["items"][0])
        json.dumps(out)
        w.settle(dict(p, items=[dict(i, names=["New"]) for i in items]), img)
        self.assertEqual(w.told, {})

    def test_covered_part_is_not_unknown(self):
        """A favour that was deferred is gone from the list; what a tooltip covers for a moment is not new."""
        from poe_bar import gamewatch
        w = gamewatch.Watch.__new__(gamewatch.Watch)
        w.told, w.layout, w.unknown, w.back, w.heads = {}, {}, {}, {}, {}
        img, g = self.np.zeros((400, 480, 3), self.np.uint8), self.g.Grid(0, 0, 40, 12, 10)
        items = [{"names": [f"Thing {i}"], "n": 1, "box": list(g.box(i, 0)), "cell": (i, 0, 1, 1)} for i in range(6)]
        p = {"id": "a", "at": "a", "kind": "ritual", "grid": g, "items": items, "left": [(9, 9)]}
        w.settle(p, img)
        self.assertEqual(w.unknown["a"], [(9, 9, 1, 1)])
        for _ in range(2):                  # also in the second look
            w.settle(dict(p, items=items[:4], left=[(4, 0), (5, 0), (9, 9)]), img)
            self.assertEqual(w.unknown["a"], [(9, 9, 1, 1)])

    def test_tribute_and_rerolls_change_together(self):
        """After a reroll the dice are ahead, the Tribute still runs: else nobody learns what a reroll costs."""
        from unittest import mock
        from poe_bar import favours, gamewatch, ritualplan
        np, now = self.np, {"dice": 10, "bar": 20701, "mode": "buy", "time": 1000.0}

        class Now:                          # a pool that does it at once
            def submit(self, f, *a):
                r = f(*a)
                return type("Job", (), {"done": lambda s: True, "exception": lambda s: None, "result": lambda s: r})()
        w = gamewatch.Watch.__new__(gamewatch.Watch)
        w.heads, w.head_job, w.pool, w.reader, w.told, w.back, w.unknown = {}, None, Now(), mock.Mock(), {}, {}, {}
        p = {"id": "a", "at": "a", "kind": "ritual", "tab": None, "box": [0, 0, 9, 9], "grid": self.g.Grid(0, 0, 40, 12, 10),
             "items": [], "pointed": False}
        ledger, seen, blind = ritualplan.Ledger(), [], []

        def look(**kw):
            now.update(kw)
            w.head(None, p)
            out = w.public(p, None)
            ledger.look(out.get("tribute"), out.get("rerolls"), "a")
            seen.append((out.get("tribute"), out.get("rerolls")))
            blind.append(out.get("blind", False))
            return seen[-1]
        with mock.patch.multiple(favours, mode=lambda *_: now["mode"], is_head=lambda *_: True,
                                 rerolls=lambda *_: now["dice"], part=lambda *_: np.array([now["bar"]]),
                                 written=lambda bar: bar.copy(), tribute=lambda bar, u: int(bar[0]) or None), \
                mock.patch.object(gamewatch.time, "time", lambda: now["time"]):
            self.assertEqual([look(), look(), look()], [(None, None), (None, None), (20701, 10)])
            self.assertEqual(blind, [False] * 3)        # not read yet is something else than not to be read
            look(dice=9)                    # the first one is free: the Tribute stays
            self.assertEqual(look(), (20701, 9))
            for bar in (20701, 20400, 20100, 19931):
                self.assertEqual(look(dice=8, bar=bar), (20701, 9))
            self.assertEqual([look(), look()], [(20701, 9), (19931, 8)])
            self.assertEqual(ledger.paid, [770])
            self.assertEqual([look(bar=0), look(), look()][-1], (None, 8))      # it cannot be read: no old number
            self.assertTrue(blind[-1])
            look(bar=19931), look(), look()
            self.assertEqual(look(time=1003.0), (19931, 8))                     # a tooltip may cover it for a while
            self.assertEqual(look(time=1060.0, bar=7000, dice=10), (None, None))        # the next map
            self.assertEqual([look(), look()][-1], (7000, 10))

    def favour(self, colour, ground=(4, 4, 30), u=62):
        """A cell with a frame around it, drawn like the game's: a bright line and a darker one inside."""
        cell = self.np.zeros((u, u, 3), self.np.uint8)
        cell[:] = ground
        for d, k in ((1, 0.7), (2, 1.0), (3, 0.6), (4, 0.45)):
            for part in (cell[d], cell[-d - 1], cell[:, d], cell[:, -d - 1]):
                part[d:u - d] = [int(v * k) for v in colour]
        cell[20:42, 20:42] = (150, 90, 60)
        return cell

    def test_frames_of_favours(self):
        from poe_bar import favours
        gold, grey = (250, 197, 75), (149, 149, 149)
        img = self.np.zeros((62, 248, 3), self.np.uint8)
        img[:, :62], img[:, 62:124], img[:, 124:186] = self.favour(gold), self.favour(grey), (4, 4, 30)
        img[:, 186:] = self.favour(gold, ground=(12, 60, 14))
        self.assertEqual([favours.frame(img, (x, 0, x + 62, 62), 62) for x in (0, 62, 124, 186)], ["back", "off", None, "back"])
        # the golden frame covers the green ground at the edge: looked at further inside
        self.assertEqual([self.g.pointed_gold(img[:, x:x + 62]) for x in (0, 62, 124, 186)], [False, False, False, True])

    def test_large_item_under_the_mouse(self):
        """It hides a part of its green ground."""
        np = self.np
        occ = np.zeros((10, 12), bool)
        occ[0:3, 1:3] = True
        green = occ.copy()
        green[1, 2] = False
        self.assertEqual(self.g.Reader.beneath(green, occ, []), (1, 0, 2, 3))
        green[:] = False
        green[2, 1] = True
        self.assertEqual(self.g.Reader.beneath(green, occ, [{"cell": (1, 0, 2, 3)}]), (1, 0, 2, 3))
        green[2, 1], green[0, 1], green[2, 11] = True, True, True      # no item is so wide
        self.assertIsNone(self.g.Reader.beneath(green, occ, []))

    def test_what_rose_most_in_three_days(self):
        from poe_bar.economy import change_days, rising
        self.assertAlmostEqual(change_days([0, 0, 0, 100, 1, 2, 300]), 100)     # 2 times -> 4 times
        self.assertAlmostEqual(change_days([10, 20, 30, 40, 50, 60, 5]), -25)
        for data in (None, [], [1, 2, 3], [0, 0, 0, None, 0, 0, 5], [0, None], [0, 0, 0, -100, 0, 0, 5]):
            self.assertIsNone(change_days(data))

        def s(name, change, vol):
            return {"id": name, "change3": change, "flip": {"vol": vol}}
        series = [s("a", 5, 500), s("odd sale", 900, 2), s("b", 40, 500), s("falls", -20, 500), s("new", None, 500),
                  s("no volume", 70, None), {"id": "old cache"}]
        self.assertEqual([x["id"] for x in rising("poe2", series)], ["b", "a"])
        self.assertEqual(len(rising("poe2", [s(str(i), i + 1, 500) for i in range(30)])), 12)

    def test_top_30_by_span(self):
        from poe_bar import risers
        day, now = 86400, 1_800_000_000
        self.assertEqual(risers.SPANS, (1, 3, 7, 10))
        # a unique, one price a day: 10 for a week, then 20, 30, 60
        daily = [[now - (10 - i) * day, v] for i, v in enumerate([10] * 8 + [20, 30, 60])]
        self.assertAlmostEqual(risers.change(daily, 1), 100)
        self.assertAlmostEqual(risers.change(daily, 3), 500)
        self.assertAlmostEqual(risers.change(daily, 10), 500)
        self.assertEqual(len(risers.cut(daily, 3)), 4)
        self.assertIsNone(risers.change(daily[5:], 7))                       # its history is too short
        self.assertIsNone(risers.change([], 1))
        self.assertIsNone(risers.change(daily[-1:], 1))
        # every hour, doubled within ten days; one odd hour at either end changes nothing
        hourly = [[now - (264 - h) * 3600, 100 + 100 * max(0, h - 24) / 240] for h in range(265)]
        self.assertAlmostEqual(risers.change(hourly, 10), 100, delta=3)
        odd = [list(p) for p in hourly]
        odd[-1][1], odd[24][1] = 390, 190
        self.assertAlmostEqual(risers.change(odd, 10), 100, delta=3)
        self.assertEqual(risers.cut(hourly, 1)[0][0], now - day)
        # the order follows the span; what fell or has no history is not there
        goods = [{"name": n, "change": dict(zip(risers.SPANS, c))} for n, c in (
            ("fast", (50, 60, 70, 80)), ("long", (2, 90, 900, 9000)), ("falls", (-5, -5, -5, -5)), ("new", (70, None, None, None)))]
        self.assertEqual([g["name"] for g in risers.top(goods, 1)], ["new", "fast", "long"])
        self.assertEqual([g["name"] for g in risers.top(goods, 7)], ["long", "fast"])
        many = [{"name": str(i), "change": {3: i + 1}} for i in range(50)]
        self.assertEqual([g["name"] for g in risers.top(many, 3)], [str(i) for i in range(49, 19, -1)])

    def test_top_30_leaves_out_what_hardly_trades(self):
        from poe_bar import risers
        goods = [{"name": "rune", "group": "Runes", "traded": 500, "div": 0.01},
                 {"name": "rare rune", "group": "Runes", "traded": 3, "div": 9},
                 {"name": "base", "group": "Currency", "traded": None, "div": 1},
                 {"name": "belt", "group": "UniqueAccessories", "base": "Heavy Belt", "offers": 900, "div": 20},
                 {"name": "one seller", "group": "UniqueArmours", "base": "Robe", "offers": 2, "div": 900},
                 {"name": "cheap", "group": "UniqueArmours", "base": "Robe", "offers": 9000, "div": 0.05},
                 {"name": "belt", "group": "UniqueAccessories", "base": "Runeforged Heavy Belt", "offers": 50, "div": 90}]
        found = risers.candidates(goods)
        self.assertEqual([(g["name"], g["div"]) for g in found], [("rune", 0.01), ("belt", 20)])

    def test_worth_holding(self):
        from poe_bar import holding
        table = {"step": 5, "leagues": {
            "A": {"goods": {"rises": [1, 1, 1, 2, 2, 2, 2, 2, 4, 4, 4], "once": [1] * 11, "falls": [4, 4, 4, 2, 2, 2, 2, 2, 1, 1, 1],
                            "belt|Heavy Belt": [1, 1, 1, 1, 1, 1, 1, 3, 3, 3, 3]}},
            "B": {"goods": {"rises": [1, 1, 1, 1, 1, 1, 1, 1, 1.5, 1.5, 1.5], "once": [1] * 7 + [90] * 4, "falls": [1] * 11,
                            "belt|Heavy Belt": [1, 1, 1, 1, 1, 1, 1, 3, 3, 3, 3]}},
            "C": {"goods": {"rises": [1, 1, 1, 1, 1, 1, 1, 1, 1.2, 1.2, 1.2], "once": [1] * 11, "falls": [1] * 11,
                            "new": [1, 1, 1, 1, 1, 1, 1, 9, 9, 9, 9]}}}}
        self.assertEqual(holding.price([1, 4, None, 2], 5, 5), 4)
        self.assertAlmostEqual(holding.price([1, 4, None, 2], 5, 2), 4 ** 0.4)
        for day in (-1, 7, 10, 12, 20, 99):
            self.assertIsNone(holding.price([1, 4, None, 2], 5, day), day)
        found = holding.gains(table, "rises", 15)
        self.assertEqual({k: round(v, 3) for k, v in found.items()}, {"A": 1, "B": 0.5, "C": 0.2})
        self.assertEqual(list(holding.gains(table, "rises", 15, without="A")), ["B", "C"])

        def good(name, change, group="Currency", base=""):
            return {"name": name, "group": group, "base": base, "change": {10: change}}
        goods = [good("rises", 5), good("once", 5), good("falls", 5), good("new", 5), good("unknown", 5),
                 good("belt", 5, "UniqueAccessories", "Heavy Belt")]
        self.assertEqual([g["name"] for g, _f in holding.best(table, goods, 15)], ["rises"])
        self.assertEqual([g["name"] for g, _f in holding.best(table, goods, 15, leagues=2)], ["belt", "rises"])
        self.assertEqual(holding.best(table, [good("rises", -1)], 15), [])     # falls in this league
        self.assertEqual(holding.best(table, [good("rises", None)], 15), [])
        self.assertEqual([holding.in_time(d) for d in (None, 11, 12, 29, 30)], [False, False, True, True, False])

    def test_worth_holding_knows_what_is_for_crafting(self):
        from poe_bar import holding
        for name, group, yes in (("Hinekora's Lock", "Currency", True), ("Cryptic Key", "Currency", False),
                                 ("Omen of Whittling", "Ritual", True), ("Omen of the Blessed", "Ritual", True),
                                 ("Omen of Chance", "Ritual", False), ("Omen of Bartering", "Ritual", False),
                                 ("Ancient Jawbone", "Abyss", True), ("Tecrod's Gaze", "Abyss", False),
                                 ("Flesh Catalyst", "Breach", True), ("Breachstone", "Breach", False),
                                 ("Essence of Horror", "Essences", True), ("Masterwork Rune", "Runes", False)):
            self.assertEqual(holding.crafting({"name": name, "group": group}), yes, name)

    def test_past_leagues(self):
        from datetime import date
        from poe_bar import economy, holding
        table = holding.load()
        self.assertGreaterEqual(len(table["leagues"]), holding.LEAGUES)
        for league, d in table["leagues"].items():
            date.fromisoformat(d["start"])
            self.assertIn("Chaos Orb", d["goods"], league)
            self.assertTrue(all(v is None or v > 0 for row in d["goods"].values() for v in row), league)
        days = [{"Time": "2026-12-13T00:00:00Z", "Volume": 90000}, {"Time": "2026-12-11T00:00:00Z", "Volume": 3},
                {"Time": "2026-12-12T00:00:00Z", "Volume": 5000}]
        self.assertEqual(economy.league_start(days), date(2026, 12, 12))
        self.assertIsNone(economy.league_start([]))

    def test_top_30_loads_both_sources(self):
        import time as clock
        from poe_bar import risers
        from datetime import datetime, timezone
        now = clock.time()

        def log(last):
            return [{"Price": last * (1 - h / 500), "Quantity": 9, "Time": datetime.fromtimestamp(
                now - h * 3600, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")} for h in range(264)]

        class Ninja:
            league, data = "L", {"goods": [
                {"name": "rune", "group": "Runes", "traded": 500, "div": 2.0},
                {"name": "other price", "group": "Runes", "traded": 500, "div": 2.0},
                {"name": "no answer", "group": "Runes", "traded": 500, "div": 2.0},
                {"name": "belt", "id": 7, "group": "UniqueAccessories", "base": "Belt", "offers": 900, "div": 20.0}]}

            def reload(self): pass
            def stale(self): return False
            def history(self, g, at): return [[at - d * 86400, 20.0 - d] for d in range(10, -1, -1)]

        class Scout:
            def scout_ids(self, league): return {"rune": 1, "other price": 2, "no answer": 3}

            def scout_log(self, league, item, unit, points):
                if item == 3:
                    raise OSError("timeout")
                return log(2.0 if item == 1 else 5.0)
        r, seen = risers.Risers(Scout(), Ninja()), []
        self.assertTrue(r.stale())
        goods = {g["name"]: g for g in r.fetch(lambda done, of: seen.append((done, of)))}
        self.assertEqual(set(goods), {"rune", "belt"})      # the other two: another price, no answer
        self.assertAlmostEqual(goods["belt"]["change"][10], 100)
        self.assertGreater(goods["rune"]["change"][10], goods["rune"]["change"][1])
        self.assertEqual(seen[-1], (4, 4))
        self.assertFalse(r.stale())

    def test_hourly_prices(self):
        from poe_bar.economy import hourly
        log = [{"Price": 100 + h, "Time": f"2026-12-{10 + h // 24:02d}T{h % 24:02d}:21:38.7494280Z", "Quantity": 9}
               for h in range(48)][::-1]
        pts = hourly(log, 150)
        self.assertEqual((len(pts), pts[0][1], pts[-1][1], pts[1][0] - pts[0][0]), (48, 100, 147, 3600))
        log[10]["Price"] = 9000                         # one odd sale
        self.assertEqual(len(hourly(log + [None], 150)), 47)
        self.assertIsNone(hourly(log, 15))              # another price than poe.ninja's
        self.assertIsNone(hourly(log[:10], 150))        # too few
        self.assertIsNone(hourly(None, 150))

    def test_chart_shows_hours_or_days(self):
        try:
            from poe_bar.chart import shown, ticks
        except (ImportError, ValueError):
            self.skipTest("no GTK here")
        days = [[f"2026-12-{d:02d}", d] for d in range(1, 21)]
        self.assertEqual([v for _t, v in shown({"history": days}, 7)], list(range(14, 21)))
        self.assertEqual(len(shown({"history": days, "fine": None}, 0)), 20)
        fine = [[1_797_000_000 + 3600 * h, h] for h in range(240)]
        self.assertEqual(len(shown({"history": days, "fine": fine}, 3)), 73)
        self.assertEqual(len(shown({"history": days, "fine": fine}, 0)), 240)
        self.assertEqual(shown({"history": None}, 7), [])
        for span in (1, 3, 7, 20, 120):
            t = ticks(fine[0][0], fine[0][0] + span * 86400, 8)
            self.assertTrue(1 <= len(t) <= 9, (span, t))
            self.assertEqual([x for x, _ in t], sorted(x for x, _ in t))

    def test_dearer_things_stand_out_more(self):
        try:
            from poe_bar.panelview import FRAMES, LOOKS, step
        except (ImportError, ValueError):
            self.skipTest("no GTK here")
        got = [step(v, 400) for v in (0.001, 0.01, 0.0251, 0.99, 1, 9.99, 10, 49.9, 50, 300)]
        self.assertEqual(got, ["bit", "low", "mid", "mid", "top", "top", "rich", "rich", "crown", "crown"])
        self.assertTrue(set(got) == set(LOOKS) and set(FRAMES) < set(LOOKS))
        self.assertEqual(step(0.5, None), "bit")        # the Exalted Orb's price is not known yet

    def test_colours_instead_of_prices_only_in_the_currency_tab(self):
        try:
            from poe_bar.panelview import LINES, PanelView
        except (ImportError, ValueError):
            self.skipTest("no GTK here")
        from types import SimpleNamespace
        v = PanelView.__new__(PanelView)
        v.book, v.scale, v.least = SimpleNamespace(exalted=400), lambda: 1, lambda: 0

        def tags(kind, tab, *worth):
            return v.panel_tags({"kind": kind, "tab": tab, "box": (0, 0, 70, 70), "items": [
                {"names": ["Orb"], "n": 1, "one": d, "div": d, "box": (0, 0, 70, 70), "guess": False} for d in worth]})
        red, orange, green = (colour for _least, colour in LINES)
        got = tags("stash", "currency", 0.01, 0.99, 1, 9.9, 10, 99, 100, 234)
        self.assertEqual([t[-1] for t in got], [green, green, orange, orange, red, red])
        self.assertTrue(all(t[4] == "" for t in got))           # no price
        for kind, tab in (("stash", None), ("stash", "essence"), ("inventory", None), ("ritual", None),
                          ("merchant", None), ("exchange", None)):
            tag, = tags(kind, tab, 234)
            self.assertTrue(tag[4] and tag[6] == "crown" and tag[-1] is None)

    def test_tooltip_of_the_item_and_not_of_what_is_worn(self):
        """With Shift there are two tooltips; and a tooltip read in part does not rate the item."""
        from poe_bar import gamewatch, pricebook, tooltip
        w = gamewatch.Watch.__new__(gamewatch.Watch)
        w.book = pricebook.Book()
        w.book.data = {"goods": [
            {"name": "Hat", "base": "Cap", "group": "UniqueArmours", "image": "", "div": 1, "sure": 2,
             "mods": ["+(10-20) to Strength", "+(10-20) to Dexterity"]},
            {"name": "Crown", "base": "Tiara", "group": "UniqueArmours", "image": "", "div": 1, "mods": [], "sure": 0}]}
        w.book.index()
        hat = {"title": ["HAT", "CAP"], "mods": ["+15 TO STRENGTH", "+20 TO DEXTERITY"], "identified": True}
        crown = {"title": ["CROWN", "TIARA"], "mods": [], "identified": True}
        tips = {(900, 0, 1500, 60): crown, (100, 0, 700, 60): hat}
        old = tooltip.find, tooltip.read, tooltip.plain
        tooltip.find, tooltip.read, tooltip.plain = lambda _i: list(tips), lambda _i, b: tips[b], lambda _i: []
        try:
            for names, mid, want in ((["Hat"], 1200, ["Hat"]), (None, 400, ["Hat"]), (None, 1200, ["Crown"])):
                self.assertEqual(w.read(None, names, mid)["names"], want)
            self.assertIsNone(w.read(None, ["Other"], 400))
            self.assertEqual(gamewatch.told(w.read(None, ["Hat"], 400))["at"], 0.75)
            hat["mods"] = hat["mods"][:1]
            self.assertNotIn("at", gamewatch.told(w.read(None, ["Hat"], 400)))
            hat.update(title=["CAP"], identified=False)     # only its base is known
            got = gamewatch.told(w.read(None, ["Hat"], 400))
            self.assertEqual((got["names"], got["identified"], "at" in got), (["Hat"], False, False))
        finally:
            tooltip.find, tooltip.read, tooltip.plain = old

    def test_mouse_on_an_item(self):
        cell = self.np.zeros((62, 62, 3), self.np.uint8)
        cell[:] = (14, 48, 16)
        self.assertTrue(self.g.pointed(cell))
        cell[:] = (74, 70, 8)               # an orb in use
        self.assertTrue(self.g.pointed(cell))
        cell[:] = (12, 12, 46)
        self.assertFalse(self.g.pointed(cell))

    def test_boxes_of_the_currency_exchange(self):
        H, W = 1280, 2560
        u, img = H / self.g.CELLS, self.np.full((H, W, 3), 70, self.np.uint8)
        want = []
        for off in self.g.LIST_X:
            for y in (300, 356, 460):
                x0, x1, y1 = round(W / 2 + off * u), round(W / 2 + (off + self.g.LIST_W) * u), y + round(self.g.LIST_H * u)
                img[y - 1:y1 + 1, x0 - 1:x1 + 1] = 105
                img[y:y1, x0:x1] = 30
                want.append((x0, y, x1, y1))
        self.assertEqual(sorted(self.g.list_boxes(img)), sorted(want))
        self.assertEqual(self.g.list_boxes(self.np.full((H, W, 3), 70, self.np.uint8)), [])

    def test_kinds_of_windows(self):
        from poe_bar import gamewatch
        u, plate = 1280 / self.g.CELLS, (260, 68, 530, 100)
        for down, cols, rows, want in ((1.297, 24, 24, "stash"), (1.297, 12, 12, "stash"), (1.965, 12, 12, "merchant"),
                                       (2.122, 12, 12, "merchant"), (1.58, 12, 11, "vendor"), (2.453, 12, 10, "ritual"),
                                       (1.535, 12, 12, "vendor")):
            size = u * 12 / cols
            self.assertEqual(gamewatch.kind_of(self.g.Grid(20, 68 + down * u, size, cols, rows), plate, 1280, 2560), want)
        self.assertEqual(gamewatch.kind_of(self.g.Grid(1791, 699, u, 12, 5), (2034, 68, 2302, 100), 1280, 2560), "inventory")
        self.assertTrue(gamewatch.inside((0, 0, 10, 10), (0, 0, 20, 20)))
        self.assertFalse(gamewatch.inside((0, 0, 30, 30), (0, 0, 12, 12)))


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "needs numpy and Pillow")
class Favours(unittest.TestCase):
    """PoE 2's Ritual window: what is written in it."""

    def test_numbers(self):
        from poe_bar.favours import number
        for text, want in (("20,701 Tribute", 20701), ("20.701( -800 )", 20701), ("770", 770), ("2,92 x", None),
                           ("Tribute", None), ("1,234,567", 1234567)):
            self.assertEqual(number(text), want, text)

    def test_what_a_tooltip_says_about_tribute(self):
        from poe_bar.favours import said
        self.assertEqual(said(["2,926x @ TRIBUTE"]), {"cost": 2926})
        self.assertEqual(said(["FUTURE DISCOUNT: 275x TRIBUTE", "DEFERRAL FEE: 14x TRIBUTE", "TOTAL DEFERRAL COST: 289x TRIBUTE"]),
                         {"off": 275, "pay": 289})
        self.assertIsNone(said(["FUTURE DISCOUNT: 275x TRIBUTE", "TOTAL DEFERRAL COST: 2x TRIBUTE"]))      # misread
        self.assertIsNone(said(["DEFERRAL FEE: 14x TRIBUTE"]))
        self.assertIsNone(said(["7x TRIBUTE"]))                 # a part of the number was covered
        self.assertIsNone(said([]))

    def test_head_of_the_window(self):
        import numpy as np
        from poe_bar import favours, gamegrid
        g = gamegrid.Grid(506, 316, 62.38, 12, 10)
        img = np.full((1280, 2000, 3), (30, 26, 24), np.uint8)

        def paint(box, colour):
            favours.part(img, g, box)[:] = colour
        paint(favours.BAR, (4, 4, 5))
        paint(favours.DICE, (82, 51, 32))
        self.assertFalse(favours.is_head(img, g))               # nothing is written there
        bar = favours.part(img, g, favours.BAR)
        bar[20:36, 100:140] = 200
        bar[20:36, 200:240] = (190, 30, 30)                     # "( -800 )", in red
        self.assertTrue(favours.is_head(img, g))
        self.assertEqual(int(favours.written(bar).sum()), 16 * 40)
        for colour, want in (((75, 61, 37), "buy"), ((100, 83, 50), "buy"), ((75, 19, 19), "defer"), ((33, 23, 43), None)):
            paint(favours.GLASS, colour)
            self.assertEqual(favours.mode(img, g), want, colour)


class RitualPlan(unittest.TestCase):
    """PoE 2's Ritual: what to buy, what to defer and what to leave."""

    def setUp(self):
        from poe_bar import ritualplan
        self.r = ritualplan

    def do(self, goods, have=8000, rolls=0, **kw):
        kw = dict(dict(rate=20.0, by=5.0, per_map=5000, bother=20.0), **kw)
        rows, s = self.r.plan([dict(zip(("value", "cost"), g)) if isinstance(g, tuple) else g for g in goods], have, rolls, **kw)
        return [r["do"] for r in rows], rows, s

    def test_what_deferring_costs(self):
        r = self.r
        self.assertEqual(r.rounds(4000, 4000, 5000), 1)                 # at least once
        self.assertEqual(r.rounds(15000, 15000, 5000), 12)              # 900 cheaper every time
        self.assertAlmostEqual(r.total(15000, 15000, 12), 15000 + 12 * 600)
        self.assertAlmostEqual(r.total(15000, 15000, 12, fee=0.06), 15000)      # with a low fee waiting is free
        top = r.up_to(1000, 5000, 20.0)
        self.assertTrue(r.pays(1000, top, top, 5000, 20.0) and not r.pays(1000, top + 50, top + 50, 5000, 20.0))
        self.assertGreater(r.up_to(1000, 5000, 20.0, fee=0.06), top)

    def test_one_page(self):
        # can be paid: bought. Too dear, but worth it: deferred. Too dear for what it is: left
        do, rows, s = self.do([(3000, 6000), (3000, 14000), (100, 14000), (12, 300)])
        self.assertEqual(do, ["buy", "defer", "skip", "buy"])
        self.assertEqual((s["buy"], s["fees"], s["left"]), (6300, 1400, 300))
        self.assertEqual(rows[1]["fee"], 1400)

    def test_never_more_than_there_is(self):
        import random
        rnd = random.Random(3)
        for _ in range(60):
            goods = [(rnd.choice((5, 50, 400, 3000)), rnd.randint(90, 16000)) for _ in range(20)]
            have, rolls = rnd.randint(0, 20000), rnd.randint(0, 10)
            do, rows, s = self.do(goods, have, rolls)
            self.assertLessEqual(s["buy"] + s["fees"], have)
            self.assertEqual(s["left"], have - s["buy"] - s["fees"])
            self.assertTrue(0 <= s["roll"] <= rolls)
        self.assertEqual(self.do([], 5000, 2)[2]["roll"], 2)

    def test_small_things_wait_for_the_last_page(self):
        goods = [(30, 1500)]
        self.assertEqual(self.do(goods, 8000, rolls=6)[0], ["skip"])
        self.assertEqual(self.do(goods, 8000, rolls=0)[0], ["buy"])

    def test_fee_for_a_dear_favour_stays_in_hand(self):
        r = self.r
        self.assertEqual(r.more(1500, 3, 1000), 0)                      # a new page, and nothing to pay with
        self.assertEqual(r.more(2100, 3, 1000), 1)
        self.assertEqual(r.more(100, 3, 0), 3)                          # they are free

    def test_the_cost_decides(self):
        cheap = {"value": 130.0, "low": 700, "high": 20000}
        self.assertEqual(self.do([cheap])[0], ["look"])                 # point at it once
        self.assertNotEqual(self.do([dict(cheap, sure=True)])[0], ["look"])     # nothing more to be read
        self.assertEqual(self.do([dict(cheap, cost=900)])[0], ["buy"])
        self.assertEqual(self.do([dict(cheap, cost=19000)])[0], ["skip"])
        rows = self.do([(5000, 14000)], have=500)[1]
        self.assertEqual((rows[0]["do"], rows[0].get("short")), ("skip", True))     # not even the fee

    def test_without_the_tribute(self):
        self.assertEqual(self.do([(5000, 14000), (3, 14000)], have=None)[0], ["defer", "skip"])

    def test_choosier_with_many_favours(self):
        r = self.r
        self.assertLess(r.strict(20000, 27), r.strict(5000, 27))
        self.assertLess(r.strict(5000, 27), r.strict(5000, 200))
        self.assertTrue(r.LEAST <= r.strict(10 ** 6, 1) and r.strict(1, 1000) <= r.MOST)

    def test_going_rate(self):
        r = self.r
        self.assertEqual(r.going_rate(lambda n: None), r.RATE)          # no prices yet
        want = 1000 * 10 / 345
        self.assertAlmostEqual(r.going_rate(lambda n: 10 if r.USUAL[n] == r.LOW else None), want)

    def test_ledger(self):
        r = self.r
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "tribute.json")
            l = r.Ledger(path)
            self.assertEqual((l.fee, l.roll(), l.per_map()), (r.FEE, r.REROLL, r.PER_MAP))
            l.look(20701, 10, "a")
            l.page(26)
            l.look(19901, 10, "a")          # the fees of what was deferred
            l.look(19901, 9, "a")           # a free reroll says nothing about the next
            l.page(12)
            l.page(19)
            l.page(17)                      # a tooltip covers some
            l.look(19131, 8, "a")
            self.assertEqual((l.paid, l.maps, l.pages, l.goods), ([770], [20701], 11, [26, 19]))
            l.look(9000, 6, "b")
            self.assertEqual((l.maps, l.pages, l.roll()), ([20701, 9000], 7, 770))
            l.terms(275, 289)
            self.assertAlmostEqual(l.fee, 0.0631, 4)
            l.terms(20, 60)                 # too small a number, and nobody pays more than the full fee
            self.assertAlmostEqual(l.fee, 0.0631, 4)
            l.cost("Omen of Whittling", 7183)
            l.cost("Omen of Whittling", 7190)
            lo, hi = l.range("Omen of Whittling")
            self.assertTrue(4000 < lo < 7183 < hi < 10000)
            self.assertLess(l.range("Omen of Whittling", back=True)[0], lo)
            l.save()
            again = r.Ledger(path)
            self.assertEqual((again.costs, again.maps, again.paid, again.pages), ({"Omen of Whittling": [7183]}, [20701, 9000], [770], 7))
            for broken in ("[1, 2", "[1, 2]", '{"costs": [1]}', '{"fee": null}', '{"maps": ["x"], "costs": {"a": [1]}}'):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(broken)         # start anew
                new = r.Ledger(path)
                self.assertEqual((new.maps, new.costs, new.fee, new.roll()), ([], {}, r.FEE, r.REROLL), broken)

    def test_a_window_with_prices(self):
        """What the watcher says goes in, what to do comes out."""
        r = self.r
        panel = {"tribute": 18281, "rerolls": 0, "deferring": False, "unknown": [[0, 0, 1, 1]], "items": [
            {"names": ["Omen of Whittling"], "div": 6.2, "cost": 7183},
            {"names": ["Omen of Chance"], "div": 9.7, "off": 900, "pay": 945},
            {"names": ["Omen of Dextral Crystallisation"], "div": 0.37, "off": 275, "pay": 289, "back": True, "cost": 2926},
            {"names": ["Berek's Grip"], "div": 0.3}]}
        l = r.Ledger()
        r.learn(panel, l, "a")
        self.assertEqual((l.costs["Omen of Chance"], l.costs["Omen of Dextral Crystallisation"], l.goods), ([15000], [4583], [4]))
        rows, s = r.advise(panel, l, 370.0, lambda n: None, lambda n: n == "Berek's Grip")
        # both are worth it, but only one can be paid: the dearer one, so that less Tribute is left over
        self.assertEqual([x["do"] for x in rows[:2]], ["defer", "buy"])
        self.assertEqual((rows[0]["cost"], rows[1]["cost"], rows[2]["cost"], rows[2]["fee"]), (7183, 15000, 2926, 289))
        self.assertEqual((s["have"], s["rolls"], s["roll"]), (18281, 0, 0))
        self.assertGreater(s["from"], 0)
        # the rerolls could not be read: not taken for the last page, where one also buys the small things
        small = [{"names": ["Omen of Bartering"], "div": 30 / 370, "cost": 1500}]
        do = [r.advise(dict(panel, items=small, tribute=8000, rerolls=n), r.Ledger(), 370.0, lambda n: None, lambda n: False)
              for n in (0, None)]
        self.assertEqual([(rows[0]["do"], s["rolls"]) for rows, s in do], [("buy", 0), ("skip", None)])

    def test_words_and_marks(self):
        try:
            from poe_bar import panelview
        except (ImportError, ValueError):
            self.skipTest("no GTK here")
        self.assertEqual(panelview.number(20701), "20,701")
        self.assertEqual({panelview.doing(k) for k in panelview.DOING}, {"DEFER", "BUY", "?", "✕"})
        step = panelview.Card.advise_next
        a = {"have": 9000, "roll": 2, "rolls": 2}
        self.assertIn("reroll", step(a, {"defer", "skip"}))
        self.assertIn("reroll", step(a, {"skip"}))
        self.assertIn("?", step(a, {"look", "buy"}))
        self.assertEqual(step(dict(a, roll=0, rolls=0), {"buy"}), "")


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "needs numpy and Pillow")
class Tooltip(unittest.TestCase):
    """PoE 2: what a unique's tooltip says, and how good its values are. All texts and pictures are made here."""

    @classmethod
    def setUpClass(cls):
        from poe_bar import tooltip
        cls.t = tooltip

    def at(self, lines, mods):
        return [r["at"] for r in self.t.rolls(lines, mods)]

    def test_values_between_least_and_most(self):
        mods = ["+(80-120) to maximum Life", "Adds (8-12) to (14-20) Physical Damage", "+(10-15) to all Attributes"]
        lines = ["HAS 2 CHARM SLOTS", "+100 TO MAXIMUM LIFE", "ADD5 12 TO 14 PHYSICAL DAMAGE", "+15 to all Attributes"]
        self.assertEqual(self.at(lines, mods), [0.5, 0.5, 1.0])
        self.assertEqual(self.t.rolls(lines, mods)[1]["text"], "Adds 12 to 14 Physical Damage")
        self.assertEqual(self.t.quality(self.t.rolls(lines, mods)), 0.667)
        self.assertIsNone(self.t.quality([]))

    def test_misread_numbers_are_left_out(self):
        self.assertEqual(self.at(["+1OO TO MAXIMUM LIFE"], ["+(80-120) to maximum Life"]), [])
        self.assertEqual(self.at(["+300 to maximum Life"], ["+(80-120) to maximum Life"]), [])
        self.assertEqual(self.at(["20% chance to do 3 things"], ["(10-20)% chance to do 4 things"]), [])

    def test_ranges_shown_by_the_game(self):
        self.assertEqual(self.at(["+110(80-120) to maximum Life"], ["+(80-120) to maximum Life"]), [0.75])

    def test_long_line_goes_on_in_the_next(self):
        self.assertEqual(self.at(["Gain (nothing)", "Enemies you kill have a 15% chance to explode, dealing a",
                                  "quarter of their maximum Life as damage"],
                                 ["Enemies you kill have a (10-20)% chance to explode, dealing a quarter of their "
                                  "maximum Life as damage"]), [0.5])

    def test_less_can_be_better(self):
        low = self.t.lower_is_better
        for text in ("-(10-20)% to Fire Resistance", "(10-20)% reduced maximum Life", "(5-9)% less Life Flask Recovery",
                     "Minions Revive (10-20)% slower", "(1-2)% increased Cost of Skills for each 200 total Mana Spent Recently"):
            self.assertTrue(low(text), text)
        for text in ("+(10-20)% to Fire Resistance", "(20-30)% reduced Freeze Duration on you", "(10-20)% reduced Charges per use",
                     "Hits against you have (10-20)% reduced Critical Damage Bonus", "(10-20)% increased Attack Speed",
                     "Skills have -(1-2) seconds to Cooldown", "Enemies you Curse have -(5-10)% to Chaos Resistance",
                     "(10-20)% of Damage taken Recouped as Life"):
            self.assertFalse(low(text), text)
        self.assertEqual(self.at(["-10% to Fire Resistance"], ["-(10-20)% to Fire Resistance"]), [1.0])
        self.assertEqual(self.at(["+-10 to maximum Mana"], ["+(-10-30) to maximum Mana"]), [0.0])

    def test_name_and_base(self):
        goods = [{"name": "Mageblood", "base": "Utility Belt"}, {"name": "Constricting Command", "base": "Viper Cap"},
                 {"name": "Constricting Command", "base": "Runemastered Viper Cap"}]
        who = lambda *l: self.t.who(list(l), goods)
        self.assertEqual(who("MAGEBL0OD", "UTILITY BELT"), ("Mageblood", "Utility Belt"))
        self.assertEqual(who("Constricting Command", "Runemastered Viper Cap"), ("Constricting Command", "Runemastered Viper Cap"))
        self.assertEqual(who("Constricting Command", "Viper Cap"), ("Constricting Command", "Viper Cap"))
        self.assertEqual(who("UTILITY BELT"), (None, "Utility Belt"))      # not identified
        self.assertEqual(who("Chain Mail of Doom"), (None, None))
        self.assertEqual(who(), (None, None))

    def test_title_bar(self):
        import numpy as np
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (2560, 1280), (60, 62, 58))
        draw = ImageDraw.Draw(img)
        draw.rectangle((900, 300, 1500, 700), fill=(5, 5, 6))
        draw.rectangle((900, 300, 1500, 366), fill=(42, 28, 20))
        for y in (301, 364):
            draw.rectangle((900, y, 1500, y + 2), fill=(118, 66, 21))
        for i in range(12):                 # strokes in the place of letters
            draw.rectangle((1110 + i * 15, 318, 1114 + i * 15, 332), fill=(226, 112, 43))
            draw.rectangle((1110 + i * 15, 340, 1114 + i * 15, 354), fill=(226, 112, 43))
        found = self.t.find(np.asarray(img))
        self.assertEqual(len(found), 1)
        self.assertTrue(all(abs(a - b) < 12 for a, b in zip(found[0], (900, 301, 1500, 367))), found)
        self.assertEqual(self.t.find(np.full((1280, 2560, 3), 60, np.uint8)), [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
