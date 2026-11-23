from collections.abc import Sequence

from .types import Peak


def find_peaks(mag_spec: Sequence[Sequence[float]], top_per_frame: int = 3) -> list[Peak]:
    peaks: list[Peak] = []

    for frame, row in enumerate(mag_spec):
        best_bins = sorted(range(len(row)), key=lambda idx: row[idx], reverse=True)[:top_per_frame]
        for freq_bin in best_bins:
            peaks.append(Peak(frame=frame, freq_bin=int(freq_bin), mag=float(row[freq_bin])))

    return peaks