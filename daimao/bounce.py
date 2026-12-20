"""Desktop throws, in logical pixels. Screen Y increases downwards; Z points up."""

from collections import deque
from math import exp, hypot, pi, sin


class Flick:
    """Measure the last stretch of pointer motion using X11 event milliseconds."""

    def __init__(self, x, y, time):
        self.points = deque([(x, y, time)])

    def sample(self, x, y, time):
        while self.points and (time - self.points[0][2]) % 2**32 > 90:
            self.points.popleft()
        self.points.append((x, y, time))

    def release(self, x, y, time):
        if (time - self.points[-1][2]) % 2**32 >= 60:
            return None
        self.sample(x, y, time)
        sx, sy, start = self.points[0]
        elapsed = (time - start) % 2**32 / 1000
        distance = hypot(x - sx, y - sy)
        if not elapsed or distance < 16 or distance / elapsed < 600:
            return None
        return (x - sx) / elapsed, (y - sy) / elapsed


def _travel(position, speed, dt, low, high):
    position += speed * dt
    if position < low or position > high:
        return min(high, max(low, position)), -speed * 0.55
    return position, speed


class Flight:
    """Planar momentum, independent free fall and a short contact at each landing."""

    def __init__(self, x, y, velocity, size, bounds, now):
        self.x, self.y, self.bounds = x, y, bounds
        speed = hypot(*velocity)
        gain = 0.6 * min(1, 2000 / speed)
        self.vx, self.vy = (v * gain for v in velocity)
        self.gravity = 11 * size
        self.vz = size * (1.55 + min(1, speed / 2000))
        self.z = self.compression = self._contact = 0.0
        self._impact = 0.0
        self._last = now
        self._settling = False

    def settle(self):
        self._settling = True
        self.vx = self.vy = 0
        self.vz = min(0, self.vz)

    def advance(self, now, paused=False):
        # A hidden window can lose its frame clock for minutes.
        elapsed = min(0.05, max(0, now - self._last))
        self._last = now
        if paused and not self._settling:
            return True
        left, top, right, bottom = self.bounds
        while elapsed > 0:
            dt = min(elapsed, 1 / 120)
            elapsed -= dt
            self.x, self.vx = _travel(self.x, self.vx, dt, left, right)
            self.y, self.vy = _travel(self.y, self.vy, dt, top, bottom)
            drag = exp(-1.15 * dt)
            self.vx *= drag
            self.vy *= drag
            if self._contact:
                self._contact = max(0, self._contact - dt)
                self.compression = self._impact * sin(pi * self._contact / 0.075)
                if not self._contact and not self.vz:
                    return False
                continue
            self.z += (self.vz - 0.5 * self.gravity * dt) * dt
            self.vz -= self.gravity * dt
            if self.z <= 0:
                self.z = 0
                self._contact = 0.075
                self._impact = min(0.075, -self.vz / self.gravity * 0.32)
                self.vz = -self.vz * 0.43 if self._impact > 0.016 and not self._settling else 0
                self.vx *= 0.4
                self.vy *= 0.4
        return True
