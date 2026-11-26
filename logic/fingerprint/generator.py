from .types import Fingerprint, Peak


def make_hash(f1: int, f2: int, dt: int) -> int:
    return ((f1 & 0x3FF) << 22) | ((f2 & 0x3FF) << 12) | (dt & 0xFFF)


def create_fingerprints(
    peaks: list[Peak],
    song_id: str,
    min_dt: int = 1,
    max_dt: int = 30,
    fan_out: int = 3,
) -> list[Fingerprint]:
    fingerprints: list[Fingerprint] = []

    for i, anchor in enumerate(peaks):
        count = 0
        for target in peaks[i + 1 :]:
            dt = target.frame - anchor.frame
            if dt < min_dt:
                continue
            if dt > max_dt:
                break

            h = make_hash(anchor.freq_bin, target.freq_bin, dt)
            fingerprints.append(
                Fingerprint(hash_key=h, song_id=song_id, anchor_frame=anchor.frame)
            )
            count += 1
            if count >= fan_out:
                break

    return fingerprints