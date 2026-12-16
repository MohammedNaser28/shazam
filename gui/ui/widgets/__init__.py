"""Custom painted widgets and UI helpers for Sonar ID."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame

from .waveform import WaveformWidget
from .spectrogram import SpectrogramWidget
from .thin_bar import ThinBar
from .stat_block import StatBlock


def hairline() -> QFrame:
    """Create a 1px horizontal divider line."""
    line = QFrame()
    line.setObjectName("hairline")
    line.setFixedHeight(1)
    return line


def render_svg_icon(svg_template: str, size: int, color: str) -> QIcon:
    """Render an inline SVG string with stroke/color substitution into a crisp QIcon."""
    svg = svg_template.replace("currentColor", color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def format_mmss(seconds: float) -> str:
    """Format seconds as M:SS (e.g. 0:42, 3:41)."""
    total = max(0, int(round(seconds)))
    return f"{total // 60}:{total % 60:02d}"


def format_hashes(count: int) -> str:
    """Format hash counts compactly (e.g. 24.3k, 1.2 M)."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f} M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}k"
    return str(count)


__all__ = [
    "WaveformWidget",
    "SpectrogramWidget",
    "ThinBar",
    "StatBlock",
    "hairline",
    "render_svg_icon",
    "format_mmss",
    "format_hashes",
]
