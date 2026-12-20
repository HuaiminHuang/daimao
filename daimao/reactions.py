"""Local Codex presentation. Rules never change the facts in a View."""

from dataclasses import dataclass
from random import choice

from .state import View, codex_label
from .turn import LABELS

STATES = {key: LABELS[key] for key in (
    "thinking", "working", "permission", "request_failed", "stopping", "interrupted", "unknown"
)}
MODES = {"default": "原有动作", "quiet": "仅提示", "fixed": "固定", "sequence": "依次轮换", "random": "随机"}
MAX_TEXT = 12


@dataclass(frozen=True, slots=True)
class Rule:
    mode: str = "default"
    shows: tuple[str, ...] = ()
    text: str = ""


def candidates(shows):
    # Cap additional response latency. No indefinite holds or composite Side shots.
    return tuple(k for k, frames in shows.items() if k != "Side" and frames and frames <= 90)


def decode_rules(raw, shows) -> dict[str, Rule]:
    """Ignore bad entries independently, including poses unavailable on rollback."""
    rules = {}
    if not isinstance(raw, dict):
        return rules
    available = candidates(shows)
    for key, item in raw.items():
        if key not in STATES or not isinstance(item, dict) or item.keys() - {"mode", "shows", "text"}:
            continue
        mode, names, text = item.get("mode", "default"), item.get("shows", []), item.get("text", "")
        if not isinstance(mode, str) or mode not in MODES or not isinstance(names, list):
            continue
        if not isinstance(text, str) or len(text) > MAX_TEXT or not text.isprintable() or "#" in text or "↗" in text:
            continue
        sizes = {"default": (0,), "quiet": (0,), "fixed": (1,)}.get(mode, (2, 3))
        if len(names) not in sizes or any(n not in available for n in names) or len(set(names)) != len(names):
            continue
        rule = Rule(mode, tuple(names), text.strip())
        if rule != Rule():
            rules[key] = rule
    return rules


def wording(view: View, rules: dict[str, Rule]) -> str:
    rule = rules.get(view.state)
    if not rule or not rule.text:
        return view.label
    return codex_label(view.state, sum(r.active for r in view.rows), view.link, rule.text)


class Reactions:
    """Select on a safe cut, never on a display refresh or an abandoned goal."""

    def __init__(self, rules):
        self.rules = rules
        self._last = {}
        self._current = None
        self._played = False
        self._pending = None

    def goal(self, view, default, dragging):
        state = view.activity or view.state
        episode = state, view.actor or view.hint, view.worker or view.serial
        if episode != self._current:
            self._current, self._played = episode, False
        self._pending = None
        rule = self.rules.get(state)
        if dragging or not rule or rule.mode == "default":
            return default
        if state == "working" and default != "Working":
            # Keep the original short-tool delay and handoff semantics.
            return default
        if rule.mode == "quiet" or (self._played and state not in ("thinking", "working")):
            return "Idle"
        self._pending = state
        return rule.shows[0]

    def start(self, default):
        state = self._pending
        if state is None:
            return default
        rule = self.rules[state]
        last = self._last.get(state)
        if rule.mode == "random":
            name = choice([n for n in rule.shows if n != last])
        elif rule.mode == "sequence" and last:
            name = rule.shows[(rule.shows.index(last) + 1) % len(rule.shows)]
        else:
            name = rule.shows[0]
        self._last[state] = name
        self._played = True
        return name

    def matches(self, state, goal, clip, entrance):
        rule = self.rules.get(state)
        if rule and rule.shows:
            return clip in rule.shows
        return clip in (goal, entrance) or (goal == "Working" and clip == "Groove")
