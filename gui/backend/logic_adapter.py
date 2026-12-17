"""LogicBackend: wraps existing logic/ DSP & recognition pipeline without modifying logic/."""
from __future__ import annotations

import atexit
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import tempfile
import threading
import time
import numpy as np
from PySide6.QtCore import QObject, Signal

from logic.config import QUERY_SECONDS, SAMPLE_RATE

from ..models import (
    AudioPreview,
    EvaluationLevel,
    EvaluationResult,
    FingerprintSample,
    MatchResult,
    Params,
    SongInfo,
)
from .base import FingerprintBackend

CLIP_SECONDS = QUERY_SECONDS
WAVEFORM_BARS = 96
_TMP_PREFIXES = ("shazam_preview_", "shazam_identify_", "shazam_build_", "shazam_eval_", "shazam_wav_")
_ACTIVE_TMP_DIRS: set[str] = set()
_ACTIVE_TMP_LOCK = threading.Lock()


def _tmp_root() -> str:
    env_dir = os.environ.get("SHAZAM_TMPDIR")
    root = env_dir if env_dir else tempfile.gettempdir()
    try:
        os.makedirs(root, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(
            f"Could not create temporary directory '{root}': {exc}"
        ) from exc
    return root


def _make_tmp_dir(prefix: str) -> str:
    root = _tmp_root()
    try:
        path = tempfile.mkdtemp(prefix=prefix, dir=root)
    except OSError as exc:
        raise RuntimeError(
            f"Could not create temporary directory under '{root}': {exc}"
        ) from exc
    with _ACTIVE_TMP_LOCK:
        _ACTIVE_TMP_DIRS.add(path)
    return path


def _cleanup_stale_tmp() -> None:
    roots = {tempfile.gettempdir()}
    env_dir = os.environ.get("SHAZAM_TMPDIR")
    if env_dir:
        roots.add(env_dir)
    with _ACTIVE_TMP_LOCK:
        active = set(_ACTIVE_TMP_DIRS)
    for root in roots:
        try:
            entries = os.listdir(root)
        except OSError:
            continue
        for name in entries:
            if name.startswith(_TMP_PREFIXES):
                full = os.path.join(root, name)
                if full not in active and os.path.isdir(full):
                    shutil.rmtree(full, ignore_errors=True)


@contextmanager
def _managed_tmp_dir(prefix: str):
    path = _make_tmp_dir(prefix)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
        with _ACTIVE_TMP_LOCK:
            _ACTIVE_TMP_DIRS.discard(path)


def _cleanup_all_active_tmp() -> None:
    with _ACTIVE_TMP_LOCK:
        paths = list(_ACTIVE_TMP_DIRS)
        _ACTIVE_TMP_DIRS.clear()
    for path in paths:
        shutil.rmtree(path, ignore_errors=True)


atexit.register(_cleanup_all_active_tmp)


def _friendly_db_error(exc: Exception) -> str:
    msg = str(exc)
    if (
        isinstance(exc, PermissionError)
        or getattr(exc, "winerror", None) == 32
        or "WinError 32" in msg
    ):
        return (
            "Database file is in use by another process — "
            "close any program using it and try again."
        )
    return msg


def _remove_with_retry(path: str, retries: int = 5, delay: float = 0.1) -> None:
    for attempt in range(retries):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(delay)


def _downsample_waveform(samples: np.ndarray, n_bars: int = WAVEFORM_BARS) -> np.ndarray | None:
    arr = np.asarray(samples, dtype=np.float64)
    if arr.ndim != 1 or len(arr) < n_bars:
        return None
    step = len(arr) // n_bars
    if step <= 0:
        return None
    trimmed = arr[: step * n_bars].reshape(n_bars, step)
    bars = np.abs(trimmed).max(axis=1)
    peak = float(bars.max())
    if peak > 0:
        bars = bars / peak
    return np.clip(bars, 0.05, 1.0)


class _Bridge(QObject):
    """Thread-safe signal bridge from background worker thread to Qt main thread."""

    progress = Signal(int, str)
    build_item = Signal(int, int)
    preview_loaded = Signal(object)
    identified = Signal(object)
    failed = Signal(str)
    library_changed = Signal()
    library_loading = Signal(bool)
    backup_done = Signal(str)
    evaluation_done = Signal(object)


class LogicBackend(FingerprintBackend):
    """Adapter wrapping logic/ calls off the UI thread."""

    def __init__(self, db_path: str | None = "db.sqlite", parent=None):
        super().__init__(parent)
        self.db_path = db_path
        self._index = None
        self._database = None
        self._songs_cache: list[SongInfo] = []
        self._songs_folder: str | None = None
        self._song_paths: list[str] | None = None
        self._cached_path: str | None = None
        self._cached_samples: np.ndarray | None = None
        self._cached_waveform: np.ndarray | None = None
        self._cached_sr: int = int(SAMPLE_RATE)
        self._loading_db: bool = False
        self._cancel_event = threading.Event()
        _cleanup_stale_tmp()
        # Single-worker executor keeps SQLite connections thread-affine.
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="shazam-logic")

        self._bridge = _Bridge()
        self._bridge.progress.connect(self.progress)
        self._bridge.build_item.connect(self.build_item)
        self._bridge.preview_loaded.connect(self.preview_loaded)
        self._bridge.identified.connect(self.identified)
        self._bridge.failed.connect(self.failed)
        self._bridge.library_changed.connect(self.library_changed)
        self._bridge.library_loading.connect(self.library_loading)
        self._bridge.backup_done.connect(self.backup_done)
        self._bridge.evaluation_done.connect(self.evaluation_done)

        if self.db_path and os.path.exists(self.db_path):
            self._loading_db = True
            self._submit(self._open_db_task, self.db_path)

    @property
    def is_loading(self) -> bool:
        return self._loading_db

    def _submit(self, fn, *args) -> Future:
        return self._pool.submit(fn, *args)

    def _close_database(self) -> None:
        if self._database is not None:
            close_fn = getattr(self._database, "close", None)
            if callable(close_fn):
                try:
                    close_fn()
                except Exception:
                    pass
            else:
                db_inner = getattr(self._database, "db", None)
                if db_inner is not None and hasattr(db_inner, "close"):
                    try:
                        db_inner.close()
                    except Exception:
                        pass
            self._database = None

    def _reopen_previous_db(self, prev_db_path: str | None) -> None:
        if not prev_db_path or not os.path.isfile(prev_db_path):
            return
        try:
            from logic.recognition.pipeline import load_database

            index, database = load_database(prev_db_path)
            self.db_path = prev_db_path
            self._index = index
            self._database = database
        except Exception:
            pass

    def _open_db_task(self, db_path: str) -> None:
        self._loading_db = True
        self._bridge.library_loading.emit(True)
        prev_db_path = self.db_path
        try:
            from logic.recognition.pipeline import load_database

            self._close_database()
            index, database = load_database(db_path)
            self.db_path = db_path
            self._index = index
            self._database = database
            db_inner = getattr(database, "db", None)
            if db_inner is not None and hasattr(db_inner, "select_recitations"):
                self._song_paths = [
                    os.path.abspath(row[4])
                    for row in db_inner.select_recitations()
                    if row[4] and os.path.isfile(row[4])
                ]
            self._songs_cache = self._read_songs_locked()
            self._bridge.library_changed.emit()
        except Exception as exc:
            self._reopen_previous_db(prev_db_path)
            self._bridge.failed.emit(f"Could not open library: {_friendly_db_error(exc)}")
        finally:
            self._loading_db = False
            self._bridge.library_loading.emit(False)

    def _read_songs_locked(self) -> list[SongInfo]:
        if self._database is None:
            return []
        db_inner = getattr(self._database, "db", None)
        if db_inner is not None and hasattr(db_inner, "select_recitations"):
            rows = []
            for rid, _num, surah_name, reciter, _path in db_inner.select_recitations():
                title = f"{surah_name} - {reciter}" if reciter else str(surah_name)
                rows.append(SongInfo(n=int(rid), title=title, length=None, hash_count=None))
            rows.sort(key=lambda s: s.n)
            return rows
        count = int(self._database.count())
        rows = []
        for track_id in range(1, count + 1):
            title = self._database.get_title(track_id)
            if title is not None:
                rows.append(SongInfo(n=track_id, title=str(title), length=None, hash_count=None))
        return rows

    def load_preview(self, path: str) -> AudioPreview | None:
        if not path:
            self._bridge.failed.emit("No file selected.")
            return None
        self._submit(self._load_preview_task, path)
        return None

    def _load_preview_task(self, path: str) -> None:
        try:
            from logic.audio.preprocessing import load_and_preprocess
            from logic.config import SAMPLE_RATE

            with _managed_tmp_dir("shazam_preview_") as tmp_dir:
                sr, preprocessed = load_and_preprocess(
                    path, target_sr=int(SAMPLE_RATE), wav_dir=tmp_dir
                )
            samples = np.asarray(preprocessed, dtype=np.float64)
            sr = int(sr)
            duration_s = len(samples) / sr if sr > 0 else 0.0
            if duration_s < CLIP_SECONDS:
                self._bridge.failed.emit(
                    f"Clip is shorter than {CLIP_SECONDS:g} s ({duration_s:.1f} s)."
                )
                return
            bars = _downsample_waveform(samples, WAVEFORM_BARS)
            self._cached_path = path
            self._cached_samples = samples
            self._cached_waveform = bars
            self._cached_sr = sr
            preview = AudioPreview(
                path=path,
                filename=os.path.basename(path),
                duration_s=duration_s,
                waveform=bars,
                window=(0.0, CLIP_SECONDS),
            )
            self._bridge.preview_loaded.emit(preview)
        except Exception as exc:
            self._bridge.failed.emit(str(exc))

    def identify(
        self,
        path: str,
        snr_db: int,
        params: Params,
        window: tuple[float, float] | None = None,
    ) -> None:
        self._cancel_event.clear()
        self._submit(self._identify_task, path, snr_db, params, window)

    def _identify_task(
        self,
        path: str,
        snr_db: int,
        params: Params,
        window: tuple[float, float] | None,
    ) -> None:
        try:
            from logic.audio.preprocessing import load_and_preprocess
            from logic.config import SAMPLE_RATE
            from logic.dsp import stft
            from logic.fingerprint.extractor import find_peaks
            from logic.fingerprint.generator import create_fingerprints
            from logic.recognition.matcher import MatchResult as LogicMatchResult, match
            from logic.recognition.pipeline import add_noise

            if self._database is None or self._index is None or self._database.count() == 0:
                self._bridge.failed.emit("Library is empty. Add songs before identifying.")
                return

            self._bridge.progress.emit(15, "Step 1 of 4 · loading & preprocessing audio")
            if self._cancel_event.is_set():
                return

            if self._cached_path == path and self._cached_samples is not None:
                samples = self._cached_samples
                sr = self._cached_sr
                bars = self._cached_waveform
            else:
                with _managed_tmp_dir("shazam_identify_") as tmp_dir:
                    sr, preprocessed = load_and_preprocess(
                        path, target_sr=int(SAMPLE_RATE), wav_dir=tmp_dir
                    )
                samples = np.asarray(preprocessed, dtype=np.float64)
                sr = int(sr)
                bars = _downsample_waveform(samples, WAVEFORM_BARS)

            win_start, win_end = window or (0.0, CLIP_SECONDS)
            s_idx = max(0, int(win_start * sr))
            e_idx = s_idx + int(CLIP_SECONDS * sr)
            clip = samples[s_idx:e_idx]
            if len(clip) < int(CLIP_SECONDS * sr):
                self._bridge.failed.emit("The clip is too short: it must be at least 3 seconds.")
                return

            if snr_db is not None and snr_db < 40:
                clip = add_noise(clip, snr_db, np.random.default_rng())

            if self._cancel_event.is_set():
                return
            self._bridge.progress.emit(45, "Step 2 of 4 · processing (FFT / STFT)")

            query_start = time.perf_counter()
            self._index.reset_timing()

            spec = stft(clip)
            if self._cancel_event.is_set():
                return
            self._bridge.progress.emit(70, "Step 3 of 4 · picking peaks & generating hashes")

            peaks = find_peaks(spec)
            fingerprints = create_fingerprints(peaks)
            if self._cancel_event.is_set():
                return
            self._bridge.progress.emit(90, "Step 4 of 4 · searching for a match")

            if not fingerprints:
                res = LogicMatchResult(False, None, None, 0, 0.0, None)
            else:
                res = match(fingerprints, self._index, self._database)
            query_time_s = time.perf_counter() - query_start

            if self._cancel_event.is_set():
                return
            self._bridge.progress.emit(100, "Step 4 of 4 · searching for a match")

            track_count = int(self._database.count())
            db_ms = (
                res.database_matching_seconds * 1000.0
                if getattr(res, "database_matching_seconds", None) is not None
                else None
            )
            avg_us = (
                res.avg_hash_lookup_seconds * 1e6
                if getattr(res, "avg_hash_lookup_seconds", None) is not None
                else None
            )
            peak_coords = [(int(p.frame), int(p.freq_bin)) for p in peaks]
            sample_fps = [
                FingerprintSample(
                    anchor_frame=int(fp.anchor_frame),
                    f1=(int(fp.hash_key) >> 22) & 0x3FF,
                    f2=(int(fp.hash_key) >> 12) & 0x3FF,
                    dt=int(fp.hash_key) & 0xFFF,
                    hash_key=int(fp.hash_key),
                )
                for fp in fingerprints[:8]
            ]
            mapped = MatchResult(
                title=res.title,
                track_index=res.track_id,
                track_count=track_count,
                offset_seconds=res.offset_seconds,
                confidence=res.confidence,
                query_time_s=query_time_s,
                db_match_time_ms=db_ms,
                avg_hash_lookup_us=avg_us,
                spectrogram=spec.T,
                peaks=peak_coords,
                waveform=bars,
                window=(win_start, win_end),
                matched=bool(res.matched),
                votes=int(res.votes),
                peak_count=len(peaks),
                fingerprint_count=len(fingerprints),
                sample_fingerprints=sample_fps,
            )
            self._bridge.identified.emit(mapped)
        except Exception as exc:
            if not self._cancel_event.is_set():
                self._bridge.failed.emit(str(exc))

    def cancel(self) -> None:
        self._cancel_event.set()

    def add_songs(self, paths: list[str], params: Params) -> None:
        if not paths:
            return
        self._cancel_event.clear()
        self._submit(self._build_from_paths_task, list(paths), False)

    def open_library(self, db_path: str) -> None:
        if not db_path:
            return
        self._cancel_event.clear()
        self._loading_db = True
        self._bridge.library_loading.emit(True)
        self._submit(self._open_db_task, db_path)

    def build_from_folder(self, folder: str, db_path: str | None = None) -> None:
        if not folder or not os.path.isdir(folder):
            self._bridge.failed.emit("Selected recordings folder does not exist.")
            return
        files = sorted(
            os.path.join(folder, f)
            for f in os.listdir(folder)
            if f.lower().endswith((".wav", ".mp3"))
        )
        if not files:
            self._bridge.failed.emit("No .wav or .mp3 files found in the selected folder.")
            return
        self._cancel_event.clear()
        self._submit(self._build_from_paths_task, files, False, db_path)

    def backup_database(self, out_path: str) -> None:
        if not out_path:
            return
        self._submit(self._backup_task, out_path)

    def _backup_task(self, out_path: str) -> None:
        try:
            from logic.database.database import backup_sqlite_database

            if not self.db_path or (not os.path.isfile(self.db_path) and self._database is None):
                self._bridge.failed.emit("No library database is open to back up.")
                return
            db_inner = getattr(self._database, "db", None)
            source_conn = getattr(db_inner, "conn", None)
            backup_sqlite_database(self.db_path, out_path, source_conn=source_conn)
            self._bridge.backup_done.emit(f"Backup saved to {os.path.basename(out_path)}")
        except Exception as exc:
            self._bridge.failed.emit(_friendly_db_error(exc))

    def restore_database(self, backup_path: str, db_path: str | None = None) -> None:
        if not backup_path:
            return
        self._loading_db = True
        self._bridge.library_loading.emit(True)
        self._submit(self._restore_task, backup_path, db_path)

    def _restore_task(self, backup_path: str, db_path: str | None = None) -> None:
        prev_db_path = self.db_path
        target_path = db_path or self.db_path or "db.sqlite"
        try:
            from logic.database.database import (
                _same_file_path,
                restore_sqlite_database,
                validate_sqlite_backup,
            )

            validate_sqlite_backup(backup_path)
            if _same_file_path(backup_path, target_path):
                raise ValueError("Selected backup file is already the active database.")

            self._close_database()
            restore_sqlite_database(backup_path, target_path)
            self._open_db_task(target_path)
            if self._database is not None:
                self._bridge.backup_done.emit(
                    f"Restored library from {os.path.basename(backup_path)}"
                )
        except Exception as exc:
            if self._database is None:
                self._reopen_previous_db(prev_db_path)
            self._loading_db = False
            self._bridge.library_loading.emit(False)
            self._bridge.failed.emit(_friendly_db_error(exc))

    def rebuild_library(self, params: Params) -> None:
        if self._song_paths:
            self._cancel_event.clear()
            self._submit(self._build_from_paths_task, list(self._song_paths), True)
            return
        if not self._songs_folder or not os.path.isdir(self._songs_folder):
            self._bridge.failed.emit("Original songs folder is unknown; use Add songs to rebuild.")
            return
        self.build_from_folder(self._songs_folder)

    def _build_from_paths_task(
        self, paths: list[str], replace: bool = False, db_path: str | None = None
    ) -> None:
        prev_song_paths = self._song_paths
        prev_songs_folder = self._songs_folder
        try:
            _tmp_root()
            abs_paths = [os.path.abspath(p) for p in paths]
            if replace or not self._song_paths:
                self._song_paths = list(dict.fromkeys(abs_paths))
            else:
                seen = set(self._song_paths)
                for p in abs_paths:
                    if p not in seen:
                        self._song_paths.append(p)
                        seen.add(p)
            parents = {os.path.dirname(p) for p in self._song_paths}
            self._songs_folder = next(iter(parents)) if len(parents) == 1 else None
            self._index_files_task(abs_paths, replace=replace, target_db_path=db_path)
        except Exception as exc:
            self._song_paths = prev_song_paths
            self._songs_folder = prev_songs_folder
            self._bridge.failed.emit(_friendly_db_error(exc))

    def _build_from_folder_task(
        self, folder: str, cleanup: bool = False, replace: bool = True
    ) -> None:
        try:
            files = [
                os.path.join(folder, f)
                for f in sorted(os.listdir(folder))
                if f.lower().endswith((".wav", ".mp3"))
            ]
            self._index_files_task(files, replace=replace)
        except Exception as exc:
            self._bridge.failed.emit(str(exc))
        finally:
            if cleanup and os.path.exists(folder):
                shutil.rmtree(folder, ignore_errors=True)
                with _ACTIVE_TMP_LOCK:
                    _ACTIVE_TMP_DIRS.discard(folder)

    def _index_files_task(
        self, files: list[str], replace: bool, target_db_path: str | None = None
    ) -> None:
        database = None
        prev_db_path = self.db_path
        db_path = target_db_path or self.db_path or "db.sqlite"
        try:
            from logic.audio.preprocessing import load_and_preprocess
            from logic.config import SAMPLE_RATE
            from logic.dsp import stft
            from logic.recognition._deps import TrackDatabase, fingerprint_spectrogram

            self._close_database()

            if replace and os.path.exists(db_path):
                _remove_with_retry(db_path)

            db_parent = os.path.dirname(os.path.abspath(db_path))
            if db_parent:
                os.makedirs(db_parent, exist_ok=True)
            database = TrackDatabase(db_path)
            if not replace:
                db_inner = getattr(database, "db", None)
                if db_inner is not None and hasattr(db_inner, "select_recitations"):
                    existing = {
                        os.path.abspath(row[4])
                        for row in db_inner.select_recitations()
                        if row[4]
                    }
                    files = [p for p in files if os.path.abspath(p) not in existing]

            total = len(files)
            for i, path in enumerate(files):
                if self._cancel_event.is_set():
                    break
                name = os.path.basename(path)
                base = (i / max(1, total)) * 100.0
                span = 100.0 / max(1, total)

                self._bridge.build_item.emit(i + 1, total)
                self._bridge.progress.emit(
                    int(base + 0.05 * span),
                    f"Step 1 of 4 · loading audio ({name})",
                )
                with _managed_tmp_dir("shazam_wav_") as wav_tmp:
                    _sr, preprocessed = load_and_preprocess(
                        path, target_sr=int(SAMPLE_RATE), wav_dir=wav_tmp
                    )
                samples = np.asarray(preprocessed, dtype=np.float64)
                if self._cancel_event.is_set():
                    break

                self._bridge.progress.emit(
                    int(base + 0.25 * span),
                    f"Step 2 of 4 · processing (FFT / STFT) ({name})",
                )
                spec = stft(samples)
                if self._cancel_event.is_set():
                    break

                self._bridge.progress.emit(
                    int(base + 0.65 * span),
                    f"Step 3 of 4 · generating fingerprint ({name})",
                )
                fingerprints = fingerprint_spectrogram(spec)
                if self._cancel_event.is_set():
                    break

                self._bridge.progress.emit(
                    int(base + 0.90 * span),
                    f"Step 4 of 4 · indexing hashes ({name})",
                )
                track_id = database.add_track(path)
                database.add_fingerprints(track_id, fingerprints)
                self._bridge.progress.emit(
                    int(((i + 1) / max(1, total)) * 100),
                    f"Step 4 of 4 · indexing hashes ({name})",
                )

            self.db_path = db_path
            self._index = database.load_index()
            self._database = database
            self._songs_cache = self._read_songs_locked()
            self._bridge.library_changed.emit()
        except Exception as exc:
            if database is not None:
                if not replace:
                    try:
                        self._index = database.load_index()
                        self._database = database
                        self.db_path = db_path
                        self._songs_cache = self._read_songs_locked()
                        self._bridge.library_changed.emit()
                    except Exception:
                        if hasattr(database, "close"):
                            try:
                                database.close()
                            except Exception:
                                pass
                        self._reopen_previous_db(prev_db_path)
                else:
                    if hasattr(database, "close"):
                        try:
                            database.close()
                        except Exception:
                            pass
                    self._reopen_previous_db(prev_db_path)
            else:
                self._reopen_previous_db(prev_db_path)
            self._bridge.failed.emit(_friendly_db_error(exc))

    def list_songs(self) -> list[SongInfo]:
        return list(self._songs_cache)

    def total_hashes(self) -> int | None:
        return None

    def run_evaluation(
        self,
        params: Params,
        folder: str | None = None,
        n_clips: int = 30,
    ) -> None:
        self._cancel_event.clear()
        self._submit(self._eval_task, folder, int(n_clips))

    def _eval_task(self, folder: str | None = None, n_clips: int = 30) -> None:
        try:
            from logic.audio.preprocessing import load_and_preprocess
            from logic.config import SAMPLE_RATE
            from logic.recognition.pipeline import run_evaluation as logic_eval

            if self._database is None or self._index is None or self._database.count() == 0:
                self._bridge.failed.emit("Library is empty. Add songs before running evaluation.")
                return

            n_tracks = int(self._database.count())
            target_folder = folder if folder and os.path.isdir(folder) else self._songs_folder
            if folder and os.path.isdir(folder):
                files = sorted(
                    f
                    for f in os.listdir(folder)
                    if f.lower().endswith((".wav", ".mp3"))
                )
                if len(files) != n_tracks:
                    self._bridge.failed.emit(
                        f"Folder has {len(files)} files but library has {n_tracks} tracks."
                    )
                    return
                track_paths = [os.path.join(folder, f) for f in files]
            elif self._song_paths and len(self._song_paths) == n_tracks:
                track_paths = sorted(self._song_paths, key=lambda p: os.path.basename(p))
            elif target_folder and os.path.isdir(target_folder):
                files = sorted(
                    f
                    for f in os.listdir(target_folder)
                    if f.lower().endswith((".wav", ".mp3"))
                )
                if len(files) != n_tracks:
                    self._bridge.failed.emit(
                        f"Folder has {len(files)} files but library has {n_tracks} tracks."
                    )
                    return
                track_paths = [os.path.join(target_folder, f) for f in files]
            else:
                self._bridge.failed.emit(
                    "Recordings folder is not set. Choose the folder the library was built from."
                )
                return

            tracks = {}
            for i, p in enumerate(track_paths):
                with _managed_tmp_dir("shazam_eval_") as tmp_dir:
                    tracks[i + 1] = np.asarray(
                        load_and_preprocess(
                            p, target_sr=int(SAMPLE_RATE), wav_dir=tmp_dir
                        )[1],
                        dtype=np.float64,
                    )

            def on_progress(done: int, total: int, _text: str = "") -> None:
                pct = int((done / max(1, total)) * 100)
                self._bridge.progress.emit(pct, f"Evaluating {done} of {total} clips")

            table = logic_eval(
                self._index,
                self._database,
                tracks,
                n_clips=max(1, int(n_clips)),
                progress=on_progress,
            )
            total_clips = sum(r["clips"] for r in table) or 1
            overall = sum(r["accuracy"] * r["clips"] for r in table) / total_clips
            mean_q = sum(r["avg_query_s"] * r["clips"] for r in table) / total_clips
            mean_m = (sum(r["avg_matching_s"] * r["clips"] for r in table) / total_clips) * 1000.0
            mean_h = (sum(r["avg_lookup_s"] * r["clips"] for r in table) / total_clips) * 1e6

            levels = [
                EvaluationLevel(
                    label="Clean" if r["noise"].lower() == "clean" else r["noise"],
                    accuracy=float(r["accuracy"]),
                )
                for r in table
            ]
            self._bridge.evaluation_done.emit(
                EvaluationResult(
                    overall_accuracy=overall,
                    mean_query_time_s=mean_q,
                    mean_hash_lookup_us=mean_h,
                    levels=levels,
                    mean_matching_time_ms=mean_m,
                )
            )
        except Exception as exc:
            self._bridge.failed.emit(str(exc))

    def shutdown(self) -> None:
        self._cancel_event.set()
        try:
            fut = self._pool.submit(self._close_database)
            fut.result(timeout=5.0)
        except Exception:
            pass
        self._pool.shutdown(wait=True, cancel_futures=True)
        _cleanup_all_active_tmp()
