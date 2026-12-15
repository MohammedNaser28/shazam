"""
gui/backend.py
الـ GUI بيكلم دوال Member 5 بس (load_database / build_database / identify / run_evaluation).

مهم: SQLite ما بيسمحش تستعملي الاتصال من thread غير اللي اتعمل فيه.
عشان كده كل شغل الـ database بيتنفذ في thread واحد مخصوص (self._pool)، وأي حد تاني بينده عليه.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from logic.config import SAMPLE_RATE
from logic.recognition._deps import load_audio, stft
from logic.recognition.identify import identify
from logic.recognition.pipeline import add_noise, build_database, load_database, run_evaluation
from logic.fingerprint.extractor import find_peaks

AUDIO_EXTENSIONS = (".wav", ".mp3")


class Backend:
    def __init__(self, db_path=None):
        self.sr = SAMPLE_RATE
        self.db_path = None
        self.index = self.database = None
        self._pool = ThreadPoolExecutor(max_workers=1)
        if db_path and os.path.exists(db_path):
            self.open(db_path)

    def _run(self, fn, *args):
        return self._pool.submit(fn, *args).result()

    # ---------- library ----------
    def open(self, db_path):
        def task():
            index, database = load_database(db_path)
            return index, database, database.count()
        self.index, self.database, n = self._run(task)
        self.db_path = db_path
        return n

    def track_count(self):
        return self._run(self.database.count) if self.database else 0

    @property
    def ready(self):
        return self.database is not None and self.track_count() > 0

    def library_rows(self):
        if not self.database:
            return []
        def task():
            rows = []
            for track_id in range(1, self.database.count() + 1):      # الـ ids بتبدأ من 1
                title = self.database.get_title(track_id)
                if title is not None:
                    rows.append((track_id, title))
            return rows
        return self._run(task)

    def build(self, songs_folder, db_path, progress=None):
        if os.path.exists(db_path):
            if self.db_path and os.path.abspath(db_path) == os.path.abspath(self.db_path):
                raise ValueError("Choose a different file name: this library is currently open.")
            os.remove(db_path)                         # بنبني قاعدة جديدة نضيفة (M4 مبيمسحش القديم)
        self._run(build_database, songs_folder, db_path, progress)
        return self.open(db_path)

    # ---------- identify ----------
    def load_audio(self, path):
        return load_audio(path)

    def make_clip(self, samples, start_s, noise_db=None, seconds=3.0):
        s = int(start_s * self.sr)
        clip = np.asarray(samples[s:s + int(seconds * self.sr)], dtype=np.float64)
        if noise_db is not None and len(clip):
            clip = add_noise(clip, noise_db, np.random.default_rng())
        return clip

    def identify_and_analyze(self, clip):
        result = self._run(identify, clip, self.index, self.database)
        spectrogram = stft(clip) if len(clip) >= 1024 else None
        peaks = [(p.frame, p.freq_bin) for p in find_peaks(spectrogram)] if spectrogram is not None else []
        return result, spectrogram, peaks

    # ---------- evaluation ----------
    def evaluation_tracks(self, songs_folder):
        files = sorted(f for f in os.listdir(songs_folder) if f.lower().endswith(AUDIO_EXTENSIONS))
        n = self.track_count()
        if len(files) != n:
            raise ValueError(f"The folder has {len(files)} audio files but the library has {n} tracks: "
                             "choose the folder the library was built from.")
        return {i + 1: load_audio(os.path.join(songs_folder, f)) for i, f in enumerate(files)}   # نفس ترتيب build

    def run_evaluation(self, songs_folder, n_clips, progress=None):
        tracks = self.evaluation_tracks(songs_folder)
        return self._run(lambda: run_evaluation(self.index, self.database, tracks, n_clips=n_clips, progress=progress))
