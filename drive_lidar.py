"""Short transport buffer. Only the browser maintains the display history."""
from collections import deque
from math import isfinite
from threading import Lock


class ScanBuffer:
    def __init__(self):
        self.lock = Lock()
        self.frames = deque(maxlen=16)
        self.last = None
        self.stamp = float('-inf')
        self.epoch = 0

    def pose(self, x, y, yaw, now):
        if not all(map(isfinite, (x, y, yaw))):
            return
        with self.lock:
            if now - self.stamp > .35:
                self.frames.clear()
                self.epoch += 1
            self.last = (x, y, yaw)
            self.stamp = now

    def scan(self, msg, now):
        if not all(map(isfinite, (msg.angle_min, msg.angle_increment))):
            return
        ranges = [round(r*1000) if 0 < r <= 12 and msg.range_min <= r <= msg.range_max else 0
                  for r in msg.ranges]
        with self.lock:
            pose = self.last if now - self.stamp <= .35 else None
            if not pose or (self.frames and now - self.frames[-1][0] > .65):
                self.frames.clear()
                self.epoch += 1
            self.frames.append((now, pose, msg.angle_min, msg.angle_increment, ranges))

    def snapshot(self, now):
        with self.lock:
            if not self.frames or now - self.frames[-1][0] > .65:
                return None
            pose = self.last if now - self.stamp <= .35 else None
            frames = [f for f in self.frames if now - f[0] <= .65] if pose else [self.frames[-1]]
            return dict(now=now, pose=pose, epoch=self.epoch, frames=frames)
