"""Abstract backend contract for Sonar ID."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..models import AudioPreview, Params, SongInfo


class FingerprintBackend(QObject):
    """Contract between the PySide6 GUI and a fingerprinting backend."""

    progress = Signal(int, str)          # percent (0..100), step label
    build_item = Signal(int, int)        # current song index, total songs
    preview_loaded = Signal(object)      # AudioPreview
    identified = Signal(object)          # MatchResult, or None when nothing matches
    failed = Signal(str)
    library_changed = Signal()
    library_loading = Signal(bool)
    transfer_done = Signal(str)
    evaluation_done = Signal(object)     # EvaluationResult

    def load_preview(self, path: str) -> AudioPreview | None:
        """Load audio preview metadata/waveform for path and emit preview_loaded or failed."""
        raise NotImplementedError

    def identify(
        self,
        path: str,
        snr_db: int,
        params: Params,
        window: tuple[float, float] | None = None,
    ) -> None:
        """Identify the selected clip asynchronously and emit progress / identified / failed."""
        raise NotImplementedError

    def cancel(self) -> None:
        """Abort an in-progress identification or background operation if possible."""
        raise NotImplementedError

    def add_songs(self, paths: list[str], params: Params) -> None:
        """Add songs to the library asynchronously, emitting progress and library_changed."""
        raise NotImplementedError

    def open_library(self, db_path: str) -> None:
        """Open an existing fingerprint database asynchronously."""
        raise NotImplementedError

    def build_from_folder(self, folder: str, db_path: str | None = None) -> None:
        """Build a fingerprint database from all audio files in folder asynchronously."""
        raise NotImplementedError

    def export_library(self, out_path: str) -> None:
        """Export the current library database to a portable archive asynchronously."""
        raise NotImplementedError

    def import_library(self, export_path: str, db_path: str) -> None:
        """Import a library archive into db_path and open it asynchronously."""
        raise NotImplementedError

    def rebuild_library(self, params: Params) -> None:
        """Rebuild the library using updated audio processing params."""
        raise NotImplementedError

    def list_songs(self) -> list[SongInfo]:
        """Return songs currently in the library."""
        raise NotImplementedError

    def song_count(self) -> int:
        """Return total number of songs in the library."""
        return len(self.list_songs())

    def total_hashes(self) -> int | None:
        """Return total hash count across the library, or None if unavailable."""
        return None

    def run_evaluation(
        self,
        params: Params,
        folder: str | None = None,
        n_clips: int = 30,
    ) -> None:
        """Run evaluation asynchronously and emit progress / evaluation_done / failed."""
        raise NotImplementedError
