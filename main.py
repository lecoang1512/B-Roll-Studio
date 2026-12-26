import multiprocessing, os, shutil, subprocess, sys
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

multiprocessing.freeze_support()
if getattr(sys, "frozen", False):     # bản .exe dùng FFmpeg đi kèm
    base = Path(sys.executable).parent
    bundled = base.parent / "Resources" / "ffmpeg" if sys.platform == "darwin" else base / "ffmpeg"
    os.environ["PATH"] = str(bundled) + os.pathsep + os.environ["PATH"]
if "--selftest" in sys.argv:
    from app.selftest import run
    sys.exit(run())

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox
from app.ui.window import Window

if sys.platform == "win32":           # để thanh tác vụ hiện đúng icon
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("lecoang.BRollStudio")
app = QApplication(sys.argv)
app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "icon.ico")))
if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
    QMessageBox.critical(None, "Thiếu FFmpeg", "Cài FFmpeg rồi mở lại (xem README).")
    sys.exit(1)
window = Window(); window.show()
sys.exit(app.exec())
