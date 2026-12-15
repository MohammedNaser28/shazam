"""gui/main_window.py — الشريط العلوي (Identify | Library | Evaluation) + الصفحات."""
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QStackedWidget, QButtonGroup)

from .identify_page import IdentifyPage
from .other_pages import LibraryPage, EvaluationPage
from .widgets import label


class MainWindow(QMainWindow):
    def __init__(self, backend):
        super().__init__(); self.setWindowTitle("Recitation Recognizer"); self.resize(1100, 820)
        self.backend = backend
        self.identify_page = IdentifyPage(backend)
        self.library_page = LibraryPage(backend, on_change=self.identify_page.refresh_state)
        self.pages = QStackedWidget()
        for p in (self.identify_page, self.library_page, EvaluationPage(backend)):
            self.pages.addWidget(p)

        title = label("Recitation Recognizer", "h1"); title.setStyleSheet("font-size:17px;font-weight:600")
        nav = QHBoxLayout(); nav.addWidget(title); nav.addStretch(); group = QButtonGroup(self)
        for i, name in enumerate(("Identify", "Library", "Evaluation")):
            b = QPushButton(name); b.setObjectName("nav"); b.setCheckable(True); b.setChecked(i == 0)
            b.clicked.connect(lambda _, i=i: self.pages.setCurrentIndex(i)); group.addButton(b); nav.addWidget(b)

        root = QWidget(); root.setObjectName("page"); l = QVBoxLayout(root)
        l.setContentsMargins(80, 24, 80, 24); l.setSpacing(24); l.addLayout(nav); l.addWidget(self.pages, 1)
        self.setCentralWidget(root)
