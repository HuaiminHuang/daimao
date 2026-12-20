"""Project independent Codex turns into a single desktop view."""

from dataclasses import dataclass, field
from uuid import UUID

from .turn import LABELS, TERMINAL, SessionRow, Tracker, View, remember, valid_event

_PRIORITY = {"thinking": 1, "working": 2, "permission": 3}


def _thread_uri(session):
    # Events are local but untrusted. Never accept a URI or path from a hook.
    try:
        if str(UUID(session)) == session:
            return "codex://threads/" + session
    except ValueError:
        pass
    return None


@dataclass
class _Session:
    uri: str | None = field(repr=False)
    tracker: Tracker
    number: int
    serial: int = 0
    state: str = "idle"
    last: str = ""
    changed: float = 0

    def refresh(self, now):
        view, changed = self.tracker.sample(now)
        self.update(view, changed)
        return view

    def update(self, view, now):
        if self.state == view.state:
            return
        previous, self.state = self.state, view.state
        if view.state != "idle":
            self.last = "已收尾" if view.state == "stopping" else view.label
            self.changed = now
        elif previous in _PRIORITY:
            # The display may have slept through the whole timeout hint.
            self.last = LABELS["unknown"]
            self.changed = now


def codex_label(state, active, link, text=""):
    """Keep the jump target and activity count independent of custom wording."""
    if link:
        target = f"#{link} 收尾 ↗"
        if state == "stopping":
            return f"{target} · {text}" if text else target
        short = {"permission": "可能需确认", "working": "执行中", "thinking": "处理中"}
        return f"{target} · {active}会话 · {text or short[state]}"
    label = text or LABELS[state]
    return f"{active} 个会话 · {label}" if active > 1 else label


class CodexSessions:
    """Keep each thread's tool IDs, retries, pauses and timeouts independent."""

    def __init__(self):
        self._sessions: dict[str, _Session] = {}
        # Shared across threads: eviction must not allow a closed turn to reopen.
        self._closed = {}
        self._number = self._serial = 0
        self._connected = False

    def uri(self, number):
        for slot in self._sessions.values():
            if slot.number == number:
                return slot.uri
        return None

    def _make_room(self, now):
        if len(self._sessions) < 64:
            return True
        for slot in self._sessions.values():
            slot.refresh(now)
        inactive = (key for key, slot in self._sessions.items() if slot.state not in _PRIORITY)
        oldest = min(inactive, key=lambda key: self._sessions[key].changed, default=None)
        if oldest is None:
            return False
        del self._sessions[oldest]
        return True

    def feed(self, event: dict, now: float):
        if not valid_event(event, "codex"):
            return
        self._connected = True
        session = event["session"]
        slot = self._sessions.get(session)
        if slot is None:
            key = session, event.get("turn")
            if key in self._closed:
                return
            if event["event"] in TERMINAL and "turn" in event:
                remember(self._closed, key, True)
                return
            if event["event"] not in ("start", "thinking") or not self._make_room(now):
                return
            self._number += 1
            tracker = Tracker("codex", closed=self._closed)
            slot = self._sessions[session] = _Session(_thread_uri(session), tracker, self._number)
        before = slot.refresh(now)
        slot.tracker.feed(event, now)
        after = slot.tracker.view(now)
        if after.serial != before.serial:
            self._serial += 1
            slot.serial = self._serial
            slot.changed = now
        if before != after:
            # Hooks drained in one GTK tick can share the same timestamp.
            self._sessions[session] = self._sessions.pop(session)
        slot.update(after, now)

    def view(self, now: float) -> View:
        rows = []
        lead = notice = stop = actor = None
        active = 0
        for session, slot in self._sessions.items():
            slot.refresh(now)
            busy = slot.state in _PRIORITY
            rows.append(SessionRow(slot.number, slot.last, busy, slot.changed, session if slot.uri else None))
            if busy:
                active += 1
                if slot.state != "permission" and (not actor or _PRIORITY[slot.state] > _PRIORITY[actor.state]):
                    actor = slot
                if lead is None or _PRIORITY[slot.state] > _PRIORITY[lead.state]:
                    lead = slot
            elif slot.state == "stopping" and slot.uri:
                stop = slot
            elif slot.state != "idle" and (not notice or slot.changed >= notice.changed):
                notice = slot
        # Keep live buttons in place during tool changes. Most recent finishes
        # come first, preserving delivery order when timestamps coincide.
        ordered = tuple(sorted(
            reversed(rows), key=lambda r: (not r.active, r.number if r.active else -r.changed)
        ))
        chosen = lead or stop or notice
        if not chosen:
            return View("idle", "", self._serial, self._connected, rows=ordered)
        link = stop.number if stop else None
        label = codex_label(chosen.state, active, link)
        return View(
            chosen.state, label, chosen.serial, self._connected,
            activity=actor.state if actor else None, rows=ordered, link=link,
            worker=(actor.number, actor.serial) if actor and actor.state == "working" else None,
            hint=chosen.number, actor=actor.number if actor else None,
        )


def tracker_for(source: str) -> Tracker | CodexSessions:
    return CodexSessions() if source == "codex" else Tracker(source)
