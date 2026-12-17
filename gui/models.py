"""Shared dataclasses for Shazam GUI and backends."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass
class Params:
    """Audio processing and recognition settings."""

    sample_rate: int = 11025
    window_size: int = 1024
    hop_size: int = 256
    min_confidence: int = 0
    show_timing: bool = True


@dataclass
class SongInfo:
    """Metadata row for a song stored in the fingerprint library."""

    n: int
    title: str
    length: float | None = None      # duration in seconds, or None if unavailable
    hash_count: int | None = None    # number of hashes, or None if unavailable


@dataclass
class AudioPreview:
    """Loaded audio clip metadata and downsampled amplitude bars for IdentifyPage."""

    path: str
    filename: str
    duration_s: float
    waveform: np.ndarray | None
    window: tuple[float, float] = (0.0, 3.0)


@dataclass(frozen=True)
class FingerprintSample:
    """Representative fingerprint decoded for Identify view display."""

    anchor_frame: int
    f1: int
    f2: int
    dt: int
    hash_key: int


@dataclass
class MatchResult:
    """Result returned by FingerprintBackend.identify."""

    title: str | None
    track_index: int | None
    track_count: int
    offset_seconds: float | None
    confidence: float | None
    query_time_s: float | None
    db_match_time_ms: float | None
    avg_hash_lookup_us: float | None
    spectrogram: np.ndarray | None
    peaks: list[tuple[int, int]] | None
    waveform: np.ndarray | None
    window: tuple[float, float]
    matched: bool = True
    votes: int | None = None
    peak_count: int | None = None
    fingerprint_count: int | None = None
    sample_fingerprints: list[FingerprintSample] | None = None


@dataclass
class EvaluationLevel:
    """Accuracy result for a single SNR condition."""

    label: str
    accuracy: float


@dataclass
class EvaluationResult:
    """Aggregated evaluation run summary."""

    overall_accuracy: float | None
    mean_query_time_s: float | None
    mean_hash_lookup_us: float | None
    levels: list[EvaluationLevel]
    mean_matching_time_ms: float | None = None
