"""StatBlock widget: large monospace metric paired with a muted caption."""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class StatBlock(QWidget):
    """Vertical pair of a mono numeric value and a 13px muted caption."""

    def __init__(self, caption: str, value: str = "—", variant: str = "identify", accent: bool = False, parent=None):
        super().__init__(parent)
        self._value_label = QLabel(value)
        if variant == "evaluation":
            self._value_label.setObjectName("statValueEvalAccent" if accent else "statValueEval")
        else:
            self._value_label.setObjectName("statValueIdentify")

        self._caption_label = QLabel(caption)
        self._caption_label.setObjectName("caption")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._value_label)
        layout.addWidget(self._caption_label)

    def set_value(self, text: str | None) -> None:
        if text is None:
            self.hide()
            return
        self._value_label.setText(text)
        self.show()
