"""identify: من ملف صوت (أو samples) لحد MatchResult."""
import time
from pathlib import Path

import numpy as np

from ..config import SAMPLE_RATE
from ._deps import load_audio, stft, fingerprint_spectrogram
from .matcher import match, MatchResult

QUERY_SECONDS = 3.0                      


def identify(path_or_samples, index, database):
    start = time.perf_counter()

    if database.count() == 0:
        raise ValueError("The database is empty: build it first.")

    if isinstance(path_or_samples, (str, Path)):
        samples = load_audio(str(path_or_samples))
    else:
        samples = np.asarray(path_or_samples, dtype=np.float64)

    if len(samples) < QUERY_SECONDS * SAMPLE_RATE:
        raise ValueError(f"The clip is too short: it must be at least {QUERY_SECONDS:g} seconds.")

    index.reset_timing()                         

    spectrogram = stft(samples)
    fingerprints = fingerprint_spectrogram(spectrogram)

    if not fingerprints:                         
        result = MatchResult(False, None, None, 0, 0.0, None)
    else:
        result = match(fingerprints, index, database)

    result.query_processing_seconds = time.perf_counter() - start
    return result
