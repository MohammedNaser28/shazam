import sqlite3
import os
import sys

_MEIPASS = getattr(sys, "_MEIPASS", None)
if _MEIPASS:
    SCHEMA_PATH = os.path.join(_MEIPASS, "logic", "database", "schema.sql")
else:
    SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


class RecitationDatabase:

    def __init__(self, db_path="quran_database.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        try:
            self.create_tables()
        except Exception:
            self.conn.close()
            raise

    # CREATE
    def create_tables(self):
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema_sql = f.read()
        self.conn.executescript(schema_sql)
        self.conn.commit()

    # UPDATE
    def update_recitation(self, recitation_id, new_reciter):
        cursor = self.conn.cursor()

        cursor.execute("""
            UPDATE Recitations
            SET reciter = ?
            WHERE id = ?
        """, (new_reciter, recitation_id))

        self.conn.commit()

        return cursor.rowcount > 0

    # SELECT
    def select_recitations(self):
        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT * FROM Recitations
            ORDER BY surah_number, reciter
        """)

        return cursor.fetchall()

    def add_recitation(self, filename):
        base = os.path.basename(filename)
        name, _ext = os.path.splitext(base)
        if not name:
            name = base

        parts = [part.strip() for part in name.split("_")]

        if len(parts) >= 3 and parts[0].isdigit() and parts[1] and any(parts[2:]):
            surah_number = int(parts[0])
            surah_name = parts[1]
            reciter = " ".join(part for part in parts[2:] if part)
        else:
            surah_number = 0
            surah_name = name.replace("_", " ")
            reciter = ""

        full_path = filename

        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT OR IGNORE INTO Recitations
            (surah_number, surah_name, reciter, file_path)
            VALUES (?, ?, ?, ?)
        """, (surah_number, surah_name, reciter, full_path))

        self.conn.commit()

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
            if os.path.splitext(filename)[1].lower() in (".mp3", ".wav"):
                full_path = os.path.join(folder_path, filename)
                self.add_recitation(full_path)

    # Keep old method name for compatibility
    def get_all_recitations(self):
        return self.select_recitations()

    def close(self):
        if getattr(self, "conn", None) is not None:
            self.conn.close()