"""Several monitors: who lives where, and getting from one to the other."""

import random
import tempfile
import unittest

from claude_pets import config as config_mod
from claude_pets.brain import Pet
from claude_pets.screens import Monitor, Screens
from claude_pets.store import Store

WIDE = Monitor("DP-1", (0, 0, 5120, 1440), 32, 1434, True)
TALL = Monitor("HDMI-1", (5120, 0, 1080, 1920), 0, 1914)


class ScreensTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.cfg = dict(config_mod.DEFAULTS)
        self.screens = Screens([TALL, WIDE], self.cfg, random.Random(1))
        self.wide, self.tall = self.screens.worlds
        self.pets = []

    def pet(self, **profile):
        prof = self.store.fresh("/work/%d" % len(self.pets))
        for key, value in profile.items():
            setattr(prof, key, value)
        world = self.screens.place(prof)
        pet = Pet("p%d" % len(self.pets), prof, world, 1000.0)
        pet.phase, pet.spread_to = "live", world.name
        world.pets.append(pet)
        self.pets.append(pet)
        return pet

    def run_for(self, pet, seconds):
        for _ in range(int(seconds * 30)):
            pet.update(1 / 30, 1000.0)

    def change(self, *monitors):
        self.screens.update(monitors)
        for pet, world in self.screens.arrange(self.pets):
            pet.go_to(world, walk=False)

    def set_screen(self, value):
        self.screens.configure(dict(self.cfg, screen=value))
        for pet, world in self.screens.arrange(self.pets, afresh=True):
            pet.go_to(world)

    def test_screens_are_found_by_name_number_and_place(self):
        self.assertEqual([w.name for w in self.screens.worlds], ["DP-1", "HDMI-1"])
        self.assertIs(self.screens.default, self.wide)
        for name in ("hdmi-1", "2", 2):
            self.assertIs(self.screens.find(name), self.tall)
        self.assertIsNone(self.screens.find("3"))
        self.assertIsNone(self.screens.find(""))
        self.assertIs(self.screens.at(5200, 1900), self.tall)
        self.assertIs(self.screens.at(2000, 1900), self.wide)          # below the short one: the nearest

    def test_pets_walk_in_from_an_edge_without_a_neighbour(self):
        self.assertEqual((self.wide.open_left, self.wide.open_right), (True, False))
        self.assertLess(self.wide.entry_x(5000), 0)
        self.wide.open_left = False
        self.assertIsNone(self.wide.entry_x(5000))

    def test_the_setting_decides_where_new_pets_go(self):
        self.assertIs(self.pet().world, self.wide)
        self.set_screen("HDMI-1")
        self.assertIs(self.pets[0].world, self.tall)
        self.assertIs(self.pet().world, self.tall)
        self.set_screen("DP-9")                                         # not connected
        self.assertEqual({p.world.name for p in self.pets}, {"DP-1"})
        self.set_screen("spread")
        self.pet(), self.pet()
        self.assertEqual((len(self.wide.pets), len(self.tall.pets)), (2, 2))
        self.set_screen("primary")
        self.assertEqual((len(self.wide.pets), len(self.tall.pets)), (4, 0))

    def test_carrying_a_pet_over_makes_it_live_there(self):
        pet = self.pet()
        pet.grab(5000, 1000)
        pet.drag_to(5600, 900)
        self.run_for(pet, 1)
        self.assertIs(pet.world, self.wide)
        pet.release(0, 0)
        self.run_for(pet, 4)
        self.assertIs(pet.world, self.tall)
        self.assertEqual((self.wide.pets, self.tall.pets), ([], [pet]))
        self.assertEqual((pet.y, pet.profile.screen), (1914, "HDMI-1"))
        self.store.save(pet.profile)
        again = self.store.load_key(pet.profile.key)
        self.assertIs(self.screens.place(again), self.tall)
        pet.grab(5600, 1000)
        pet.drag_to(3000, 1000)
        pet.release(0, 0)
        self.assertEqual(pet.profile.screen, "")                        # back to where the setting says

    def test_throwing_goes_over_only_where_there_is_a_screen(self):
        pet = self.pet()
        pet.x, pet.y, pet.airborne = 5000, 900, True
        pet.vx, pet.vy = 1200, -300
        self.run_for(pet, 4)
        self.assertIs(pet.world, self.tall)
        self.assertEqual(pet.y, 1914)
        pet.x, pet.y, pet.airborne = 5200, 1880, True                   # lower than the other screen reaches
        pet.vx, pet.vy = -1200, 0
        self.run_for(pet, 4)
        self.assertIs(pet.world, self.tall)
        self.assertGreater(pet.x, 5120)

    def test_living_along_the_top(self):
        pet = self.pet()
        self.screens.configure(dict(self.cfg, ground="top"))
        pet.change_ground()
        self.screens.update([WIDE, TALL])
        self.assertEqual((self.wide.floor, self.tall.floor), (32 + 128, 128))
        heights = []
        for _ in range(120):
            pet.update(1 / 30, 1000.0)
            heights.append(pet.y)
        self.assertEqual((heights[-1], pet.airborne), (160, False))         # floated up ...
        self.assertGreater(min(heights), 120)                               # ... without leaving the screen
        pet.grab(pet.x, 100)
        pet.drag_to(2000, 1000)
        self.run_for(pet, 1)
        pet.release(0, 1600)                                                # thrown down: comes back up
        peak = 0
        for _ in range(150):
            pet.update(1 / 30, 1000.0)
            peak = max(peak, pet.y)
        self.assertLessEqual(peak, 1434)
        self.assertEqual((pet.y, pet.airborne), (160, False))
        self.screens.configure(dict(self.cfg, floor_offset=50))
        pet.change_ground()
        self.screens.update([WIDE, TALL])
        self.run_for(pet, 5)
        self.assertEqual(pet.y, 1434 - 50)

    def test_staying_put_without_gravity_works_along_the_top(self):
        self.screens.configure(dict(self.cfg, ground="top", gravity=False))
        self.screens.update([WIDE, TALL])
        pet = self.pet()
        self.assertEqual(pet.y, 160)
        pet.grab(2000, 100)
        pet.drag_to(2000, 700)
        self.run_for(pet, 1)
        pet.release(0, 0)
        self.assertAlmostEqual(pet._rest_y(), pet.y, delta=0.01)
        self.assertGreater(pet.y, 600)

    def test_unplugging_and_plugging_back_in(self):
        stays, moved = self.pet(), self.pet(screen="HDMI-1", home=0.5)
        self.assertIs(moved.world, self.tall)
        self.change(WIDE)
        self.assertIs(moved.world, self.wide)
        self.assertTrue(0 < moved.x < 5120)
        self.assertEqual(moved.y, 1434)
        self.change(WIDE, TALL)
        self.assertEqual((stays.world.name, moved.world.name), ("DP-1", "HDMI-1"))
        self.change()                                                   # briefly none at all
        self.assertEqual(len(self.screens.worlds), 2)

    def test_spread_pets_come_back_too(self):
        self.set_screen("spread")
        for _ in range(4):
            self.pet()
        before = [p.world.name for p in self.pets]
        self.change(WIDE)
        self.assertEqual({p.world.name for p in self.pets}, {"DP-1"})
        self.change(WIDE, TALL)
        self.assertEqual([p.world.name for p in self.pets], before)

    def test_pets_move_along_when_their_screen_does(self):
        pet = self.pet()
        offset = pet.x - self.wide.left
        self.change(Monitor("HDMI-1", (0, 0, 1080, 1920), 0, 1914), Monitor("DP-1", (1080, 0, 5120, 1440), 32, 1434, True))
        self.assertEqual((pet.x - 1080, pet.world.name), (offset, "DP-1"))


if __name__ == "__main__":
    unittest.main()
