"""Identify page: file picker / drop target, draggable 3s waveform window, and 3 result states."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from logic.config import HOP_SIZE, SAMPLE_RATE

from ..models import AudioPreview, MatchResult, Params
from .widgets import SpectrogramWidget, StatBlock, ThinBar, WaveformWidget, format_mmss, hairline

AUDIO_FILTER = "Audio files (*.wav *.mp3 *.m4a *.flac *.ogg)"
CLIP_SECONDS = 3.0


class IdentifyPage(QWidget):
    """Identify screen with Idle, Analyzing, and Match states."""

    fileChosen = Signal(str)
    identifyRequested = Signal(str, int, tuple)
    cancelRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_path: str | None = None
        self._duration_s: float = 0.0
        self._window: tuple[float, float] = (0.0, CLIP_SECONDS)
        self._library_size: int = 0
        self._library_loading: bool = False
        self._params = Params()
        self._analyzing = False
        self._last_result: MatchResult | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 56, 0, 0)
        root.setSpacing(0)

        # Top section (always visible)
        top_section = QWidget()
        top_layout = QVBoxLayout(top_section)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(20)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.file_label = QLabel("No file selected")
        self.file_label.setObjectName("mono")
        self.window_label = QLabel("")
        self.window_label.setObjectName("muted14")
        meta_row.addWidget(self.file_label)
        meta_row.addStretch(1)
        meta_row.addWidget(self.window_label)

        self.waveform = WaveformWidget(n_bars=96)
        self.waveform.windowChanged.connect(self._on_waveform_window_changed)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(20)

        self.btn_choose = QPushButton("Choose file")
        self.btn_choose.setAccessibleName("Choose audio file")
        self.btn_choose.setCursor(Qt.PointingHandCursor)
        self.btn_choose.clicked.connect(self._open_file_dialog)

        noise_box = QHBoxLayout()
        noise_box.setSpacing(14)
        self.noise_box_lbl = QLabel("SNR 10 dB")
        self.noise_label = self.noise_box_lbl
        self.noise_label.setObjectName("muted14")
        self.noise_slider = QSlider(Qt.Horizontal)
        self.noise_slider.setRange(0, 40)
        self.noise_slider.setValue(10)
        self.noise_slider.setAccessibleName("SNR in dB (40 is clean)")
        self.noise_slider.valueChanged.connect(self._on_noise_changed)
        noise_box.addWidget(self.noise_label)
        noise_box.addWidget(self.noise_slider, 1)

        self.btn_identify = QPushButton("Identify")
        self.btn_identify.setObjectName("primary")
        self.btn_identify.setAccessibleName("Identify audio clip")
        self.btn_identify.setCursor(Qt.PointingHandCursor)
        self.btn_identify.setEnabled(False)
        self.btn_identify.clicked.connect(self._on_identify_clicked)

        controls_row.addWidget(self.btn_choose)
        controls_row.addLayout(noise_box, 1)
        controls_row.addWidget(self.btn_identify)

        self.inline_error = QLabel("")
        self.inline_error.setObjectName("caption")
        self.inline_error.setWordWrap(True)
        self.inline_error.hide()

        top_layout.addLayout(meta_row)
        top_layout.addWidget(self.waveform)
        top_layout.addLayout(controls_row)
        top_layout.addWidget(self.inline_error)

        root.addWidget(top_section)
        root.addSpacing(56)

        # Lower section (3 states)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_idle_view())
        self.stack.addWidget(self._build_analyzing_view())
        self.stack.addWidget(self._build_result_view())
        root.addWidget(self.stack, 1)

        # Explicit tab order
        self.setTabOrder(self.waveform, self.btn_choose)
        self.setTabOrder(self.btn_choose, self.noise_slider)
        self.setTabOrder(self.noise_slider, self.btn_identify)
        self.setTabOrder(self.btn_identify, self.btn_cancel)

        self._update_idle_copy()

    def _build_idle_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(hairline())

        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(0, 48, 0, 48)
        center_layout.setSpacing(8)

        title = QLabel("No result yet")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignHCenter)

        self.idle_subtitle = QLabel("Press Identify to match this clip against the 0-song library.")
        self.idle_subtitle.setObjectName("muted")
        self.idle_subtitle.setAlignment(Qt.AlignHCenter)
        self.idle_subtitle.setWordWrap(True)

        center_layout.addWidget(title)
        center_layout.addWidget(self.idle_subtitle)
        layout.addWidget(center)
        layout.addStretch(1)
        return page

    def _build_analyzing_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(hairline())

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 40, 0, 0)
        body_layout.setSpacing(20)

        tag = QLabel("Analyzing")
        tag.setObjectName("accentCaption")

        bar_row = QHBoxLayout()
        bar_row.setSpacing(16)
        self.progress_bar = ThinBar(height=6)
        self.progress_pct = QLabel("0%")
        self.progress_pct.setObjectName("mono")
        bar_row.addWidget(self.progress_bar, 1)
        bar_row.addWidget(self.progress_pct)

        self.step_label = QLabel("Step 1 of 4 · loading audio")
        self.step_label.setObjectName("muted")

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("textButton")
        self.btn_cancel.setAccessibleName("Cancel identification")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.cancelRequested.emit)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addStretch(1)

        body_layout.addWidget(tag)
        body_layout.addLayout(bar_row)
        body_layout.addWidget(self.step_label)
        body_layout.addLayout(btn_row)

        layout.addWidget(body)
        layout.addStretch(1)
        return page

    def _build_result_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(hairline())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 40, 0, 0)
        body_layout.setSpacing(0)

        head_row = QHBoxLayout()
        head_row.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(8)
        self.result_tag = QLabel("Match")
        self.result_tag.setObjectName("accentCaption")
        self.result_title = QLabel("Neon Harbor")
        self.result_title.setObjectName("resultTitle")
        self.result_title.setWordWrap(True)
        self.result_sub = QLabel("")
        self.result_sub.setObjectName("muted")
        left.addWidget(self.result_tag)
        left.addWidget(self.result_title)
        left.addWidget(self.result_sub)

        self.conf_box = QWidget()
        conf_layout = QVBoxLayout(self.conf_box)
        conf_layout.setContentsMargins(0, 0, 0, 0)
        conf_layout.setSpacing(2)
        self.conf_value = QLabel("94%")
        self.conf_value.setObjectName("confidenceValue")
        self.conf_value.setAlignment(Qt.AlignRight)
        self.conf_caption = QLabel("confidence")
        self.conf_caption.setObjectName("caption")
        self.conf_caption.setAlignment(Qt.AlignRight)
        conf_layout.addWidget(self.conf_value)
        conf_layout.addWidget(self.conf_caption)

        head_row.addLayout(left, 1)
        head_row.addWidget(self.conf_box, 0, Qt.AlignBottom | Qt.AlignRight)

        body_layout.addLayout(head_row)

        self.spec_section = QWidget()
        spec_layout = QVBoxLayout(self.spec_section)
        spec_layout.setContentsMargins(0, 40, 0, 0)
        spec_layout.setSpacing(12)
        self.spectrogram = SpectrogramWidget()
        self.spec_caption = QLabel("Spectrogram of the clip. White dots are the peaks used to build hashes.")
        self.spec_caption.setObjectName("caption")
        spec_layout.addWidget(self.spectrogram)
        spec_layout.addWidget(self.spec_caption)
        body_layout.addWidget(self.spec_section)

        self.hash_section = QWidget()
        hash_outer = QVBoxLayout(self.hash_section)
        hash_outer.setContentsMargins(0, 32, 0, 0)
        hash_outer.setSpacing(16)
        hash_outer.addWidget(hairline())

        hash_header = QHBoxLayout()
        hash_header.setSpacing(12)
        hash_title = QLabel("Generated fingerprints")
        hash_title.setObjectName("muted14")
        self.hash_summary = QLabel("")
        self.hash_summary.setObjectName("caption")
        hash_header.addWidget(hash_title)
        hash_header.addStretch(1)
        hash_header.addWidget(self.hash_summary)
        hash_outer.addLayout(hash_header)

        self.hash_grid = QGridLayout()
        self.hash_grid.setContentsMargins(0, 0, 0, 0)
        self.hash_grid.setHorizontalSpacing(24)
        self.hash_grid.setVerticalSpacing(6)
        for col, heading in enumerate(("Anchor", "Freq pair (f₁ → f₂)", "Δt", "Hash")):
            lbl = QLabel(heading)
            lbl.setObjectName("caption")
            self.hash_grid.addWidget(lbl, 0, col)
        self._hash_rows: list[tuple[QLabel, QLabel, QLabel, QLabel]] = []
        for row_idx in range(1, 9):
            cells = tuple(QLabel("") for _ in range(4))
            for col, cell in enumerate(cells):
                cell.setObjectName("mono" if col == 3 else "monoMuted")
                cell.hide()
                self.hash_grid.addWidget(cell, row_idx, col)
            self._hash_rows.append(cells)
        self.hash_grid.setColumnStretch(3, 1)
        hash_outer.addLayout(self.hash_grid)
        body_layout.addWidget(self.hash_section)

        self.timing_section = QWidget()
        timing_outer = QVBoxLayout(self.timing_section)
        timing_outer.setContentsMargins(0, 40, 0, 0)
        timing_outer.setSpacing(32)
        timing_outer.addWidget(hairline())

        stats_row = QHBoxLayout()
        stats_row.setSpacing(40)
        self.stat_query = StatBlock("Query processing", variant="identify")
        self.stat_db = StatBlock("Database matching", variant="identify")
        self.stat_hash = StatBlock("Avg hash lookup", variant="identify")
        stats_row.addWidget(self.stat_query)
        stats_row.addWidget(self.stat_db)
        stats_row.addWidget(self.stat_hash)
        stats_row.addStretch(1)
        timing_outer.addLayout(stats_row)
        body_layout.addWidget(self.timing_section)

        again_row = QHBoxLayout()
        again_row.setContentsMargins(0, 28, 0, 0)
        self.btn_search_again = QPushButton("Search again")
        self.btn_search_again.setAccessibleName("Search again")
        self.btn_search_again.setCursor(Qt.PointingHandCursor)
        self.btn_search_again.clicked.connect(self.show_idle)
        again_row.addWidget(self.btn_search_again)
        again_row.addStretch(1)
        body_layout.addLayout(again_row)
        body_layout.addStretch(1)

        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        return page

    def _open_file_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose audio file", "", AUDIO_FILTER)
        if path:
            self.fileChosen.emit(path)

    def _on_noise_changed(self, value: int) -> None:
        self.noise_label.setText("Clean (no noise)" if value >= 40 else f"SNR {value} dB")

    def _on_waveform_window_changed(self, start_s: float, end_s: float) -> None:
        self._window = (start_s, end_s)
        self.window_label.setText(f"3.0 s window · {format_mmss(start_s)} – {format_mmss(end_s)}")

    def _on_identify_clicked(self) -> None:
        if self._current_path:
            self.identifyRequested.emit(self._current_path, self.noise_slider.value(), self._window)

    def _update_idle_copy(self) -> None:
        if self._library_loading:
            self.idle_subtitle.setText("Loading database…")
        elif self._library_size > 0:
            self.idle_subtitle.setText(
                f"Press Identify to match this clip against the {self._library_size}-song library."
            )
        else:
            self.idle_subtitle.setText("Add songs in the Library tab to build the fingerprint index.")

    def set_library_loading(self, loading: bool) -> None:
        self._library_loading = bool(loading)
        self._update_idle_copy()
        self._sync_identify_button()

    def set_library_size(self, count: int) -> None:
        self._library_size = max(0, int(count))
        self._update_idle_copy()
        self._sync_identify_button()

    def set_params(self, params: Params) -> None:
        self._params = params
        if self.stack.currentIndex() == 2 and self._last_result is not None:
            self.show_result(self._last_result)

    def set_preview(self, preview: AudioPreview) -> None:
        self.inline_error.hide()
        self._current_path = preview.path
        self._duration_s = preview.duration_s
        self._window = preview.window
        self.file_label.setText(preview.filename)
        self.window_label.setText(
            f"3.0 s window · {format_mmss(preview.window[0])} – {format_mmss(preview.window[1])}"
        )
        self.waveform.set_data(preview.waveform, preview.duration_s, preview.window)
        self._last_result = None
        self.stack.setCurrentIndex(0)
        self._sync_identify_button()

    def show_error(self, message: str) -> None:
        self.set_analyzing(False)
        self.inline_error.setText(message)
        self.inline_error.show()

    def set_analyzing(self, busy: bool) -> None:
        self._analyzing = busy
        self.btn_choose.setEnabled(not busy)
        self.noise_label.setEnabled(not busy)
        self.noise_slider.setEnabled(not busy)
        self.waveform.set_interactive(not busy)
        if busy:
            self.inline_error.hide()
            self.btn_identify.setText("Analyzing…")
            self.btn_identify.setEnabled(False)
            self.progress_bar.set_percent(0)
            self.progress_pct.setText("0%")
            self.step_label.setText("Step 1 of 4 · loading audio")
            self.stack.setCurrentIndex(1)
        else:
            self.btn_identify.setText("Identify")
            self._sync_identify_button()

    def set_progress(self, percent: int, step_text: str) -> None:
        if not self._analyzing:
            return
        pct = max(0, min(100, int(percent)))
        self.progress_bar.set_percent(pct)
        self.progress_pct.setText(f"{pct}%")
        self.step_label.setText(step_text)

    def show_idle(self) -> None:
        self.set_analyzing(False)
        self.stack.setCurrentIndex(0)

    def show_result(self, result: MatchResult | None) -> None:
        self._last_result = result
        self.set_analyzing(False)

        if result is None:
            self.result_tag.setText("No match")
            self.result_title.setText("No confident match")
            self.result_sub.setText("No matching song found in the library.")
            self.conf_box.hide()
            self.spec_section.hide()
            self.hash_section.hide()
            self.timing_section.hide()
            self.stack.setCurrentIndex(2)
            return

        if result.waveform is not None:
            self.waveform.set_data(result.waveform, self._duration_s or 221.0, result.window)

        below_threshold = (
            result.confidence is not None
            and result.confidence * 100.0 < float(self._params.min_confidence)
        )
        is_match = bool(result.matched and result.title and not below_threshold)

        if is_match:
            self.result_tag.setText("Match")
            self.result_title.setText(result.title or "")
            track_part = (
                f"Track {result.track_index} of {result.track_count}"
                if result.track_index is not None
                else f"{result.track_count} tracks"
            )
            parts = [track_part]
            if result.offset_seconds is not None:
                parts.append(f"clip starts at {format_mmss(result.offset_seconds)}")
            if result.votes is not None:
                parts.append(f"{result.votes} votes")
            self.result_sub.setText(" · ".join(parts))
        else:
            self.result_tag.setText("No match")
            self.result_title.setText("No confident match")
            if below_threshold and result.confidence is not None:
                self.result_sub.setText(
                    f"Best candidate fell below the {self._params.min_confidence}% minimum confidence."
                )
            else:
                self.result_sub.setText("No matching song found in the library.")

        if result.confidence is not None:
            self.conf_value.setText(f"{result.confidence * 100:.0f}%")
            self.conf_box.show()
        else:
            self.conf_box.hide()

        if result.spectrogram is not None:
            self.spectrogram.set_data(result.spectrogram, result.peaks)
            if result.peak_count is not None and result.fingerprint_count is not None:
                self.spec_caption.setText(
                    f"Spectrogram of the clip · {result.peak_count} peaks detected (white dots) · "
                    f"{result.fingerprint_count} hashes generated."
                )
            elif result.peaks is not None:
                self.spec_caption.setText(
                    f"Spectrogram of the clip · {len(result.peaks)} peaks detected (white dots)."
                )
            else:
                self.spec_caption.setText(
                    "Spectrogram of the clip. White dots are the peaks used to build hashes."
                )
            self.spec_section.show()
        else:
            self.spectrogram.clear()
            self.spec_section.hide()

        samples = list(result.sample_fingerprints or [])[:8]
        if samples:
            total_fps = (
                result.fingerprint_count
                if result.fingerprint_count is not None
                else len(samples)
            )
            self.hash_summary.setText(f"Showing {len(samples)} of {total_fps}")
            frame_step_s = HOP_SIZE / float(SAMPLE_RATE)
            for idx, row_cells in enumerate(self._hash_rows):
                if idx < len(samples):
                    fp = samples[idx]
                    anchor_s = fp.anchor_frame * frame_step_s
                    dt_ms = fp.dt * frame_step_s * 1000.0
                    row_cells[0].setText(f"frame {fp.anchor_frame} ({anchor_s:.2f} s)")
                    row_cells[1].setText(f"bin {fp.f1} → {fp.f2}")
                    row_cells[2].setText(f"{fp.dt} frames ({dt_ms:.0f} ms)")
                    row_cells[3].setText(f"0x{fp.hash_key:08X} ({fp.hash_key})")
                    for cell in row_cells:
                        cell.show()
                else:
                    for cell in row_cells:
                        cell.hide()
            self.hash_section.show()
        else:
            for row_cells in self._hash_rows:
                for cell in row_cells:
                    cell.hide()
            self.hash_section.hide()

        has_timing = (
            self._params.show_timing
            and any(
                v is not None
                for v in (result.query_time_s, result.db_match_time_ms, result.avg_hash_lookup_us)
            )
        )
        if has_timing:
            self.stat_query.set_value(
                f"{result.query_time_s:.2f} s" if result.query_time_s is not None else None
            )
            self.stat_db.set_value(
                f"{result.db_match_time_ms:.0f} ms" if result.db_match_time_ms is not None else None
            )
            self.stat_hash.set_value(
                f"{result.avg_hash_lookup_us:.1f} µs" if result.avg_hash_lookup_us is not None else None
            )
            self.timing_section.show()
        else:
            self.timing_section.hide()

        self.stack.setCurrentIndex(2)

    def _sync_identify_button(self) -> None:
        if self._analyzing:
            self.btn_identify.setEnabled(False)
            return
        self.btn_identify.setEnabled(self._current_path is not None and self._library_size > 0)
