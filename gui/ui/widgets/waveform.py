"""Custom-painted 96-bar waveform widget with draggable 3-second highlight window."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ...theme import ACCENT, WAVEFORM_INACTIVE


class WaveformWidget(QWidget):
    """Displays 96 vertical rounded bars and lets the user drag the 3 s query window."""

    windowChanged = Signal(float, float)

    def __init__(self, n_bars: int = 96, parent=None):
        super().__init__(parent)
        self.n_bars = n_bars
        self._bars = np.full(n_bars, 0.14, dtype=np.float64)
        self._has_audio = False
        self._duration_s = 0.0
        self._win_s = 3.0
        self._start_s = 0.0
        self._dragging = False
        self._interactive = True
        self.setFixedHeight(80)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Audio waveform and 3 second window selector")

    def set_interactive(self, enabled: bool) -> None:
        self._interactive = enabled
        self.setEnabled(enabled)
        self._update_cursor()

    def clear(self) -> None:
        self._bars = np.full(self.n_bars, 0.14, dtype=np.float64)
        self._has_audio = False
        self._duration_s = 0.0
        self._start_s = 0.0
        self._update_cursor()
        self.update()

    def set_data(
        self,
        bars: np.ndarray | None,
        duration_s: float,
        window: tuple[float, float] = (0.0, 3.0),
    ) -> None:
        if bars is None or len(bars) == 0:
            self._bars = np.full(self.n_bars, 0.14, dtype=np.float64)
            self._has_audio = duration_s > 0
        else:
            arr = np.asarray(bars, dtype=np.float64)
            if len(arr) != self.n_bars:
                x_old = np.linspace(0.0, 1.0, len(arr))
                x_new = np.linspace(0.0, 1.0, self.n_bars)
                arr = np.interp(x_new, x_old, arr)
            self._bars = np.clip(arr, 0.10, 1.0)
            self._has_audio = True
        self._duration_s = max(0.0, float(duration_s))
        self._win_s = max(0.5, float(window[1] - window[0]))
        max_start = max(0.0, self._duration_s - self._win_s)
        self._start_s = min(max(0.0, float(window[0])), max_start)
        self._update_cursor()
        self.update()

    def set_window(self, start_s: float, win_s: float = 3.0) -> None:
        self._win_s = win_s
        max_start = max(0.0, self._duration_s - self._win_s)
        self._start_s = min(max(0.0, float(start_s)), max_start)
        self.update()

    def window(self) -> tuple[float, float]:
        end_s = min(self._duration_s, self._start_s + self._win_s)
        return (self._start_s, end_s)

    def _can_drag(self) -> bool:
        return self._interactive and self._has_audio and self._duration_s > self._win_s

    def _update_cursor(self) -> None:
        if self._dragging:
            self.setCursor(Qt.ClosedHandCursor)
        elif self._can_drag():
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.setCursor(Qt.ArrowCursor)

    def _move_to_x(self, x: float) -> None:
        if not self._can_drag() or self.width() <= 0:
            return
        frac = min(1.0, max(0.0, x / self.width()))
        center_s = frac * self._duration_s
        max_start = max(0.0, self._duration_s - self._win_s)
        new_start = min(max_start, max(0.0, center_s - self._win_s / 2.0))
        if abs(new_start - self._start_s) > 1e-3:
            self._start_s = new_start
            self.update()
            self.windowChanged.emit(self._start_s, min(self._duration_s, self._start_s + self._win_s))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._can_drag():
            self._dragging = True
            self._update_cursor()
            self._move_to_x(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            self._move_to_x(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._update_cursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if not self._can_drag():
            super().keyPressEvent(event)
            return
        step = 1.0
        if event.key() == Qt.Key_Left:
            self._start_s = max(0.0, self._start_s - step)
        elif event.key() == Qt.Key_Right:
            max_start = max(0.0, self._duration_s - self._win_s)
            self._start_s = min(max_start, self._start_s + step)
        else:
            super().keyPressEvent(event)
            return
        self.update()
        self.windowChanged.emit(self._start_s, min(self._duration_s, self._start_s + self._win_s))
        event.accept()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        if w <= 0 or h <= 0:
            return

        gap = 2.0
        bar_w = max(1.0, (w - gap * (self.n_bars - 1)) / self.n_bars)
        total = self._duration_s if self._duration_s > 0 else 1.0
        win_start_idx = int(round((self._start_s / total) * self.n_bars))
        win_end_idx = int(round(((self._start_s + self._win_s) / total) * self.n_bars))
        if win_end_idx - win_start_idx < 3:
            win_end_idx = win_start_idx + 3
        if win_end_idx > self.n_bars:
            win_end_idx = self.n_bars
            win_start_idx = max(0, win_end_idx - 3)

        accent_color = QColor(ACCENT)
        inactive_color = QColor(WAVEFORM_INACTIVE)
        painter.setPen(Qt.NoPen)

        for i, amp in enumerate(self._bars):
            in_window = self._has_audio and (win_start_idx <= i < win_end_idx)
            painter.setBrush(accent_color if in_window else inactive_color)
            bar_h = max(4.0, float(amp) * h * 0.96)
            x = i * (bar_w + gap)
            y = (h - bar_h) / 2.0
            painter.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 2.0, 2.0)

        if self.hasFocus():
            pen = QPen(accent_color, 2.0)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 4.0, 4.0)
