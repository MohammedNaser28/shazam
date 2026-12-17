"""Main window controller wiring TopBar, pages, backend signals, drag-and-drop, and Settings."""
from __future__ import annotations

from pathlib import Path
import os
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

import gui
from ..backend.base import FingerprintBackend
from ..models import Params
from ..theme import CONTENT_MAX_WIDTH, SIDE_PADDING, WINDOW_DEFAULT_SIZE, WINDOW_MIN_SIZE
from .evaluation_page import EvaluationPage
from .identify_page import IdentifyPage
from .library_page import LibraryPage
from .settings_dialog import SettingsDialog
from .top_bar import TopBar

_AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}


class MainWindow(QMainWindow):
    """Application controller owning state, navigation, and backend signal routing."""

    def __init__(self, backend: FingerprintBackend, params: Params | None = None, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.params = params or SettingsDialog.load_params()
        self._active_op: str | None = None

        self.setWindowTitle("Sonar ID")
        self.resize(*WINDOW_DEFAULT_SIZE)
        self.setMinimumSize(*WINDOW_MIN_SIZE)
        self.setAcceptDrops(True)

        # Centered fluid column (max-width 920px, 24px side padding, 64px bottom padding)
        root = QWidget()
        root.setObjectName("rootWindow")
        root.setFocusPolicy(Qt.ClickFocus)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(SIDE_PADDING, 0, SIDE_PADDING, 0)
        outer.setSpacing(0)
        outer.setAlignment(Qt.AlignHCenter)

        column = QWidget()
        column.setObjectName("pageContainer")
        column.setMaximumWidth(CONTENT_MAX_WIDTH)
        column.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        col_layout = QVBoxLayout(column)
        col_layout.setContentsMargins(0, 0, 0, 64)
        col_layout.setSpacing(0)

        self.top_bar = TopBar()
        self.pages = QStackedWidget()
        self.identify_page = IdentifyPage()
        self.library_page = LibraryPage()
        self.evaluation_page = EvaluationPage()

        self.pages.addWidget(self.identify_page)
        self.pages.addWidget(self.library_page)
        if gui.SHOW_EVALUATION:
            self.pages.addWidget(self.evaluation_page)

        col_layout.addWidget(self.top_bar)
        col_layout.addWidget(self.pages, 1)
        outer.addWidget(column)
        self.setCentralWidget(root)

        self._wire_signals()
        self.identify_page.set_params(self.params)
        self.refresh_library()
        if getattr(self.backend, "is_loading", False):
            self._on_library_loading(True)
        root.setFocus(Qt.OtherFocusReason)

    def _wire_signals(self) -> None:
        self.top_bar.pageSelected.connect(self.switch_page)
        self.top_bar.settingsClicked.connect(self.open_settings)

        # Page actions -> controller
        self.identify_page.fileChosen.connect(self._on_file_chosen)
        self.identify_page.identifyRequested.connect(self._on_identify_requested)
        self.identify_page.cancelRequested.connect(self._on_cancel_requested)

        self.library_page.addSongsRequested.connect(self._on_add_songs_requested)
        self.library_page.openLibraryRequested.connect(self._on_open_library_requested)
        self.library_page.buildFolderRequested.connect(self._on_build_folder_requested)
        self.library_page.backupDatabaseRequested.connect(self._on_backup_database_requested)
        self.library_page.restoreDatabaseRequested.connect(self._on_restore_database_requested)
        self.library_page.rebuildRequested.connect(self._on_rebuild_requested)

        self.evaluation_page.runRequested.connect(self._on_run_evaluation)

        # Backend signals -> active view
        self.backend.preview_loaded.connect(self.identify_page.set_preview)
        self.backend.progress.connect(self._on_backend_progress)
        self.backend.build_item.connect(self.library_page.set_build_item)
        self.backend.identified.connect(self._on_identified)
        self.backend.library_changed.connect(self._on_library_changed)
        self.backend.library_loading.connect(self._on_library_loading)
        self.backend.backup_done.connect(self._on_backup_done)
        self.backend.evaluation_done.connect(self._on_evaluation_done)
        self.backend.failed.connect(self._on_backend_failed)

    def switch_page(self, index: int) -> None:
        if not (0 <= index < self.pages.count()):
            return
        self.top_bar.set_current_index(index)
        self.pages.setCurrentIndex(index)

    def refresh_library(self) -> None:
        songs = self.backend.list_songs()
        db_path = getattr(self.backend, "db_path", None)
        db_name = Path(db_path).name if db_path else None
        self.library_page.set_songs(
            songs,
            total_hashes=self.backend.total_hashes(),
            db_name=db_name,
            db_path=db_path,
        )
        self.identify_page.set_library_size(len(songs))

    def _on_file_chosen(self, path: str) -> None:
        self.backend.load_preview(path)

    def _on_identify_requested(self, path: str, snr_db: int, window: tuple[float, float]) -> None:
        self._active_op = "identify"
        self.identify_page.set_analyzing(True)
        self.backend.identify(path, snr_db, self.params, window=window)

    def _on_cancel_requested(self) -> None:
        self.backend.cancel()
        self._active_op = None
        self.identify_page.show_idle()

    def _on_add_songs_requested(self, paths: list[str]) -> None:
        self._active_op = "build"
        self.library_page.set_building(True)
        self.backend.add_songs(paths, self.params)

    def _on_open_library_requested(self, db_path: str) -> None:
        self._active_op = "library"
        self.backend.open_library(db_path)

    def _on_build_folder_requested(self, folder: str, db_path: str) -> None:
        self._active_op = "build"
        self.library_page.set_building(True)
        self.backend.build_from_folder(folder, db_path)

    def _on_backup_database_requested(self, out_path: str) -> None:
        self._active_op = "library"
        self.backend.backup_database(out_path)

    def _on_restore_database_requested(self, backup_path: str) -> None:
        self._active_op = "library"
        self.backend.restore_database(backup_path)

    def _on_library_loading(self, loading: bool) -> None:
        self.library_page.set_loading(loading)
        self.identify_page.set_library_loading(loading)

    def _on_rebuild_requested(self) -> None:
        self._active_op = "build"
        self.library_page.set_building(True)
        self.backend.rebuild_library(self.params)

    def _on_run_evaluation(self) -> None:
        self._active_op = "eval"
        self.evaluation_page.set_running(True)
        self.backend.run_evaluation(
            self.params,
            folder=self.evaluation_page.selected_folder(),
            n_clips=self.evaluation_page.clip_count(),
        )

    def _on_backend_progress(self, percent: int, step_text: str) -> None:
        if self._active_op == "identify":
            self.identify_page.set_progress(percent, step_text)
        elif self._active_op == "build":
            self.library_page.set_build_progress(percent, step_text)
        elif self._active_op == "eval":
            self.evaluation_page.set_progress(percent, step_text)

    def _on_identified(self, result) -> None:
        if self._active_op == "identify":
            self._active_op = None
        self.identify_page.show_result(result)

    def _on_library_changed(self) -> None:
        if self._active_op == "build":
            self._active_op = None
            self.library_page.set_building(False)
            self.library_page.set_needs_rebuild(False)
        elif self._active_op == "library":
            self._active_op = None
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            db_path = getattr(self.backend, "db_path", None)
            if db_path and os.path.isfile(db_path):
                QSettings("SonarID", "SonarID").setValue(
                    "library/last_db_path", os.path.abspath(db_path)
                )
        self.refresh_library()

    def _on_backup_done(self, message: str) -> None:
        if self._active_op == "library":
            self._active_op = None
        self.library_page.show_status(message)

    def _on_evaluation_done(self, result) -> None:
        if self._active_op == "eval":
            self._active_op = None
        self.evaluation_page.set_result(result)

    def _on_backend_failed(self, message: str) -> None:
        op = self._active_op
        self._active_op = None
        if op in ("build", "library"):
            self.library_page.show_error(message)
        elif op == "eval":
            self.evaluation_page.show_error(message)
        else:
            self.identify_page.show_error(message)

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.params, self)
        dlg.paramsSaved.connect(self._on_params_saved)
        dlg.exec()

    def _on_params_saved(self, new_params: Params, audio_changed: bool) -> None:
        self.params = new_params
        self.identify_page.set_params(new_params)
        if audio_changed:
            self.library_page.set_needs_rebuild(True)

    # Drag-and-drop audio anywhere on window
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in _AUDIO_EXTS:
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            if url.isLocalFile():
                local = url.toLocalFile()
                if Path(local).suffix.lower() in _AUDIO_EXTS:
                    self.switch_page(0)
                    self.backend.load_preview(local)
                    event.acceptProposedAction()
                    return
        event.ignore()

    def closeEvent(self, event) -> None:
        shutdown = getattr(self.backend, "shutdown", None)
        if callable(shutdown):
            shutdown()
        super().closeEvent(event)
