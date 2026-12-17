"""Top navigation bar for Sonar ID."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QWidget

import gui
from ..theme import TEXT_MUTED
from .widgets import render_svg_icon

_GEAR_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none">
  <circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="2" fill="none"/>
  <path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"
        stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
</svg>
"""


class TopBar(QWidget):
    """Minimalist top navigation bar: brand on left, 3 tabs + Settings icon on right."""

    pageSelected = Signal(int)
    settingsClicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._brand = QLabel("Sonar ID")
        self._brand.setObjectName("appBrand")
        self._brand.setMinimumHeight(44)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: list[QPushButton] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._brand)
        layout.addStretch(1)

        titles = ("Identify", "Library", "Evaluation") if gui.SHOW_EVALUATION else ("Identify", "Library")
        for idx, title in enumerate(titles):
            btn = QPushButton(title)
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setAccessibleName(f"{title} page")
            btn.clicked.connect(lambda _checked=False, i=idx: self.pageSelected.emit(i))
            self._group.addButton(btn, idx)
            self._buttons.append(btn)
            layout.addWidget(btn)

        self._btn_settings = QPushButton()
        self._btn_settings.setObjectName("iconButton")
        self._btn_settings.setIcon(render_svg_icon(_GEAR_SVG, 18, TEXT_MUTED))
        self._btn_settings.setIconSize(QSize(18, 18))
        self._btn_settings.setToolTip("Settings")
        self._btn_settings.setAccessibleName("Settings")
        self._btn_settings.setCursor(Qt.PointingHandCursor)
        self._btn_settings.clicked.connect(self.settingsClicked.emit)
        layout.addWidget(self._btn_settings)

    def set_current_index(self, index: int) -> None:
        if 0 <= index < len(self._buttons):
            self._buttons[index].setChecked(True)
