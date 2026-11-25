import os
import pickle


class RecitationDatabase:
    """Stores info for each recitation file: id, surah name, reciter."""

    def __init__(self):
        self.recitations = {}    # id -> info
        self.next_id = 0

    def add_recitation(self, filename):
        name = os.path.splitext(os.path.basename(filename))[0]
        parts = [p.strip() for p in name.split("_")]
        recitation_id = self.next_id
        self.recitations[recitation_id] = {
            "surah_number": parts[0],
            "surah_name": "_".join(parts[1:-1]),
            "reciter": parts[-1],
            "file": filename,
        }
        self.next_id += 1
        return recitation_id

    def get_info(self, recitation_id):
        return self.recitations.get(recitation_id)

    def save(self, path):
        with open(path, "wb") as f:
            pickle.dump(self.recitations, f)

    def load(self, path):
        with open(path, "rb") as f:
            self.recitations = pickle.load(f)
        self.next_id = max(self.recitations, default=-1) + 1