from pathlib import Path
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QImage, QPixmap, QIcon
from PySide6.QtWidgets import *
from app.ai import catalog, rooms

ROOMS = [r for r in rooms.ROOMS if r]
BEDS = [f"Phòng ngủ {n}" for n in (1, 2, 3)]
UNKNOWN = "Chưa rõ"

def review_rooms(parent, found, bad) -> None:
    """Hiện mọi cảnh B-roll, cho gán lại phòng rồi ghi nhớ."""
    d = QDialog(parent); d.setWindowTitle("Phân loại B-roll theo phòng"); d.resize(900, 620)
    view = QListWidget(); view.setViewMode(QListWidget.IconMode); view.setIconSize(QSize(192, 108))
    view.setResizeMode(QListWidget.Adjust); view.setSelectionMode(QAbstractItemView.ExtendedSelection)
    summary, show, pick = QLabel(), QComboBox(), QComboBox()
    show.addItems(["Tất cả", UNKNOWN, *ROOMS]); pick.addItems([*ROOMS, *BEDS, UNKNOWN])
    items = []
    def label(item, s):
        item.setText(f"{s['room'] or UNKNOWN} {s.get('group') or ''}\n{Path(s['path']).name} · {int(s['start'])}s")
    def refresh():
        names = [s["room"] or UNKNOWN for s in found]
        summary.setText(" · ".join(f"{r}: {names.count(r)}" for r in [UNKNOWN, *ROOMS])
                        + (f" · Không đọc được: {', '.join(Path(p).name for p in bad)}" if bad else ""))
        for item, s in zip(items, found):
            item.setHidden(show.currentIndex() > 0 and (s["room"] or UNKNOWN) != show.currentText())
    for s in sorted(found, key=lambda s: (s["room"] is not None, s["room"] or "")):
        a = s["image"]
        image = QImage(a.tobytes(), a.shape[1], a.shape[0], a.shape[1] * 3, QImage.Format_RGB888)
        item = QListWidgetItem(QIcon(QPixmap.fromImage(image.scaled(192, 108))), "", view)
        item.setData(Qt.UserRole, len(items)); items.append(item); label(item, s)
    found[:] = sorted(found, key=lambda s: (s["room"] is not None, s["room"] or ""))
    def assign():
        for item in view.selectedItems():
            s = found[item.data(Qt.UserRole)]
            text = pick.currentText()
            s["room"] = None if text == UNKNOWN else "Phòng ngủ" if text in BEDS else text
            s["group"] = int(text[-1]) if text in BEDS else None
            label(item, s)
        refresh()
    show.currentIndexChanged.connect(lambda _: refresh())
    apply = QPushButton("Gán cho cảnh đã chọn"); apply.clicked.connect(assign)
    buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject)
    top = QHBoxLayout()
    for w in (QLabel("Xem:"), show, QLabel("Chọn nhiều cảnh (Ctrl/Shift) rồi chuyển sang:"), pick, apply):
        top.addWidget(w)
    top.addStretch()
    layout = QVBoxLayout(d); summary.setWordWrap(True)
    for x in (summary, top, view, buttons):
        layout.addLayout(x) if isinstance(x, QLayout) else layout.addWidget(x)
    refresh()
    if d.exec():
        catalog.save({catalog.key(s): f"{s['room']} {s['group']}" if s.get("group") else s["room"] or "" for s in found})
