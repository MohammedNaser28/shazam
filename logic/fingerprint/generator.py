from __future__ import annotations

from collections.abc import Iterable, Sequence

import numpy as np

from ..config import FAN_OUT, MAX_DF, MAX_DT, MIN_DT
from .extractor import find_peaks, to_db
from .types import Fingerprint, Peak


def make_hash(f1: int, f2: int, dt: int) -> int:
    if f1 < 0 or f1 >= 1024:
        raise ValueError("f1 must be in the range [0, 1023]")
    if f2 < 0 or f2 >= 1024:
        raise ValueError("f2 must be in the range [0, 1023]")
    if dt < 0 or dt >= 4096:
        raise ValueError("dt must be in the range [0, 4095]")
    return (f1 << 22) | (f2 << 12) | dt


def create_fingerprints(peaks: Iterable[Peak]) -> list[Fingerprint]:
    ordered = sorted(peaks, key=lambda peak: (peak.frame, peak.freq_bin))
    fingerprints: list[Fingerprint] = []

    for anchor_index, anchor in enumerate(ordered):
        count = 0
        for target in ordered[anchor_index + 1 :]:
            dt = target.frame - anchor.frame
            if dt < MIN_DT:
                continue
            if dt > MAX_DT:
                break
            if abs(target.freq_bin - anchor.freq_bin) > MAX_DF:
                continue

            fingerprints.append(
                Fingerprint(
                    hash_key=make_hash(anchor.freq_bin, target.freq_bin, dt),
                    anchor_frame=anchor.frame,
                )
            )
            count += 1
            if count >= FAN_OUT:
                break

    return fingerprints


def fingerprint_spectrogram(mag_spec: Sequence[Sequence[float]] | np.ndarray) -> list[Fingerprint]:
    _ = to_db(mag_spec)
    peaks = find_peaks(mag_spec)
    return create_fingerprints(peaks)