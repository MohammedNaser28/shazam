"""Evaluation page: 3 summary stats, Run test button, and noise-level accuracy bars."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..models import EvaluationResult
from .widgets import StatBlock, ThinBar, hairline

DEFAULT_LEVELS = ("Clean", "20 dB", "10 dB", "5 dB", "0 dB")


class EvaluationPage(QWidget):
    """Evaluation screen matching Evaluation.dc.html."""

    runRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._folder: str | None = None
        self._level_rows: list[tuple[QLabel, ThinBar, QLabel]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 48, 0, 0)
        root.setSpacing(48)

        # Header
        header_wrap = QWidget()
        header_outer = QVBoxLayout(header_wrap)
        header_outer.setContentsMargins(0, 0, 0, 0)
        header_outer.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(16)
        title_col = QVBoxLayout()
        title_col.setSpacing(6)
        title = QLabel("Evaluation")
        title.setObjectName("pageTitle")
        self.subtitle = QLabel("30 random 3-second clips per run")
        self.subtitle.setObjectName("muted")
        title_col.addWidget(title)
        title_col.addWidget(self.subtitle)

        self.btn_folder = QPushButton("Choose folder…")
        self.btn_folder.setAccessibleName("Choose recordings folder for evaluation")
        self.btn_folder.setCursor(Qt.PointingHandCursor)
        self.btn_folder.clicked.connect(self._on_choose_folder)

        self.clips_spin = QSpinBox()
        self.clips_spin.setRange(5, 500)
        self.clips_spin.setValue(30)
        self.clips_spin.setSuffix(" clips")
        self.clips_spin.setAccessibleName("Number of evaluation clips")
        self.clips_spin.valueChanged.connect(self._on_clips_changed)

        self.btn_run = QPushButton("Run test")
        self.btn_run.setObjectName("primary")
        self.btn_run.setAccessibleName("Run evaluation test")
        self.btn_run.setCursor(Qt.PointingHandCursor)
        self.btn_run.clicked.connect(self.runRequested.emit)

        header.addLayout(title_col, 1)
        header.addWidget(self.btn_folder, 0, Qt.AlignBottom)
        header.addWidget(self.clips_spin, 0, Qt.AlignBottom)
        header.addWidget(self.btn_run, 0, Qt.AlignBottom)
        header_outer.addLayout(header)

        # Running progress row (hidden when idle)
        self.progress_wrap = QWidget()
        p_layout = QHBoxLayout(self.progress_wrap)
        p_layout.setContentsMargins(0, 4, 0, 0)
        p_layout.setSpacing(14)
        self.progress_bar = ThinBar(height=6)
        self.progress_label = QLabel("0%")
        self.progress_label.setObjectName("monoMuted")
        p_layout.addWidget(self.progress_bar, 1)
        p_layout.addWidget(self.progress_label)
        self.progress_wrap.hide()
        header_outer.addWidget(self.progress_wrap)

        self.error_label = QLabel("")
        self.error_label.setObjectName("caption")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        header_outer.addWidget(self.error_label)

        root.addWidget(header_wrap)

        # Four stat blocks (32px mono)
        stats_row = QHBoxLayout()
        stats_row.setSpacing(40)
        self.stat_accuracy = StatBlock("Overall accuracy", "—", variant="evaluation", accent=True)
        self.stat_query = StatBlock("Mean query time", "—", variant="evaluation")
        self.stat_matching = StatBlock("Mean matching time", "—", variant="evaluation")
        self.stat_lookup = StatBlock("Mean hash lookup", "—", variant="evaluation")
        stats_row.addWidget(self.stat_accuracy)
        stats_row.addWidget(self.stat_query)
        stats_row.addWidget(self.stat_matching)
        stats_row.addWidget(self.stat_lookup)
        stats_row.addStretch(1)
        root.addLayout(stats_row)

        # Accuracy by noise level section
        bars_outer = QWidget()
        bars_outer_layout = QVBoxLayout(bars_outer)
        bars_outer_layout.setContentsMargins(0, 0, 0, 0)
        bars_outer_layout.setSpacing(0)
        bars_outer_layout.addWidget(hairline())

        bars_body = QWidget()
        bars_layout = QVBoxLayout(bars_body)
        bars_layout.setContentsMargins(0, 32, 0, 0)
        bars_layout.setSpacing(20)

        sec_lbl = QLabel("Accuracy by noise level")
        sec_lbl.setObjectName("muted14")
        bars_layout.addWidget(sec_lbl)

        self.rows_container = QVBoxLayout()
        self.rows_container.setSpacing(16)
        bars_layout.addLayout(self.rows_container)

        footnote = QLabel("Lower dB means louder noise")
        footnote.setObjectName("caption")
        bars_layout.addWidget(footnote)

        bars_outer_layout.addWidget(bars_body)
        root.addWidget(bars_outer)
        root.addStretch(1)

        self._populate_empty_rows()

    def _clear_rows(self) -> None:
        self._level_rows.clear()
        while self.rows_container.count():
            item = self.rows_container.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _populate_empty_rows(self) -> None:
        self._clear_rows()
        for name in DEFAULT_LEVELS:
            self._add_row(name, 0.0, "—")

    def _add_row(self, label_text: str, accuracy: float, pct_text: str) -> None:
        row_w = QWidget()
        row = QHBoxLayout(row_w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        lbl = QLabel(label_text)
        lbl.setObjectName("monoMuted")
        lbl.setFixedWidth(64)

        bar = ThinBar(height=8)
        bar.set_value(accuracy)

        pct = QLabel(pct_text)
        pct.setObjectName("monoRight")
        pct.setFixedWidth(52)
        pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        row.addWidget(lbl)
        row.addWidget(bar, 1)
        row.addWidget(pct)
        self.rows_container.addWidget(row_w)
        self._level_rows.append((lbl, bar, pct))

    def _on_choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose recordings folder")
        if folder:
            self._folder = folder
            self.subtitle.setText(f"{self.clips_spin.value()} random 3-second clips · {folder}")

    def _on_clips_changed(self, value: int) -> None:
        if self._folder:
            self.subtitle.setText(f"{value} random 3-second clips · {self._folder}")
        else:
            self.subtitle.setText(f"{value} random 3-second clips per run")

    def selected_folder(self) -> str | None:
        return self._folder

    def clip_count(self) -> int:
        return int(self.clips_spin.value())

    def set_running(self, busy: bool) -> None:
        self._running = busy
        self.btn_run.setEnabled(not busy)
        self.btn_folder.setEnabled(not busy)
        self.clips_spin.setEnabled(not busy)
        self.btn_run.setText("Running…" if busy else "Run test")
        if busy:
            self.error_label.hide()
            self.progress_bar.set_percent(0)
            self.progress_label.setText("0%")
            self.progress_wrap.show()
        else:
            self.progress_wrap.hide()

    def set_progress(self, percent: int, step_text: str) -> None:
        if not self._running:
            return
        pct = max(0, min(100, int(percent)))
        self.progress_bar.set_percent(pct)
        self.progress_label.setText(f"{pct}% · {step_text}" if step_text else f"{pct}%")

    def set_result(self, result: EvaluationResult) -> None:
        self.set_running(False)
        self.stat_accuracy.set_value(
            f"{result.overall_accuracy * 100:.1f}%" if result.overall_accuracy is not None else None
        )
        self.stat_query.set_value(
            f"{result.mean_query_time_s:.2f} s" if result.mean_query_time_s is not None else None
        )
        self.stat_matching.set_value(
            f"{result.mean_matching_time_ms:.1f} ms" if result.mean_matching_time_ms is not None else None
        )
        self.stat_lookup.set_value(
            f"{result.mean_hash_lookup_us:.1f} µs" if result.mean_hash_lookup_us is not None else None
        )
        self._clear_rows()
        for lvl in result.levels:
            self._add_row(lvl.label, lvl.accuracy, f"{lvl.accuracy * 100:.0f}%")

    def show_error(self, message: str) -> None:
        self.set_running(False)
        self.error_label.setText(message)
        self.error_label.show()
