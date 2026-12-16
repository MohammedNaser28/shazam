"""Custom-painted spectrogram heatmap widget with white peak dots."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from ...theme import BG_PANEL, TEXT_PRIMARY


class SpectrogramWidget(QWidget):
    """Renders a 2D magnitude spectrogram (freq x time) and constellation peaks."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._img: QImage | None = None
        self._buf: np.ndarray | None = None
        self._shape: tuple[int, int] = (0, 0)
        self._peaks: list[tuple[int, int]] = []
        self.setFixedHeight(200)
        self.setAccessibleName("Clip spectrogram with fingerprint peaks")

    def clear(self) -> None:
        self._img = None
        self._buf = None
        self._shape = (0, 0)
        self._peaks = []
        self.update()

    def set_data(
        self,
        spectrogram: np.ndarray | None,
        peaks: list[tuple[int, int]] | None = None,
    ) -> None:
        """Expects spectrogram shape (freq_bins, time_frames) and peaks as (time_idx, freq_idx)."""
        if spectrogram is None or spectrogram.ndim != 2 or spectrogram.size == 0:
            self.clear()
            return
        arr = np.asarray(spectrogram, dtype=np.float64)
        # Flip vertical axis so low frequencies sit at the bottom
        flipped = np.log1p(np.maximum(arr, 0.0))[::-1, :]
        lo = float(flipped.min())
        span = float(np.ptp(flipped)) or 1.0
        norm = np.clip((flipped - lo) / span, 0.0, 1.0)

        # Blend from #111113 (17, 17, 19) to #3DD6C6 (61, 214, 198)
        rgb = np.empty((*norm.shape, 3), dtype=np.uint8)
        rgb[..., 0] = (17 + (61 - 17) * norm).astype(np.uint8)
        rgb[..., 1] = (17 + (214 - 17) * norm).astype(np.uint8)
        rgb[..., 2] = (19 + (198 - 19) * norm).astype(np.uint8)

        self._buf = np.ascontiguousarray(rgb)
        h, w = self._buf.shape[:2]
        self._img = QImage(self._buf.data, w, h, 3 * w, QImage.Format_RGB888)
        self._shape = (h, w)
        self._peaks = list(peaks) if peaks else []
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, 10.0, 10.0)
        painter.setClipPath(clip_path)

        painter.fillRect(rect, QColor(BG_PANEL))

        if self._img is not None:
            painter.drawImage(rect, self._img)

        n_bins, n_frames = self._shape
        if n_bins > 0 and n_frames > 0 and self._peaks:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(TEXT_PRIMARY))
            w = float(self.width())
            h = float(self.height())
            for t_idx, f_idx in self._peaks:
                x = (t_idx / max(1, n_frames - 1)) * w
                y = (1.0 - (f_idx / max(1, n_bins - 1))) * h
                painter.drawEllipse(QPointF(x, y), 3.0, 3.0)
