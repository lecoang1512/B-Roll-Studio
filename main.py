import shutil, subprocess, sys
from pathlib import Path

if sys.stderr is None:      # mở không có cửa sổ đen (pythonw): ghi lỗi vào file
    folder = Path.home() / "BRollStudio"; folder.mkdir(exist_ok=True)
    sys.stdout = sys.stderr = open(folder / "log.txt", "a", encoding="utf-8", buffering=1)
if sys.platform == "win32":  # không cho ffmpeg nháy cửa sổ đen
    class _Quiet(subprocess.Popen):
        def __init__(self, *args, **kw):
            kw.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
            super().__init__(*args, **kw)
    subprocess.Popen = _Quiet

from PySide6.QtWidgets import QApplication, QMessageBox
from app.ui.window import Window

app = QApplication(sys.argv)
if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
    QMessageBox.critical(None, "Thiếu FFmpeg", "Cài FFmpeg rồi mở lại (xem README).")
    sys.exit(1)
window = Window(); window.show()
sys.exit(app.exec())
