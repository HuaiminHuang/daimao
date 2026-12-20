"""Choose complete poses at 30 fps. The label is always read directly from Tracker."""

from dataclasses import dataclass
from random import choice, uniform

from .idle_draw import IdleDraw
from .reactions import Reactions
from .state import View

FPS = 30
WORK_DELAY_MS = 180
WORK_CYCLE = ("Working", "Working", "Groove")
SHOWS = {
    "Pet": "摸摸头",
    "Caught": "偷看被发现",
    "Wave": "挥爪",
    "Look": "追空气",
    "Listen": "侧耳听",
    "CupEar": "合爪侧听",
    "Hesitate": "光点去哪了",
    "Hush": "掩嘴偷笑",
    "Rub": "揉眼睛",
    "Wash": "舔爪洗脸",
    "FoxtailIdle": "举起狗尾巴草",
    "Peekaboo": "躲猫猫",
    "Foxtail": "摇狗尾巴草",
    "Nibble": "咬狗尾巴草",
    "Flutter": "追蝴蝶",
    "Toss": "双爪抛绣球",
    "Fumble": "漏接 · 追弹球",
    "ReachHop": "跳起够一够",
    "Row": "荷叶舟划水",
    "Duckling": "摸摸小黄鸭",
    "Harvest": "拔胡萝卜",
    "Bloom": "浇水等花开",
    "Walk": "原地踏步",
    "Side": "小跑 · 回头偷看",
    "Trail": "出猎 · 回头等你",
    "Boxer": "左右直拳",
    "FanStrike": "梅花扇连击",
    "Parasol": "旋伞格挡",
    "Dizzy": "晕头转向",
    "Potion": "仰头喝药",
    "Dance": "摇摆舞",
    "Shuffle": "碎步小跳",
    "Encore": "加演 · 唱跳谢幕",
    "Horn": "吹号听回声",
    "Drum": "太鼓加油",
    "Gong": "敲锣吓一跳",
    "Shades": "推墨镜",
    "Ten": "给你十分",
    "Clear": "击掌结算",
    "Photo": "赶上合照",
    "Bow": "鞠个躬",
    "DozePeek": "趴着探头",
    "Sleep": "打个盹",
}
_ENTER = {
    "Thinking": "ThinkingIn",
    "Waiting": "WaitingIn",
    "Working": "WorkIn",
    "Drag": "DragIn",
    "Sleep": "SleepIn",
}
_LEAVE = {key: value[:-2] + "Out" for key, value in _ENTER.items()}
_LOOP = {clip: state for state, clip in _ENTER.items()}
_PROFILE = ("SideIn", "SideRun", "SideRun", "SideLook", "SideOut")
CLIPS = (
    set(SHOWS) - {"Side"}
    | set(_PROFILE)
    | set(_LOOP)
    | set(_ENTER)
    | set(_LEAVE.values())
    | {"Idle", "Done", "Error", "Groove", "WorkLand"}
)


def available_shows(lengths):
    """Finite durations in frames; Sleep holds until interrupted."""
    result = {}
    for name in SHOWS:
        parts = _PROFILE if name == "Side" else (name,)
        if name == "Sleep":
            parts = ("SleepIn", "Sleep", "SleepOut")
        if all(lengths.get(part, 0) > 0 for part in parts):
            result[name] = None if name == "Sleep" else sum(lengths[p] for p in parts)
    return result


def validate_routine(shows, mode, show, interval):
    if mode not in ("idle", "random", "loop", "interval"):
        raise ValueError("未知常驻模式")
    if show is not None and (not isinstance(show, str) or show not in shows):
        raise ValueError("动作不可用")
    if mode in ("loop", "interval") and (not show or mode == "interval" and show == "Sleep"):
        raise ValueError("请选择可用的常驻动作")
    if type(interval) is not int or not 5 <= interval <= 600:
        raise ValueError("间隔应为 5 到 600 秒")


@dataclass(frozen=True, slots=True)
class Frame:
    clip: str
    number: int


def entry(goal):
    return _ENTER.get(goal, goal)


def next_pose(clip, f, length, goal):
    """One 30 Hz step, zero-based. None means the next pose can start at Lean.

    The DSH installer also uses this to build a transition table. Never advance
    two frames through a landing, an entrance or an exit to catch up with text.
    """
    i = f + 1
    if clip == "Idle":
        if goal == clip:
            return clip, i % length
        # Settle the nearer breath; finish any blink already in progress.
        if 46 <= f < 54:
            return clip, i
        target = min((0, 71.25, length), key=lambda x: abs(x - f))
        if abs(target - f) <= 8:
            return None
        i = f + (4 if target > f else -4)
        return clip, 46 if f < 46 < i else i
    if clip in ("Working", "Groove"):
        if goal != "Working" and i in (16, length):
            return ("WorkLand" if clip == "Working" and i == 16 else "WorkOut"), 0
        return (clip, i) if i < length else ("Working", 0)
    if clip in _LEAVE:
        if goal == clip:
            return clip, i % length
        if clip == "Drag":
            # The pendulum crosses its rest pose twice.
            if i not in (length // 2, length):
                return clip, i
        elif min(f, length - f) > 5:
            # Shorten only the quiet part of the hold. Don't snap from a deep
            # head tilt or a full inhale straight to the first exit pose.
            return clip, f + (3 if f >= length // 2 else -3)
        return _LEAVE[clip], 0
    if i < length:
        return clip, i
    if clip in _LOOP:
        hold = _LOOP[clip]
        return (hold if goal == hold else _LEAVE[hold]), 0
    return None


class Director:
    def __init__(self, lengths: dict[str, int], now: float):
        self.lengths = lengths
        self.shows = available_shows(lengths)
        self._draw = IdleDraw(self.shows, lambda: uniform(22, 42))
        self.mode, self.show, self.interval = "random", None, 30
        self.dragging = False
        self.reset(now)

    def reset(self, now):
        self._clip = "Idle"
        self._index = 0
        self._clock = now
        self._fraction = 0.0
        self.rebind(now)

    def rebind(self, now):
        """Forget the previous assistant, preserving the pose already on screen."""
        self._reactions = Reactions()
        self.transition = None
        self._manual = None
        # Finish the current side shot, then take SideOut at its next splice.
        self._profile = len(_PROFILE) - 2 if self._clip in _PROFILE[:-1] else 0
        self._serial = None
        self._pending_result = None
        self._finished = None
        self._work_since = None
        self._worker = None
        self._laps = 0
        self._sleep = False
        self._next_idle = None
        self._draw.restart(now if self.mode == "random" and self._clip == "Idle" else None)

    def set_reactions(self, rules):
        self._reactions.configure(rules)

    def set_routine(self, mode, show=None, interval=30):
        validate_routine(self.shows, mode, show, interval)
        if mode != self.mode:
            self._draw.restart()
        playing = "Side" if self._clip in _PROFILE else self._clip
        if mode != "interval" or show == playing:
            # The current performance counts. Start the rest when it finishes.
            self._next_idle = None
        elif self.mode != "interval" or show != self.show:
            self._next_idle = self._clock
        elif self._next_idle is not None and self._next_idle > self._clock:
            # Editing the duration while resting preserves time already spent idle.
            self._next_idle += interval - self.interval
        self.mode, self.show, self.interval = mode, show, interval
        self._sleep = False

    def request(self, name):
        if name not in self.shows:
            raise ValueError(f"unknown performance: {name}")
        self._draw.restart()
        self._pending_result = None
        self._sleep = name == "Sleep"
        self._manual = None if self._sleep else name

    def drag(self, active):
        self.dragging = active
        if active:
            self._draw.restart()
            self._pending_result = None
            self._sleep = False
            self._manual = None

    def _goal(self, view, now):
        new_turn = self._serial != view.serial
        self._serial = view.serial
        activity = view.activity or view.state
        # A handoff between threads keeps the delay. A new turn in the same
        # thread starts over, even if another thread owns the visible hint.
        worker = view.worker or (0, view.serial)
        if activity != "working" or (self._worker and self._worker[0] == worker[0] and self._worker != worker):
            self._work_since = None
        self._worker = worker
        if new_turn or view.state != "idle":
            self._pending_result = None
        if view.state != "idle" or self.dragging:
            self._sleep = False
            self._manual = None
            self._next_idle = None
        if self.dragging:
            return "Drag"
        if activity == "working":
            if self._work_since is None:
                self._work_since = now
            # The status text already changed; spare a short command a wind-up.
            if now - self._work_since >= WORK_DELAY_MS / 1000 or self._clip in ("WorkIn", "Working", "Groove"):
                return "Working"
            return "Thinking" if self._clip in ("Thinking", "ThinkingIn") else "Idle"
        if activity == "thinking":
            return "Thinking"
        if view.state == "waiting":
            return "Waiting"
        if view.state in ("done", "error") and self._finished != view.serial:
            # The label may fade before a long shot or wake-up reaches Lean.
            self._pending_result = (
                "Error"
                if view.state == "error"
                else ("Done", "Clear", "Done", "Photo")[(view.serial - 1) % 4]
            )
        if self._pending_result:
            return self._pending_result
        if self._sleep:
            return "Sleep"
        if self._manual or view.state != "idle":
            return self._manual or "Idle"
        if self.mode == "loop":
            return self.show
        if self.mode == "interval":
            if self._next_idle is None:
                if self._clip == "Idle":
                    self._next_idle = now + self.interval
            elif now >= self._next_idle:
                return self.show
        return "Idle"

    def _start(self, clip):
        self._clip = clip
        self._index = 0

    def _neutral(self, goal, view):
        goal = self._reactions.start(goal)
        self._next_idle = None
        if goal == self._manual:
            self._manual = None
        if goal == "Side":
            self._profile = 0
            self._start(_PROFILE[0])
        else:
            if goal == self._pending_result:
                self._finished = view.serial
                self._pending_result = None
            self._start(entry(goal))

    def _step(self, goal, view):
        clip = self._clip
        pose = next_pose(clip, self._index, self.lengths[clip], goal)
        if pose is not None:
            if pose == ("Working", 0):
                self._laps = 0 if clip == "WorkIn" else (self._laps + 1) % len(WORK_CYCLE)
                pose = (WORK_CYCLE[self._laps], 0)
            self._clip, self._index = pose
        elif clip in _PROFILE[:-1]:
            urgent = self.dragging or view.state != "idle" or self._pending_result is not None
            self._side_complete = clip == "SideLook"
            self._profile = len(_PROFILE) - 1 if urgent else self._profile + 1
            self._start(_PROFILE[self._profile])
        else:
            if clip == "SideOut" and self._side_complete:
                clip = "Side"
            self._draw.complete(clip)
            self._neutral(goal, view)

    def observe_paused(self, view: View, now: float):
        """A whole task may pass between two paints of the same idle pose."""
        if view.state != "idle":
            self._draw.update(now, False)

    def advance(self, view: View, now: float) -> Frame:
        elapsed = max(0.0, now - self._clock)
        self._clock = now
        # A whole idle cycle without a refresh breaks continuity with the cue.
        if elapsed * FPS >= self.lengths["Idle"]:
            self._pending_result = None
        # Preserve normal clock jitter. After a stall resume from the visible
        # pose instead of skipping the intermediate frames in a single paint.
        self._fraction += elapsed * FPS
        default = self._goal(view, now)
        goal = self._reactions.goal(view, default, self.dragging)
        free = self.mode == "random" and view.state == "idle" and goal == "Idle"
        if self._fraction >= 1 - 1e-7:
            self._fraction = self._fraction - 1 if self._fraction < 2 else 0.0
            if free and self._clip == "Idle" and self._index in (70, 149):
                goal = self._draw.pick(now, choice) or goal
            self._step(goal, view)
        elif self._clip == "Idle" and goal != "Idle" and self._index == 0:
            self._neutral(goal, view)
        self._draw.update(now, free and self._clip == "Idle")
        self.transition = None
        activity = view.activity or view.state
        if not self.dragging and activity in ("working", "thinking"):
            if activity == "working" and default != "Working":
                self.transition = "delay"
            elif not self._reactions.matches(activity, goal, self._clip, entry(goal)):
                self.transition = "cut"
        elif self._reactions.awaiting_hint:
            self.transition = "cut"
        return Frame(self._clip, self._index + 1)
