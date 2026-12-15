from ..config import HOP_SIZE, SAMPLE_RATE
from ..audio import load_and_preprocess
from ..dsp import stft
from ..fingerprint import extract_peaks, generate_hashes

# ✨for trying: process one song or query clip
# sr, signal = load_and_preprocess("songs/song1.mp3", target_sr=config.TARGET_SR)
# stft_matrix = stft(signal, N=config.WINDOW_SIZE, H=config.HOP_SIZE)
# peaks = extract_peaks(stft_matrix)
# hashes = generate_hashes(peaks)

#Akhatab 👆

import time
from collections import Counter, defaultdict
from dataclasses import dataclass

MIN_VOTES = 12      


@dataclass
class MatchResult:
    matched: bool
    track_id: int | None
    title: str | None
    votes: int
    confidence: float
    offset_seconds: float | None
    query_processing_seconds: float = 0.0
    database_matching_seconds: float = 0.0
    avg_hash_lookup_seconds: float = 0.0


def build_histograms(query_fingerprints, index):
    hash_keys = [fp.hash_key for fp in query_fingerprints]
    hits_per_hash = index.lookup_many(hash_keys)

    histograms = defaultdict(Counter)           
    for fp, hits in zip(query_fingerprints, hits_per_hash):
        for track_id, db_frame in hits:
            histograms[track_id][db_frame - fp.anchor_frame] += 1
    return histograms


def smoothed_peak(histogram):
    smoothed = Counter()
    for delta, count in histogram.items():
        for d in (delta - 1, delta, delta + 1):
            smoothed[d] += count
  
    delta = max(smoothed, key=lambda d: (smoothed[d], histogram.get(d, 0)))
    return delta, smoothed[delta]


def pick_winner(histograms):
    best_id, best_delta, best_count, second_count = None, 0, 0, 0
    for track_id, histogram in histograms.items():
        top_delta, top_count = smoothed_peak(histogram)
        if top_count > best_count:
            second_count = best_count
            best_id, best_delta, best_count = track_id, top_delta, top_count
        elif top_count > second_count:
            second_count = top_count
    return best_id, best_delta, best_count, second_count


def match(query_fingerprints, index, database, min_votes=MIN_VOTES):
    if database.count() == 0:
        raise ValueError("The database is empty: build it first.")

    start = time.perf_counter()
    histograms = build_histograms(query_fingerprints, index)
    track_id, delta, votes, _second = pick_winner(histograms)
    matching_seconds = time.perf_counter() - start

    n_query = len(query_fingerprints)
    confidence = min(1.0, votes / n_query) if n_query else 0.0
    matched = track_id is not None and votes >= min_votes

    return MatchResult(
        matched=matched,
        track_id=track_id if matched else None,
        title=database.get_title(track_id) if matched else None,
        votes=votes,
        confidence=confidence,
        offset_seconds=max(0, delta) * HOP_SIZE / SAMPLE_RATE if matched else None,
        database_matching_seconds=matching_seconds,
        avg_hash_lookup_seconds=index.avg_lookup_seconds(),
    )
