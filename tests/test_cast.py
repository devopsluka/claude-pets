"""The lineup / disabled settings."""

import os
import tempfile
import unittest

from claude_pets import cast
from claude_pets import config as config_mod
from claude_pets import gtkui
from claude_pets.lineup import Choice, build, save


class CastTests(unittest.TestCase):
    def test_names_ids_and_labels_all_work(self):
        self.assertEqual(cast.parse("Donald, melania fox,Hatsune Miku, fox"), (["trump", "melania", "fox", "miku"], []))
        self.assertEqual(cast.parse(""), ([], []))
        self.assertEqual(cast.parse("none"), ([], []))
        self.assertEqual(cast.parse("elvis"), ([], ["elvis"]))

    def test_config_stores_ids_and_rejects_strangers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            self.assertEqual(config_mod.set_value("lineup", "Donald Melania", path), "trump,melania")
            with self.assertRaises(ValueError):
                config_mod.set_value("disabled", "elvis", path)
            with self.assertRaises(ValueError):
                config_mod.set_value("disabled", ",".join(cast.ALL_SPECIES), path)
            self.assertEqual(config_mod.set_value("lineup", "", path), "")

    def test_pick_goes_in_order_and_wraps(self):
        order = ["trump", "melania"]
        self.assertEqual(cast.pick(order, []), "trump")
        self.assertEqual(cast.pick(order, ["trump"]), "melania")
        self.assertEqual(cast.pick(order, ["trump", "melania"]), "trump")

    def test_choice_keeps_the_two_settings_consistent(self):
        choice = Choice("trump,pablo,melania", "pablo")
        self.assertEqual(choice.lineup, ["trump", "melania"])
        choice.toggle_lineup("fox")
        choice.move("fox", -1)
        choice.move("trump", -1)                       # already first
        self.assertEqual(choice.lineup, ["trump", "fox", "melania"])
        choice.set_enabled("fox", False)               # switched off: out of the lineup too
        self.assertEqual((choice.lineup, choice.disabled), (["trump", "melania"], ["pablo", "fox"]))
        choice.toggle_lineup("fox")
        self.assertNotIn("fox", choice.lineup)
        for who in cast.ALL_SPECIES:
            choice.set_enabled(who, False)
        self.assertEqual(len(choice.disabled), len(cast.ALL_SPECIES) - 1)      # somebody has to stay

    @unittest.skipUnless(os.environ.get("DISPLAY"), "no X display")
    def test_window_clicks_are_saved(self):
        theme = gtkui.start({"theme": "dark"}, "test")
        if theme is None:
            self.skipTest("no X display")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            root = build(theme, Choice(), lambda c: save(c, path))
            root.parts["cards"]["trump"].clicked()
            root.parts["cards"]["miku"].clicked()
            root.parts["switches"]["ghost"].set_active(False)
            root.parts["rows"].get_children()[1].get_children()[3].clicked()   # Miku: up
            cfg = config_mod.load(path)
            self.assertEqual((cfg["lineup"], cfg["disabled"]), ("miku,trump", "ghost"))
            root.parts["clear"].clicked()
            self.assertEqual(config_mod.load(path)["lineup"], "")
            root.destroy()


if __name__ == "__main__":
    unittest.main()
