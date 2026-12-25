"""Chạy trong CI: nạp và chạy thật model khớp hình bên trong bản đóng gói."""
import traceback
from pathlib import Path

def run() -> int:
    out = Path.home() / "BRollStudio" / "selftest.txt"
    out.parent.mkdir(exist_ok=True)
    try:
        import numpy as np, faster_whisper, shutil, sys
        from app.media import stabilize
        assert stabilize.available(), "FFmpeg đi kèm thiếu vid.stab"
        if getattr(sys, "frozen", False):
            found = shutil.which("ffmpeg")
            assert "ffmpeg" in Path(found).parent.name, "Không dùng FFmpeg đi kèm: " + found
        import subprocess, tempfile
        from app.ai.models import Embedder, transcribe
        with tempfile.TemporaryDirectory() as tmp:      # chạy thử cả chép lời
            wav = str(Path(tmp) / "a.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=3", wav], check=True)
            transcribe(wav)
        ai = Embedder()
        a = ai.images([np.zeros((384, 384, 3), np.uint8)])
        b = ai.texts(["a kitchen"])
        assert a.shape[1] == b.shape[1]
        out.write_text(f"OK {a.shape} {b.shape}", encoding="utf-8")
        return 0
    except Exception:
        out.write_text(traceback.format_exc(), encoding="utf-8")
        return 1
