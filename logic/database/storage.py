import sqlite3
import os
import pickle


class FingerprintStorage:
    """Stores and retrieves audio fingerprints using SQLite."""

    def __init__(self, database):
        self.conn = database.conn

    # STORE FINGERPRINTS USING BATCH INSERTION
    def store_fingerprints(self, recitation_id, fingerprints, batch_size=10000):

        if batch_size <= 0:
            raise ValueError("Batch size must be greater than zero")

        cursor = self.conn.cursor()

        total_inserted = 0
        fingerprints = iter(fingerprints)

        with self.conn:

            while True:
                batch = []

                for _ in range(batch_size):
                    try:
                        hash_value, timestamp = next(fingerprints)
                    except StopIteration:
                        break

                    if not isinstance(hash_value, int):
                        raise TypeError(
                            "Fingerprint hash must be an integer"
                        )

                    if not isinstance(timestamp, (int, float)):
                        raise TypeError(
                            "Timestamp must be numeric"
                        )

                    batch.append((
                        str(hash_value),
                        recitation_id,
                        float(timestamp)
                    ))

                if not batch:
                    break

                cursor.executemany("""
                    INSERT INTO Fingerprints
                    (hash_value, recitation_id, timestamp)
                    VALUES (?, ?, ?)
                """, batch)

                total_inserted += len(batch)

        return total_inserted

    # GET FINGERPRINTS
    def get_fingerprints(self, recitation_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT hash_value, timestamp
            FROM Fingerprints
            WHERE recitation_id = ?
            ORDER BY timestamp
        """, (recitation_id,))

        return [
            (int(hash_value), timestamp)
            for hash_value, timestamp in cursor.fetchall()
        ]

    # DELETE FINGERPRINTS
    def delete_fingerprints(self, recitation_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            DELETE FROM Fingerprints
            WHERE recitation_id = ?
        """, (recitation_id,))

        deleted_count = cursor.rowcount

        self.conn.commit()

        return deleted_count