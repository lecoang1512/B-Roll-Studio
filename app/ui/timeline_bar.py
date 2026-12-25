from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QPainter, QColor, QPixmap
from PySide6.QtWidgets import QWidget

class TimelineBar(QWidget):
    """Hàng trên: B-roll. Hàng dưới: sóng A-roll. Ctrl+lăn: thu phóng, lăn: cuộn."""
    seek = Signal(int)
    moved = Signal(int, int)
    released = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedHeight(120)
        self.set(None, None)
        self.pos = 0

    def set(self, t, peaks):
        self.t, self.peaks, self.cache = t, peaks, {}
        self.selected = self.drag = None
        self.scrub = False
        self.offset, self.span = 0.0, float(t.length if t else 1)
        self.top = max(float(peaks.max()), 0.01) if peaks is not None else 1
        self.update()

    def frame_at(self, x: float) -> float:
        return self.offset + x / max(self.width(), 1) * self.span

    def x_of(self, frame: float) -> float:
        return (frame - self.offset) / self.span * self.width()

    def scroll(self, offset: float):
        if self.t:
            self.offset = max(0.0, min(offset, self.t.length - self.span))
            self.update()

    def zoom(self, factor: float, x: float | None = None):
        """factor > 1 là phóng to; giữ nguyên điểm dưới con trỏ (hoặc vạch phát)."""
        if not self.t:
            return
        if x is None:
            x = self.x_of(self.pos) if 0 <= self.x_of(self.pos) <= self.width() else self.width() / 2
        anchor = self.frame_at(x)
        shortest = min(float(self.t.fps) * 2, self.t.length)
        self.span = max(shortest, min(self.span / factor, self.t.length))
        self.scroll(anchor - x / max(self.width(), 1) * self.span)

    def follow(self, pos: int):
        self.pos = pos
        if self.t and not self.offset <= pos < self.offset + self.span:
            self.scroll(pos - self.span * 0.1)
        self.update()

    def wave(self, color):
        """Chỉ vẽ phần đang nhìn thấy, lưu lại để kéo không giật."""
        key = (self.width(), self.offset, self.span, color)
        if key not in self.cache:
            if len(self.cache) > 4:
                self.cache.clear()
            pm = QPixmap(self.width(), 82); pm.fill(Qt.transparent)
            q = QPainter(pm); n = len(self.peaks)
            for x in range(self.width()):
                i = min(int(self.frame_at(x) / self.t.length * n), n - 1)
                j = max(int(self.frame_at(x + 1) / self.t.length * n), i + 1)
                h = max(float(self.peaks[i:j].max()) / self.top * 38, 0.5)
                q.fillRect(QRectF(x, 41 - h, 1, 2 * h), QColor(color))
            q.end(); self.cache[key] = pm
        return self.cache[key]

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1e1f22"))
        if not self.t:
            return
        k = self.width() / self.span
        x = max(0, min(int(self.x_of(self.pos)), self.width()))
        if self.peaks is not None:
            p.drawPixmap(0, 34, self.wave("#596066"))
            p.drawPixmap(0, 34, self.wave("#43e08b"), 0, 0, x, 82)
        for i, (at, _, n) in enumerate(self.t.spans()):
            if self.selected == ("a", i):
                p.fillRect(QRectF(self.x_of(at), 34, n * k, 82), QColor(255, 255, 255, 50))
            if at:
                p.fillRect(QRectF(self.x_of(at) - 1, 34, 3, 82), QColor("#ff5d5d"))
        for i, c in enumerate(self.t.broll):
            start = self.drag[2] if self.drag and self.drag[0] == i else c.start
            r = QRectF(self.x_of(start), 4, max(c.length * k, 2), 26)
            p.fillRect(r, QColor("#c4adff" if self.selected == ("b", i) else "#9b7bff"))
            p.setPen(QColor("#141516")); p.drawRect(r)
        p.fillRect(QRectF(self.x_of(self.pos), 0, 2, 120), Qt.white)

    def wheelEvent(self, e):
        steps = (e.angleDelta().y() or e.angleDelta().x()) / 120
        if e.modifiers() & Qt.ControlModifier:    # trên Mac là phím Cmd
            self.zoom(1.25 ** steps, e.position().x())
        else:
            self.scroll(self.offset - steps * self.span * 0.1)
        e.accept()

    def mousePressEvent(self, e):
        if not self.t:
            return
        frame = max(0, min(int(self.frame_at(e.position().x())), self.t.length - 1))
        self.selected, self.drag = None, None
        if e.position().y() < 34:
            for i, c in enumerate(self.t.broll):
                if c.start <= frame < c.end:
                    self.selected, self.drag = ("b", i), [i, frame - c.start, c.start]
        else:
            for i, (at, _, n) in enumerate(self.t.spans()):
                if at <= frame < at + n:
                    self.selected = ("a", i)
        self.scrub = self.drag is None
        self.seek.emit(frame); self.update()

    def mouseMoveEvent(self, e):
        if self.scrub and self.t:
            self.seek.emit(max(0, min(int(self.frame_at(e.position().x())), self.t.length - 1)))
        elif self.drag:
            c = self.t.broll[self.drag[0]]
            self.drag[2] = max(0, min(int(self.frame_at(e.position().x())) - self.drag[1], self.t.length - c.length))
            self.update()

    def mouseReleaseEvent(self, e):
        if self.scrub:
            self.scrub = False
            self.released.emit()
        if self.drag:
            index, _, start = self.drag
            self.drag = None
            if start != self.t.broll[index].start:
                self.moved.emit(index, start)
