"""Modal Settings dialog with QSettings persistence and SVG close icon."""
from __future__ import annotations

from PySide6.QtCore import QSettings, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..models import Params
from ..theme import TEXT_MUTED
from .widgets import hairline, render_svg_icon

_CLOSE_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 14 14" fill="none">
  <path d="M2 2l10 10M12 2L2 12" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
</svg>
"""

_SAMPLE_RATES = [("11,025 Hz", 11025), ("22,050 Hz", 22050), ("44,100 Hz", 44100)]
_WINDOW_SIZES = [("1024", 1024), ("2048", 2048), ("4096", 4096)]
_HOP_SIZES = [("256", 256), ("512", 512), ("1024", 1024), ("2048", 2048)]


class SettingsDialog(QDialog):
    """Modal settings dialog persisting Params via QSettings."""

    paramsSaved = Signal(object, bool)  # Params, audio_params_changed

    def __init__(self, params: Params, parent=None):
        super().__init__(parent)
        self.setObjectName("settingsDialog")
        self.setWindowTitle("Settings")
        self.setModal(True)
        self.setFixedWidth(640)
        self._initial_params = params

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(28)

        # Header
        header = QHBoxLayout()
        title = QLabel("Settings")
        title.setObjectName("dialogTitle")
        btn_close = QPushButton()
        btn_close.setObjectName("iconButton")
        btn_close.setIcon(render_svg_icon(_CLOSE_SVG, 16, TEXT_MUTED))
        btn_close.setIconSize(QSize(16, 16))
        btn_close.setToolTip("Close settings")
        btn_close.setAccessibleName("Close settings")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.clicked.connect(self.reject)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(btn_close)
        root.addLayout(header)

        # Audio processing section
        audio_sec = QVBoxLayout()
        audio_sec.setSpacing(14)
        audio_lbl = QLabel("Audio processing")
        audio_lbl.setObjectName("caption")
        audio_sec.addWidget(audio_lbl)

        combos_row = QHBoxLayout()
        combos_row.setSpacing(14)

        self.sr_combo = self._make_combo(_SAMPLE_RATES, params.sample_rate, "Sample rate")
        self.win_combo = self._make_combo(_WINDOW_SIZES, params.window_size, "Window size")
        self.hop_combo = self._make_combo(_HOP_SIZES, params.hop_size, "Hop size")

        for col_title, combo in (
            ("Sample rate", self.sr_combo),
            ("Window size (STFT)", self.win_combo),
            ("Hop size", self.hop_combo),
        ):
            col = QVBoxLayout()
            col.setSpacing(8)
            lbl = QLabel(col_title)
            lbl.setObjectName("caption")
            col.addWidget(lbl)
            col.addWidget(combo)
            combos_row.addLayout(col, 1)

        audio_sec.addLayout(combos_row)
        audio_note = QLabel("Active DSP engine uses 11,025 Hz · 1024 window · 256 hop.")
        audio_note.setObjectName("caption")
        audio_sec.addWidget(audio_note)
        root.addLayout(audio_sec)

        # Recognition section
        rec_wrap = QWidget()
        rec_outer = QVBoxLayout(rec_wrap)
        rec_outer.setContentsMargins(0, 0, 0, 0)
        rec_outer.setSpacing(24)
        rec_outer.addWidget(hairline())

        rec_sec = QVBoxLayout()
        rec_sec.setSpacing(14)
        rec_lbl = QLabel("Recognition")
        rec_lbl.setObjectName("caption")
        rec_sec.addWidget(rec_lbl)

        conf_row = QHBoxLayout()
        conf_row.setSpacing(14)
        conf_lbl = QLabel("Min. confidence")
        conf_lbl.setFixedWidth(140)
        self.conf_slider = QSlider(Qt.Horizontal)
        self.conf_slider.setRange(0, 100)
        self.conf_slider.setValue(int(params.min_confidence))
        self.conf_slider.setAccessibleName("Minimum confidence percentage")
        self.conf_val = QLabel(f"{int(params.min_confidence)}%")
        self.conf_val.setObjectName("mono")
        self.conf_val.setFixedWidth(48)
        self.conf_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.conf_slider.valueChanged.connect(lambda v: self.conf_val.setText(f"{v}%"))
        conf_row.addWidget(conf_lbl)
        conf_row.addWidget(self.conf_slider, 1)
        conf_row.addWidget(self.conf_val)
        rec_sec.addLayout(conf_row)

        time_row = QHBoxLayout()
        time_row.setSpacing(14)
        time_lbl = QLabel("Show processing time")
        time_lbl.setMinimumHeight(44)
        self.time_check = QCheckBox()
        self.time_check.setChecked(bool(params.show_timing))
        self.time_check.setAccessibleName("Show processing time")
        time_row.addWidget(time_lbl)
        time_row.addStretch(1)
        time_row.addWidget(self.time_check)
        rec_sec.addLayout(time_row)

        rec_outer.addLayout(rec_sec)
        root.addWidget(rec_wrap)

        # Footer buttons
        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("textButton")
        btn_cancel.setAccessibleName("Cancel settings")
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("Save")
        btn_save.setObjectName("primary")
        btn_save.setAccessibleName("Save settings")
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.clicked.connect(self._on_save)

        footer.addWidget(btn_cancel)
        footer.addWidget(btn_save)
        root.addLayout(footer)

        self.setTabOrder(btn_close, self.sr_combo)
        self.setTabOrder(self.sr_combo, self.win_combo)
        self.setTabOrder(self.win_combo, self.hop_combo)
        self.setTabOrder(self.hop_combo, self.conf_slider)
        self.setTabOrder(self.conf_slider, self.time_check)
        self.setTabOrder(self.time_check, btn_cancel)
        self.setTabOrder(btn_cancel, btn_save)
        self.setFocus(Qt.OtherFocusReason)

    def _make_combo(self, items: list[tuple[str, int]], current: int, name: str) -> QComboBox:
        combo = QComboBox()
        combo.setAccessibleName(name)
        for label, value in items:
            combo.addItem(label, value)
        idx = combo.findData(current)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        return combo

    def _on_save(self) -> None:
        updated = Params(
            sample_rate=int(self.sr_combo.currentData()),
            window_size=int(self.win_combo.currentData()),
            hop_size=int(self.hop_combo.currentData()),
            min_confidence=int(self.conf_slider.value()),
            show_timing=bool(self.time_check.isChecked()),
        )
        audio_changed = (
            updated.sample_rate != self._initial_params.sample_rate
            or updated.window_size != self._initial_params.window_size
            or updated.hop_size != self._initial_params.hop_size
        )
        self.save_params(updated)
        self.paramsSaved.emit(updated, audio_changed)
        self.accept()

    @staticmethod
    def load_params() -> Params:
        s = QSettings("SonarID", "SonarID")
        return Params(
            sample_rate=int(s.value("audio/sample_rate", 11025)),
            window_size=int(s.value("audio/window_size", 1024)),
            hop_size=int(s.value("audio/hop_size", 256)),
            min_confidence=int(s.value("recognition/min_confidence", 0)),
            show_timing=str(s.value("recognition/show_timing", "true")).lower() in ("true", "1", "yes"),
        )

    @staticmethod
    def save_params(params: Params) -> None:
        s = QSettings("SonarID", "SonarID")
        s.setValue("audio/sample_rate", params.sample_rate)
        s.setValue("audio/window_size", params.window_size)
        s.setValue("audio/hop_size", params.hop_size)
        s.setValue("recognition/min_confidence", params.min_confidence)
        s.setValue("recognition/show_timing", params.show_timing)
