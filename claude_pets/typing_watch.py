"""Is the user typing in a session's terminal right now?

Wayland does not tell apps where other windows are or what is typed, but the
kernel stamps a terminal's access time when input is read from it (never on
output). It does so in steps of 8 s, so typing counts as going on for a little
longer than that after the last new stamp. Only the time is looked at.
"""

import os

HOLD = 9.0


def _atime(tty):
    try:
        return int(os.stat(tty).st_atime)
    except OSError:
        return None


class TypingWatch:
    def __init__(self, stamp=_atime):
        self._stamp = stamp
        self._seen = {}         # tty -> last stamp
        self._until = {}        # tty -> typing counts as going on until then

    def poll(self, ttys, now):
        """True while somebody types in one of ``ttys``."""
        ttys = {t for t in ttys if t}
        for old in set(self._seen) - ttys:
            self._seen.pop(old, None)
            self._until.pop(old, None)
        for tty in ttys:
            stamp = self._stamp(tty)
            if stamp is None:
                continue
            if tty in self._seen and stamp != self._seen[tty]:
                self._until[tty] = now + HOLD
            self._seen[tty] = stamp
        return any(until > now for until in self._until.values())

    def sent(self, tty):
        """The prompt went off: done typing."""
        self._until.pop(tty, None)
        stamp = self._stamp(tty) if tty else None
        if stamp is not None:
            self._seen[tty] = stamp
