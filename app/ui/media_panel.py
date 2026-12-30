from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem
from app.ai import catalog
from app.core import library
from app.ui.jobs import Job

SHOWN = {"Phòng bếp": "Phòng bếp ăn", "Phòng tắm": "Nhà vệ sinh"}
ORDER = ["Ngoại thất", "Phòng khách", "Phòng thờ", "Phòng bếp ăn", "Phòng ngủ", "Nhà vệ sinh", "Chưa rõ"]

def folder_name(scene: dict) -> str:
    name = scene["room"] or "Chưa rõ"
    return f"{SHOWN.get(name, name)} {scene['group']}" if scene.get("group") else SHOWN.get(name, name)

class MediaPanel(QTreeWidget):
    """Danh sách B-roll; sau khi phân tích thì gom theo phòng. Bấm đúp để chèn."""
    insert = Signal(str)

    def __init__(self):
        super().__init__()
        self.setHeaderLabel("B-roll (bấm đúp để chèn)")
        self.setIconSize(QSize(80, 45)); self.setIndentation(10); self.setFixedWidth(230)
        self.thumbs, self.job, self.paths = {}, None, []
        self.itemDoubleClicked.connect(self._pick)

    def _pick(self, item, _):
        if item.data(0, Qt.UserRole):
            self.insert.emit(item.data(0, Qt.UserRole))

    def _item(self, parent, path):
        item = QTreeWidgetItem(parent, [Path(path).name])
        item.setData(0, Qt.UserRole, path); item.setToolTip(0, path)
        if path in self.thumbs:
            item.setIcon(0, QIcon(self.thumbs[path]))

    def set_folders(self, folders, exclude=""):
        self.paths = catalog.files(folders, exclude)
        self.clear()
        for p in self.paths:
            self._item(self, p)
        self._load_thumbs()

    def set_rooms(self, found):
        """Mỗi file vào thư mục của phòng chiếm nhiều cảnh nhất trong file đó."""
        names = {}
        for s in found:
            names.setdefault(s["path"], []).append(folder_name(s))
        groups = {}
        for path, rooms in names.items():
            known = [r for r in rooms if r != "Chưa rõ"] or rooms
            groups.setdefault(max(known, key=known.count), []).append(path)
        self.clear()
        rank = lambda n: (next((i for i, o in enumerate(ORDER) if n.startswith(o)), 99), n)
        for name in sorted(groups, key=rank):
            parent = QTreeWidgetItem(self, [f"📁 {name} ({len(groups[name])})"])
            for p in groups[name]:
                self._item(parent, p)
            parent.setExpanded(True)
        self.paths = list(names)
        self._load_thumbs()

    def _load_thumbs(self):
        todo = [p for p in self.paths if p not in self.thumbs]
        if not todo or (self.job and self.job.isRunning()):
            return
        def work(report):
            for p in todo:
                report(p, library.video_thumbnail(p))
        self.job = Job(work)
        self.job.progress.connect(self._set_thumb)
        self.job.finished.connect(self._load_thumbs)
        self.job.start()

    def _set_thumb(self, path, image):
        self.thumbs[path] = image
        stack = [self.topLevelItem(i) for i in range(self.topLevelItemCount())]
        while stack:
            item = stack.pop()
            if item.data(0, Qt.UserRole) == path:
                item.setIcon(0, QIcon(image))
            stack += [item.child(i) for i in range(item.childCount())]
