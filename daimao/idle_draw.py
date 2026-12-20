"""Per-player timing and history for random idle performances."""

from collections import deque
from collections.abc import Callable


class IdleDraw:
    def __init__(self, shows: dict[str, int | None], delay: Callable[[], float]):
        self._plays = {name: 0 for name, frames in shows.items() if frames is not None}
        self._recent: deque[str] = deque(maxlen=5)
        self._delay = delay
        self.restart()

    def restart(self, now: float | None = None):
        """Discard the current wait without forgetting completed shows."""
        self._since = now
        self._remaining = self._delay() if now is not None else 0.0

    def update(self, now: float, idle: bool):
        if idle and self._since is None:
            self._since = now
            self._remaining = self._remaining or self._delay()
        elif not idle and self._since is not None:
            if self._ready(now):
                # A missed breath is never a queued performance.
                self.restart()
            else:
                # Every resumed stretch must last at least five seconds.
                self._remaining = max(5, self._remaining - (now - self._since))
                self._since = None

    def _ready(self, now: float) -> bool:
        return self._since is not None and now >= self._since + self._remaining

    def complete(self, name: str):
        if name not in self._plays:
            return
        self._plays[name] += 1
        self._recent.append(name)
        if all(self._plays.values()):
            self._plays = dict.fromkeys(self._plays, 0)

    def pick(self, now: float, choose: Callable[[list[str]], str]) -> str | None:
        if not self._plays or not self._ready(now):
            return None
        fewest = min(self._plays.values())
        names = [name for name, plays in self._plays.items() if plays == fewest]
        # Keep the oldest option if a small album would otherwise run out.
        for recent in reversed(self._recent):
            if len(names) > 1 and recent in names:
                names.remove(recent)
        return choose(names)
