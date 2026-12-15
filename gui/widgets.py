"""gui/widgets.py — Waveform + Spectrogram (مرسومين بـ QPainter) + helpers."""
import numpy as np
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QImage
from PySide6.QtWidgets import QWidget, QFrame, QLabel

from .theme import ACCENT


def hline():
    f = QFrame(); f.setObjectName("line"); f.setFixedHeight(1); return f

def label(text, name=""):
    l = QLabel(text)
    if name: l.setObjectName(name)
    return l


class WaveformWidget(QWidget):
    """بيرسم bars زي التصميم، والجزء المختار (3s window) بلون الـ accent."""
    def __init__(self, n_bars=120):
        super().__init__()
        self.n_bars, self.peaks = n_bars, np.zeros(n_bars)
        self.win = (0.0, 0.0)           # (start_frac, end_frac)
        self.setMinimumHeight(110)

    def set_samples(self, x, sr, start_s=0.0, win_s=3.0):
        n = len(x) // self.n_bars
        if n == 0: return
        self.peaks = np.array([np.abs(x[i*n:(i+1)*n]).max() for i in range(self.n_bars)])
        self.peaks /= (self.peaks.max() or 1)
        self._total = len(x) / sr
        self.set_window(start_s, win_s)

    def set_window(self, start_s, win_s=3.0):
        total = getattr(self, '_total', 0) or 1
        self.win = (start_s / total, min(1.0, (start_s + win_s) / total))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        bw = w / self.n_bars
        for i, v in enumerate(self.peaks):
            frac = i / self.n_bars
            on = self.win[0] <= frac <= self.win[1]
            p.setBrush(QColor(ACCENT) if on else QColor("#2B2B2E")); p.setPen(Qt.NoPen)
            bh = max(6, v * h * 0.9)
            p.drawRoundedRect(QRectF(i*bw + 1, (h-bh)/2, bw-3, bh), 1.5, 1.5)


class SpectrogramWidget(QWidget):
    """spectrogram + النقط البيضا (peaks) اللي بتتحول لـ hashes."""
    def __init__(self):
        super().__init__(); self.img = None; self.pts = []; self.setMinimumHeight(220)

    def set_data(self, S, peaks):
        """S: (frames, bins) magnitude | peaks: list[(frame, bin)]"""
        L = np.log1p(S).T[::-1]                      # التردد لفوق
        L = (L - L.min()) / (np.ptp(L) or 1)
        rgb = np.zeros((*L.shape, 3), np.uint8)
        rgb[..., 0] = 20 + 20 * L; rgb[..., 1] = 25 + 160 * L; rgb[..., 2] = 25 + 150 * L
        self._buf = np.ascontiguousarray(rgb)
        self.img = QImage(self._buf.data, L.shape[1], L.shape[0], 3 * L.shape[1], QImage.Format_RGB888)
        self.shape, self.pts = L.shape, peaks
        self.update()

    def paintEvent(self, _):
        if self.img is None: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.drawImage(self.rect(), self.img)
        H, W = self.shape
        p.setBrush(QColor("white")); p.setPen(Qt.NoPen)
        for t, k in self.pts:
            p.drawEllipse(int(t / W * self.width()), int((1 - k / H) * self.height()), 6, 6)
