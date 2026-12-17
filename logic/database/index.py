import pickle
import time


class HashTable:
    """Hash table with chaining and a custom FNV-1a (64-bit) hash function."""

    FNV_OFFSET_BASIS_64 = 0xCBF29CE484222325
    FNV_PRIME_64 = 0x100000001B3
    MASK_64 = 0xFFFFFFFFFFFFFFFF

    def __init__(self, size=1024):
        self.size = size
        self.buckets = [None] * size
        self.count = 0
        self.max_load_factor = 0.75

    def _hash(self, key):
        h = self.FNV_OFFSET_BASIS_64
        for byte in str(key).encode("utf-8"):
            h ^= byte
            h = (h * self.FNV_PRIME_64) & self.MASK_64
        return h % self.size

    def insert(self, key, value):
        i = self._hash(key)

        if self.buckets[i] is None:
            self.buckets[i] = []

        self.buckets[i].append((key, value))
        self.count += 1

        if self.count / self.size > self.max_load_factor:
            self.resize()

    def resize(self):
        old_buckets = self.buckets

        self.size *= 2
        self.buckets = [None] * self.size
        self.count = 0

        for bucket in old_buckets:
            if bucket:
                for key, value in bucket:
                    self.insert(key, value)

    def lookup(self, key):
        bucket = self.buckets[self._hash(key)]

        if bucket is None:
            return []

        return [v for k, v in bucket if k == key]

    def stats(self):
        used = 0
        collided = 0
        max_chain = 0

        for b in self.buckets:
            if b:
                used += 1
                max_chain = max(max_chain, len(b))

                if len({k for k, _ in b}) > 1:
                    collided += 1

        return {
            "entries": self.count,
            "load_factor": round(self.count / self.size, 3),
            "used_buckets": used,
            "buckets_with_collisions": collided,
            "max_chain": max_chain,
        }


class FingerprintIndex:
    """hash -> [(recitation_id, time_offset), ...]"""

    def __init__(self):
        self.table = HashTable()
        self.lookup_times = []

    def add_recitation_fingerprints(self, recitation_id, fingerprints):
        for h, t in fingerprints:
            self.table.insert(h, (recitation_id, t))

    def lookup(self, h):
        start = time.perf_counter()
        result = self.table.lookup(h)
        self.lookup_times.append(time.perf_counter() - start)
        return result

    def avg_lookup_time(self):
        if not self.lookup_times:
            return 0.0

        return sum(self.lookup_times) / len(self.lookup_times)

    def get_stats(self):
        return self.table.stats()

    def save(self, path):
        with open(path, "wb") as f:
            pickle.dump(self.table, f)

    def load(self, path):
        with open(path, "rb") as f:
            self.table = pickle.load(f)
        self.lookup_times = []
