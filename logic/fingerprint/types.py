class Peak:
    def __init__(self, frame: int, freq_bin: int, mag: float) -> None:
        self.frame = frame
        self.freq_bin = freq_bin
        self.mag = mag

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Peak):
            return NotImplemented
        return (
            self.frame == other.frame
            and self.freq_bin == other.freq_bin
            and self.mag == other.mag
        )

    def __repr__(self) -> str:
        return f"Peak(frame={self.frame}, freq_bin={self.freq_bin}, mag={self.mag})"


class Fingerprint:
    def __init__(self, hash_key: int, anchor_frame: int) -> None:
        self.hash_key = hash_key
        self.anchor_frame = anchor_frame

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Fingerprint):
            return NotImplemented
        return (
            self.hash_key == other.hash_key
            and self.anchor_frame == other.anchor_frame
        )

    def __repr__(self) -> str:
        return (
            f"Fingerprint(hash_key={self.hash_key}, "
            f"anchor_frame={self.anchor_frame})"
        )