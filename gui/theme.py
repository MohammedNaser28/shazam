"""gui/theme.py — dark theme (QSS) مطابق للتصميم."""
ACCENT = "#3ED6C4"
BG = "#0B0B0B"
MUTED = "#8A8A8A"

QSS = f"""
* {{ font-family: 'Inter', 'Segoe UI', sans-serif; font-size: 14px; color: #EDEDED; }}
QMainWindow, QDialog, QWidget#page {{ background: {BG}; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#h1 {{ font-size: 26px; font-weight: 600; }}
QLabel#accent {{ color: {ACCENT}; }}
QLabel#mono {{ font-family: 'JetBrains Mono', 'Consolas', monospace; }}
QLabel#big {{ font-size: 34px; font-weight: 600; }}
QPushButton {{ background: transparent; border: 1px solid #262626; border-radius: 10px; padding: 10px 18px; }}
QPushButton:hover {{ background: #161616; }}
QPushButton#primary {{ background: {ACCENT}; color: #06201C; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: #52E3D2; }}
QPushButton:disabled {{ color: #555; background: #1A1A1A; border-color: #1A1A1A; }}
QPushButton#nav {{ border: none; color: {MUTED}; padding: 6px 10px; }}
QPushButton#nav:checked {{ color: #FFFFFF; font-weight: 600; }}
QProgressBar {{ background: #1C1C1C; border: none; border-radius: 3px; max-height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::groove:horizontal {{ background: #333; height: 6px; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; }}
QComboBox {{ background: #0F0F0F; border: 1px solid #262626; border-radius: 10px; padding: 10px 14px; }}
QComboBox QAbstractItemView {{ background: #111; selection-background-color: #1E1E1E; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border-radius: 4px; background: #222; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; }}
QTableWidget {{ background: transparent; border: none; gridline-color: #1A1A1A; }}
QHeaderView::section {{ background: transparent; border: none; color: {MUTED}; }}
QFrame#line {{ background: #1A1A1A; max-height: 1px; }}
"""

QSS += f"""
QSpinBox {{ background: #0F0F0F; border: 1px solid #262626; border-radius: 10px; padding: 8px 10px; }}
"""
