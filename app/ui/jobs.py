import time
from PySide6.QtCore import QThread, Signal

class Job(QThread):
    """Chạy fn(report) ở luồng nền; report(nội dung, tỉ lệ 0..1 hoặc None)."""
    progress = Signal(str, object)
    done = Signal(object, str)

    def __init__(self, fn):
        super().__init__(); self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(self.progress.emit), "")
        except Exception as e:
            self.done.emit(None, f"{type(e).__name__}: {e}")

def eta(started: float, fraction) -> str:
    if not fraction or fraction < 0.03 or time.monotonic() - started < 1:
        return "đang ước tính thời gian..."
    left = int((time.monotonic() - started) * (1 - fraction) / fraction) + 1
    return f"còn khoảng {left // 60} phút {left % 60:02d} giây" if left >= 60 else f"còn khoảng {left} giây"
