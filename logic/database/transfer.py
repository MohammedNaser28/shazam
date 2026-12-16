"""Portable binary export/import for SQLite fingerprint databases.

Only files produced by ``export_database`` are supported: ``import_database``
executes the ``CREATE TABLE`` and ``CREATE INDEX`` statements stored in the
export manifest.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import zipfile
import numpy as np

EXPORT_FORMAT = "sonar_id_sqlite_export"
EXPORT_VERSION = 1


class TransferError(Exception):
    """Raised when exporting, inspecting, or importing a database fails."""


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _encode_column(table: str, col_name: str, values: list[object]) -> tuple[str, dict[str, np.ndarray]]:
    n = len(values)
    is_null = np.fromiter((v is None for v in values), dtype=np.bool_, count=n)
    non_null = [v for v in values if v is not None]
    if not non_null:
        return "null", {"null": is_null}

    has_blob = any(isinstance(v, (bytes, bytearray, memoryview)) for v in non_null)
    if has_blob:
        raise TransferError(
            f"Unsupported BLOB value in table '{table}', column '{col_name}'."
        )

    has_str = any(isinstance(v, str) for v in non_null)
    has_num = any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in non_null)
    has_bool = any(isinstance(v, bool) for v in non_null)
    if has_str and (has_num or has_bool):
        raise TransferError(
            f"Mixed text and numeric values in table '{table}', column '{col_name}'."
        )

    if has_str:
        chunks: list[bytes] = []
        lengths = np.zeros(n, dtype=np.int64)
        for i, v in enumerate(values):
            if v is not None:
                if not isinstance(v, str):
                    raise TransferError(
                        f"Unsupported value type {type(v).__name__} in table '{table}', column '{col_name}'."
                    )
                encoded = v.encode("utf-8")
                chunks.append(encoded)
                lengths[i] = len(encoded)
        joined = b"".join(chunks)
        data = np.frombuffer(joined, dtype=np.uint8).copy()
        return "text", {"null": is_null, "data": data, "lens": lengths}

    if all(isinstance(v, int) and not isinstance(v, bool) for v in non_null):
        arr = np.zeros(n, dtype=np.int64)
        try:
            for i, v in enumerate(values):
                if v is not None:
                    arr[i] = int(v)
        except OverflowError as exc:
            raise TransferError(
                f"Integer overflow in table '{table}', column '{col_name}': {exc}"
            ) from exc
        return "int", {"null": is_null, "data": arr}

    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in non_null):
        arr_f = np.zeros(n, dtype=np.float64)
        for i, v in enumerate(values):
            if v is not None:
                arr_f[i] = float(v)
        return "float", {"null": is_null, "data": arr_f}

    types = sorted({type(v).__name__ for v in non_null})
    raise TransferError(
        f"Unsupported column types {types} in table '{table}', column '{col_name}'."
    )


def _decode_column(
    kind: str,
    n: int,
    npz: np.lib.npyio.NpzFile,
    key_prefix: str,
) -> list[object]:
    null_key = f"{key_prefix}_null"
    if null_key not in npz:
        raise TransferError(f"Corrupt export: missing array '{null_key}'.")
    is_null = np.asarray(npz[null_key], dtype=np.bool_)
    if len(is_null) != n:
        raise TransferError(f"Corrupt export: length mismatch in '{null_key}'.")

    if kind == "null" or n == 0:
        return [None] * n

    data_key = f"{key_prefix}_data"
    if data_key not in npz:
        raise TransferError(f"Corrupt export: missing array '{data_key}'.")
    data = npz[data_key]

    if kind == "int":
        if len(data) != n:
            raise TransferError(f"Corrupt export: length mismatch in '{data_key}'.")
        return [None if is_null[i] else int(data[i]) for i in range(n)]

    if kind == "float":
        if len(data) != n:
            raise TransferError(f"Corrupt export: length mismatch in '{data_key}'.")
        return [None if is_null[i] else float(data[i]) for i in range(n)]

    if kind == "text":
        lens_key = f"{key_prefix}_lens"
        if lens_key not in npz:
            raise TransferError(f"Corrupt export: missing array '{lens_key}'.")
        lens = np.asarray(npz[lens_key], dtype=np.int64)
        if len(lens) != n:
            raise TransferError(f"Corrupt export: length mismatch in '{lens_key}'.")
        raw = np.asarray(data, dtype=np.uint8).tobytes()
        expected_total = int(lens.sum())
        if len(raw) != expected_total:
            raise TransferError(f"Corrupt export: byte length mismatch in '{data_key}'.")
        out: list[object] = [None] * n
        pos = 0
        for i in range(n):
            length = int(lens[i])
            if is_null[i]:
                pos += length
                continue
            out[i] = raw[pos : pos + length].decode("utf-8")
            pos += length
        return out

    raise TransferError(f"Unsupported column kind '{kind}' in manifest.")


def _read_manifest(npz: np.lib.npyio.NpzFile) -> dict:
    if "manifest" not in npz:
        raise TransferError("Invalid export file: missing manifest.")
    try:
        raw = np.asarray(npz["manifest"], dtype=np.uint8).tobytes()
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise TransferError(f"Invalid export manifest: {exc}") from exc

    if not isinstance(manifest, dict):
        raise TransferError("Invalid export manifest structure.")
    if manifest.get("format") != EXPORT_FORMAT:
        raise TransferError(
            f"Unsupported export format: {manifest.get('format')!r}."
        )
    if manifest.get("version") != EXPORT_VERSION:
        raise TransferError(
            f"Unsupported export version: {manifest.get('version')!r}."
        )
    if not isinstance(manifest.get("tables"), list) or not isinstance(manifest.get("indexes"), list):
        raise TransferError("Invalid export manifest: missing tables or indexes.")
    return manifest


def export_database(db_path: str | os.PathLike[str], out_path: str | os.PathLike[str]) -> dict[str, int]:
    """Export all user tables and indexes from a SQLite file into a compact .npz archive."""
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
    arrays: dict[str, np.ndarray] = {}
    tables_meta: list[dict] = []
    indexes_meta: list[dict] = []
    counts: dict[str, int] = {}

    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(uri, uri=True)
        cur = conn.cursor()
        cur.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY rowid"
        )
        tables = cur.fetchall()

        for t_idx, (t_name, t_sql) in enumerate(tables):
            if not t_sql:
                raise TransferError(f"Missing CREATE TABLE SQL for '{t_name}'.")
            cur.execute(f"PRAGMA table_info({_quote_ident(t_name)})")
            col_names = [row[1] for row in cur.fetchall()]
            if not col_names:
                raise TransferError(f"Table '{t_name}' has no columns.")

            cur.execute(f"SELECT * FROM {_quote_ident(t_name)}")
            rows = cur.fetchall()
            n_rows = len(rows)
            counts[t_name] = n_rows

            cols_meta: list[dict[str, str]] = []
            for c_idx, c_name in enumerate(col_names):
                col_values = [row[c_idx] for row in rows]
                kind, col_arrays = _encode_column(t_name, c_name, col_values)
                prefix = f"t{t_idx}_c{c_idx}"
                for suffix, arr in col_arrays.items():
                    arrays[f"{prefix}_{suffix}"] = arr
                cols_meta.append({"name": c_name, "kind": kind})

            tables_meta.append(
                {
                    "name": t_name,
                    "sql": t_sql,
                    "row_count": n_rows,
                    "columns": cols_meta,
                }
            )

        cur.execute(
            "SELECT name, tbl_name, sql FROM sqlite_master "
            "WHERE type='index' AND sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
            "ORDER BY rowid"
        )
        for i_name, tbl_name, i_sql in cur.fetchall():
            indexes_meta.append({"name": i_name, "table": tbl_name, "sql": i_sql})
    except TransferError:
        raise
    except sqlite3.Error as exc:
        raise TransferError(f"Failed reading SQLite database '{db_path}': {exc}") from exc
    finally:
        if conn is not None:
            conn.close()

    manifest = {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "tables": tables_meta,
        "indexes": indexes_meta,
    }
    arrays["manifest"] = np.frombuffer(
        json.dumps(manifest, ensure_ascii=False).encode("utf-8"), dtype=np.uint8
    ).copy()

    try:
        with open(tmp_out, "wb") as f:
            np.savez_compressed(f, **arrays)
        os.replace(tmp_out, out)
    except Exception as exc:
        if tmp_out.exists():
            tmp_out.unlink(missing_ok=True)
        raise TransferError(f"Failed writing export file '{out_path}': {exc}") from exc

    return counts


def info(export_path: str | os.PathLike[str]) -> dict[str, int]:
    """Read table row counts from an export file without importing it."""
    path = Path(export_path)
    if not path.is_file():
        raise TransferError(f"Export file not found: {export_path}")
    try:
        with np.load(path, allow_pickle=False) as npz:
            manifest = _read_manifest(npz)
            return {str(t["name"]): int(t["row_count"]) for t in manifest["tables"]}
    except TransferError:
        raise
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as exc:
        raise TransferError(f"Invalid or unreadable export file '{export_path}': {exc}") from exc


def import_database(
    export_path: str | os.PathLike[str],
    db_path: str | os.PathLike[str],
    overwrite: bool = False,
) -> dict[str, int]:
    """Rebuild a SQLite database from an export archive produced by ``export_database``."""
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

    counts: dict[str, int] = {}
    conn: sqlite3.Connection | None = None
    try:
        with np.load(src, allow_pickle=False) as npz:
            manifest = _read_manifest(npz)
            conn = sqlite3.connect(tmp_db)
            conn.execute("BEGIN")

            for t_idx, t_meta in enumerate(manifest["tables"]):
                t_name = str(t_meta["name"])
                t_sql = str(t_meta["sql"])
                n_rows = int(t_meta["row_count"])
                cols_meta = t_meta["columns"]

                conn.execute(t_sql)
                if n_rows > 0:
                    col_lists = [
                        _decode_column(
                            str(col["kind"]),
                            n_rows,
                            npz,
                            f"t{t_idx}_c{c_idx}",
                        )
                        for c_idx, col in enumerate(cols_meta)
                    ]
                    quoted_cols = ", ".join(_quote_ident(str(c["name"])) for c in cols_meta)
                    placeholders = ", ".join("?" for _ in cols_meta)
                    insert_sql = (
                        f"INSERT INTO {_quote_ident(t_name)} ({quoted_cols}) "
                        f"VALUES ({placeholders})"
                    )
                    conn.executemany(insert_sql, zip(*col_lists))

                actual = conn.execute(
                    f"SELECT COUNT(*) FROM {_quote_ident(t_name)}"
                ).fetchone()[0]
                if int(actual) != n_rows:
                    raise TransferError(
                        f"Row count mismatch for '{t_name}': expected {n_rows}, got {actual}."
                    )
                counts[t_name] = n_rows

            for idx_meta in manifest["indexes"]:
                conn.execute(str(idx_meta["sql"]))

            conn.commit()
            conn.close()
            conn = None

        os.replace(tmp_db, dst)
    except TransferError:
        if conn is not None:
            conn.close()
        if tmp_db.exists():
            tmp_db.unlink(missing_ok=True)
        raise
    except (OSError, ValueError, zipfile.BadZipFile, sqlite3.Error, KeyError) as exc:
        if conn is not None:
            conn.close()
        if tmp_db.exists():
            tmp_db.unlink(missing_ok=True)
        raise TransferError(f"Failed importing '{export_path}': {exc}") from exc

    return counts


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
            print(f"Archive ({_format_counts(counts, args.export_path)})")
        return 0
    except TransferError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_cli())
