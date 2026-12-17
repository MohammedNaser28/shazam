"""build_database / load_database / run_evaluation."""
import os
import random

import numpy as np

from ..config import SAMPLE_RATE
from ._deps import load_audio, stft, fingerprint_spectrogram, TrackDatabase
from .identify import identify, QUERY_SECONDS


def build_database(songs_folder, db_path, progress=None):
    database = TrackDatabase(db_path)
    try:
        files = sorted(f for f in os.listdir(songs_folder) if f.lower().endswith((".wav", ".mp3")))

        for i, name in enumerate(files):
            path = os.path.join(songs_folder, name)
            samples = load_audio(path)
            fingerprints = fingerprint_spectrogram(stft(samples))

            # TODO(Member 4): اضبطي السطرين دول على توقيع add_track / add_fingerprints الحقيقي
            track_id = database.add_track(path)
            database.add_fingerprints(track_id, fingerprints)

            if progress:
                progress(i + 1, len(files), name)

        return database.load_index(), database
    except Exception:
        database.close()
        raise


def load_database(db_path):
    database = TrackDatabase(db_path)
    try:
        return database.load_index(), database
    except Exception:
        database.close()
        raise


def add_noise(samples, snr_db, rng):
    signal_power = np.mean(samples ** 2)
    noise_power = signal_power / (10 ** (snr_db / 10))      # SNR أقل = ضوضاء أعلى
    return samples + rng.normal(0.0, np.sqrt(noise_power), len(samples))


def run_evaluation(index, database, tracks, n_clips=100, noise_levels=(None, 20, 10, 5, 0), seed=0, progress=None):
    """tracks: dict track_id -> samples.   بترجع list فيها صف لكل مستوى ضوضاء."""
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)
    ids = sorted(tracks)
    length = int(QUERY_SECONDS * SAMPLE_RATE)

    stats = {level: dict(correct=0, total=0, q=0.0, m=0.0, l=0.0) for level in noise_levels}
    for i in range(n_clips):
        level = noise_levels[i % len(noise_levels)]          # توزيع متوازن على المستويات
        true_id = py_rng.choice(ids)
        x = tracks[true_id]
        s = py_rng.randrange(0, len(x) - length + 1)
        clip = x[s:s + length]
        if level is not None:
            clip = add_noise(clip, level, rng)

        r = identify(clip, index, database)
        if progress:
            progress(i + 1, n_clips, "")
        st = stats[level]
        st["total"] += 1
        st["correct"] += int(r.matched and r.track_id == true_id)
        st["q"] += r.query_processing_seconds
        st["m"] += r.database_matching_seconds
        st["l"] += r.avg_hash_lookup_seconds

    table = []
    for level, st in stats.items():
        n = max(st["total"], 1)
        table.append(dict(noise="clean" if level is None else f"{level} dB", clips=st["total"],
                          accuracy=st["correct"] / n, avg_query_s=st["q"] / n,
                          avg_matching_s=st["m"] / n, avg_lookup_s=st["l"] / n))
    return table
