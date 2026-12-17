import os
import subprocess
import tempfile
import wave
import numpy as np

from ..config import SAMPLE_RATE


# ---------------- Member 3: fingerprint_spectrogram ----------------
from ..fingerprint.extractor import find_peaks
from ..fingerprint.generator import create_fingerprints


def fingerprint_spectrogram(mag_spec):
    peaks = find_peaks(mag_spec)
    return create_fingerprints(peaks)


# ---------------- Member 1: load_audio  ----------------
def load_audio_wav(path):
    with wave.open(path, "rb") as w:
        n_channels, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(w.getnframes())
    if width != 2:
        raise ValueError("Only 16-bit WAV files are supported.")
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if n_channels > 1:
        x = x.reshape(-1, n_channels).mean(axis=1)        
    if rate != SAMPLE_RATE:                              
        new_len = int(len(x) * SAMPLE_RATE / rate)
        x = np.interp(np.linspace(0, len(x) - 1, new_len), np.arange(len(x)), x)
    return x


def _find_ffmpeg():
    from ..audio.loader import _find_ffmpeg as _loader_find_ffmpeg
    return _loader_find_ffmpeg()


def load_audio_any(path):
    if path.lower().endswith(".wav"):
        return load_audio_wav(path)
    ffmpeg = _find_ffmpeg()
    if ffmpeg is None:
        raise ValueError("ffmpeg is not installed: it is needed to read non-WAV files (like mp3).")
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "converted.wav")
        run_kwargs = {"capture_output": True, "text": True}
        if os.name == "nt":
            run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        done = subprocess.run(
            [ffmpeg, "-v", "error", "-i", path, "-ac", "1", "-ar", str(SAMPLE_RATE), "-y", out],
            **run_kwargs,
        )
        if done.returncode != 0:
            raise ValueError(f"Could not convert the file: {done.stderr.strip()}")
        return load_audio_wav(out)


# ---------------- Member 4: TrackDatabase  ----------------
from ..database.database import RecitationDatabase
from ..database.index import FingerprintIndex as _OldIndex
from ..database.storage import FingerprintStorage


class FingerprintIndex(_OldIndex):

    def lookup_many(self, hash_keys):
        return [self.lookup(h) for h in hash_keys]

    def avg_lookup_seconds(self):
        return self.avg_lookup_time()

    def reset_timing(self):
        self.lookup_times.clear()


class TrackDatabase:
    def __init__(self, path):
        self.db = RecitationDatabase(path)
        self.storage = FingerprintStorage(self.db)
        self.index = FingerprintIndex()

    def add_track(self, file_path):
        return self.db.add_recitation(file_path)

    def add_fingerprints(self, track_id, fingerprints):
        pairs = [(fp.hash_key, int(fp.anchor_frame)) for fp in fingerprints]
        self.storage.store_fingerprints(track_id, pairs)
        self.index.add_recitation_fingerprints(track_id, pairs)

    def count(self):
        return len(self.db.select_recitations())

    def get_title(self, track_id):
        for rid, _num, surah_name, reciter, _path in self.db.select_recitations():
            if rid == track_id:
                return f"{surah_name} - {reciter}" if reciter else surah_name
        return None

    def load_index(self):
        self.index = FingerprintIndex()
        for rid, *_ in self.db.select_recitations():
            self.index.add_recitation_fingerprints(rid, [(h, int(t)) for h, t in self.storage.get_fingerprints(rid)])
        return self.index

    def close(self):
        if getattr(self, "db", None) is not None:
            self.db.close()
