"""Custom-painted 6-8px rounded progress / accuracy bar."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ...theme import ACCENT, DIVIDER


class ThinBar(QWidget):
    """Minimalist rounded horizontal bar (6px for progress, 8px for accuracy)."""

    def __init__(self, height: int = 6, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self.setFixedHeight(height)

    def set_value(self, fraction: float) -> None:
        self._value = min(1.0, max(0.0, float(fraction)))
        self.update()

    def set_percent(self, percent: float) -> None:
        self.set_value(percent / 100.0)

    def value(self) -> float:
        return self._value

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        if w <= 0 or h <= 0:
            return
        radius = h / 2.0
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(DIVIDER))
        painter.drawRoundedRect(QRectF(0.0, 0.0, w, h), radius, radius)

        fill_w = w * self._value
        if fill_w > 0:
            fill_w = max(h, fill_w) if fill_w >= 2.0 else fill_w
            fill_w = min(w, fill_w)
            painter.setBrush(QColor(ACCENT))
            painter.drawRoundedRect(QRectF(0.0, 0.0, fill_w, h), radius, radius)
