"""
gui/workers.py
الشغل التقيل (identify / build / evaluation) لازم يشتغل في Thread منفصل (QThread)
وإلا النافذة هتفضل "Not Responding". الـ Worker بينفذ function وبيبعت signals للـ GUI.
"""
from PySide6.QtCore import QObject, Signal, Slot


class Worker(QObject):
    progress = Signal(int, int, str)      # done, total, text
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, with_progress=False):
        super().__init__()
        self.fn, self.with_progress = fn, with_progress

    @Slot()
    def run(self):
        try:
            if self.with_progress:
                result = self.fn(lambda done, total, text="": self.progress.emit(done, total, str(text)))
            else:
                result = self.fn()
            self.finished.emit(result)
        except Exception as e:                      # noqa
            self.failed.emit(str(e))
