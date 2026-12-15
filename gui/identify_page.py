"""gui/identify_page.py — شاشة Identify: اختيار ملف -> مقطع 3 ثواني -> تحليل -> نتيجة."""
import os

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider,
                               QProgressBar, QFileDialog, QStackedWidget, QMessageBox)

from .widgets import WaveformWidget, SpectrogramWidget, hline, label
from .workers import Worker

CLIP_SECONDS = 3.0
NO_NOISE = 31                  # أقصى قيمة للـ slider = بدون ضوضاء


def fmt_time(seconds):
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


class IdentifyPage(QWidget):
    def __init__(self, backend):
        super().__init__(); self.setObjectName("page")
        self.backend, self.samples, self.thread, self.worker = backend, None, None, None

        self.file_lbl = label("No file selected", "mono")
        self.win_lbl = label("", "muted")
        top = QHBoxLayout(); top.addWidget(self.file_lbl); top.addStretch(); top.addWidget(self.win_lbl)
        self.wave = WaveformWidget()

        self.btn_choose = QPushButton("Choose file"); self.btn_choose.clicked.connect(self.choose_file)
        self.start_lbl = label("Start 0.0 s", "muted")
        self.start = QSlider(Qt.Horizontal); self.start.setRange(0, 0); self.start.setEnabled(False)
        self.start.valueChanged.connect(self.on_start_changed)
        self.noise_lbl = label("No noise", "muted")
        self.noise = QSlider(Qt.Horizontal); self.noise.setRange(0, NO_NOISE); self.noise.setValue(NO_NOISE)
        self.noise.valueChanged.connect(self.on_noise_changed)
        self.btn_id = QPushButton("Identify"); self.btn_id.setObjectName("primary")
        self.btn_id.clicked.connect(self.begin); self.btn_id.setEnabled(False)

        row1 = QHBoxLayout(); row1.addWidget(self.btn_choose); row1.addWidget(self.start_lbl)
        row1.addWidget(self.start, 1)
        row2 = QHBoxLayout(); row2.addWidget(self.noise_lbl); row2.addWidget(self.noise, 1); row2.addWidget(self.btn_id)
        self.hint = label("", "muted")

        self.stack = QStackedWidget()
        self.stack.addWidget(self._empty_view())      # 0
        self.stack.addWidget(self._progress_view())   # 1
        self.stack.addWidget(self._result_view())     # 2

        root = QVBoxLayout(self); root.setSpacing(16)
        root.addLayout(top); root.addWidget(self.wave); root.addLayout(row1); root.addLayout(row2); root.addWidget(self.hint)
        root.addWidget(hline()); root.addWidget(self.stack, 1)
        self.refresh_state()

    # ---------- views ----------
    def _empty_view(self):
        w = QWidget(); l = QVBoxLayout(w); l.setAlignment(Qt.AlignCenter)
        t = label("No result yet", "big"); t.setStyleSheet("font-size:22px"); t.setAlignment(Qt.AlignCenter)
        s = label("Choose a file, pick a 3-second window, then press Identify.", "muted"); s.setAlignment(Qt.AlignCenter)
        l.addWidget(t); l.addWidget(s); return w

    def _progress_view(self):
        w = QWidget(); l = QVBoxLayout(w)
        self.p_title = label("Analyzing…", "accent")
        self.bar = QProgressBar(); self.bar.setRange(0, 0)             # شريط متحرك (مفيش نسبة)
        l.addWidget(self.p_title); l.addWidget(self.bar); l.addStretch(); return w

    def _result_view(self):
        w = QWidget(); l = QVBoxLayout(w)
        self.r_tag = label("Match", "accent")
        self.r_title = label("", "big"); self.r_title.setStyleSheet("font-size:28px")
        self.r_sub = label("", "muted")
        self.r_conf = label("", "big"); self.r_conf_s = label("confidence (votes / fingerprints)", "muted")
        left = QVBoxLayout(); left.addWidget(self.r_tag); left.addWidget(self.r_title); left.addWidget(self.r_sub)
        right = QVBoxLayout(); right.addWidget(self.r_conf, 0, Qt.AlignRight); right.addWidget(self.r_conf_s, 0, Qt.AlignRight)
        head = QHBoxLayout(); head.addLayout(left, 1); head.addLayout(right)
        self.spec = SpectrogramWidget()
        self.r_cap = label("Spectrogram of the clip. White dots are the peaks used to build hashes.", "muted")
        self.m_q, self.m_d, self.m_h = (label("", "mono") for _ in range(3))
        stats = QHBoxLayout()
        for val, cap in ((self.m_q, "Query processing"), (self.m_d, "Database matching"), (self.m_h, "Avg hash lookup")):
            col = QVBoxLayout(); col.addWidget(val); col.addWidget(label(cap, "muted")); stats.addLayout(col)
        stats.addStretch()
        self.btn_again = QPushButton("Search again"); self.btn_again.clicked.connect(self.reset)
        l.addLayout(head); l.addWidget(self.spec, 1); l.addWidget(self.r_cap)
        l.addWidget(hline()); l.addLayout(stats); l.addWidget(self.btn_again, 0, Qt.AlignLeft)
        return w

    # ---------- state ----------
    def refresh_state(self):
        ready = self.backend.ready
        self.hint.setText("" if ready else "No library loaded. Go to the Library tab to build or open one.")
        self.btn_id.setEnabled(ready and self.samples is not None)

    def on_start_changed(self, v):
        start = v / 10
        self.start_lbl.setText(f"Start {start:.1f} s")
        self.wave.set_window(start, CLIP_SECONDS)
        self.win_lbl.setText(f"{CLIP_SECONDS:g} s window · {fmt_time(start)} – {fmt_time(start + CLIP_SECONDS)}")

    def on_noise_changed(self, v):
        self.noise_lbl.setText("No noise" if v == NO_NOISE else f"Noise {v} dB (lower = louder)")

    # ---------- actions ----------
    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select audio file", "", "Audio (*.wav *.mp3)")
        if not path:
            return
        try:
            x = self.backend.load_audio(path)
        except Exception as e:                                    # نافذة "الملف مش صالح"
            QMessageBox.warning(self, "Invalid file", f"This file can't be used:\n{e}")
            return
        self.samples = x
        sr = self.backend.sr
        total = len(x) / sr
        self.file_lbl.setText(os.path.basename(path))
        self.wave.set_samples(x, sr, 0.0, CLIP_SECONDS)
        self.start.setRange(0, max(0, int((total - CLIP_SECONDS) * 10)))
        self.start.setEnabled(total > CLIP_SECONDS); self.start.setValue(0)
        self.on_start_changed(0)
        self.stack.setCurrentIndex(0); self.refresh_state()

    def begin(self):
        start = self.start.value() / 10
        noise = None if self.noise.value() == NO_NOISE else self.noise.value()
        self._clip = self.backend.make_clip(self.samples, start, noise, CLIP_SECONDS)
        self._lock(True); self.stack.setCurrentIndex(1)

        self.thread = QThread(); self.worker = Worker(lambda: self.backend.identify_and_analyze(self._clip))
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_done); self.worker.failed.connect(self.on_fail)
        for sig in (self.worker.finished, self.worker.failed):
            sig.connect(self.thread.quit)
        self.thread.start()

    def on_done(self, payload):
        result, spectrogram, peaks = payload
        self._lock(False)
        if result.matched:
            self.r_tag.setText("Match")
            self.r_title.setText(result.title)
            self.r_sub.setText(f"Track {result.track_id} of {self.backend.track_count()} · {result.votes} votes · "
                               f"clip starts at {fmt_time(result.offset_seconds)} in the recording")
        else:
            self.r_tag.setText("No match")
            self.r_title.setText("No match found")
            self.r_sub.setText(f"Not enough matching fingerprints ({result.votes} votes).")
        self.r_conf.setText(f"{result.confidence * 100:.0f}%")
        self.m_q.setText(f"{result.query_processing_seconds:.2f} s")
        self.m_d.setText(f"{result.database_matching_seconds * 1000:.1f} ms")
        self.m_h.setText(f"{result.avg_hash_lookup_seconds * 1e6:.2f} µs")
        if spectrogram is not None:
            self.spec.set_data(spectrogram, peaks)
        self.stack.setCurrentIndex(2)

    def on_fail(self, msg):
        self._lock(False); self.stack.setCurrentIndex(0)
        QMessageBox.critical(self, "Error", msg)

    def reset(self):
        self.stack.setCurrentIndex(0)

    def _lock(self, busy):
        for w in (self.btn_choose, self.noise, self.btn_id):
            w.setEnabled(not busy)
        self.start.setEnabled(not busy and self.samples is not None and len(self.samples) / self.backend.sr > CLIP_SECONDS)
        if not busy:
            self.refresh_state()
