"""The settings window."""

import os
import tempfile
import unittest

from claude_pets import config as config_mod
from claude_pets import gtkui, settings

SCREENS = [{"name": "DP-1", "width": 5120, "height": 1440}, {"name": "HDMI-1", "width": 1080, "height": 1920}]


class SettingsTests(unittest.TestCase):
    items = [item for _title, items in settings.SECTIONS for item in items]

    def test_every_setting_has_a_control(self):
        keys = [item.key for item in self.items]
        self.assertEqual(sorted(keys + list(settings.ELSEWHERE)), sorted(config_mod.DEFAULTS))
        for item in self.items:
            default = config_mod.DEFAULTS[item.key]
            if item.options:
                self.assertIn(default, [value for value, _label in item.options])
            elif not isinstance(default, bool):
                self.assertTrue(item.span[0] <= default <= item.span[1], item.key)

    def test_choices_and_numbers_survive_a_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            for item in self.items:
                for value in [v for v, _label in item.options] or list(item.span[:2]) or [True, False]:
                    self.assertEqual(config_mod.set_value(item.key, value, path), value, item.key)

    def build(self, **cfg):
        if gtkui.start(dict(config_mod.DEFAULTS), "test") is None:
            self.skipTest("no display")
        self.changes = []
        root = settings.build(dict(config_mod.DEFAULTS, **cfg), lambda k, v: self.changes.append((k, v)),
                              lambda: self.changes.append("lineup"), SCREENS)
        self.addCleanup(root.destroy)
        return root

    @unittest.skipUnless(os.environ.get("DISPLAY"), "no display")
    def test_clicks_are_saved(self):
        root = self.build()
        controls = root.parts["controls"]
        self.assertEqual(self.changes, [])                      # opening it changes nothing
        controls["avoid_cursor"].set_active(False)
        self.assertFalse(root.parts["dependents"]["avoid_cursor"][0].get_sensitive())
        controls["screen"].set_active_id("HDMI-1")
        root.parts["lineup"].clicked()
        self.assertEqual(self.changes, [("avoid_cursor", False), ("screen", "HDMI-1"), "lineup"])
        controls["scale"].set_value(1.3)
        controls["scale"].set_value(1.5)
        self.assertEqual(len(self.changes), 3)                  # not while it is still moving ...
        root.destroy()
        self.assertEqual(self.changes[3:], [("scale", 1.5)])    # ... but never lost

    @unittest.skipUnless(os.environ.get("DISPLAY"), "no display")
    def test_restore_defaults_asks_first(self):
        root = self.build(scale=1.7, emoji=False, screen="DP-7", lineup="fox")
        self.assertEqual(root.parts["controls"]["screen"].get_active_id(), "DP-7")
        root.parts["reset"].clicked()
        self.assertEqual(self.changes, [])
        root.parts["reset"].clicked()
        self.assertEqual(sorted(self.changes), [("emoji", True), ("scale", 1.0), ("screen", "primary")])


if __name__ == "__main__":
    unittest.main()
