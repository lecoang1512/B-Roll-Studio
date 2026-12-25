"""Lấy frame theo đúng quy tắc của bộ lọc fps trong FFmpeg (làm tròn gần nhất)."""
import math
from fractions import Fraction
import av

class FrameReader:
    def __init__(self, path: str, fps: Fraction):
        self.box = av.open(path)
        self.stream = self.box.streams.video[0]
        self.stream.thread_type = "AUTO"
        self.fps = fps
        self.origin = Fraction(self.box.start_time or 0, av.time_base)
        self._restart(0)

    def _slot(self, f) -> int:
        return math.floor((f.pts * f.time_base - self.origin) * self.fps + Fraction(1, 2))

    def _restart(self, index: int):
        t = max(Fraction(index) / self.fps - 1, 0) + self.origin
        self.box.seek(int(t / self.stream.time_base), stream=self.stream)
        self.frames = self.box.decode(self.stream)
        self.current = None
        self.pending = next(self.frames, None)

    def keyframe(self, index: int):
        """Khung khoá gần nhất: rất nhanh, dùng khi đang kéo."""
        self._restart(index)
        frame, self.current = self.pending, None
        self.dirty = True
        return frame

    def get(self, index: int):
        if getattr(self, "dirty", False):
            self.dirty = False
            self._restart(index)
        cur = self.current
        if cur is not None and (index < self._slot(cur) or index - self._slot(cur) > 3 * self.fps):
            self._restart(index)
        while self.pending is not None and (self.current is None or self._slot(self.pending) <= index):
            self.current, self.pending = self.pending, next(self.frames, None)
        return self.current
