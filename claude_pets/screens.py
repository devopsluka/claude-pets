"""The monitors: one ``World`` each, and which of them a pet lives on.

No GTK in here; the daemon measures the monitors and passes them in.
"""

from dataclasses import dataclass

from .brain import World

#: Values of the ``screen`` setting besides a monitor's own name.
PRIMARY, SPREAD = "primary", "spread"


@dataclass
class Monitor:
    name: str
    area: tuple                 # x, y, width, height of the whole monitor
    top: float                  # below the panel
    bottom: float               # above the dock
    primary: bool = False


class Screens:
    def __init__(self, monitors, config, rng=None):
        self.config = config
        self.rng = rng
        self.worlds = []
        self.default = None
        self.update(monitors)

    # -- layout -----------------------------------------------------------

    def update(self, monitors):
        """Take over a new layout. Pets on a screen that is gone stay in its (dropped) world
        until ``arrange`` finds them a new place."""
        if not monitors:                        # between two layouts there can briefly be none
            return
        old = {w.name: w for w in self.worlds}
        self.worlds = []
        for m in sorted(monitors, key=lambda m: (m.area[0], m.area[1])):
            x, y, width, height = (float(v) for v in m.area)
            w = old.get(m.name)
            if w is None:
                w = World(x, m.top, x + width, m.bottom, self.config.get("scale", 1.0), self.config, self.rng)
                w.name, w.screens = m.name, self
            for pet in w.pets:                  # the screen moved: so do the pets on it
                pet.shift(x - w.left)
            w.left, w.top, w.right = x, float(m.top), x + width
            w.set_ground(m.bottom, self.config.get("ground") == "top", self.config.get("floor_offset", 0))
            w.area = (x, y, width, height)
            self.worlds.append(w)
        first = next((m.name for m in monitors if m.primary), self.worlds[0].name)
        self.default = self.find(first)
        for w in self.worlds:
            w.open_left = self._at_point(w.left - 40.0, w.floor - 40.0) is None
            w.open_right = self._at_point(w.right + 40.0, w.floor - 40.0) is None

    def configure(self, config):
        self.config = config
        for w in self.worlds:
            w.config, w.scale = config, float(config["scale"])

    def _at_point(self, x, y):
        for w in self.worlds:
            left, top, width, height = w.area
            if left <= x < left + width and top <= y < top + height:
                return w
        return None

    def at(self, x, y):
        """The screen at a point, or the nearest one."""
        def distance(w):
            left, top, width, height = w.area
            dx = max(left - x, 0.0, x - (left + width - 1))
            dy = max(top - y, 0.0, y - (top + height - 1))
            return dx * dx + dy * dy
        return min(self.worlds, key=distance)

    def beside(self, world, side, y):
        """The screen a pet flies into when it leaves ``world`` at height ``y``, or None."""
        return self._at_point(world.right + 40.0 if side > 0 else world.left - 40.0, y)

    def find(self, name):
        """By name, or by its number counted from the left; None if there is no such screen."""
        text = str(name or "").strip().lower()
        for w in self.worlds:
            if w.name.lower() == text:
                return w
        if text == PRIMARY:
            return self.default
        if text.isdecimal() and 1 <= int(text) <= len(self.worlds):
            return self.worlds[int(text) - 1]
        return None

    def describe(self):
        return [{"number": i + 1, "name": w.name, "width": int(w.area[2]), "height": int(w.area[3]),
                 "primary": w is self.default, "pets": len([p for p in w.pets if not p.leaving])}
                for i, w in enumerate(self.worlds)]

    # -- who lives where ----------------------------------------------------

    @property
    def spreading(self):
        return str(self.config.get("screen", PRIMARY)).lower() == SPREAD

    def _chosen(self):
        """Where pets go that were never put on a screen by hand (unless they spread out)."""
        return self.find(self.config.get("screen", PRIMARY)) or self.default

    def _emptiest(self, count, keep=None):
        return min(self.worlds, key=lambda w: (count[w.name], w is not keep, w is not self.default))

    def _count(self):
        return {w.name: len([p for p in w.pets if not p.leaving]) for w in self.worlds}

    def place(self, profile):
        """The screen for a pet that is about to appear."""
        pinned = self.find(profile.screen) if profile.screen else None
        return pinned or (self._emptiest(self._count()) if self.spreading else self._chosen())

    def pin(self, pet):
        """The user put the pet on the screen it is on now: remember that."""
        name = pet.world.name
        pet.profile.screen = "" if not self.spreading and pet.world is self._chosen() else name
        pet.spread_to = name
        pet.dirty_profile = True

    def arrange(self, pets, afresh=False):
        """``[(pet, world)]`` for the pets that should be on another screen.

        A pet put somewhere by hand belongs there whenever that screen is
        connected. ``afresh``: the setting changed, so share out the others again.
        """
        moves = []
        count = {w.name: 0 for w in self.worlds}
        loose = []
        for pet in pets:
            if pet.leaving or pet.held:
                continue
            pinned = self.find(pet.profile.screen) if pet.profile.screen else None
            target = pinned or (None if self.spreading else self._chosen())
            if target is None and not afresh:
                target = self.find(getattr(pet, "spread_to", ""))
            if target is None:
                loose.append(pet)
                continue
            count[target.name] += 1
            if target is not pet.world:
                moves.append((pet, target))
        for pet in loose:
            target = self._emptiest(count, pet.world)
            count[target.name] += 1
            if afresh:
                pet.spread_to = target.name
            if target is not pet.world:
                moves.append((pet, target))
        return moves
