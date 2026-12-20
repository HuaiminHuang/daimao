"""In-memory projection of local assistant events. All times are monotonic seconds."""

from dataclasses import dataclass, field
from uuid import UUID

_PAIRS = {
    f"{family}_{phase}": family
    for family in ("tool", "approval", "question")
    for phase in ("start", "end")
}
_COMMON = {"start", "thinking", "tool_start", "tool_end", "interrupted", "unknown", "session_end"}
_EVENTS = {
    "codex": _COMMON | {"permission", "stopping", "step_end", "step_failed"},
    "dsh": _COMMON | _PAIRS.keys() | {"completed", "error"},
}
_TERMINAL = {
    "completed": "done",
    "error": "error",
    "unknown": "unknown",
    "interrupted": "interrupted",
    "session_end": "unknown",
}
_LABELS = {
    "idle": "",
    "thinking": "处理中",
    "working": "正在执行",
    "waiting": "需要确认",
    "permission": "可能需要确认",
    "request_failed": "本次请求失败",
    "stopping": "收尾中，结果未知",
    "done": "本轮已完成",
    "error": "本轮出错",
    "interrupted": "已中断",
    "unknown": "状态未知",
}
_HOLD = 2.5
_HINT = 5.0
_STALE = 300.0


def _valid(packet, source):
    if not isinstance(packet, dict) or packet.get("source") != source:
        return False
    event = packet.get("event")
    if not isinstance(event, str) or event not in _EVENTS[source]:
        return False
    identifiers = {"session"}
    if event != "session_end" or "turn" in packet:
        identifiers.add("turn")
    if event in _PAIRS or event == "step_failed":
        identifiers.add("id")
    elif source == "codex" and event in ("thinking", "step_end") and "id" in packet:
        identifiers.add("id")
    keys = identifiers | {"source", "event"}
    if source == "dsh":
        keys.add("seq")
        if type(packet.get("seq")) is not int or packet["seq"] < 0:
            return False
    return packet.keys() == keys and all(
        isinstance(packet[k], str) and 0 < len(packet[k]) <= 256 for k in identifiers
    )


@dataclass
class _Calls:
    active: dict[str, int] = field(default_factory=dict)
    ended: set[str] = field(default_factory=set)

    def update(self, event, key, seq):
        if key in self.ended:
            return False
        if event.endswith("_end"):
            # An end arriving first must also suppress the delayed start.
            self.ended.add(key)
            self.active.pop(key, None)
        elif key in self.active:
            return False
        else:
            self.active[key] = seq
        return True


def _remember(history, key, value):
    """Bound replay history for a long-running desktop process."""
    history.pop(key, None)
    history[key] = value
    if len(history) > 1024:
        del history[next(iter(history))]


@dataclass(frozen=True, slots=True)
class SessionRow:
    number: int
    label: str
    active: bool
    changed: float
    thread: str | None = field(repr=False)

    @property
    def can_open(self):
        return self.thread is not None


@dataclass(frozen=True, slots=True)
class View:
    state: str
    label: str
    serial: int
    connected: bool
    # Another Codex thread may still be working under a permission hint.
    activity: str | None = None
    rows: tuple[SessionRow, ...] = ()
    link: int | None = None
    # Local session number and turn serial, independent of the visible hint.
    worker: tuple[int, int] | None = None

    def thread_ids(self) -> dict[int, str]:
        return {row.number: row.thread for row in self.rows if row.thread}


class Tracker:
    """Feed and sample on one event loop, using the same monotonic clock."""

    def __init__(self, source: str = "standalone", *, closed=None):
        self._serial = 0
        self.bind(source)
        if closed is not None:
            self._closed = closed

    def bind(self, source: str):
        if source not in ("standalone", "codex", "dsh"):
            raise ValueError("unsupported source")
        self._source = source
        self._connected = False
        self._seq = {}
        self._closed = {}
        self._reset()
        self._result = "idle"
        self._until = 0.0

    def _reset(self):
        self._key = None
        self._seen = {}
        self._calls = {family: _Calls() for family in ("tool", "approval", "question")}
        self._hint_until = None
        self._pause = None
        self._attempt = None
        self._ended_attempts = {}

    def _finish(self, result, now):
        _remember(self._closed, self._key, True)
        self._reset()
        self._result = result
        self._until = now + _HOLD

    def _expire(self, now):
        if self._key and now >= self._last + _STALE:
            # Anchor expiry to the signal, even after a long GUI suspension.
            self._finish("idle" if self._pause else "unknown", self._last + _STALE)

    def feed(self, event: dict, now: float):
        if self._source == "standalone" or not _valid(event, self._source):
            return
        self._connected = True
        self._expire(now)
        session = event["session"]
        kind = event["event"]
        key = (session, event.get("turn"))
        calls = self._calls[_PAIRS[kind]] if kind in _PAIRS else None
        seq = event.get("seq", -1)
        if self._source == "dsh":
            latest = self._seq.get(session, -1)
            # Disposal isn't written to DSH's event log. Its synthetic
            # sequence may be reused by the next turn after a resume.
            if kind == "session_end" and "turn" not in event:
                if seq > latest and self._key and self._key[0] == session:
                    self._finish("unknown", now)
                return
            if seq <= latest:
                # Independent ends may cross in transit. Only fill a gap for
                # an already open call whose start predates that gap.
                if (
                    key != self._key
                    or calls is None
                    or not kind.endswith("_end")
                    or seq in self._seen
                    or latest - seq >= 1024
                    or calls.active.get(event["id"], seq) >= seq
                ):
                    return
            else:
                _remember(self._seq, session, seq)
            # Sequence numbers belong to the session, including packets
            # ignored below for referring to a different turn.
            if self._key and self._key[0] == session:
                _remember(self._seen, seq, True)

        if kind == "session_end" and "turn" not in event:
            if not self._key or self._key[0] != session:
                return
            key = self._key

        if key in self._closed:
            return
        if key != self._key:
            if kind in _TERMINAL:
                _remember(self._closed, key, True)
                return
            if kind not in ("start", "thinking"):
                return
            if self._key:
                # A fresh submission can replace a missing end in this session.
                can_yield = self._pause == "stopping" or (
                    self._pause == "request_failed" and now >= self._last + _HOLD
                )
                if not can_yield and (session != self._key[0] or kind != "start"):
                    return
                self._finish("idle", now)
            self._key = key
            self._serial += 1
        elif kind == "start":
            return

        if kind == "session_end" and self._pause == "stopping":
            # Disposal closes the turn without replacing or renewing the Stop hint.
            self._finish("stopping", self._last)
            return
        if kind in _TERMINAL:
            self._finish(_TERMINAL[kind], now)
            return
        if kind in ("step_end", "step_failed"):
            self._end_attempt(event, now)
            return
        if kind == "thinking" and "id" in event:
            if event["id"] in self._ended_attempts or event["id"] == self._attempt:
                return
            self._attempt = event["id"]
        if calls is not None:
            if not calls.update(kind, event["id"], seq):
                return
            if self._pause and kind == "tool_end":
                return
        if kind == "stopping":
            if self._pause == "stopping":
                return
            tools = self._calls["tool"]
            tools.ended.update(tools.active)
            tools.active.clear()
        self._pause = "stopping" if kind == "stopping" else None
        self._hint_until = now + _HINT if kind == "permission" else None
        self._last = now

    def _end_attempt(self, event, now):
        # Async post-hooks can arrive after a retry or Stop. An end cannot
        # resume a turn, extend a pause, or override an outstanding tool.
        if "id" in event:
            attempt = event["id"]
            if attempt in self._ended_attempts:
                return
            _remember(self._ended_attempts, attempt, True)
            if self._attempt is not None and self._attempt != attempt:
                return
        if self._pause:
            return
        self._last = now
        if event["event"] == "step_failed" and not self._calls["tool"].active:
            if self._hint_until is None or now >= self._hint_until:
                self._pause = "request_failed"

    def sample(self, now: float) -> tuple[View, float]:
        """Attribute clock-driven changes to their deadline, even after suspension."""
        changed = now
        if self._key and now >= self._last + _STALE:
            changed = self._last + _STALE
        elif self._hint_until is not None and now >= self._hint_until:
            changed = self._hint_until
        return self.view(now), changed

    def view(self, now: float) -> View:
        self._expire(now)
        if not self._key:
            state = self._result if now < self._until else "idle"
        elif self._pause:
            state = self._pause if now < self._last + _HOLD else "idle"
        elif self._calls["approval"].active:
            state = "waiting"
        elif self._calls["question"].active:
            return View("waiting", "等待回答", self._serial, self._connected)
        elif self._hint_until is not None and now < self._hint_until:
            state = "permission"
        elif self._calls["tool"].active:
            state = "working"
        else:
            state = "thinking"
        return View(state, _LABELS[state], self._serial, self._connected)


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
            self.last = _LABELS["unknown"]
            self.changed = now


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
        if not _valid(event, "codex"):
            return
        self._connected = True
        session = event["session"]
        slot = self._sessions.get(session)
        if slot is None:
            key = session, event.get("turn")
            if key in self._closed:
                return
            if event["event"] in _TERMINAL and "turn" in event:
                _remember(self._closed, key, True)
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
        lead = notice = stop = None
        activity = None
        worker = None
        active = 0
        for session, slot in self._sessions.items():
            slot.refresh(now)
            busy = slot.state in _PRIORITY
            row = SessionRow(slot.number, slot.last, busy, slot.changed, session if slot.uri else None)
            rows.append(row)
            if busy:
                active += 1
                if slot.state == "working" and worker is None:
                    worker = slot.number, slot.serial
                    activity = "working"
                elif slot.state == "thinking" and not activity:
                    activity = "thinking"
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
        label = _LABELS[chosen.state]
        if active > 1:
            label = f"{active} 个会话 · {label}"
        if stop:
            label = f"#{stop.number} 收尾 ↗"
            if lead:
                short = {"permission": "可能需确认", "working": "执行中", "thinking": "处理中"}
                label = f"{label} · {active}会话 · {short[lead.state]}"
        return View(chosen.state, label, chosen.serial, self._connected, activity,
                    rows=ordered, link=stop.number if stop else None, worker=worker)


def tracker_for(source: str) -> Tracker | CodexSessions:
    return CodexSessions() if source == "codex" else Tracker(source)
