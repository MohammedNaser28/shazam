"""gui/app.py — تشغيل الواجهة:  python main.py gui db.sqlite"""
import sys

from PySide6.QtWidgets import QApplication

from .backend import Backend
from .main_window import MainWindow
from .theme import QSS


def run(db_path=None):
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    window = MainWindow(Backend(db_path))
    window.show()
    return app.exec()
