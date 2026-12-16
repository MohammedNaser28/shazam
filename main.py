"""
python main.py build data/songs db.sqlite
python main.py identify clip.wav db.sqlite
python main.py gui db.sqlite          (needs: pip install PySide6)
"""
import argparse
import os
import sys

from logic import config
from logic.audio import load_and_preprocess
from logic.database.transfer import TransferError, export_database, import_database, info
from logic.recognition.pipeline import build_database, load_database
from logic.recognition.identify import identify


def cmd_build(args):
    def show(done, total, name):
        print(f"[{done}/{total}] {name}")
    index, database = build_database(args.songs_folder, args.db_path, progress=show)
    print(f"Done: {database.count()} tracks.")


def cmd_identify(args):
    index, database = load_database(args.db_path)
    r = identify(args.clip, index, database)
    if not r.matched:
        print("No match found.")
    else:
        print(f"Title:      {r.title}")
        print(f"Confidence: {r.confidence:.2f}   (votes: {r.votes})")
        print(f"Offset:     {r.offset_seconds:.2f} s")
    print(f"Query processing time:  {r.query_processing_seconds:.4f} s")
    print(f"Database matching time: {r.database_matching_seconds:.4f} s")
    print(f"Avg hash lookup time:   {r.avg_hash_lookup_seconds:.8f} s")


def cmd_gui(args):
    from gui.app import run
    run(db_path=args.db_path)


def _format_transfer_summary(counts, export_path):
    size_mb = os.path.getsize(export_path) / (1024.0 * 1024.0)
    parts = ", ".join(f"{name}: {cnt}" for name, cnt in counts.items()) or "no tables"
    return f"{parts} | Export size: {size_mb:.3f} MB"


def cmd_export(args):
    counts = export_database(args.db_path, args.out_path)
    print(f"Exported ({_format_transfer_summary(counts, args.out_path)})")


def cmd_import(args):
    counts = import_database(args.export_path, args.db_path, overwrite=args.force)
    print(f"Imported ({_format_transfer_summary(counts, args.export_path)})")


def cmd_export_info(args):
    counts = info(args.export_path)
    print(f"SQL export ({_format_transfer_summary(counts, args.export_path)})")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build");    b.add_argument("songs_folder"); b.add_argument("db_path"); b.set_defaults(func=cmd_build)
    i = sub.add_parser("identify"); i.add_argument("clip");         i.add_argument("db_path"); i.set_defaults(func=cmd_identify)

    g = sub.add_parser("gui");      g.add_argument("db_path", nargs="?", default=None); g.set_defaults(func=cmd_gui)

    e = sub.add_parser("export");      e.add_argument("db_path");     e.add_argument("out_path");  e.set_defaults(func=cmd_export)
    im = sub.add_parser("import");     im.add_argument("export_path"); im.add_argument("db_path"); im.add_argument("--force", action="store_true"); im.set_defaults(func=cmd_import)
    ei = sub.add_parser("export-info"); ei.add_argument("export_path"); ei.set_defaults(func=cmd_export_info)

    if len(sys.argv) <= 1:
        sys.exit(cmd_gui(argparse.Namespace(db_path=None)))

    args = parser.parse_args()
    try:
        args.func(args)
    except (ValueError, TransferError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
