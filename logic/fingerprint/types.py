class Peak:
    def __init__(self, frame: int, freq_bin: int, mag: float) -> None:
        self.frame = frame
        self.freq_bin = freq_bin
        self.mag = mag

    def __repr__(self) -> str:
        return f"Peak(frame={self.frame}, freq_bin={self.freq_bin}, mag={self.mag})"


class Fingerprint:
    def __init__(self, hash_key: int, song_id: str, anchor_frame: int) -> None:
        self.hash_key = hash_key
        self.song_id = song_id
        self.anchor_frame = anchor_frame

    def __repr__(self) -> str:
        return (
            f"Fingerprint(hash_key={self.hash_key}, "
            f"song_id={self.song_id!r}, anchor_frame={self.anchor_frame})"
        )