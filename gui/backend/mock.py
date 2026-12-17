"""MockBackend using QTimers and sample data from the HTML mockups."""
from __future__ import annotations

import math
import os
from pathlib import Path
import numpy as np
from PySide6.QtCore import QTimer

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


_SAMPLE_SONGS = [
    ("Neon Harbor", 221.0, 24300),
    ("Glass Rooms", 252.0, 27900),
    ("Paper Moons", 188.0, 21100),
    ("Slow Static", 302.0, 33500),
    ("Copper Skyline", 235.0, 25800),
    ("Low Tide Radio", 270.0, 29000),
    ("Velvet Circuit", 199.0, 22400),
    ("Night Bus Home", 287.0, 31300),
]

_EXTRA_TITLES = [
    "Silver Metro", "Rain Over Pier 9", "Ghost Frequency", "Subway Echo",
    "Midnight Ferry", "Amber Signal", "Concrete Bloom", "Static Shoreline",
    "Faded Tape", "Harbor Lights", "Distant Relay", "Cold Receiver",
    "Paper Lanterns", "Solar Drift", "Late Shift", "Northbound Line",
    "Glass Observatory", "Red Beacon", "Quiet Terminal", "Sodium Glow",
    "Blue Telemetry", "Tidal Loop", "Analog Dusk", "Shortwave Waltz",
    "Broken Compass", "Harbor Fog", "Eastbound Express", "Low Orbit",
    "Neon Rain", "Steel Viaduct", "Open Channel", "Dusty Vinyl",
    "Night Watch", "Soft Carrier", "Deep Water", "Signal Hill",
    "City Grid", "Last Transmission", "Empty Platform", "Pulse Width",
    "Driftwood", "Morning Static",
]


def _rnd(i: float) -> float:
    x = math.sin(i * 127.1 + 3.7) * 43758.5453
    return x - math.floor(x)


def make_sample_waveform(n_bars: int = 96, seed_offset: int = 0) -> np.ndarray:
    """Deterministic waveform bars matching the HTML mockup."""
    bars = np.empty(n_bars, dtype=np.float64)
    for i in range(n_bars):
        env = 0.35 + 0.65 * abs(math.sin((i + seed_offset) / 9.0))
        h = 0.12 + 0.84 * env * (0.4 + 0.6 * _rnd(i + seed_offset * 17))
        bars[i] = min(1.0, max(0.08, h))
    return bars


def make_sample_spectrogram(n_bins: int = 48, n_frames: int = 80) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Deterministic spectrogram (freq x time) and ~30 peak dots matching Match.dc.html."""
    spec = np.zeros((n_bins, n_frames), dtype=np.float64)
    for c in range(n_frames):
        for r in range(n_bins):
            f = r / max(1, n_bins - 1)
            val = max(0.0, (1.0 - f) * 0.7 * _rnd(c * 13 + r / 4.0) - 0.1)
            spec[r, c] = val
    peaks: list[tuple[int, int]] = []
    for p in range(30):
        t_idx = int((0.02 + _rnd(p * 5 + 1) * 0.95) * (n_frames - 1))
        f_idx = int((1.0 - (0.08 + (_rnd(p * 11 + 2) ** 1.6) * 0.85)) * (n_bins - 1))
        peaks.append((t_idx, f_idx))
    return spec, peaks


def make_sample_fingerprints(
    peaks: list[tuple[int, int]], limit: int = 8
) -> list[FingerprintSample]:
    """Build deterministic synthetic fingerprint samples matching the bit-packed hash layout."""
    ordered = sorted(peaks)
    samples: list[FingerprintSample] = []
    for idx, (t1, f1) in enumerate(ordered):
        for t2, f2 in ordered[idx + 1 :]:
            dt = t2 - t1
            if dt <= 0:
                continue
            hash_key = ((f1 & 0x3FF) << 22) | ((f2 & 0x3FF) << 12) | (dt & 0xFFF)
            samples.append(
                FingerprintSample(
                    anchor_frame=t1,
                    f1=f1 & 0x3FF,
                    f2=f2 & 0x3FF,
                    dt=dt & 0xFFF,
                    hash_key=hash_key,
                )
            )
            if len(samples) >= limit:
                return samples
    return samples


class MockBackend(FingerprintBackend):
    """Timer-driven mock backend returning the HTML mockup data."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._songs: list[SongInfo] = []
        self._init_sample_songs()
        self._total_hashes_override: int | None = 1_200_000
        self._timer: QTimer | None = None
        self._cancelled = False
        self._op_kind: str | None = None

    def _init_sample_songs(self) -> None:
        self._songs.clear()
        for idx, (title, length, hashes) in enumerate(_SAMPLE_SONGS, start=1):
            self._songs.append(SongInfo(n=idx, title=title, length=length, hash_count=hashes))
        for offset, title in enumerate(_EXTRA_TITLES):
            idx = len(_SAMPLE_SONGS) + offset + 1
            length = 180.0 + ((offset * 19) % 130)
            hashes = 19000 + ((offset * 1700) % 15000)
            self._songs.append(SongInfo(n=idx, title=title, length=length, hash_count=hashes))

    def _stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer.deleteLater()
            self._timer = None

    def load_preview(self, path: str) -> AudioPreview | None:
        if not path:
            self.failed.emit("No file selected.")
            return None
        name = os.path.basename(path)
        ext = Path(path).suffix.lower()
        if ext and ext not in {".wav", ".mp3", ".m4a", ".flac", ".ogg"}:
            self.failed.emit(f"Unsupported file format: {ext}")
            return None
        if os.path.exists(path) and os.path.getsize(path) == 0:
            self.failed.emit("Unreadable audio file: file is empty.")
            return None
        seed = sum(ord(c) for c in name) % 13
        duration = 221.0 if name == "clip_017.wav" else 185.0
        window = (42.0, 45.0) if name == "clip_017.wav" else (0.0, 3.0)
        preview = AudioPreview(
            path=path,
            filename=name,
            duration_s=duration,
            waveform=make_sample_waveform(96, seed_offset=seed),
            window=window,
        )
        self.preview_loaded.emit(preview)
        return preview

    def identify(
        self,
        path: str,
        snr_db: int,
        params: Params,
        window: tuple[float, float] | None = None,
    ) -> None:
        self._stop_timer()
        self._cancelled = False
        self._op_kind = "identify"
        if not self._songs:
            self.failed.emit("Library is empty. Add songs before identifying.")
            return

        steps = [
            (18, "Step 1 of 4 · loading audio"),
            (42, "Step 2 of 4 · processing (FFT / STFT)"),
            (68, "Step 3 of 4 · generating fingerprint"),
            (92, "Step 4 of 4 · searching for a match"),
        ]
        idx = 0

        def tick() -> None:
            nonlocal idx
            if self._cancelled:
                self._stop_timer()
                return
            if idx < len(steps):
                pct, msg = steps[idx]
                idx += 1
                self.progress.emit(pct, msg)
                return
            self._stop_timer()
            self._op_kind = None
            self.progress.emit(100, "Step 4 of 4 · searching for a match")
            spec, peaks = make_sample_spectrogram()
            sample_fps = make_sample_fingerprints(peaks)
            win = window or (42.0, 45.0)
            name = os.path.basename(path)
            if "nomatch" in name.lower():
                self.identified.emit(
                    MatchResult(
                        title=None,
                        track_index=None,
                        track_count=len(self._songs),
                        offset_seconds=None,
                        confidence=0.22,
                        query_time_s=0.42,
                        db_match_time_ms=18.0,
                        avg_hash_lookup_us=0.6,
                        spectrogram=spec,
                        peaks=peaks,
                        waveform=make_sample_waveform(96),
                        window=win,
                        matched=False,
                        votes=7,
                        peak_count=len(peaks),
                        fingerprint_count=96,
                        sample_fingerprints=sample_fps,
                    )
                )
                return
            conf = 0.94 if snr_db >= 5 else max(0.58, 0.94 - (5 - snr_db) * 0.06)
            self.identified.emit(
                MatchResult(
                    title="Neon Harbor",
                    track_index=23,
                    track_count=len(self._songs),
                    offset_seconds=win[0],
                    confidence=conf,
                    query_time_s=0.42,
                    db_match_time_ms=18.0,
                    avg_hash_lookup_us=0.6,
                    spectrogram=spec,
                    peaks=peaks,
                    waveform=make_sample_waveform(96),
                    window=win,
                    matched=True,
                    votes=78,
                    peak_count=len(peaks),
                    fingerprint_count=96,
                    sample_fingerprints=sample_fps,
                )
            )

        self._timer = QTimer(self)
        self._timer.setInterval(260)
        self._timer.timeout.connect(tick)
        self._timer.start()
        tick()

    def cancel(self) -> None:
        self._cancelled = True
        self._stop_timer()
        self._op_kind = None

    def add_songs(self, paths: list[str], params: Params) -> None:
        if not paths:
            return
        self._stop_timer()
        self._cancelled = False
        self._op_kind = "build"
        total = len(paths)
        idx = 0
        sub_steps = [
            "Step 1 of 4 · loading audio",
            "Step 2 of 4 · processing (FFT / STFT)",
            "Step 3 of 4 · generating fingerprint (STFT, peaks, hashes)",
            "Step 4 of 4 · indexing hashes",
        ]

        def tick() -> None:
            nonlocal idx
            if self._cancelled:
                self._stop_timer()
                return
            if idx < total * 4:
                song_i = idx // 4
                sub_i = idx % 4
                pct = int(((idx + 1) / (total * 4)) * 100)
                self.build_item.emit(song_i + 1, total)
                self.progress.emit(pct, sub_steps[sub_i])
                idx += 1
                return
            self._stop_timer()
            self._op_kind = None
            for p in paths:
                stem = Path(p).stem.replace("_", " ").strip() or Path(p).name
                self._songs.append(
                    SongInfo(
                        n=len(self._songs) + 1,
                        title=stem,
                        length=215.0,
                        hash_count=23500,
                    )
                )
            self._total_hashes_override = None
            self.library_changed.emit()

        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(tick)
        self._timer.start()
        tick()

    def rebuild_library(self, params: Params) -> None:
        self._stop_timer()
        self._cancelled = False
        self._op_kind = "build"
        total = max(1, len(self._songs))
        pct_steps = [20, 45, 62, 85, 100]
        step_i = 0

        def tick() -> None:
            nonlocal step_i
            if self._cancelled:
                self._stop_timer()
                return
            if step_i < len(pct_steps):
                pct = pct_steps[step_i]
                song_i = max(1, int(total * pct / 100))
                self.build_item.emit(song_i, total)
                self.progress.emit(pct, "Step 3 of 4 · generating fingerprint (STFT, peaks, hashes)")
                step_i += 1
                return
            self._stop_timer()
            self._op_kind = None
            self.library_changed.emit()

        self._timer = QTimer(self)
        self._timer.setInterval(220)
        self._timer.timeout.connect(tick)
        self._timer.start()
        tick()

    def list_songs(self) -> list[SongInfo]:
        return list(self._songs)

    def open_library(self, db_path: str) -> None:
        self.library_changed.emit()

    def build_from_folder(self, folder: str, db_path: str | None = None) -> None:
        self.rebuild_library(Params())

    def backup_database(self, out_path: str) -> None:
        self.backup_done.emit(f"Backup saved to {os.path.basename(out_path)}")

    def restore_database(self, backup_path: str, db_path: str | None = None) -> None:
        self.library_changed.emit()
        self.backup_done.emit(f"Restored library from {os.path.basename(backup_path)}")

    def total_hashes(self) -> int | None:
        if self._total_hashes_override is not None and len(self._songs) == 50:
            return self._total_hashes_override
        return sum(s.hash_count or 0 for s in self._songs)

    def run_evaluation(
        self,
        params: Params,
        folder: str | None = None,
        n_clips: int = 30,
    ) -> None:
        self._stop_timer()
        self._cancelled = False
        self._op_kind = "eval"
        pct = 0

        def tick() -> None:
            nonlocal pct
            if self._cancelled:
                self._stop_timer()
                return
            pct += 20
            if pct <= 100:
                self.progress.emit(pct, f"Evaluating {n_clips} clips ({pct}%)")
            if pct >= 100:
                self._stop_timer()
                self._op_kind = None
                self.evaluation_done.emit(
                    EvaluationResult(
                        overall_accuracy=0.965,
                        mean_query_time_s=0.44,
                        mean_hash_lookup_us=0.6,
                        mean_matching_time_ms=18.0,
                        levels=[
                            EvaluationLevel("Clean", 1.00),
                            EvaluationLevel("20 dB", 0.99),
                            EvaluationLevel("10 dB", 0.97),
                            EvaluationLevel("5 dB", 0.94),
                            EvaluationLevel("0 dB", 0.90),
                        ],
                    )
                )

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(tick)
        self._timer.start()
        tick()
