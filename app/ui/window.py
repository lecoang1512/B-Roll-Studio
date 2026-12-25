import sys
import time
from PySide6.QtCore import Qt, QTimer, QBuffer, QByteArray
from PySide6.QtGui import QImage, QPixmap, QKeySequence, QShortcut
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
from PySide6.QtWidgets import *
from dataclasses import replace
from app.ai import planner
from app.ai.worker import auto_broll
from app.ui.jobs import Job, eta
from app.preview.worker import Preview
from app import update
from app.version import VERSION, REPO
from app.ui.theme import QSS
from app.core import project, library
from app.core.timeline import Clip, SAMPLE_RATE
from app.ui.timeline_bar import TimelineBar
from app.media.probe import probe, new_timeline
from app.preview.audio import load_pcm, peaks, playback_chunk
from app.render.ffmpeg import render, ASPECTS, HEIGHTS
from app.preview.audio import edit_pcm
from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from app.ai.scenes import detect, smoothest
from app.media import stabilize, exposure
import numpy as np
from app.ai import catalog
from app.ui.rooms_dialog import review_rooms, ROOMS
from app.media.join import join
from app.render.xmeml import export_xml

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("B-Roll Studio"); self.setStyleSheet(QSS); self.resize(1100, 800)
        self.t = self.sink = self.buffer = self.ai = None
        self.readers, self.pcm, self.base, self.folder = {}, b"", 0, ""
        self.folders = []
        self.history, self.future = [], []
        self.rate = 1

        def button(text, fn, name=""):
            b = QPushButton(text); b.setObjectName(name); b.clicked.connect(lambda _=False: fn()); return b
        def label(text, name=""):
            w = QLabel(text); w.setObjectName(name); w.setWordWrap(True); return w
        def row(*items):
            h = QHBoxLayout()
            for w in items:
                h.addStretch() if w is None else h.addWidget(w)
            return h
        def card(*items):
            f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(20, 20, 20, 20)
            for w in items:
                v.addLayout(w) if isinstance(w, QLayout) else v.addWidget(w)
            return f
        def page(*items):
            w = QWidget(); v = QVBoxLayout(w)
            for x in items:
                v.addLayout(x) if isinstance(x, QLayout) else v.addWidget(x)
            self.pages.addWidget(w)

        def panel(title, *items):
            return card(label(title, "head"), *items)

        root = QWidget(); main = QVBoxLayout(root); main.setContentsMargins(18, 14, 18, 14)
        logo = QVBoxLayout(); logo.addWidget(label("✂  B-Roll Studio", "title"))
        slogan = label("Tinh chỉnh & edit Broll tự động bằng AI", "muted"); slogan.setWordWrap(False)
        logo.addWidget(slogan)
        self.steps = [button(x, lambda n=n: self.go(n), "step")
                      for n, x in enumerate(["1  Chọn video", "2  Dựng", "3  Xuất"])]
        for b in self.steps:
            b.setCheckable(True)
        head = QHBoxLayout(); head.addLayout(logo); head.addStretch()
        for w in [*self.steps, None, button("Kiểm tra cập nhật", self.check_update), label("v" + VERSION, "muted")]:
            head.addStretch() if w is None else head.addWidget(w)
        main.addLayout(head)
        self.pages = QStackedWidget(); main.addWidget(self.pages, 1)

        self.a_label = label("Chưa chọn", "muted"); self.b_label = label("Chưa chọn", "muted")
        self.thumbs = QCheckBox("Hiện thumbnail"); self.thumbs.setChecked(True)
        self.thumbs.toggled.connect(lambda _: self.refresh_projects())
        self.projects = QListWidget(); self.projects.setIconSize(QSize(96, 54)); self.projects.setMinimumHeight(220)
        self.projects.itemDoubleClicked.connect(lambda _: self.open_selected())
        page(panel("DỰ ÁN CỦA ANH (TỰ LƯU)", self.projects,
                   row(button("Mở dự án đã chọn", self.open_selected), button("Đổi tên", self.rename_project), button("Xoá dự án", self.delete_project), None, self.thumbs)),
             panel("VIDEO NGƯỜI NÓI (A-ROLL)", self.a_label,
                   row(button("Chọn A-roll (được nhiều file)", self.open_a), button("Mở dự án", self.open_project), None)),
             panel("THƯ MỤC B-ROLL", self.b_label, row(button("+ Thêm thư mục", self.choose_folder), button("Bỏ hết", self.clear_folders), None)),
             row(None, button("Sang bước dựng  →", lambda: self.go(1), "primary")))
        self.pages.widget(0).layout().addStretch()

        self.view = QLabel(alignment=Qt.AlignCenter); self.view.setMinimumSize(480, 270)
        self.view.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self.show_frame)
        self.slider.sliderPressed.connect(self.stop)
        self.slider.sliderReleased.connect(lambda: self.show_frame(self.slider.value()))
        self.bar = TimelineBar(); self.bar.seek.connect(self.jump); self.bar.moved.connect(self.move_clip)
        self.bar.released.connect(lambda: self.show_frame(self.slider.value()))
        self.time = label("00:00 / 00:00", "muted")
        self.density = QComboBox(); self.density.addItems(planner.DENSITY); self.density.setCurrentText("Vừa")
        self.match = QComboBox(); self.match.addItems(["Cảnh đang đứng", "Lời nói"])

        left = QVBoxLayout(); left.addWidget(self.view, 1); left.addWidget(self.slider); left.addWidget(self.bar)
        left.addWidget(panel("PHÁT LẠI", row(
            button("▶  Phát / Dừng", self.toggle), button("‹ Khung", lambda: self.frame_step(-1)),
            button("Khung ›", lambda: self.frame_step(1)), self.time, None,
            button("✂ Cắt (C)", self.cut), button("↶ Hoàn tác", self.undo), button("↷ Làm lại", self.redo),
            label("✓ Tự lưu", "muted")),
            row(label("J: phát ngược · K: dừng · L: tua x2 · Space: phát/dừng", "muted"), None,
                button("−", lambda: self.bar.zoom(1 / 1.5)), button("+", lambda: self.bar.zoom(1.5)),
                button("Vừa khung", lambda: self.bar.zoom(1e-9)))))

        auto = panel("✦  AUTO B-ROLL", label("Khớp theo", "muted"), self.match,
                     label("Mật độ", "muted"), self.density,
                     button("Phân loại B-roll theo phòng", self.sort_rooms),
                     button("TẠO B-ROLL TỰ ĐỘNG", self.auto_broll, "primary"))
        manual = panel("✂  B-ROLL THỦ CÔNG",
            button("Trám phòng cho đoạn A-roll đã chọn", self.fill_room),
            row(button("+ Chèn", self.add_b), button("Xoá", self.delete_b)),
            label("Đoạn nguồn", "muted"),
            row(button("−1 giây", lambda: self.nudge_safe(-1, 0)), button("+1 giây", lambda: self.nudge_safe(1, 0))),
            label("Độ dài", "muted"),
            row(button("Ngắn hơn", lambda: self.nudge_safe(0, -0.5)), button("Dài hơn", lambda: self.nudge_safe(0, 0.5))))
        self.level = QComboBox(); self.level.addItems(stabilize.LEVELS); self.level.setCurrentText("Vừa")
        stab = panel("◎  CHỐNG RUNG", self.level, button("Bật/tắt cho clip đang chọn", self.toggle_stab),
                     button("Chống rung tất cả", self.stab_all))
        self.side = QWidget(); self.side.setFixedWidth(290); col = QVBoxLayout(self.side); col.setContentsMargins(0, 0, 0, 0)
        light = panel("☀  CÂN SÁNG B-ROLL",
            button("Tự cân theo A-roll (clip này)", lambda: self.auto_light(False)),
            button("Tự cân tất cả", lambda: self.auto_light(True)),
            row(button("Tối hơn", lambda: self.light(-0.1)), button("Sáng hơn", lambda: self.light(0.1))),
            button("Trả về gốc", lambda: self.light(0)))
        white = panel("◐  CÂN BẰNG TRẮNG",
            button("Tự cân theo A-roll (clip này)", lambda: self.auto_white(False)),
            button("Tự cân tất cả", lambda: self.auto_white(True)),
            row(button("Lạnh hơn", lambda: self.white(3, -3)), button("Ấm hơn", lambda: self.white(-3, 3))),
            row(button("Thêm xanh lá", lambda: self.white(-2, -2)), button("Thêm hồng", lambda: self.white(2, 2))),
            button("Trả về màu gốc", lambda: self.white(0, 0)))
        for w in [auto, manual, stab, light, white]:
            col.addWidget(w)
        col.addStretch(); col.addWidget(button("Tiếp: Xuất  →", lambda: self.go(2)))
        build = QHBoxLayout(); build.addLayout(left, 1); area = QScrollArea(); area.setWidget(self.side); area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame); area.setFixedWidth(308); area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        build.addWidget(area)
        page(build)

        self.quality = QComboBox()
        for text, crf in [("Cao", 18), ("Rất cao", 16), ("Tối đa", 14)]:
            self.quality.addItem(text, crf)
        self.quality.setCurrentIndex(1)
        self.export_button = button("Xuất file", self.export, "primary")
        self.aspect, self.res, self.position, self.mode = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.aspect.addItems(ASPECTS); self.res.addItems(HEIGHTS)
        for text, value in [("Giữa", 0.5), ("Trái", 0.0), ("Phải", 1.0)]:
            self.position.addItem(text, value)
        for text, value in [("Video có tiếng", "av"), ("Chỉ hình", "video"), ("Chỉ âm thanh (WAV 48 kHz)", "audio")]:
            self.mode.addItem(text, value)
        self.mbps = QDoubleSpinBox(); self.mbps.setRange(0, 200); self.mbps.setSuffix(" Mbps")
        self.res.currentTextChanged.connect(
            lambda x: self.mbps.setValue({"480p": 10, "720p": 20, "1080p": 40, "4K": 60}.get(x, 0)))
        self.mode.currentIndexChanged.connect(lambda _: [x.setEnabled(self.mode.currentData() != "audio")
                                              for x in (self.aspect, self.position, self.res, self.mbps, self.quality)])
        page(panel("XUẤT VIDEO MP4", label("Chất lượng", "muted"), self.quality,
                   label("Khung hình", "muted"), self.aspect, label("Vị trí khi cắt khung", "muted"), self.position,
                   label("Độ phân giải", "muted"), self.res, label("Bitrate (0 = theo chất lượng)", "muted"), self.mbps,
                   label("Loại file", "muted"), self.mode, row(self.export_button, None)),
             panel("DỰNG TIẾP Ở PHẦN MỀM KHÁC",
                   label("XML cho Premiere Pro và DaVinci Resolve. Giữ nguyên vị trí video nguồn.", "muted"),
                   row(button("Xuất XML", self.export_project), None)))
        self.pages.widget(2).layout().addStretch()

        self.status = label("", "muted"); self.progress = QProgressBar(); self.progress.setTextVisible(False)
        self.progress.hide(); self.status.hide(); main.addWidget(self.status); main.addWidget(self.progress)
        self.setCentralWidget(root)
        self.preview = Preview(); self.preview.ready.connect(self.paint_frame); self.preview.start()
        self.timer = QTimer(self, interval=15); self.timer.timeout.connect(self.tick)
        for key, fn in [("Space", self.toggle), ("Delete", self.delete_b), ("Backspace", self.delete_b), ("C", self.cut), ("Ctrl+Z", self.undo),
                        ("Ctrl+Shift+Z", self.redo), ("Ctrl+S", self.autosave),
                        ("Left", lambda: self.frame_step(-1)), ("Right", lambda: self.frame_step(1)),
                        ("J", lambda: self.play(-1)), ("K", self.stop), ("L", lambda: self.play(2)),
                        ("+", lambda: self.bar.zoom(1.5)), ("=", lambda: self.bar.zoom(1.5)),
                        ("-", lambda: self.bar.zoom(1 / 1.5))]:
            QShortcut(QKeySequence(key), self, activated=fn)
        for w in [self.slider, *self.findChildren(QPushButton)]:
            w.setFocusPolicy(Qt.NoFocus)
        self.refresh_projects(); self.go(0)

    def closeEvent(self, e):
        self.stop(); self.preview.close(); super().closeEvent(e)

    def busy(self):
        return getattr(self, "job", None) is not None

    def run_job(self, title, fn, finish):
        if self.busy():
            return
        started, state = time.monotonic(), [title, None]
        def show(text=None, fraction=None):
            if text:
                state[:] = [text, fraction]
            f = state[1]
            self.progress.setRange(0, 0 if f is None else 1000); self.progress.setValue(int((f or 0) * 1000))
            self.status.setText(f"{state[0]} · " + ("" if f is None else f"{int(f * 100)}% · ") + eta(started, f))
        clock = QTimer(self, interval=1000); clock.timeout.connect(lambda: show())
        def done(result, error):
            clock.stop(); self.job.wait(); self.job = None
            self.status.hide(); self.progress.hide(); self.pages.setEnabled(True)
            if error:
                return QMessageBox.warning(self, "Lỗi", error)
            finish(result)
        self.job = Job(fn); self.job.progress.connect(show); self.job.done.connect(done)
        self.pages.setEnabled(False); self.status.show(); self.progress.show(); show(); clock.start(); self.job.start()

    def frame_step(self, n):
        self.stop(); self.slider.setValue(self.slider.value() + n)

    def nudge_safe(self, shift, grow):
        self.guard(lambda: self.nudge(shift, grow))

    def paint_frame(self, img):
        self.view.setPixmap(QPixmap.fromImage(img).scaled(self.view.size(), Qt.KeepAspectRatio,
                                                          Qt.SmoothTransformation))

    def go(self, n):
        if n and not self.t:
            n = 0; self.statusBar().showMessage("Hãy chọn A-roll trước", 4000)
        self.stop(); self.pages.setCurrentIndex(n)
        for i, b in enumerate(self.steps):
            b.setChecked(i == n)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Thêm thư mục B-roll")
        if folder and folder not in self.folders:
            self.folders.append(folder); self.b_label.setText("\n".join(self.folders))

    def clear_folders(self):
        self.folders = []; self.b_label.setText("Chưa chọn")

    def check_update(self):
        if not REPO:
            return QMessageBox.information(self, "Cập nhật", "Chưa khai báo REPO trong app/version.py")
        try:
            new = update.check()
            if not new:
                return QMessageBox.information(self, "Cập nhật", "Anh đang dùng bản mới nhất")
            if getattr(sys, "frozen", False):     # bản cài đặt: tải và cài bản mới
                url = new[2].get(update.installer_name())
                if not url:
                    return QMessageBox.information(self, "Cập nhật", f"Bản {new[0]} chưa build xong, thử lại sau.")
                if QMessageBox.question(self, "Cập nhật", f"Có bản {new[0]}. Tải, cài và mở lại app?") == QMessageBox.Yes:
                    def install(path):
                        update.launch_installer(path); self.close(); QApplication.quit()
                    self.run_job("Đang tải bản mới",
                                 lambda report: update.download(url, lambda f: report("Đang tải bản mới", f)),
                                 lambda path: self.guard(lambda: install(path)))
                return
            if QMessageBox.question(self, "Cập nhật", f"Có bản {new[0]}. Tải và cài?") == QMessageBox.Yes:
                update.install(new[1])
                QMessageBox.information(self, "Cập nhật", "Đã cập nhật. Đóng và mở lại app.")
        except Exception as e:
            QMessageBox.warning(self, "Cập nhật", f"Không cập nhật được: {e}")

    def pick(self):
        return QFileDialog.getOpenFileName(self, "Chọn video", "", "Video (*.mp4 *.mov *.mkv *.avi *.m4v)")[0]

    def guard(self, fn):
        try:
            fn()
        except Exception as e:
            QMessageBox.warning(self, "Lỗi", str(e))

    def open_a(self):
        paths = sorted(QFileDialog.getOpenFileNames(
            self, "Chọn A-roll (giữ Ctrl/Cmd để chọn nhiều)", "", "Video (*.mp4 *.mov *.mkv *.avi *.m4v)")[0])
        if not paths:
            return
        def load(report):
            report("Đang nối A-roll" if len(paths) > 1 else "Đang nạp A-roll và sóng âm", None)
            path = join(paths, lambda f: report("Đang nối A-roll", f)) if len(paths) > 1 else paths[0]
            t = new_timeline(path)
            t.fps = probe(paths[0])["fps"]
            t.length = int(probe(path)["duration"] * t.fps)
            report("Đang nạp sóng âm", None)
            return t, load_pcm(path)
        def done(result):
            self.use(*result)
            self.a_label.setText("\n".join(f"{n}. {p}" for n, p in enumerate(paths, 1)))
        self.run_job("Đang mở video", load, done)

    def add_b(self):
        path = self.pick() if self.t else ""
        if not path:
            return
        t, start = self.t, self.slider.value()
        def find(report):
            report("Đang tìm đoạn mượt nhất", None)
            length = min(int(3 * t.fps), t.length - start, int(probe(path)["duration"] * t.fps))
            found = detect(path, images=False)
            best = min((smoothest(x, length / float(t.fps)) for x in found), key=lambda x: x[1], default=(0, 0))
            source = int(best[0] * t.fps)
            return Clip(path, start, min(length, int(probe(path)["duration"] * t.fps) - source), source)
        def add(clip):
            before = list(t.broll)
            self.guard(lambda: (t.add(clip), self.changed(before)))
        self.run_job("Đang phân tích B-roll", find, add)

    def refresh_projects(self):
        self.projects.clear()
        for p in library.entries():
            item = QListWidgetItem(p.stem, self.projects); item.setData(Qt.UserRole, str(p))
            if self.thumbs.isChecked():
                item.setIcon(QIcon(library.thumbnail(p)))

    def autosave(self):
        if not self.t:
            return
        try:
            project.save(self.t, self.project_path)
        except OSError as e:
            QMessageBox.warning(self, "Không lưu được dự án", str(e))

    def load_project(self, path):
        def load(report):
            report("Đang mở dự án", None)
            t = project.load(path)
            return t, load_pcm(t.a_roll)
        self.run_job("Đang mở dự án", load, lambda r: (self.use(*r, path=path), self.go(1)))

    def open_selected(self):
        item = self.projects.currentItem()
        if item:
            self.load_project(item.data(Qt.UserRole))

    def delete_project(self):
        item = self.projects.currentItem()
        if not item or self.busy():
            return
        ask = f"Xoá dự án “{item.text()}”? Video gốc vẫn được giữ."
        if QMessageBox.question(self, "Xoá dự án", ask) != QMessageBox.Yes:
            return
        path = item.data(Qt.UserRole)
        if self.t and path == self.project_path:
            self.stop(); self.t = None; self.view.clear(); self.bar.set(None, None)
            self.a_label.setText("Chưa chọn")
        self.guard(lambda: library.delete(path)); self.refresh_projects()

    def use(self, t, pcm=None, path=None):
        self.stop()
        pcm = load_pcm(t.a_roll) if pcm is None else pcm
        self.t, self.source_pcm, self.history, self.future = t, pcm, [], []
        self.project_path = path or library.new_path(t.a_roll)
        self.autosave(); self.refresh_projects()
        self.retime(); self.a_label.setText(t.a_roll)
        self.slider.setValue(0); self.show_frame(0)

    def jump(self, index):
        self.stop(); self.slider.setValue(index)

    def retime(self):
        """Cập nhật tiếng, sóng âm, độ dài sau khi cắt hoặc hoàn tác."""
        t = self.t
        self.pcm = edit_pcm(self.source_pcm, t)
        view = (self.bar.offset, self.bar.span) if self.bar.t is t else None
        self.bar.set(t, peaks(self.pcm, t.samples(t.length), max(4000, int(t.seconds(t.length) * 100)))
                     if self.pcm else None)
        self.slider.setRange(0, t.length - 1)
        if view:
            self.bar.span = min(view[1], t.length); self.bar.scroll(view[0])

    def state(self):
        return list(self.t.broll), list(self.t.cuts), self.t.length

    def restore(self, state):
        recut = state[1] != self.t.cuts
        self.t.broll, self.t.cuts, self.t.length = list(state[0]), list(state[1]), state[2]
        if recut:
            self.retime()

    def changed(self, before):
        if not isinstance(before, tuple):
            before = (before, list(self.t.cuts), self.t.length)
        self.history.append(before); self.future.clear()
        self.autosave()
        self.bar.selected = None; self.bar.update()
        self.show_frame(self.slider.value())

    def cut(self):
        if not self.t:
            return
        self.stop(); before = self.state()
        if self.t.split(self.slider.value()):
            self.changed(before)

    def move_clip(self, index, start):
        before = self.state()
        self.t.move(index, start); self.changed(before)

    def delete_b(self):
        if not self.t:
            return
        self.stop()
        kind, i = self.bar.selected or (None, None)
        before = self.state()
        if kind == "a":
            at = list(self.t.spans())[i][0]
            def ripple():
                self.t.ripple_delete(i); self.retime(); self.slider.setValue(min(at, self.t.length - 1))
                self.changed(before)
            return self.guard(ripple)
        frame = self.slider.value()
        keep = [c for n, c in enumerate(self.t.broll)
                if not (n == i if kind == "b" else c.start <= frame < c.end)]
        if len(keep) < len(self.t.broll):
            self.t.broll = keep; self.changed(before)

    def step(self, source, target):
        if self.t and source:
            self.stop(); target.append(self.state()); self.restore(source.pop())
            self.autosave(); self.show_frame(min(self.slider.value(), self.t.length - 1)); self.bar.update()

    def undo(self):
        self.step(self.history, self.future)

    def redo(self):
        self.step(self.future, self.history)

    def nudge(self, shift, grow):
        if not self.t:
            return
        i = self.slider.value()
        old = next((c for c in self.t.broll if c.start <= i < c.end), None)
        if not old:
            return
        new = replace(old, source_in=max(0, old.source_in + int(shift * self.t.fps)),
                      length=old.length + int(grow * self.t.fps))
        if new.source_in + new.length > int(probe(new.path)["duration"] * self.t.fps):
            raise ValueError("Video B-roll không còn đủ dài")
        before = self.t.broll
        self.t.broll = [c for c in before if c != old]
        try:
            self.t.add(new)
        except ValueError:
            self.t.broll = before
            raise
        self.changed(before)

    def toggle_stab(self):
        i = self.slider.value()
        clip = next((c for c in self.t.broll if c.start <= i < c.end), None) if self.t else None
        if not clip:
            return self.statusBar().showMessage("Đặt vạch trắng lên một khối B-roll", 4000)
        if clip.original:
            before = self.t.broll
            self.t.broll = [replace(c, path=c.original, original="") if c == clip else c for c in before]
            self.changed(before)
            self.statusBar().showMessage("Đã tắt chống rung", 4000)
        else:
            self.run_stab([clip])

    def stab_all(self):
        if self.t:
            self.run_stab([c for c in self.t.broll if not c.original])

    def run_stab(self, clips):
        if not clips:
            return
        if not stabilize.available():
            return QMessageBox.warning(self, "Chống rung", "FFmpeg này không có vid.stab. Xem README.")
        t, targets, paths = self.t, set(clips), sorted({c.path for c in clips})
        level = self.level.currentText()
        def work(report):
            made = {}
            for n, p in enumerate(paths):
                text = f"Đang chống rung {n + 1}/{len(paths)}"
                made[p] = stabilize.stabilize(p, lambda f: report(text, (n + f) / len(paths)), level)
            return made
        def finish(made):
            before = t.broll
            t.broll = [replace(c, path=made[c.path], original=c.path) if c in targets else c for c in before]
            self.changed(before)
        self.run_job("Đang chống rung", work, finish)

    def current_clip(self):
        if not self.t:
            return None
        kind, i = self.bar.selected or (None, None)
        if kind == "b":
            return self.t.broll[i]
        at = self.slider.value()
        return next((c for c in self.t.broll if c.start <= at < c.end), None)

    def set_gamma(self, values: dict):
        before = self.state()
        self.t.broll = [replace(c, gamma=values[c]) if c in values else c for c in self.t.broll]
        self.changed(before)

    def light(self, step):
        clip = self.current_clip()
        if not clip:
            return self.statusBar().showMessage("Đặt vạch trắng lên một khối B-roll", 4000)
        self.set_gamma({clip: round(min(max(clip.gamma + step, 0.5), 2.0), 3) if step else 1.0})

    def auto_light(self, every):
        clips = list(self.t.broll) if every and self.t else [c for c in [self.current_clip()] if c]
        if not clips:
            return self.statusBar().showMessage("Chưa có B-roll để cân sáng", 4000)
        t = self.t
        def work(report):
            out = {}
            for n, c in enumerate(clips):
                report(f"Đang cân sáng {n + 1}/{len(clips)}", n / len(clips))
                out[c] = exposure.auto_gamma(t, c)
            return out
        self.run_job("Đang cân sáng", work, self.set_gamma)

    def white(self, du, dv):
        clip = self.current_clip()
        if not clip:
            return self.statusBar().showMessage("Đặt vạch trắng lên một khối B-roll", 4000)
        limit = lambda x: max(-30, min(x, 30))
        new = replace(clip, du=limit(clip.du + du), dv=limit(clip.dv + dv)) if du or dv else replace(clip, du=0, dv=0)
        self.set_clips({clip: new})

    def set_clips(self, values: dict):
        before = self.state()
        self.t.broll = [values.get(c, c) for c in self.t.broll]
        self.changed(before)

    def auto_white(self, every):
        clips = list(self.t.broll) if every and self.t else [c for c in [self.current_clip()] if c]
        if not clips:
            return self.statusBar().showMessage("Chưa có B-roll để cân trắng", 4000)
        t = self.t
        def work(report):
            out = {}
            for n, c in enumerate(clips):
                report(f"Đang cân trắng {n + 1}/{len(clips)}", n / len(clips))
                du, dv = exposure.auto_white(t, c)
                out[c] = replace(c, du=du, dv=dv)
            return out
        self.run_job("Đang cân trắng", work, self.set_clips)

    def sort_rooms(self):
        if not self.folders:
            self.choose_folder()
        if not self.folders:
            return
        folders, exclude = list(self.folders), self.t.a_roll if self.t else ""
        self.run_job("Đang phân loại B-roll", lambda report: catalog.scan(folders, exclude, report),
                     lambda r: review_rooms(self, *r))

    def fill_room(self):
        kind, i = (self.bar.selected if self.t else None) or (None, None)
        if kind != "a":
            return QMessageBox.information(self, "Trám phòng", "Cắt (C) hai đầu đoạn MC ở phòng đó, "
                                           "bấm vào đoạn trên sóng âm rồi bấm lại nút này.")
        room, ok = QInputDialog.getItem(self, "Trám phòng", "MC đang đứng ở:", ROOMS, 0, False)
        if ok and not self.folders:
            self.choose_folder()
        if not ok or not self.folders:
            return
        t, folders = self.t, list(self.folders)
        at, _, n = list(t.spans())[i]
        begin, end = float(t.seconds(at)), float(t.seconds(at + n))
        def work(report):
            found, _ = catalog.scan(folders, t.a_roll, report)
            views = [{"start": begin + k, "end": min(begin + k + 4, end)} for k in range(0, int(end - begin), 4)]
            there = [s["room"] for s in found]
            if room not in there:
                raise ValueError(f"Chưa có cảnh B-roll nào gán là {room}. Bấm “Phân loại B-roll theo phòng”.")
            inside = sum(c.length for c in t.broll)
            density = min((inside + 0.7 * n) / t.length, 1.0)
            return planner.plan_rooms(t, views, [room] * len(views), found, there,
                                      np.ones((len(views), len(found))), density)
        def apply(items):
            before = self.state()
            for clip, _, _ in items:
                self.guard(lambda: t.add(clip))
            self.changed(before)
        self.run_job("Đang trám " + room, work, apply)

    def auto_broll(self):
        if not self.t or self.busy():
            return
        if not self.folders:
            self.choose_folder()
        if not self.folders:
            return
        by_scene = self.match.currentIndex() == 0
        need = "SigLIP 2 (khoảng 1,5 GB)" if by_scene else "Whisper small và SigLIP 2 (khoảng 2 GB)"
        ask = f"Lần đầu cần tải model {need} từ Hugging Face. Video không được gửi đi đâu. Tiếp tục?"
        if QMessageBox.question(self, "Tải model", ask) != QMessageBox.Yes:
            return
        args = (self.t, list(self.folders), planner.DENSITY[self.density.currentText()], by_scene)
        self.run_job("Đang chuẩn bị AI", lambda report: auto_broll(*args, report), self.review)

    def review(self, result):
        items, summary = result
        if not items:
            return QMessageBox.information(self, "AI", "Không có cảnh nào đủ khớp.\n" + summary)
        dialog, rows = QDialog(self), QListWidget()
        dialog.setWindowTitle("Duyệt đề xuất B-roll"); dialog.resize(700, 400)
        for clip, score, text in items:
            name = clip.path.replace("\\", "/").split("/")[-1]
            item = QListWidgetItem(f"{float(self.t.seconds(clip.start)):.1f}s · {name} · "
                                   f"điểm {score:.2f}\n“{text}”", rows)
            item.setCheckState(Qt.Checked)
        ok = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok.accepted.connect(dialog.accept); ok.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog); note = QLabel(summary); note.setWordWrap(True); layout.addWidget(note); layout.addWidget(rows); layout.addWidget(ok)
        if not dialog.exec():
            return
        before = list(self.t.broll)
        for n, (clip, _, _) in enumerate(items):
            free = not any(clip.start < c.end and c.start < clip.end for c in self.t.broll)
            if rows.item(n).checkState() == Qt.Checked and free:
                self.t.add(clip)
        self.changed(before)




    def open_project(self):
        path = QFileDialog.getOpenFileName(self, "Mở dự án", "", "Dự án (*.brs)")[0]
        if path:
            self.load_project(path)

    def show_frame(self, index):
        if not self.t:
            return
        self.bar.follow(index)
        clock = lambda n: "{:02d}:{:02d}".format(*divmod(int(self.t.seconds(n)), 60))
        self.time.setText(f"{clock(index)} / {clock(self.t.length)}")
        self.preview.request(self.t, index, self.slider.isSliderDown() or self.bar.scrub or self.rate < 0)

    def toggle(self):
        if self.timer.isActive():
            return self.stop()
        self.play(1)

    def play(self, rate):
        self.stop()
        if not self.t:
            return
        self.rate, self.base = rate, self.slider.value()
        data = playback_chunk(self.pcm, self.t.samples(self.base), rate) if self.pcm else b""
        if data and not QMediaDevices.defaultAudioOutput().isNull():
            fmt = QAudioFormat(); fmt.setSampleRate(SAMPLE_RATE); fmt.setChannelCount(2)
            fmt.setSampleFormat(QAudioFormat.Int16)
            self.buffer = QBuffer(self)
            self.buffer.setData(QByteArray(data))
            self.buffer.open(QBuffer.ReadOnly)
            self.sink = QAudioSink(fmt, self); self.sink.start(self.buffer)
        self.started = time.monotonic(); self.timer.start()

    def tick(self):
        # tiếng là đồng hồ chính; không có thiết bị âm thanh thì dùng đồng hồ máy
        secs = self.sink.processedUSecs() / 1e6 if self.sink else time.monotonic() - self.started
        index = self.base + int(secs * self.rate * self.t.fps)
        if not 0 <= index < self.t.length:
            return self.stop()
        if index != self.slider.value():
            self.slider.setValue(index)

    def stop(self):
        self.timer.stop()
        if self.sink:
            self.sink.stop(); self.sink = None
        if self.rate < 0:    # vừa phát ngược: hiện lại đúng khung
            self.rate = 1; self.show_frame(self.slider.value())
        self.rate = 1

    def export_project(self):
        if not self.t:
            return
        out = QFileDialog.getSaveFileName(self, "Xuất XML", "b_roll_timeline.xml", "XML (*.xml)")[0]
        if out:
            t = self.t
            self.run_job("Đang xuất XML",
                         lambda report: export_xml(t, out, lambda f: report("Đang tạo B-roll đã cân sáng", f)),
                         lambda _: QMessageBox.information(self, "Xong", "Đã xuất: " + out))

    def export(self):
        if not self.t:
            return
        mode = self.mode.currentData()
        ext = "wav" if mode == "audio" else "mp4"
        out = QFileDialog.getSaveFileName(self, "Xuất file", "ket_qua." + ext, f"{ext.upper()} (*.{ext})")[0]
        if not out:
            return
        if out in (self.t.a_roll, *(c.path for c in self.t.broll), *(c.original for c in self.t.broll)):
            return QMessageBox.warning(self, "Lỗi", "Không được ghi đè video nguồn")
        t = self.t
        options = dict(crf=self.quality.currentData(), aspect=self.aspect.currentText(), res=self.res.currentText(),
                       mbps=self.mbps.value(), mode=mode, position=self.position.currentData())
        self.run_job("Đang xuất",
                     lambda report: render(t, out, lambda f: report("Đang xuất", f), **options),
                     lambda _: QMessageBox.information(self, "Xong", "Đã xuất: " + out))

    def rename_project(self):
        item = self.projects.currentItem()
        if not item or self.busy():
            return
        name, ok = QInputDialog.getText(self, "Đổi tên dự án", "Tên mới:", text=item.text())
        if ok:
            def apply():
                old = item.data(Qt.UserRole)
                new = library.rename(old, name)
                if self.t and old == self.project_path:
                    self.project_path = new
            self.guard(apply); self.refresh_projects()
