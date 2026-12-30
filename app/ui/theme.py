ACCENT = "#43e08b"
QSS = """
QWidget { background:#141516; color:#e9ecef; font-size:13px; }
QLabel, QCheckBox { background:transparent; }
QFrame#card { background:#1d1f21; border:1px solid #2e3134; border-radius:12px; }
QLabel#head { color:#43e08b; font-weight:800; font-size:12px; }
QLabel#title { font-size:22px; font-weight:800; } QLabel#muted { color:#8b9197; }
QPushButton { background:#26292c; border:1px solid #363a3e; border-radius:8px; padding:8px 12px; font-weight:600; }
QPushButton:hover { border-color:#43e08b; } QPushButton:disabled { color:#5d6368; border-color:#2a2d30; }
QPushButton#tool { padding:0; font-size:15px; }
QLabel#track { background:#26292c; border-radius:6px; color:#8b9197; font-weight:700; font-size:11px; }
QPushButton#primary { background:#43e08b; border:0; color:#08150e; padding:12px 22px; font-weight:800; }
QPushButton#primary:disabled { background:#28533c; }
QPushButton#step { background:transparent; border:0; color:#8b9197; padding:8px 18px; }
QPushButton#step:checked { background:#1f3a2b; border:1px solid #43e08b; color:#43e08b; border-radius:16px; }
QComboBox, QListWidget, QDoubleSpinBox { background:#26292c; border:1px solid #363a3e; border-radius:8px; padding:7px 10px; }
QSlider::groove:horizontal { height:4px; background:#2e3134; border-radius:2px; }
QSlider::sub-page:horizontal { background:#43e08b; }
QSlider::handle:horizontal { background:#fff; width:14px; margin:-5px 0; border-radius:7px; }
QScrollBar:vertical { background:transparent; width:8px; }
QScrollBar::handle:vertical { background:#3a3f44; border-radius:4px; min-height:30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { height:0; background:none; }
QProgressBar { background:#26292c; border:0; border-radius:4px; max-height:8px; }
QProgressBar::chunk { background:#43e08b; border-radius:4px; }
"""
