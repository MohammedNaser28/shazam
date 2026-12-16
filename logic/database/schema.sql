CREATE TABLE IF NOT EXISTS Recitations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    surah_number INTEGER NOT NULL,
    surah_name TEXT NOT NULL,
    reciter TEXT NOT NULL,
    file_path TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS Fingerprints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hash_value TEXT NOT NULL,
    recitation_id INTEGER NOT NULL,
    timestamp REAL,
    FOREIGN KEY (recitation_id)
    REFERENCES Recitations(id)
);

CREATE INDEX IF NOT EXISTS idx_fingerprints_recitation
    ON Fingerprints(recitation_id);
