"""Giải mã preview ở luồng nền, luôn chỉ xử lý yêu cầu mới nhất để kéo không giật."""
import threading
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QImage, QTransform
from app.preview.reader import FrameReader
from app.media import exposure

class Preview(QThread):
    ready = Signal(QImage)

    def __init__(self):
        super().__init__()
        self.cond, self.job, self.quit_flag, self.readers = threading.Condition(), None, False, {}

    def request(self, timeline, index: int, fast: bool):
        with self.cond:
            self.job = (timeline, index, fast); self.cond.notify()

    def close(self):
        with self.cond:
            self.quit_flag = True; self.cond.notify()
        self.wait()

    def run(self):
        while True:
            with self.cond:
                while not self.job and not self.quit_flag:
                    self.cond.wait()
                if self.quit_flag:
                    return
                (t, index, fast), self.job = self.job, None
            try:
                self.ready.emit(self.image(t, index, fast))
            except Exception:
                pass      # file lỗi: giữ khung cũ

    def image(self, t, index, fast):
        path, src = t.resolve(index)
        key = (path, t.fps)
        if key not in self.readers:
            self.readers[key] = FrameReader(path, t.fps)
        r = self.readers[key]
        f = r.keyframe(src) if fast else r.get(src)
        rot = getattr(f, "rotation", 0)
        c = t.clip_at(index)
        if c and exposure.changed(c):
            f = exposure.apply(f, c.gamma, c.du, c.dv)
        k = min(1.0, 960 / max(f.width, f.height))
        a = f.reformat(int(f.width * k) // 2 * 2, int(f.height * k) // 2 * 2, "rgb24").to_ndarray()
        img = QImage(a.data, a.shape[1], a.shape[0], a.strides[0], QImage.Format_RGB888).copy()
        if rot:
            img = img.transformed(QTransform().rotate(-rot))
        k = min(1.0, 960 / max(t.width, t.height))
        w, h = int(t.width * k), int(t.height * k)
        if path == t.a_roll:
            return img.scaled(w, h)
        img = img.scaled(w, h, Qt.KeepAspectRatioByExpanding)
        return img.copy((img.width() - w) // 2, (img.height() - h) // 2, w, h)
