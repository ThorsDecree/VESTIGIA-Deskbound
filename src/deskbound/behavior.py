"""Small deterministic state resolver; no desktop or Qt dependencies."""
from dataclasses import dataclass, field
import random
import time


@dataclass(frozen=True)
class ActivitySpec:
    label: str
    sprite: str
    duration: float


@dataclass(frozen=True)
class BehaviorSpec:
    default: str
    click: tuple[str, ...]
    drag: str
    drop: str
    hover: str | None = None
    idle: tuple[tuple[str, float, float], ...] = ()
    idle_after: float = 30.0
    reaction_seconds: float = 1.2
    activities: dict[str, ActivitySpec] = field(default_factory=dict)


class BehaviorEngine:
    """An interaction interrupts an activity, preserving its remaining time."""

    def __init__(self, spec, *, clock=time.monotonic, rng=None, frequency=1.0):
        self.spec = spec
        self.clock = clock
        self.rng = rng if rng is not None else random.Random()
        self.frequency = max(0.0, float(frequency))
        self.activity = None
        self.activity_until = None
        self.paused_remaining = None
        self.override = None
        self.override_until = None
        self.click_times = []
        self.last_hover = float("-inf")
        self._schedule_idle(self.clock())

    @property
    def pose(self):
        return self.override or self.activity or self.spec.default

    def _schedule_idle(self, now):
        self.next_idle = now + self.spec.idle_after / self.frequency if self.frequency else float("inf")

    def set_frequency(self, frequency):
        self.frequency = max(0.0, float(frequency))
        self._schedule_idle(self.clock())

    def start_activity(self, activity_id):
        """Start or queue a declared activity without interrupting a reaction."""
        choice = self.spec.activities[activity_id]
        self.update()
        now = self.clock()
        self.activity = choice.sprite
        if self.override is not None:
            self.activity_until = None
            self.paused_remaining = choice.duration
        else:
            self.activity_until = now + choice.duration
            self.paused_remaining = None

    def stop_activity(self):
        """Stop the activity while leaving a current interaction intact."""
        self.activity = self.activity_until = self.paused_remaining = None
        self._schedule_idle(self.clock())

    def _interrupt(self, pose, until, now):
        if self.activity is None:
            self._schedule_idle(now)
        if self.activity is not None and self.paused_remaining is None:
            self.paused_remaining = max(0.0, self.activity_until - now)
            self.activity_until = None
        self.override = pose
        self.override_until = until

    def handle(self, event):
        now = self.clock()
        self.update()
        if event == "click":
            self.click_times = [t for t in self.click_times if now - t <= 3.0]
            self.click_times.append(now)
            pose = self.spec.click[min(len(self.click_times) - 1, len(self.spec.click) - 1)]
            self._interrupt(pose, now + self.spec.reaction_seconds, now)
        elif event == "drag_start":
            self._interrupt(self.spec.drag, None, now)
        elif event == "drag_end":
            self._interrupt(self.spec.drop, now + self.spec.reaction_seconds, now)
        elif event == "hover" and self.spec.hover and self.override is None and now - self.last_hover >= 10:
            self.last_hover = now
            self._interrupt(self.spec.hover, now + self.spec.reaction_seconds, now)

    def update(self):
        now = self.clock()
        if self.override is not None:
            if self.override_until is None or now < self.override_until:
                return self.pose
            ended_at = self.override_until
            self.override = self.override_until = None
            if self.activity is not None:
                self.activity_until = ended_at + self.paused_remaining
                self.paused_remaining = None
        if self.activity is not None:
            if now < self.activity_until:
                return self.pose
            self.activity = self.activity_until = None
            self._schedule_idle(now)
        if self.frequency and self.spec.idle and now >= self.next_idle:
            choice = self.rng.choices(self.spec.idle, weights=[x[1] for x in self.spec.idle], k=1)[0]
            self.activity, _, duration = choice
            self.activity_until = now + duration
        return self.pose
