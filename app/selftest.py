"""Chạy trong CI: nạp và chạy thật model khớp hình bên trong bản đóng gói."""
import traceback
from pathlib import Path

def run() -> int:
    out = Path.home() / "BRollStudio" / "selftest.txt"
    out.parent.mkdir(exist_ok=True)
    try:
        import numpy as np, faster_whisper
        from app.ai.models import Embedder
        ai = Embedder()
        a = ai.images([np.zeros((384, 384, 3), np.uint8)])
        b = ai.texts(["a kitchen"])
        assert a.shape[1] == b.shape[1]
        out.write_text(f"OK {a.shape} {b.shape}", encoding="utf-8")
        return 0
    except Exception:
        out.write_text(traceback.format_exc(), encoding="utf-8")
        return 1
