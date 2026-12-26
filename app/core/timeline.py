"""Timeline tính bằng frame nguyên, fps là phân số. Không phụ thuộc Qt/FFmpeg."""
from dataclasses import dataclass, field, replace
from fractions import Fraction

SAMPLE_RATE = 48_000

@dataclass(frozen=True)
class Clip:
    path: str
    start: int      # vị trí trên timeline (frame)
    length: int
    source_in: int  # frame nguồn, đã quy về fps dự án
    original: str = ""  # file gốc, khi path là bản đã chống rung
    gamma: float = 1.0  # cân sáng: >1 sáng hơn, <1 tối hơn
    du: int = 0         # cân trắng: dịch kênh U (xanh dương)
    dv: int = 0         # cân trắng: dịch kênh V (đỏ)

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
    cuts: list = field(default_factory=list)   # [(frame nguồn A-roll, độ dài)]; rỗng = nguyên video

    @property
    def segments(self) -> list:
        return self.cuts or [(0, self.length)]

    def spans(self):
        """(vị trí trên timeline, frame nguồn, độ dài) của từng đoạn A-roll."""
        at = 0
        for source, n in self.segments:
            yield at, source, n
            at += n

    def source(self, frame: int) -> int:
        for at, source, n in self.spans():
            if at <= frame < at + n:
                return source + frame - at
        return frame

    def to_timeline(self, begin: float, end: float) -> list:
        """Đổi khoảng giây của A-roll gốc sang giây trên timeline (bỏ phần đã cắt)."""
        out = []
        for at, source, n in self.spans():
            a, b = max(begin * self.fps, source), min(end * self.fps, source + n)
            if b - a >= self.fps:
                out.append((float((at + a - source) / self.fps), float((at + b - source) / self.fps)))
        return out

    def split(self, frame: int) -> bool:
        for i, (at, source, n) in enumerate(list(self.spans())):
            if at < frame < at + n:
                self.cuts = list(self.segments)
                self.cuts[i:i+1] = [(source, frame - at), (source + frame - at, n - (frame - at))]
                return True
        return False

    def ripple_delete(self, index: int) -> None:
        """Xoá một đoạn A-roll, khít lại; B-roll dịch theo."""
        if len(self.segments) < 2:
            raise ValueError("Hãy cắt (C) trước, rồi chọn đoạn cần xoá")
        at, _, n = list(self.spans())[index]
        cuts = list(self.segments); del cuts[index]
        kept = []
        for c in self.broll:
            start = c.start if c.start < at else max(at, c.start - n)
            end = c.end if c.end <= at else max(at, c.end - n)
            skip = max(0, min(at + n, c.end) - c.start) if at <= c.start else 0
            if end > start:
                kept.append(replace(c, start=start, length=end - start, source_in=c.source_in + skip))
        self.cuts, self.broll, self.length = cuts, kept, self.length - n

    def move(self, index: int, start: int) -> None:
        """Di chuyển một shot B-roll, không đè lên shot bên cạnh."""
        c = self.broll[index]
        low = self.broll[index-1].end if index else 0
        high = self.broll[index+1].start if index + 1 < len(self.broll) else self.length
        start = max(low, min(start, high - c.length))
        self.broll = self.broll[:index] + [replace(c, start=start)] + self.broll[index+1:]

    def add(self, clip: Clip) -> None:
        if clip.length <= 0 or clip.start < 0 or clip.source_in < 0 or clip.end > self.length:
            raise ValueError("Clip nằm ngoài timeline")
        if any(clip.start < c.end and c.start < clip.end for c in self.broll):
            raise ValueError("Clip B-roll bị chồng nhau")
        self.broll.append(clip)
        self.broll.sort(key=lambda c: c.start)

    def clip_at(self, frame: int):
        return next((c for c in self.broll if c.start <= frame < c.end), None)

    def resolve(self, frame: int) -> tuple[str, int]:
        """(file, frame nguồn) hiển thị tại một frame timeline."""
        for c in self.broll:
            if c.start <= frame < c.end:
                return c.path, c.source_in + frame - c.start
        return self.a_roll, self.source(frame)

    def seconds(self, frame: int) -> Fraction:
        return Fraction(frame) / self.fps

    def samples(self, frame: int) -> int:
        return round(self.seconds(frame) * SAMPLE_RATE)
