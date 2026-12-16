"""Design tokens, bundled font loader, and QSS stylesheet loader for Sonar ID."""
from __future__ import annotations

from pathlib import Path
import sys
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

# Design tokens
BG_WINDOW = "#0B0B0C"
BG_PANEL = "#111113"
TEXT_PRIMARY = "#EDEDED"
TEXT_MUTED = "#8A8A8F"
TEXT_DISABLED = "#5C5C61"
DIVIDER = "#1E1E21"
CONTROL_BORDER = "#2A2A2E"
ACCENT = "#3DD6C6"
ACCENT_HOVER = "#57DFD1"
TEXT_ON_ACCENT = "#0B0B0C"
WAVEFORM_INACTIVE = "#2A2A2E"

CONTENT_MAX_WIDTH = 920
SIDE_PADDING = 24
WINDOW_DEFAULT_SIZE = (1100, 760)
WINDOW_MIN_SIZE = (760, 600)

_ROOT_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ASSETS_DIR = _ROOT_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
QSS_PATH = ASSETS_DIR / "style.qss"

UI_FONT_FAMILY = "Inter"
MONO_FONT_FAMILY = "JetBrains Mono"


def load_fonts(app: QApplication) -> tuple[str, str]:
    """Load bundled Inter and JetBrains Mono fonts via QFontDatabase with safe fallbacks."""
    loaded_ui = None
    loaded_mono = None
    if FONTS_DIR.is_dir():
        for font_file in sorted(FONTS_DIR.glob("*.ttf")):
            font_id = QFontDatabase.addApplicationFont(str(font_file))
            if font_id < 0:
                continue
            for family in QFontDatabase.applicationFontFamilies(font_id):
                low = family.lower()
                if "inter" in low and loaded_ui is None:
                    loaded_ui = family
                elif "jetbrains" in low and loaded_mono is None:
                    loaded_mono = family

    ui_family = loaded_ui or ("Inter" if "Inter" in QFontDatabase.families() else app.font().family())
    mono_family = loaded_mono or (
        "JetBrains Mono" if "JetBrains Mono" in QFontDatabase.families() else "monospace"
    )
    default_font = QFont(ui_family)
    default_font.setPixelSize(15)
    app.setFont(default_font)
    return ui_family, mono_family


def load_stylesheet() -> str:
    """Read assets/style.qss from disk and resolve asset icon paths."""
    if QSS_PATH.is_file():
        qss = QSS_PATH.read_text(encoding="utf-8")
        icons_dir = (ASSETS_DIR / "icons").as_posix()
        return qss.replace("{{ICONS_DIR}}", icons_dir)
    return ""
