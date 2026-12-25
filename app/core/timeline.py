"""Timeline tính bằng frame nguyên, fps là phân số. Không phụ thuộc Qt/FFmpeg."""
from dataclasses import dataclass, field
from fractions import Fraction

SAMPLE_RATE = 48_000

@dataclass(frozen=True)
class Clip:
    path: str
    start: int      # vị trí trên timeline (frame)
    length: int
    source_in: int  # frame nguồn, đã quy về fps dự án
    original: str = ""  # file gốc, khi path là bản đã chống rung

    @property
    def end(self) -> int:
        return self.start + self.length

@dataclass
class Timeline:
    a_roll: str
    fps: Fraction
    length: int
    width: int
    height: int
    broll: list[Clip] = field(default_factory=list)

    def add(self, clip: Clip) -> None:
        if clip.length <= 0 or clip.start < 0 or clip.source_in < 0 or clip.end > self.length:
            raise ValueError("Clip nằm ngoài timeline")
        if any(clip.start < c.end and c.start < clip.end for c in self.broll):
            raise ValueError("Clip B-roll bị chồng nhau")
        self.broll.append(clip)
        self.broll.sort(key=lambda c: c.start)

    def resolve(self, frame: int) -> tuple[str, int]:
        """(file, frame nguồn) hiển thị tại một frame timeline."""
        for c in self.broll:
            if c.start <= frame < c.end:
                return c.path, c.source_in + frame - c.start
        return self.a_roll, frame

    def seconds(self, frame: int) -> Fraction:
        return Fraction(frame) / self.fps

    def samples(self, frame: int) -> int:
        return round(self.seconds(frame) * SAMPLE_RATE)
