"""Application entrypoint, CLI parsing, and offscreen screenshot generator."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from PySide6.QtCore import QSettings, QStandardPaths, Qt
from PySide6.QtWidgets import QApplication

import gui
from .backend.logic_adapter import LogicBackend
from .backend.mock import MockBackend, make_sample_spectrogram, make_sample_waveform
from .models import EvaluationLevel, EvaluationResult, MatchResult, Params
from .theme import load_fonts, load_stylesheet
from .ui.main_window import MainWindow
from .ui.settings_dialog import SettingsDialog


def default_data_dir() -> Path:
    """Return a writable per-user application data directory for Sonar ID."""
    base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    root = Path(base) if base else (Path.home() / ".local" / "share")
    data_dir = root / "SonarID"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def resolve_default_db_path() -> str:
    """Choose the startup SQLite library path (remembered DB, local DB, or user data dir)."""
    saved = QSettings("SonarID", "SonarID").value("library/last_db_path", "")
    if isinstance(saved, str) and saved and os.path.isfile(saved):
        return saved
    if not getattr(sys, "frozen", False) and os.path.isfile("db.sqlite"):
        return "db.sqlite"
    return str(default_data_dir() / "db.sqlite")


def create_backend(name: str, db_path: str | None = "db.sqlite"):
    """Instantiate the requested backend ('logic' or 'mock')."""
    if name == "mock":
        return MockBackend()
    return LogicBackend(db_path=db_path)


def _render_screenshots(out_dir: Path) -> None:
    """Render all 6 screens with MockBackend to PNGs for visual comparison."""
    out_dir.mkdir(parents=True, exist_ok=True)
    backend = MockBackend()
    params = Params(sample_rate=44100, window_size=4096, hop_size=1024, min_confidence=70, show_timing=True)
    window = MainWindow(backend, params=params)
    window.resize(1100, 760)
    window.show()
    QApplication.processEvents()

    # 1. Identify: idle (with sample clip loaded)
    backend.load_preview("clip_017.wav")
    QApplication.processEvents()
    window.resize(1100, 700)
    QApplication.processEvents()
    window.grab().save(str(out_dir / "01_Main.png"))

    # 2. Identify: analyzing (68%, Step 3 of 4)
    window.identify_page.set_analyzing(True)
    window.identify_page.set_progress(68, "Step 3 of 4 · generating fingerprint")
    QApplication.processEvents()
    window.grab().save(str(out_dir / "02_Analyzing.png"))

    # 3. Identify: match found
    spec, peaks = make_sample_spectrogram()
    window.identify_page.show_result(
        MatchResult(
            title="Neon Harbor",
            track_index=23,
            track_count=50,
            offset_seconds=42.0,
            confidence=0.94,
            query_time_s=0.42,
            db_match_time_ms=18.0,
            avg_hash_lookup_us=0.6,
            spectrogram=spec,
            peaks=peaks,
            waveform=make_sample_waveform(96),
            window=(42.0, 45.0),
            matched=True,
        )
    )
    window.resize(1100, 980)
    QApplication.processEvents()
    window.grab().save(str(out_dir / "03_Match.png"))

    # 4. Library (with building fingerprints panel)
    window.switch_page(1)
    window.library_page.set_songs(backend.list_songs(), total_hashes=backend.total_hashes(), shown_count=8)
    window.library_page.set_building(True)
    window.library_page.set_build_item(31, 50)
    window.library_page.set_build_progress(62, "Step 3 of 4 · generating fingerprint (STFT, peaks, hashes)")
    window.resize(1100, 900)
    QApplication.processEvents()
    window.grab().save(str(out_dir / "04_Library.png"))

    # 5. Evaluation
    if gui.SHOW_EVALUATION:
        window.switch_page(2)
        window.evaluation_page.set_result(
            EvaluationResult(
                overall_accuracy=0.965,
                mean_query_time_s=0.44,
                mean_hash_lookup_us=0.6,
                levels=[
                    EvaluationLevel("Clean", 1.00),
                    EvaluationLevel("20 dB", 0.99),
                    EvaluationLevel("10 dB", 0.97),
                    EvaluationLevel("5 dB", 0.94),
                    EvaluationLevel("0 dB", 0.90),
                ],
            )
        )
        window.resize(1100, 760)
        QApplication.processEvents()
        window.grab().save(str(out_dir / "05_Evaluation.png"))

    # 6. Settings dialog
    dlg = SettingsDialog(params, window)
    dlg.setWindowFlags(Qt.Dialog)
    dlg.show()
    QApplication.processEvents()
    dlg.grab().save(str(out_dir / "06_Settings.png"))
    dlg.close()
    window.close()


def run(
    db_path: str | None = None,
    backend_name: str = "logic",
    screenshot_dir: str | None = None,
) -> int:
    """Launch the Sonar ID PySide6 application."""
    if screenshot_dir is not None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        backend_name = "mock"

    app = QApplication.instance() or QApplication(sys.argv)
    load_fonts(app)
    app.setStyleSheet(load_stylesheet())

    if screenshot_dir is not None:
        _render_screenshots(Path(screenshot_dir))
        return 0

    if db_path is None:
        db_path = resolve_default_db_path()

    backend = create_backend(backend_name, db_path=db_path)
    window = MainWindow(backend)
    window.show()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gui", description="Sonar ID audio fingerprinting GUI")
    parser.add_argument("--backend", choices=("logic", "mock"), default="logic")
    parser.add_argument("--db", default=None, help="Path to SQLite fingerprint database")
    parser.add_argument(
        "--screenshot",
        nargs="?",
        const="screenshots",
        default=None,
        help="Render all screens offscreen with MockBackend into directory",
    )
    args = parser.parse_args(argv)
    return run(db_path=args.db, backend_name=args.backend, screenshot_dir=args.screenshot)
