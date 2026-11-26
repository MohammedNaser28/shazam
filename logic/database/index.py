import pickle
import time
class HashTable:
    """Hash table with chaining. Average O(1) insert and lookup."""

    def __init__(self, size=1000003):   # prime number
        self.size = size
        self.buckets = [None] * size

    def _hash(self, key):
        return key % self.size          # division method

    def insert(self, key, value):
        i = self._hash(key)
        if self.buckets[i] is None:
            self.buckets[i] = []
        self.buckets[i].append((key, value))

    def lookup(self, key):
        bucket = self.buckets[self._hash(key)]
        if bucket is None:
            return []
        return [v for k, v in bucket if k == key]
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

    def save(self, path):
        with open(path, "wb") as f:
            pickle.dump(self.table, f)

    def load(self, path):
        with open(path, "rb") as f:
            self.table = pickle.load(f)
   