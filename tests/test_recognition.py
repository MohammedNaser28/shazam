import random
import time
from dataclasses import dataclass

from logic.config import HOP_SIZE, SAMPLE_RATE
from logic.recognition.matcher import match


@dataclass(frozen=True)
class Fingerprint:                      
    hash_key: int
    anchor_frame: int


class FakeIndex:
    def __init__(self):
        self.table, self.total, self.count = {}, 0.0, 0
    def add_track(self, track_id, fingerprints):
        for fp in fingerprints:
            self.table.setdefault(fp.hash_key, []).append((track_id, fp.anchor_frame))
    def lookup_many(self, hash_keys):
        t = time.perf_counter()
        out = [list(self.table.get(h, [])) for h in hash_keys]
        self.total += time.perf_counter() - t; self.count += len(hash_keys)
        return out
    def avg_lookup_seconds(self):
        return self.total / self.count if self.count else 0.0
    def reset_timing(self):
        self.total, self.count = 0.0, 0


class FakeDB:
    def __init__(self): self.titles = {}
    def add_track(self, title):
        track_id = len(self.titles) + 1                
        self.titles[track_id] = title
        return track_id
    def count(self): return len(self.titles)
    def get_title(self, track_id): return self.titles.get(track_id)


def make_track(seed, n=6000, frames=1500):
    rng = random.Random(seed)
    return [Fingerprint(rng.randrange(1, 10**6), rng.randrange(0, frames)) for _ in range(n)]


def build(n_tracks=3):
    db, index, tracks = FakeDB(), FakeIndex(), {}
    for seed in range(n_tracks):
        track_id = db.add_track(f"Track {seed + 1}")
        tracks[track_id] = make_track(seed)
        index.add_track(track_id, tracks[track_id])
    return db, index, tracks


def clip_from(track, start_frame, length=300, jitter=False, seed=1):
    rng = random.Random(seed)
    out = []
    for fp in track:
        if start_frame <= fp.anchor_frame < start_frame + length:
            frame = fp.anchor_frame - start_frame
            if jitter and rng.random() < 0.3:
                frame += rng.choice([-1, 1])           
            out.append(Fingerprint(fp.hash_key, max(0, frame)))
    return out


def test_clean_clip_returns_right_track_and_offset():
    db, index, tracks = build()
    result = match(clip_from(tracks[2], 400), index, db)
    assert result.matched and result.track_id == 2 and result.title == "Track 2"
    assert abs(result.offset_seconds - 400 * HOP_SIZE / SAMPLE_RATE) <= HOP_SIZE / SAMPLE_RATE  
    assert 0.0 < result.confidence <= 1.0


def test_jittered_clip_still_matches():
    db, index, tracks = build()
    result = match(clip_from(tracks[1], 700, jitter=True), index, db)
    assert result.matched and result.track_id == 1


def test_noise_only_clip_returns_no_match():
    db, index, _ = build()
    rng = random.Random(99)
    noise = [Fingerprint(rng.randrange(1, 10**6), rng.randrange(0, 300)) for _ in range(500)]
    result = match(noise, index, db)
    assert not result.matched and result.title is None and result.track_id is None


def test_empty_query_returns_no_match():
    db, index, _ = build()
    result = match([], index, db)
    assert not result.matched and result.confidence == 0.0


def test_empty_database_raises_clear_error():
    try:
        match([Fingerprint(1, 1)], FakeIndex(), FakeDB())
    except ValueError as e:
        assert "empty" in str(e).lower()
    else:
        raise AssertionError("expected ValueError")


def test_timings_are_measured():
    db, index, tracks = build()
    index.reset_timing()
    result = match(clip_from(tracks[2], 400), index, db)
    assert result.database_matching_seconds > 0 and result.avg_hash_lookup_seconds > 0


def test_same_clip_twice_gives_same_result():
    db, index, tracks = build()
    clip = clip_from(tracks[2], 400, jitter=True)
    a, b = match(clip, index, db), match(clip, index, db)
    assert (a.track_id, a.votes, a.offset_seconds) == (b.track_id, b.votes, b.offset_seconds)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("OK  ", name)
