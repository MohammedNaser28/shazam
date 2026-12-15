from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .types import Peak


def to_db(mag_spec: Sequence[Sequence[float]] | np.ndarray) -> np.ndarray:
    magnitudes = np.asarray(mag_spec, dtype=np.float64)
    tiny = np.finfo(np.float64).tiny
    return 20.0 * np.log10(np.maximum(magnitudes, 0.0) + tiny)


def find_peaks(mag_spec: Sequence[Sequence[float]] | np.ndarray) -> list[Peak]:
    raw = np.asarray(mag_spec, dtype=np.float64)
    if raw.ndim != 2 or raw.shape[0] == 0 or raw.shape[1] == 0:
        return []

    db = to_db(raw)
    max_db = float(np.max(db))
    if not np.isfinite(max_db) or max_db < -80.0:
        return []

    frame_count, bin_count = db.shape
    if bin_count <= 4:
        return []

    floor_db = max_db - 60.0

    candidates: list[tuple[int, int, float]] = []
    for frame in range(frame_count):
        frame_start = max(0, frame - 4)
        frame_end = min(frame_count, frame + 5)
        for freq_bin in range(4, bin_count):
            value = float(db[frame, freq_bin])
            if value < floor_db:
                continue
            bin_start = max(4, freq_bin - 5)
            bin_end = min(bin_count, freq_bin + 6)
            box = db[frame_start:frame_end, bin_start:bin_end]
            if value >= float(np.max(box)):
                candidates.append((frame, freq_bin, value))

    if not candidates:
        return []

    prominent: list[tuple[int, int, float]] = []
    for frame, freq_bin, value in candidates:
        frame_start = max(0, frame - 15)
        frame_end = min(frame_count, frame + 16)
        bin_start = max(0, freq_bin - 20)
        bin_end = min(bin_count, freq_bin + 21)
        box = db[frame_start:frame_end, bin_start:bin_end]
        mean = float(np.mean(box))
        std = float(np.std(box))
        if value > mean + std:
            prominent.append((frame, freq_bin, value))

    if not prominent:
        return []

    blocks: dict[tuple[int, int], list[tuple[int, int, float]]] = {}
    band_edges = np.geomspace(4.0, float(bin_count - 1), 7)

    for frame, freq_bin, value in prominent:
        block = frame // 43
        band = int(np.searchsorted(band_edges[1:-1], freq_bin, side="right"))
        band = max(0, min(band, 5))
        blocks.setdefault((block, band), []).append((frame, freq_bin, value))

    peaks: list[Peak] = []
    for items in blocks.values():
        items.sort(key=lambda item: (-item[2], item[0], item[1]))
        for frame, freq_bin, value in items[:5]:
            peaks.append(Peak(frame=frame, freq_bin=freq_bin, mag=value))

    peaks.sort(key=lambda peak: (peak.frame, peak.freq_bin))
    return peaks