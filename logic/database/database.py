import sqlite3
import os


class RecitationDatabase:

    def __init__(self, db_path="quran_database.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.create_tables()

    def create_tables(self):

        cursor = self.conn.cursor()

        # Recitations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Recitations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                surah_number INTEGER NOT NULL,
                surah_name TEXT NOT NULL,
                reciter TEXT NOT NULL,
                file_path TEXT NOT NULL UNIQUE
            )
        """)

        # Fingerprints table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Fingerprints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hash_value TEXT NOT NULL,
                recitation_id INTEGER NOT NULL,
                timestamp REAL,
                FOREIGN KEY (recitation_id)
                REFERENCES Recitations(id)
            )
        """)

        self.conn.commit()

    def add_recitation(self, filename):

        # Get filename only
        name = os.path.basename(filename)

        # Remove repeated .mp3 extensions
        while name.lower().endswith(".mp3"):
            name = name[:-4]

        # Split filename
        parts = [part.strip() for part in name.split("_")]

        if len(parts) < 3:
            raise ValueError(f"Invalid filename: {filename}")

        # Extract information
        surah_number = int(parts[0])
        surah_name = "_".join(parts[1:-1])
        reciter = parts[-1]

        # Build correct file path
        folder = os.path.dirname(filename)
        clean_filename = name + ".mp3"
        full_path = os.path.join(folder, clean_filename)

        cursor = self.conn.cursor()

        # Insert recitation
        cursor.execute("""
            INSERT OR IGNORE INTO Recitations
            (surah_number, surah_name, reciter, file_path)
            VALUES (?, ?, ?, ?)
        """, (
            surah_number,
            surah_name,
            reciter,
            full_path
        ))

        self.conn.commit()

        # Get recitation ID
        cursor.execute(
            "SELECT id FROM Recitations WHERE file_path = ?",
            (full_path,)
        )

        result = cursor.fetchone()

        return result[0] if result else None

    def load_recitations_from_folder(self, folder_path):

        if not os.path.isdir(folder_path):
            raise FileNotFoundError(
                f"Folder not found: {folder_path}"
            )

        for filename in os.listdir(folder_path):

            if filename.lower().endswith(".mp3"):

                full_path = os.path.join(folder_path, filename)

                self.add_recitation(full_path)

    def get_all_recitations(self):

        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT * FROM Recitations
            ORDER BY surah_number, reciter
        """)

        return cursor.fetchall()

    def close(self):
        self.conn.close()