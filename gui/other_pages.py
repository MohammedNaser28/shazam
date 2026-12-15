"""gui/other_pages.py — Library و Evaluation."""
import os

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QProgressBar, QTableWidget,
                               QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QSpinBox)

from .widgets import hline, label
from .workers import Worker


def _start_worker(owner, fn, with_progress, on_progress, on_done, on_fail):
    owner.thread = QThread(); owner.worker = Worker(fn, with_progress)
    owner.worker.moveToThread(owner.thread); owner.thread.started.connect(owner.worker.run)
    if on_progress:
        owner.worker.progress.connect(on_progress)
    owner.worker.finished.connect(on_done); owner.worker.failed.connect(on_fail)
    for sig in (owner.worker.finished, owner.worker.failed):
        sig.connect(owner.thread.quit)
    owner.thread.start()


class LibraryPage(QWidget):
    def __init__(self, backend, on_change=None):
        super().__init__(); self.setObjectName("page"); self.backend, self.on_change = backend, on_change
        self.sub = label("", "muted")
        self.btn_open = QPushButton("Open library…"); self.btn_open.clicked.connect(self.open_library)
        self.btn_build = QPushButton("Build library…"); self.btn_build.setObjectName("primary")
        self.btn_build.clicked.connect(self.build_library)
        head = QHBoxLayout(); col = QVBoxLayout(); col.addWidget(label("Library", "h1")); col.addWidget(self.sub)
        head.addLayout(col, 1); head.addWidget(self.btn_open, 0, Qt.AlignTop); head.addWidget(self.btn_build, 0, Qt.AlignTop)
        self.prog = QProgressBar(); self.prog.hide(); self.prog_lbl = label("", "muted"); self.prog_lbl.hide()
        self.table = QTableWidget(0, 2); self.table.setHorizontalHeaderLabels(["#", "Title"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().hide(); self.table.setShowGrid(False)
        l = QVBoxLayout(self); l.setSpacing(16); l.addLayout(head); l.addWidget(hline())
        l.addWidget(self.prog); l.addWidget(self.prog_lbl); l.addWidget(self.table)
        self.refresh()

    def refresh(self):
        rows = self.backend.library_rows()
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                self.table.setItem(r, c, QTableWidgetItem(str(v)))
        where = f" · {os.path.basename(self.backend.db_path)}" if self.backend.db_path else ""
        self.sub.setText(f"{len(rows)} tracks{where}" if rows else "No library loaded")
        if self.on_change:
            self.on_change()

    def open_library(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open library", "", "SQLite (*.sqlite *.db)")
        if not path:
            return
        try:
            self.backend.open(path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not open this library:\n{e}")
            return
        self.refresh()

    def build_library(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder with the recordings (WAV / MP3)")
        if not folder:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Save the new library as", "db.sqlite", "SQLite (*.sqlite)")
        if not out:
            return
        self._busy(True)
        _start_worker(self, lambda progress: self.backend.build(folder, out, progress), True,
                      self.on_progress, self.on_built, self.on_fail)

    def on_progress(self, done, total, name):
        self.prog.setRange(0, total); self.prog.setValue(done); self.prog_lbl.setText(f"[{done}/{total}] {name}")

    def on_built(self, _n):
        self._busy(False); self.refresh()

    def on_fail(self, msg):
        self._busy(False); QMessageBox.critical(self, "Error", msg)

    def _busy(self, busy):
        for w in (self.btn_open, self.btn_build):
            w.setEnabled(not busy)
        self.prog.setVisible(busy); self.prog_lbl.setVisible(busy)
        if busy:
            self.prog.setValue(0)


class EvaluationPage(QWidget):
    def __init__(self, backend):
        super().__init__(); self.setObjectName("page"); self.backend, self.folder = backend, None
        self.btn_folder = QPushButton("Choose recordings folder"); self.btn_folder.clicked.connect(self.choose_folder)
        self.clips = QSpinBox(); self.clips.setRange(5, 500); self.clips.setValue(30)
        self.run = QPushButton("Run test"); self.run.setObjectName("primary"); self.run.clicked.connect(self.start)
        self.run.setEnabled(False)
        head = QHBoxLayout(); col = QVBoxLayout(); col.addWidget(label("Evaluation", "h1"))
        self.folder_lbl = label("Choose the same folder the library was built from.", "muted"); col.addWidget(self.folder_lbl)
        head.addLayout(col, 1); head.addWidget(self.btn_folder, 0, Qt.AlignTop)
        head.addWidget(label("clips", "muted"), 0, Qt.AlignTop); head.addWidget(self.clips, 0, Qt.AlignTop)
        head.addWidget(self.run, 0, Qt.AlignTop)

        self.kpis = {}
        stats = QHBoxLayout()
        for key, cap in (("acc", "Overall accuracy"), ("q", "Mean query time"), ("m", "Mean matching time"), ("h", "Mean hash lookup")):
            v = label("—", "big"); v.setStyleSheet("font-size:28px")
            if key == "acc":
                v.setObjectName("accent")
            self.kpis[key] = v
            k = QVBoxLayout(); k.addWidget(v); k.addWidget(label(cap, "muted")); stats.addLayout(k)
        stats.addStretch()
        self.bars_box = QVBoxLayout()
        self.prog = QProgressBar(); self.prog.hide()
        l = QVBoxLayout(self); l.setSpacing(16); l.addLayout(head); l.addLayout(stats); l.addWidget(hline())
        l.addWidget(self.prog); l.addWidget(label("Accuracy by noise level (lower dB means louder noise)", "muted"))
        l.addLayout(self.bars_box); l.addStretch()

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder with the recordings")
        if folder:
            self.folder = folder; self.folder_lbl.setText(folder); self.run.setEnabled(True)

    def start(self):
        self.run.setEnabled(False); self.prog.show(); self.prog.setRange(0, 0)
        n = self.clips.value()
        _start_worker(self, lambda progress: self.backend.run_evaluation(self.folder, n, progress), True,
                      self.on_progress, self.done, self.fail)

    def on_progress(self, i, n, _text):
        self.prog.setRange(0, n); self.prog.setValue(i)

    def fail(self, msg):
        self.run.setEnabled(True); self.prog.hide(); QMessageBox.critical(self, "Error", msg)

    def done(self, table):
        self.run.setEnabled(True); self.prog.hide()
        total = sum(r["clips"] for r in table) or 1
        weighted = lambda key: sum(r[key] * r["clips"] for r in table) / total
        self.kpis["acc"].setText(f"{weighted('accuracy') * 100:.1f}%")
        self.kpis["q"].setText(f"{weighted('avg_query_s'):.2f} s")
        self.kpis["m"].setText(f"{weighted('avg_matching_s') * 1000:.1f} ms")
        self.kpis["h"].setText(f"{weighted('avg_lookup_s') * 1e6:.1f} µs")
        while self.bars_box.count():                                    # نمسح الصفوف القديمة
            item = self.bars_box.takeAt(0)
            if item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w: w.deleteLater()
        for r in table:
            row = QHBoxLayout(); b = QProgressBar(); b.setRange(0, 100); b.setTextVisible(False)
            b.setValue(int(r["accuracy"] * 100))
            row.addWidget(label(r["noise"], "mono"), 1); row.addWidget(b, 8)
            row.addWidget(label(f"{r['accuracy'] * 100:.0f}%  ({r['clips']} clips)", "mono"), 2)
            self.bars_box.addLayout(row)
