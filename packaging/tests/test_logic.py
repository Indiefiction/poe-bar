#!/usr/bin/env python3
"""Logic tests without a window: the bar's layout model, the Twitch parser, the elements, the campaign timer.

    python3 packaging/tests/test_logic.py
"""
import os
import sys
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
        self.assertIn("go_chart", layers["market"])
        self.assertEqual(hidden, ["twitch"])
        self.assertEqual(sorted(x for ids in layers.values() for x in ids) + hidden,
                         sorted(x for ids in layers.values() for x in ids) + hidden)

    def test_old_arrangement(self):
        old = {"market": ["tools", "links", "run", "regex", "mnav"], "chart": ["cinfo", "rates", "chart"],
               "guide": ["gzone", "gnow", "gnext", "ginfo", "gspeed"]}
        layers, hidden = elements.repair(old, self.known())
        m = layers["market"]
        self.assertEqual(m[0], "link:trade")
        self.assertEqual(m[-5:], ["go_chart", "status", "refresh", "settings", "quit"])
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


if __name__ == "__main__":
    unittest.main(verbosity=1)
