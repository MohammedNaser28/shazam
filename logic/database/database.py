import os
from pathlib import Path
import sqlite3
import sys
import time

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


_SQLITE_HEADER = b"SQLite format 3\x00"


def _same_file_path(a: str | os.PathLike[str], b: str | os.PathLike[str]) -> bool:
    pa = Path(a).resolve()
    pb = Path(b).resolve()
    if pa == pb:
        return True
    if pa.exists() and pb.exists():
        try:
            return os.path.samefile(pa, pb)
        except OSError:
            return False
    return False


def _replace_file_with_retry(
    src: Path, dst: Path, retries: int = 5, delay: float = 0.1
) -> None:
    for attempt in range(retries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(delay)


def _remove_sqlite_sidecars(db_path: Path) -> None:
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(str(db_path) + suffix)
        if sidecar.exists():
            try:
                sidecar.unlink()
            except OSError:
                pass


def validate_sqlite_backup(backup_path: str | os.PathLike[str]) -> tuple[int, int]:
    """Validate that backup_path is a readable SQLite database with the expected tables."""
    src = Path(backup_path)
    if not src.is_file():
        raise ValueError(f"Backup file not found: {backup_path}")

    with open(src, "rb") as f:
        header = f.read(len(_SQLITE_HEADER))
    if header != _SQLITE_HEADER:
        raise ValueError("Selected file is not a valid SQLite database.")

    uri = f"{src.resolve().as_uri()}?mode=ro"
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(uri, uri=True)
        check = conn.execute("PRAGMA quick_check(1)").fetchone()
        if not check or check[0] != "ok":
            raise ValueError("Selected SQLite database failed integrity check.")
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if not {"Recitations", "Fingerprints"}.issubset(tables):
            raise ValueError(
                "Selected SQLite file does not contain Sonar ID library tables."
            )
        n_tracks = int(conn.execute("SELECT COUNT(*) FROM Recitations").fetchone()[0])
        n_fps = int(conn.execute("SELECT COUNT(*) FROM Fingerprints").fetchone()[0])
        return n_tracks, n_fps
    except sqlite3.Error as exc:
        raise ValueError(f"Invalid SQLite database '{src.name}': {exc}") from exc
    finally:
        if conn is not None:
            conn.close()


def backup_sqlite_database(
    src_path: str | os.PathLike[str],
    dst_path: str | os.PathLike[str],
    source_conn: sqlite3.Connection | None = None,
) -> None:
    """Create an online SQLite backup using sqlite3.Connection.backup()."""
    src = Path(src_path)
    dst = Path(dst_path)
    if not src.is_file() and source_conn is None:
        raise ValueError(f"Database file not found: {src_path}")
    if _same_file_path(src, dst):
        raise ValueError("Backup destination cannot overwrite the currently opened database.")

    if dst.parent:
        dst.parent.mkdir(parents=True, exist_ok=True)

    tmp_dst = Path(str(dst) + ".backup.tmp")
    if tmp_dst.exists():
        tmp_dst.unlink(missing_ok=True)

    opened_src: sqlite3.Connection | None = None
    dst_conn: sqlite3.Connection | None = None
    try:
        if source_conn is not None:
            src_conn = source_conn
        else:
            uri = f"{src.resolve().as_uri()}?mode=ro"
            opened_src = sqlite3.connect(uri, uri=True)
            src_conn = opened_src

        dst_conn = sqlite3.connect(tmp_dst)
        src_conn.backup(dst_conn)
        dst_conn.close()
        dst_conn = None
        _replace_file_with_retry(tmp_dst, dst)
    except Exception:
        if dst_conn is not None:
            dst_conn.close()
        if tmp_dst.exists():
            tmp_dst.unlink(missing_ok=True)
        raise
    finally:
        if dst_conn is not None:
            dst_conn.close()
        if opened_src is not None:
            opened_src.close()


def restore_sqlite_database(
    backup_path: str | os.PathLike[str],
    target_path: str | os.PathLike[str],
) -> tuple[int, int]:
    """Validate backup_path and safely restore it to target_path via SQLite Backup API.

    Caller must close any active connections to target_path before calling this.
    """
    counts = validate_sqlite_backup(backup_path)
    src = Path(backup_path)
    dst = Path(target_path)
    if _same_file_path(src, dst):
        raise ValueError("Selected backup file is already the active database.")

    if dst.parent:
        dst.parent.mkdir(parents=True, exist_ok=True)

    safety_path: Path | None = None
    if dst.is_file():
        safety_path = Path(str(dst) + ".safety.bak")
        try:
            backup_sqlite_database(dst, safety_path)
        except Exception:
            if safety_path.exists():
                safety_path.unlink(missing_ok=True)
            safety_path = None

    tmp_dst = Path(str(dst) + ".restore.tmp")
    if tmp_dst.exists():
        tmp_dst.unlink(missing_ok=True)

    src_conn: sqlite3.Connection | None = None
    dst_conn: sqlite3.Connection | None = None
    try:
        uri = f"{src.resolve().as_uri()}?mode=ro"
        src_conn = sqlite3.connect(uri, uri=True)
        dst_conn = sqlite3.connect(tmp_dst)
        src_conn.backup(dst_conn)
        dst_conn.close()
        dst_conn = None
        src_conn.close()
        src_conn = None

        _replace_file_with_retry(tmp_dst, dst)
        _remove_sqlite_sidecars(dst)
        if safety_path is not None and safety_path.exists():
            safety_path.unlink(missing_ok=True)
        return counts
    except Exception:
        if dst_conn is not None:
            dst_conn.close()
        if src_conn is not None:
            src_conn.close()
        if tmp_dst.exists():
            tmp_dst.unlink(missing_ok=True)
        if safety_path is not None and safety_path.is_file() and not dst.is_file():
            try:
                _replace_file_with_retry(safety_path, dst)
            except Exception:
                pass
        if safety_path is not None and safety_path.exists():
            safety_path.unlink(missing_ok=True)
        raise