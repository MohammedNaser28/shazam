"""Library page: header, build progress panel, headerless 56px song list, and rebuild notice."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, QStandardPaths, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from ..models import SongInfo
from ..theme import DIVIDER, MONO_FONT_FAMILY, TEXT_MUTED, TEXT_PRIMARY, UI_FONT_FAMILY
from .identify_page import AUDIO_FILTER
from .widgets import ThinBar, format_hashes, format_mmss, hairline


class SongListModel(QAbstractListModel):
    """Lightweight model backing the song list view."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._songs: list[SongInfo] = []

    def set_songs(self, songs: list[SongInfo]) -> None:
        self.beginResetModel()
        self._songs = list(songs)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._songs)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._songs)):
            return None
        song = self._songs[index.row()]
        if role == Qt.UserRole:
            return song
        if role == Qt.DisplayRole:
            return song.title
        return None


class SongRowDelegate(QStyledItemDelegate):
    """Paints a minimalist 56px song row with 1px top hairline and no grid/headers."""

    ROW_HEIGHT = 56

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mono_font = QFont(MONO_FONT_FAMILY)
        self._mono_font.setPixelSize(13)
        self._title_font = QFont(UI_FONT_FAMILY)
        self._title_font.setPixelSize(16)

    def sizeHint(self, option, index) -> QSize:
        return QSize(option.rect.width(), self.ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        song: SongInfo | None = index.data(Qt.UserRole)
        if song is None:
            return

        painter.save()
        rect: QRect = option.rect

        # 1px top hairline
        painter.setPen(QPen(QColor(DIVIDER), 1))
        painter.drawLine(rect.left(), rect.top(), rect.right(), rect.top())

        x = rect.left()
        right = rect.right() - 12
        top = rect.top()
        h = rect.height()

        # Index column (28px, mono muted)
        painter.setFont(self._mono_font)
        painter.setPen(QColor(TEXT_MUTED))
        idx_rect = QRect(x, top, 28, h)
        painter.drawText(idx_rect, Qt.AlignVCenter | Qt.AlignLeft, f"{song.n:02d}")
        x += 28 + 20

        # Hash count column (72px, right-aligned, mono muted)
        hashes_w = 72
        hashes_rect = QRect(right - hashes_w, top, hashes_w, h)
        if song.hash_count is not None:
            painter.drawText(hashes_rect, Qt.AlignVCenter | Qt.AlignRight, format_hashes(song.hash_count))

        # Length column (56px, mono muted)
        len_w = 56
        len_rect = QRect(right - hashes_w - 20 - len_w, top, len_w, h)
        if song.length is not None:
            painter.drawText(len_rect, Qt.AlignVCenter | Qt.AlignLeft, format_mmss(song.length))

        # Title column (16px primary, stretches)
        title_right = len_rect.left() - 20
        title_w = max(40, title_right - x)
        title_rect = QRect(x, top, title_w, h)
        painter.setFont(self._title_font)
        painter.setPen(QColor(TEXT_PRIMARY))
        elided = QFontMetrics(self._title_font).elidedText(song.title, Qt.ElideRight, title_w)
        painter.drawText(title_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)

        painter.restore()


class LibraryPage(QWidget):
    """Library screen: song list, add songs, build progress panel, and rebuild notice."""

    addSongsRequested = Signal(list)
    openLibraryRequested = Signal(str)
    buildFolderRequested = Signal(str, str)
    backupDatabaseRequested = Signal(str)
    restoreDatabaseRequested = Signal(str)
    rebuildRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._songs: list[SongInfo] = []
        self._total_hashes: int | None = None
        self._db_name: str | None = None
        self._db_path: str | None = None
        self._building = False
        self._loading = False
        self._needs_rebuild = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 40, 0, 0)
        root.setSpacing(0)

        # Header
        header = QHBoxLayout()
        header.setSpacing(16)
        title_col = QVBoxLayout()
        title_col.setSpacing(6)
        title = QLabel("Library")
        title.setObjectName("pageTitle")
        self.subtitle = QLabel("0 songs")
        self.subtitle.setObjectName("muted")
        title_col.addWidget(title)
        title_col.addWidget(self.subtitle)

        self.btn_open = QPushButton("Open…")
        self.btn_open.setAccessibleName("Open existing library database")
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.clicked.connect(self._on_open_clicked)

        self.btn_backup = QPushButton("Backup Database…")
        self.btn_backup.setAccessibleName("Back up library database to SQLite file")
        self.btn_backup.setCursor(Qt.PointingHandCursor)
        self.btn_backup.setEnabled(False)
        self.btn_backup.clicked.connect(self._on_backup_clicked)

        self.btn_restore = QPushButton("Restore Database…")
        self.btn_restore.setAccessibleName("Restore library database from SQLite backup")
        self.btn_restore.setCursor(Qt.PointingHandCursor)
        self.btn_restore.clicked.connect(self._on_restore_clicked)

        self.btn_build_folder = QPushButton("Build folder…")
        self.btn_build_folder.setAccessibleName("Build library from folder")
        self.btn_build_folder.setCursor(Qt.PointingHandCursor)
        self.btn_build_folder.clicked.connect(self._on_build_folder_clicked)

        self.btn_add = QPushButton("Add songs")
        self.btn_add.setAccessibleName("Add songs to library")
        self.btn_add.setCursor(Qt.PointingHandCursor)
        self.btn_add.clicked.connect(self._on_add_clicked)

        header.addLayout(title_col, 1)
        header.addWidget(self.btn_open, 0, Qt.AlignBottom)
        header.addWidget(self.btn_backup, 0, Qt.AlignBottom)
        header.addWidget(self.btn_restore, 0, Qt.AlignBottom)
        header.addWidget(self.btn_build_folder, 0, Qt.AlignBottom)
        header.addWidget(self.btn_add, 0, Qt.AlignBottom)
        root.addLayout(header)

        # One-line muted rebuild notice (shown when audio processing settings change)
        self.rebuild_notice = QWidget()
        notice_layout = QHBoxLayout(self.rebuild_notice)
        notice_layout.setContentsMargins(0, 16, 0, 0)
        notice_layout.setSpacing(12)
        self.rebuild_label = QLabel(
            "Audio processing settings changed — rebuild the library to apply."
        )
        self.rebuild_label.setObjectName("caption")
        self.btn_rebuild = QPushButton("Rebuild")
        self.btn_rebuild.setObjectName("textButton")
        self.btn_rebuild.setAccessibleName("Rebuild library")
        self.btn_rebuild.setCursor(Qt.PointingHandCursor)
        self.btn_rebuild.clicked.connect(self.rebuildRequested.emit)
        notice_layout.addWidget(self.rebuild_label)
        notice_layout.addWidget(self.btn_rebuild)
        notice_layout.addStretch(1)
        self.rebuild_notice.hide()
        root.addWidget(self.rebuild_notice)

        # Inline status & error notices
        self.status_label = QLabel("")
        self.status_label.setObjectName("accentCaption")
        self.status_label.setWordWrap(True)
        self.status_label.hide()
        root.addWidget(self.status_label)

        self.error_label = QLabel("")
        self.error_label.setObjectName("caption")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        root.addWidget(self.error_label)

        root.addSpacing(40)

        # Build panel (hidden when idle)
        self.build_panel = QWidget()
        build_outer = QVBoxLayout(self.build_panel)
        build_outer.setContentsMargins(0, 0, 0, 40)
        build_outer.setSpacing(0)
        build_outer.addWidget(hairline())

        build_inner = QWidget()
        build_layout = QVBoxLayout(build_inner)
        build_layout.setContentsMargins(0, 20, 0, 20)
        build_layout.setSpacing(14)

        b_top = QHBoxLayout()
        b_top.setSpacing(8)
        b_tag = QLabel("Building fingerprints")
        b_tag.setObjectName("accentCaption")
        self.build_song_lbl = QLabel("Song 0 of 0")
        self.build_song_lbl.setObjectName("monoMuted")
        b_top.addWidget(b_tag)
        b_top.addStretch(1)
        b_top.addWidget(self.build_song_lbl)

        b_bar = QHBoxLayout()
        b_bar.setSpacing(16)
        self.build_bar = ThinBar(height=6)
        self.build_pct = QLabel("0%")
        self.build_pct.setObjectName("mono")
        b_bar.addWidget(self.build_bar, 1)
        b_bar.addWidget(self.build_pct)

        self.build_step = QLabel("Step 1 of 4 · loading audio")
        self.build_step.setObjectName("muted14")

        build_layout.addLayout(b_top)
        build_layout.addLayout(b_bar)
        build_layout.addWidget(self.build_step)
        build_outer.addWidget(build_inner)
        build_outer.addWidget(hairline())
        self.build_panel.hide()
        root.addWidget(self.build_panel)

        # Content stack: empty prompt vs song list
        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(self._build_empty_view())
        self.content_stack.addWidget(self._build_list_view())
        root.addWidget(self.content_stack, 1)

        self.setTabOrder(self.btn_add, self.btn_rebuild)
        self.setTabOrder(self.btn_rebuild, self.song_list)

    def _build_empty_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(hairline())

        center = QWidget()
        c_layout = QVBoxLayout(center)
        c_layout.setContentsMargins(0, 56, 0, 56)
        c_layout.setSpacing(10)
        c_layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Library is empty")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignCenter)

        sub = QLabel("Add songs to extract peaks and build the fingerprint index.")
        sub.setObjectName("muted")
        sub.setAlignment(Qt.AlignCenter)

        empty_btns = QHBoxLayout()
        empty_btns.setSpacing(12)

        self.btn_open_empty = QPushButton("Open library…")
        self.btn_open_empty.setAccessibleName("Open existing library database")
        self.btn_open_empty.setCursor(Qt.PointingHandCursor)
        self.btn_open_empty.clicked.connect(self._on_open_clicked)

        self.btn_restore_empty = QPushButton("Restore Database…")
        self.btn_restore_empty.setAccessibleName("Restore library database from SQLite backup")
        self.btn_restore_empty.setCursor(Qt.PointingHandCursor)
        self.btn_restore_empty.clicked.connect(self._on_restore_clicked)

        self.btn_add_empty = QPushButton("Add songs")
        self.btn_add_empty.setAccessibleName("Add songs to empty library")
        self.btn_add_empty.setCursor(Qt.PointingHandCursor)
        self.btn_add_empty.clicked.connect(self._on_add_clicked)

        empty_btns.addWidget(self.btn_open_empty)
        empty_btns.addWidget(self.btn_restore_empty)
        empty_btns.addWidget(self.btn_add_empty)

        c_layout.addWidget(title)
        c_layout.addWidget(sub)
        c_layout.addSpacing(8)
        c_layout.addLayout(empty_btns)
        layout.addWidget(center)
        layout.addStretch(1)
        return w

    def _build_list_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.song_model = SongListModel(self)
        self.song_list = QListView()
        self.song_list.setObjectName("songList")
        self.song_list.setModel(self.song_model)
        self.song_list.setItemDelegate(SongRowDelegate(self.song_list))
        self.song_list.setSelectionMode(QListView.NoSelection)
        self.song_list.setUniformItemSizes(True)
        self.song_list.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.song_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.song_list.setAccessibleName("Indexed songs list")

        self.footer_wrap = QWidget()
        footer_layout = QVBoxLayout(self.footer_wrap)
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(16)
        footer_layout.addWidget(hairline())
        self.footer_label = QLabel("Showing 0 of 0")
        self.footer_label.setObjectName("caption")
        footer_layout.addWidget(self.footer_label)

        layout.addWidget(self.song_list, 1)
        layout.addWidget(self.footer_wrap)
        return w

    def _on_add_clicked(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Add songs to library", "", AUDIO_FILTER)
        if paths:
            self.addSongsRequested.emit(paths)

    def _on_open_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open library database", "", "SQLite (*.sqlite *.db)"
        )
        if path:
            self.openLibraryRequested.emit(path)

    @staticmethod
    def _default_save_db_path() -> str:
        if not getattr(sys, "frozen", False):
            return "db.sqlite"
        base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
        data_dir = (Path(base) if base else (Path.home() / ".local" / "share")) / "SonarID"
        data_dir.mkdir(parents=True, exist_ok=True)
        return str(data_dir / "db.sqlite")

    def _on_build_folder_clicked(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select folder with audio files")
        if not folder:
            return
        db_path, _ = QFileDialog.getSaveFileName(
            self, "Save library database as", self._default_save_db_path(), "SQLite (*.sqlite *.db)"
        )
        if db_path:
            self.buildFolderRequested.emit(folder, db_path)

    def _default_backup_path(self) -> str:
        stem = Path(self._db_name).stem if self._db_name else "db"
        filename = f"{stem}_backup_{date.today().isoformat()}.sqlite"
        if getattr(sys, "frozen", False):
            docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
            return str((Path(docs) if docs else Path.home()) / filename)
        if self._db_path:
            return str(Path(self._db_path).resolve().parent / filename)
        return filename

    def _on_backup_clicked(self) -> None:
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Backup database", self._default_backup_path(), "SQLite (*.sqlite *.db)"
        )
        if not out_path:
            return
        if self._db_path:
            from logic.database.database import _same_file_path

            if _same_file_path(out_path, self._db_path):
                self.show_error("Backup destination cannot overwrite the currently opened database.")
                return
        self.status_label.hide()
        self.error_label.hide()
        self.backupDatabaseRequested.emit(out_path)

    def _on_restore_clicked(self) -> None:
        backup_path, _ = QFileDialog.getOpenFileName(
            self, "Restore database from backup", "", "SQLite (*.sqlite *.db)"
        )
        if not backup_path:
            return
        reply = QMessageBox.question(
            self,
            "Restore Database",
            f"Replace the currently opened library database with '{Path(backup_path).name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self.status_label.hide()
        self.error_label.hide()
        self.restoreDatabaseRequested.emit(backup_path)

    def _sync_buttons(self) -> None:
        enabled = not (self._loading or self._building)
        for btn in (
            self.btn_open,
            self.btn_restore,
            self.btn_build_folder,
            self.btn_add,
            self.btn_open_empty,
            self.btn_restore_empty,
            self.btn_add_empty,
            self.btn_rebuild,
        ):
            btn.setEnabled(enabled)
        self.btn_backup.setEnabled(enabled and (len(self._songs) > 0 or bool(self._db_name)))

    def _update_subtitle(self) -> None:
        if self._loading:
            self.subtitle.setText("Loading database…")
            return
        n = len(self._songs)
        base = "1 song" if n == 1 else f"{n} songs"
        if self._total_hashes is not None and n > 0:
            self.subtitle.setText(f"{base} · {format_hashes(self._total_hashes)} hashes")
        elif self._db_name and n > 0:
            self.subtitle.setText(f"{base} · {self._db_name}")
        else:
            self.subtitle.setText(base)

    def set_loading(self, busy: bool) -> None:
        self._loading = bool(busy)
        self._sync_buttons()
        self._update_subtitle()

    def set_songs(
        self,
        songs: list[SongInfo],
        total_hashes: int | None = None,
        shown_count: int | None = None,
        db_name: str | None = None,
        db_path: str | None = None,
    ) -> None:
        self._songs = list(songs)
        self._total_hashes = total_hashes
        self._db_name = db_name
        self._db_path = db_path
        n = len(self._songs)

        self._update_subtitle()
        self._sync_buttons()

        self.song_model.set_songs(self._songs)
        shown = n if shown_count is None else min(n, shown_count)
        self.footer_label.setText(f"Showing {shown} of {n}")
        self.content_stack.setCurrentIndex(1 if n > 0 else 0)

    def set_needs_rebuild(self, needed: bool) -> None:
        self._needs_rebuild = needed and len(self._songs) > 0
        self.rebuild_notice.setVisible(self._needs_rebuild and not self._building)

    def set_building(self, busy: bool) -> None:
        self._building = busy
        self._sync_buttons()
        if busy:
            self.status_label.hide()
            self.error_label.hide()
            self.rebuild_notice.hide()
            self.build_song_lbl.setText("Song 0 of 0")
            self.build_bar.set_percent(0)
            self.build_pct.setText("0%")
            self.build_step.setText("Step 1 of 4 · loading audio")
            self.build_panel.show()
        else:
            self.build_panel.hide()
            self.rebuild_notice.setVisible(self._needs_rebuild and len(self._songs) > 0)

    def set_build_item(self, current: int, total: int) -> None:
        self.build_song_lbl.setText(f"Song {current} of {total}")

    def set_build_progress(self, percent: int, step_text: str) -> None:
        if not self._building:
            return
        pct = max(0, min(100, int(percent)))
        self.build_bar.set_percent(pct)
        self.build_pct.setText(f"{pct}%")
        self.build_step.setText(step_text)

    def show_status(self, message: str) -> None:
        self.error_label.hide()
        self.status_label.setText(message)
        self.status_label.show()

    def show_error(self, message: str) -> None:
        self.set_building(False)
        self.status_label.hide()
        if "WinError 32" in message or "being used by another process" in message:
            message = (
                "Database file is in use by another process — "
                "close any program using it and try again."
            )
        self.error_label.setText(message)
        self.error_label.show()
