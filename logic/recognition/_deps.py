import tempfile

import numpy as np

from ..config import SAMPLE_RATE
from ..dsp import stft                                                     # Member 2

_MISSING = ("{what} is not available yet: waiting for the final code from {who}. "
            "Add it to the project, or use the temporary bridge (logic/recognition/bridge.py).")


def _bridge(name, what, who):
    try:
        from . import bridge
        return getattr(bridge, name)
    except ImportError as e:
        raise ImportError(_MISSING.format(what=what, who=who)) from e


def _normalize_samples(arr: np.ndarray) -> np.ndarray:
    x = np.asarray(arr)
    if np.issubdtype(x.dtype, np.signedinteger):
        x = x.astype(np.float64) / float(-np.iinfo(x.dtype).min)
    elif x.dtype == np.uint8:
        x = (x.astype(np.float64) - 128.0) / 128.0
    else:
        x = x.astype(np.float64)
    if x.ndim > 1:
        x = np.mean(x, axis=-1)
    return x


def _make_m1_loader():
    try:
        from ..audio.preprocessing import load_and_preprocess
    except ImportError:
        load_and_preprocess = None

    try:
        from ..audio.loader import load_audio as _raw_load_audio
    except ImportError:
        _raw_load_audio = None

    if load_and_preprocess is None and _raw_load_audio is None:
        return _bridge("load_audio_any", "load_audio", "Member 1")

    def _wrapped_load_audio(path: str) -> np.ndarray:
        try:
            with tempfile.TemporaryDirectory(prefix="shazam_wav_") as wav_tmp:
                if load_and_preprocess is not None:
                    _sr, samples = load_and_preprocess(
                        path, target_sr=SAMPLE_RATE, wav_dir=wav_tmp
                    )
                    return _normalize_samples(samples)

                loaded = _raw_load_audio(path, wav_dir=wav_tmp)
                if isinstance(loaded, tuple) and len(loaded) == 2:
                    sr, raw = loaded
                    samples = _normalize_samples(raw)
                    if sr != SAMPLE_RATE and len(samples) > 1:
                        new_len = max(1, int(round(len(samples) * SAMPLE_RATE / sr)))
                        samples = np.interp(
                            np.linspace(0.0, len(samples) - 1, new_len),
                            np.arange(len(samples)),
                            samples,
                        )
                    return samples
                return _normalize_samples(loaded)
        except ImportError:
            fallback = _bridge("load_audio_any", "load_audio", "Member 1")
            return fallback(path)

    return _wrapped_load_audio


load_audio = _make_m1_loader()

# Member 3: fingerprint_spectrogram
try:
    from ..fingerprint import fingerprint_spectrogram
except ImportError:
    try:
        from ..fingerprint.generator import fingerprint_spectrogram
    except ImportError:
        fingerprint_spectrogram = _bridge("fingerprint_spectrogram", "fingerprint_spectrogram", "Member 3")

# Member 4: TrackDatabase
try:
    from ..database import TrackDatabase
except ImportError:
    try:
        from ..database.database import TrackDatabase
    except ImportError:
        TrackDatabase = _bridge("TrackDatabase", "TrackDatabase", "Member 4")
