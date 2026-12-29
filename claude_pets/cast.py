"""Who may turn up: reading the ``lineup`` and ``disabled`` settings."""

from .render.creature import ALL_SPECIES, LEGEND_NAMES, SPECIES

_ALIASES = {name: name for name in ALL_SPECIES}
for _id in ALL_SPECIES:
    _ALIASES[SPECIES[_id]["label"].lower()] = _id
for _id, _name in LEGEND_NAMES.items():
    _ALIASES[_name.lower()] = _id


def parse(text):
    """``"Donald, melania fox"`` -> ``(["trump", "melania", "fox"], [])``; the second list is what
    nobody answers to. Order is kept and repeats are dropped."""
    found, unknown = [], []
    for part in str(text or "").split(","):
        part = " ".join(part.lower().split())
        if not part or part == "none":
            continue
        for word in ([part] if part in _ALIASES else part.split()):
            who = _ALIASES.get(word)
            if who is None:
                unknown.append(word)
            elif who not in found:
                found.append(who)
    return found, unknown


def allowed(pool, disabled):
    """``pool`` without the disabled ones (if that leaves nobody: anyone who is not disabled)."""
    return ([s for s in pool if s not in disabled] or [s for s in ALL_SPECIES if s not in disabled]
            or list(pool))


def pick(order, on_screen):
    """The first in ``order`` who is not out yet; once everybody is, start over from the top."""
    return min(order, key=lambda who: (on_screen.count(who), order.index(who)))
