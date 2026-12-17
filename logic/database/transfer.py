"""Plain-SQL export and import for SQLite fingerprint databases.

Exports produce a UTF-8 SQL script (optionally gzip-compressed when the path
ends with ``.gz``) starting with a metadata comment line and followed by
``sqlite3.Connection.iterdump()`` statements. Imports parse statements one by
one with ``sqlite3.complete_statement`` and allow only a strict safe subset of
SQL statements before atomically replacing the target database.
"""
from __future__ import annotations

import argparse
import gzip
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import zlib
from typing import IO

EXPORT_VERSION = 1
_HEADER_RE = re.compile(r"^-- fingerprint-db-export-sql v(\d+) tables:(.*)$")

_IDENT_PATTERN = (
    r'"[^"]*(?:""[^"]*)*"'
    r"|\[[^\]]*\]"
    r"|`[^`]*(?:``[^`]*)*`"
    r"|[A-Za-z_][A-Za-z0-9_$]*"
)
_RE_BEGIN = re.compile(r"^BEGIN(?:\s+TRANSACTION)?\s*;?\s*$", re.IGNORECASE)
_RE_COMMIT = re.compile(r"^COMMIT(?:\s+TRANSACTION)?\s*;?\s*$", re.IGNORECASE)
_RE_CREATE_TABLE = re.compile(
    rf"^CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?({_IDENT_PATTERN})\s*\(",
    re.IGNORECASE,
)
_RE_CREATE_INDEX = re.compile(
    rf"^CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?({_IDENT_PATTERN})\s+ON\s+({_IDENT_PATTERN})(?=\s|\()",
    re.IGNORECASE,
)
_RE_INSERT_INTO = re.compile(
    rf"^INSERT\s+INTO\s+({_IDENT_PATTERN})(?=\s|\()",
    re.IGNORECASE,
)
_RE_SQLITE_SEQ_DELETE = re.compile(
    r'^DELETE\s+FROM\s+(?:"sqlite_sequence"|sqlite_sequence)\s*;?\s*$',
    re.IGNORECASE,
)
_RE_SQLITE_SEQ_INSERT = re.compile(
    r'^INSERT\s+INTO\s+(?:"sqlite_sequence"|sqlite_sequence)\s+VALUES\s*\(\s*\'(?:[^\']|\'\')*\'\s*,\s*-?\d+\s*\)\s*;?\s*$',
    re.IGNORECASE,
)


class TransferError(Exception):
    """Raised when exporting, inspecting, or importing a database fails."""


def _is_gzip(path: Path) -> bool:
    return path.name.lower().endswith(".gz")


def _open_text(path: Path, mode: str, use_gzip: bool | None = None) -> IO[str]:
    gz = _is_gzip(path) if use_gzip is None else use_gzip
    if gz:
        return gzip.open(path, mode, encoding="utf-8", newline="")
    return open(path, mode, encoding="utf-8", newline="")


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _unquote_ident(token: str) -> str:
    if token.startswith('"') and token.endswith('"'):
        return token[1:-1].replace('""', '"')
    if token.startswith("`") and token.endswith("`"):
        return token[1:-1].replace("``", "`")
    if token.startswith("[") and token.endswith("]"):
        return token[1:-1]
    return token


def _inspect_tables_and_check_blobs(conn: sqlite3.Connection) -> dict[str, int]:
    """Count rows in user tables and reject any table containing BLOB values."""
    cur = conn.cursor()
    tables = cur.execute(
        "SELECT name, sql FROM sqlite_master "
        "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY rowid"
    ).fetchall()

    counts: dict[str, int] = {}
    for t_name, t_sql in tables:
        if not t_sql:
            raise TransferError(f"Missing CREATE TABLE SQL for '{t_name}'.")
        q_name = _quote_ident(t_name)
        col_names = [row[1] for row in cur.execute(f"PRAGMA table_info({q_name})").fetchall()]
        if not col_names:
            raise TransferError(f"Table '{t_name}' has no columns.")

        counts[t_name] = int(cur.execute(f"SELECT COUNT(*) FROM {q_name}").fetchone()[0])

        type_exprs = ", ".join(f"typeof({_quote_ident(c)})" for c in col_names)
        blob_pred = " OR ".join(f"typeof({_quote_ident(c)}) = 'blob'" for c in col_names)
        blob_row = cur.execute(
            f"SELECT {type_exprs} FROM {q_name} WHERE {blob_pred} LIMIT 1"
        ).fetchone()
        if blob_row is not None:
            for c_name, col_type in zip(col_names, blob_row):
                if col_type == "blob":
                    raise TransferError(
                        f"Unsupported BLOB value in table '{t_name}', column '{c_name}'."
                    )
    return counts


def _format_header(counts: dict[str, int]) -> str:
    tables_part = " ".join(f"{name}={cnt}" for name, cnt in counts.items())
    if tables_part:
        return f"-- fingerprint-db-export-sql v{EXPORT_VERSION} tables: {tables_part}"
    return f"-- fingerprint-db-export-sql v{EXPORT_VERSION} tables:"


def _parse_header(first_line: str) -> dict[str, int]:
    if first_line == "":
        raise TransferError("Invalid export file: file is empty.")
    line = first_line.rstrip("\r\n")
    match = _HEADER_RE.match(line)
    if match is None:
        raise TransferError("Invalid export file: missing SQL export header.")

    version = int(match.group(1))
    if version != EXPORT_VERSION:
        raise TransferError(
            f"Unsupported export version: v{version} (expected v{EXPORT_VERSION})."
        )

    counts: dict[str, int] = {}
    raw_tables = match.group(2).strip()
    if not raw_tables:
        return counts

    for token in raw_tables.split():
        name, sep, count_str = token.rpartition("=")
        if not sep or not name:
            raise TransferError("Invalid export header: malformed table entry.")
        try:
            cnt = int(count_str)
        except ValueError as exc:
            raise TransferError(
                f"Invalid export header: bad row count for '{name}'."
            ) from exc
        if cnt < 0:
            raise TransferError(f"Invalid export header: negative row count for '{name}'.")
        if name in counts:
            raise TransferError(f"Invalid export header: duplicate table '{name}'.")
        counts[name] = cnt
    return counts


def _strip_leading_ws_and_comments(sql: str) -> str:
    """Remove leading whitespace, ``--`` line comments, and ``/* ... */`` block comments."""
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch.isspace():
            i += 1
        elif sql.startswith("--", i):
            nl = sql.find("\n", i + 2)
            if nl == -1:
                return ""
            i = nl + 1
        elif sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            if end == -1:
                raise TransferError("Malformed SQL comment in export file.")
            i = end + 2
        else:
            break
    return sql[i:]


def _split_sql_statements(sql: str) -> list[str]:
    """Split SQL text on semicolons outside quotes, identifiers, and comments."""
    statements: list[str] = []
    n = len(sql)
    start = 0
    i = 0
    while i < n:
        ch = sql[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
        elif ch == "[":
            end = sql.find("]", i + 1)
            i = n if end == -1 else end + 1
        elif sql.startswith("--", i):
            nl = sql.find("\n", i + 2)
            i = n if nl == -1 else nl + 1
        elif sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            if end == -1:
                raise TransferError("Malformed SQL comment in export file.")
            i = end + 2
        elif ch == ";":
            statements.append(sql[start : i + 1])
            i += 1
            start = i
        else:
            i += 1
    tail = sql[start:]
    if _strip_leading_ws_and_comments(tail):
        statements.append(tail)
    return statements


def _statement_type(stmt: str) -> str:
    words = re.findall(r"[A-Za-z_]+", stmt[:80])
    if not words:
        return "UNKNOWN"
    first = words[0].upper()
    if len(words) > 1 and first in ("CREATE", "DROP", "ATTACH", "DETACH", "DELETE", "ALTER"):
        return f"{first} {words[1].upper()}"
    return first


def _validate_single_statement(stmt: str) -> str | None:
    """Validate one SQL statement against the import allowlist or raise TransferError."""
    cleaned = _strip_leading_ws_and_comments(stmt)
    if not cleaned:
        return None

    if _RE_BEGIN.match(cleaned) or _RE_COMMIT.match(cleaned):
        return cleaned

    m_table = _RE_CREATE_TABLE.match(cleaned)
    if m_table is not None:
        t_name = _unquote_ident(m_table.group(1))
        if t_name.lower().startswith("sqlite_"):
            raise TransferError(
                f"Disallowed CREATE TABLE targeting internal table '{t_name}'."
            )
        return cleaned

    m_idx = _RE_CREATE_INDEX.match(cleaned)
    if m_idx is not None:
        idx_name = _unquote_ident(m_idx.group(1))
        tbl_name = _unquote_ident(m_idx.group(2))
        if idx_name.lower().startswith("sqlite_") or tbl_name.lower().startswith("sqlite_"):
            raise TransferError(
                f"Disallowed CREATE INDEX targeting internal name '{idx_name}' on '{tbl_name}'."
            )
        return cleaned

    m_ins = _RE_INSERT_INTO.match(cleaned)
    if m_ins is not None:
        t_name = _unquote_ident(m_ins.group(1))
        if t_name.lower() == "sqlite_sequence":
            if not _RE_SQLITE_SEQ_INSERT.match(cleaned):
                raise TransferError(
                    "Disallowed INSERT statement targeting 'sqlite_sequence'."
                )
            return cleaned
        if t_name.lower().startswith("sqlite_"):
            raise TransferError(
                f"Disallowed INSERT INTO internal table '{t_name}'."
            )
        return cleaned

    if _RE_SQLITE_SEQ_DELETE.match(cleaned):
        return cleaned

    stmt_type = _statement_type(cleaned)
    raise TransferError(f"Disallowed SQL statement '{stmt_type}' in export file.")


def _validate_chunk(chunk: str) -> list[str]:
    """Validate a complete SQL chunk (normally 1 statement) and return allowed statements."""
    stripped = chunk.strip()
    if not stripped:
        return []

    # Fast path for the common single-statement line with no embedded semicolons or comments.
    if (
        stripped.endswith(";")
        and ";" not in stripped[:-1]
        and not stripped.startswith(("--", "/*"))
    ):
        validated = _validate_single_statement(stripped)
        return [validated] if validated is not None else []

    out: list[str] = []
    for part in _split_sql_statements(chunk):
        validated = _validate_single_statement(part)
        if validated is not None:
            out.append(validated)
    return out


def _replace_with_retry(
    src: Path, dst: Path, retries: int = 5, delay: float = 0.1
) -> None:
    """Atomically replace dst with src, retrying brief Windows file-lock errors."""
    for attempt in range(retries):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:
            if attempt == retries - 1:
                raise TransferError(
                    f"Could not replace '{dst.name}' because it is in use by another process. "
                    "Close the database in the app and try again."
                ) from exc
            time.sleep(delay)


def export_database(
    db_path: str | os.PathLike[str],
    out_path: str | os.PathLike[str],
) -> dict[str, int]:
    """Export all user tables and indexes from a SQLite file into a plain SQL script."""
    src_path = Path(db_path)
    if not src_path.is_file():
        raise TransferError(f"Database file not found: {db_path}")

    out = Path(out_path)
    if out.parent:
        out.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = Path(str(out) + ".tmp")
    if tmp_out.exists():
        tmp_out.unlink()

    uri = f"{src_path.resolve().as_uri()}?mode=ro"
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(uri, uri=True)
        counts = _inspect_tables_and_check_blobs(conn)
        header = _format_header(counts)

        with _open_text(tmp_out, "wt", use_gzip=_is_gzip(out)) as f:
            f.write(header)
            f.write("\n")
            for stmt in conn.iterdump():
                if stmt == 'ANALYZE "sqlite_master";':
                    continue
                f.write(stmt)
                f.write("\n")

        _replace_with_retry(tmp_out, out)
        return counts
    except TransferError:
        if tmp_out.exists():
            tmp_out.unlink(missing_ok=True)
        raise
    except (sqlite3.Error, OSError, ValueError) as exc:
        if tmp_out.exists():
            tmp_out.unlink(missing_ok=True)
        raise TransferError(f"Failed exporting SQLite database '{db_path}': {exc}") from exc
    finally:
        if conn is not None:
            conn.close()


def info(export_path: str | os.PathLike[str]) -> dict[str, int]:
    """Read table row counts from the first line of a SQL export file."""
    path = Path(export_path)
    if not path.is_file():
        raise TransferError(f"Export file not found: {export_path}")
    try:
        with _open_text(path, "rt") as f:
            first_line = f.readline()
        return _parse_header(first_line)
    except TransferError:
        raise
    except (OSError, UnicodeDecodeError, EOFError, zlib.error, ValueError) as exc:
        raise TransferError(f"Invalid or unreadable export file '{export_path}': {exc}") from exc


def import_database(
    export_path: str | os.PathLike[str],
    db_path: str | os.PathLike[str],
    overwrite: bool = False,
) -> dict[str, int]:
    """Rebuild a SQLite database from a validated plain-SQL export script."""
    src = Path(export_path)
    if not src.is_file():
        raise TransferError(f"Export file not found: {export_path}")

    dst = Path(db_path)
    if dst.exists() and not overwrite:
        raise TransferError(
            f"Destination database already exists: {db_path} (use overwrite=True or --force)."
        )

    if dst.parent:
        dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = Path(str(dst) + ".tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    conn: sqlite3.Connection | None = None
    try:
        with _open_text(src, "rt") as f:
            expected_counts = _parse_header(f.readline())
            conn = sqlite3.connect(tmp_db)

            buf: list[str] = []
            for line in f:
                if not buf and (not line.strip() or line.lstrip().startswith("--")):
                    continue
                buf.append(line)
                chunk = "".join(buf)
                if sqlite3.complete_statement(chunk):
                    buf.clear()
                    for stmt in _validate_chunk(chunk):
                        conn.execute(stmt)

            if buf and _strip_leading_ws_and_comments("".join(buf)):
                raise TransferError(
                    "Invalid export file: incomplete SQL statement at end of file."
                )

        if conn is None:
            raise TransferError("Invalid export file: no SQL statements executed.")
        if conn.in_transaction:
            raise TransferError("Invalid export file: transaction was not committed.")

        actual_tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        if actual_tables != set(expected_counts.keys()):
            raise TransferError(
                "Table mismatch between export header and imported database."
            )

        for t_name, expected_rows in expected_counts.items():
            actual_rows = int(
                conn.execute(f"SELECT COUNT(*) FROM {_quote_ident(t_name)}").fetchone()[0]
            )
            if actual_rows != expected_rows:
                raise TransferError(
                    f"Row count mismatch for '{t_name}': expected {expected_rows}, got {actual_rows}."
                )

        conn.close()
        conn = None
        _replace_with_retry(tmp_db, dst)
        return expected_counts
    except TransferError:
        if tmp_db.exists():
            tmp_db.unlink(missing_ok=True)
        raise
    except (OSError, UnicodeDecodeError, EOFError, zlib.error, sqlite3.Error, ValueError) as exc:
        if tmp_db.exists():
            tmp_db.unlink(missing_ok=True)
        raise TransferError(f"Failed importing '{export_path}': {exc}") from exc
    finally:
        if conn is not None:
            conn.close()


def _format_counts(counts: dict[str, int], archive_path: str | os.PathLike[str]) -> str:
    size_mb = os.path.getsize(archive_path) / (1024.0 * 1024.0)
    parts = ", ".join(f"{name}: {cnt}" for name, cnt in counts.items()) or "no tables"
    return f"{parts} | Export size: {size_mb:.3f} MB"


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="logic.database.transfer")
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("db_path")
    p_exp.add_argument("out_path")

    p_imp = sub.add_parser("import")
    p_imp.add_argument("export_path")
    p_imp.add_argument("db_path")
    p_imp.add_argument("--force", action="store_true")

    p_info = sub.add_parser("export-info")
    p_info.add_argument("export_path")

    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            counts = export_database(args.db_path, args.out_path)
            print(f"Exported ({_format_counts(counts, args.out_path)})")
        elif args.command == "import":
            counts = import_database(args.export_path, args.db_path, overwrite=args.force)
            print(f"Imported ({_format_counts(counts, args.export_path)})")
        elif args.command == "export-info":
            counts = info(args.export_path)
            print(f"SQL export ({_format_counts(counts, args.export_path)})")
        return 0
    except TransferError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_cli())
