#!/usr/bin/env python3
"""Logic tests without a window: the bar's layout model (and, once there, the Twitch parser).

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


if __name__ == "__main__":
    unittest.main(verbosity=1)
