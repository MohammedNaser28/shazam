import os
import pickle
class FingerprintStorage:
    """Stores and retrieves audio fingerprints using SQLite."""

    def __init__(self, database):
        self.conn = database.conn

    def store_fingerprints(self, recitation_id, fingerprints):
        cursor = self.conn.cursor()

        data = []

        for hash_value, timestamp in fingerprints:

            if not isinstance(hash_value, int):
                raise TypeError("Fingerprint hash must be an integer")

            if not isinstance(timestamp, (int, float)):
                raise TypeError("Timestamp must be numeric")

            data.append((
                str(hash_value),
                recitation_id,
                float(timestamp)
            ))

        cursor.executemany("""
            INSERT INTO Fingerprints
            (hash_value, recitation_id, timestamp)
            VALUES (?, ?, ?)
        """, data)

        self.conn.commit()

        return len(data)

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

    def delete_fingerprints(self, recitation_id):
        cursor = self.conn.cursor()

        cursor.execute("""
            DELETE FROM Fingerprints
            WHERE recitation_id = ?
        """, (recitation_id,))

        deleted_count = cursor.rowcount

        self.conn.commit()

        return deleted_count