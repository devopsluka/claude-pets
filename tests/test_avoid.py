"""Keeping out of the way: of the pointer, and of somebody typing."""

import random
import tempfile
import unittest

from claude_pets import config as config_mod
from claude_pets.brain import Pet, World
from claude_pets.model import Activity as A
from claude_pets.model import SessionState
from claude_pets.store import Store
from claude_pets.typing_watch import HOLD, TypingWatch


class AvoidTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.world = World(0, 0, 1000, 600, 1.0, dict(config_mod.DEFAULTS), random.Random(1))

    def pet(self, x):
        profile = Store(self.tmp.name).fresh("/work/%d" % len(self.world.pets))
        pet = Pet("p%d" % len(self.world.pets), profile, self.world, 1000.0)
        self.world.pets.append(pet)
        self.settle(pet)
        pet.x = x
        return pet

    def settle(self, pet, seconds=2.5):
        for _ in range(int(seconds * 30)):
            pet.update(1 / 30, 1000.0)

    def test_steps_away_from_the_pointer(self):
        pet = self.pet(500)
        self.assertTrue(pet.avoid(490))
        self.assertAlmostEqual(pet.dodge, 582)
        self.assertTrue(pet.avoid(510))
        self.assertAlmostEqual(pet.dodge, 418)

    def test_goes_the_other_way_in_a_corner_or_a_crowd(self):
        pet = self.pet(955)
        pet.avoid(950)
        self.assertLess(pet.dodge, 870)
        self.pet(850)
        pet.avoid(950)
        self.assertAlmostEqual(pet.dodge, 766)

    def test_works_while_working_but_stays_when_it_needs_you(self):
        pet = self.pet(500)
        state = SessionState(session_id="x", activity=A.WRITING, activity_since=1000.0)
        pet.on_session(state, [])
        self.assertTrue(pet.avoid(500))
        self.settle(pet, 1.5)
        self.assertIsNone(pet.dodge)
        self.assertGreaterEqual(abs(pet.x - 500), 85)
        state.activity, state.needs_user, state.needs_reason = A.WAITING, True, "permission"
        self.assertFalse(pet.avoid(pet.x))


class TypingTests(unittest.TestCase):
    def test_typing_starts_lingers_and_ends(self):
        stamps = {"/dev/pts/1": 100, "/dev/pts/2": 100}
        watch = TypingWatch(stamps.get)
        ttys = list(stamps) + [None, "/dev/pts/404"]
        self.assertFalse(watch.poll(ttys, 1000.0))              # old input is not typing
        stamps["/dev/pts/1"] = 108
        self.assertTrue(watch.poll(ttys, 1001.0))
        self.assertTrue(watch.poll(ttys, 1001.0 + HOLD - 0.1))
        self.assertFalse(watch.poll(ttys, 1001.0 + HOLD + 0.1))
        stamps["/dev/pts/1"] = 130
        self.assertTrue(watch.poll(ttys, 1020.0))
        watch.sent("/dev/pts/1")                                # prompt sent: over at once
        self.assertFalse(watch.poll(ttys, 1020.3))
        stamps["/dev/pts/2"] = 131
        self.assertTrue(watch.poll(ttys, 1021.0))
        self.assertFalse(watch.poll(["/dev/pts/1"], 1021.3))    # that session is gone


if __name__ == "__main__":
    unittest.main()
