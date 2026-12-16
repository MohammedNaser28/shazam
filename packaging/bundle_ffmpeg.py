"""Copy static ffmpeg binary from imageio-ffmpeg into packaging/bin/ for PyInstaller."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat

import imageio_ffmpeg


def main() -> None:
    src = Path(imageio_ffmpeg.get_ffmpeg_exe())
    if not src.is_file():
        raise FileNotFoundError(f"imageio-ffmpeg executable not found: {src}")

    out_dir = Path(__file__).resolve().parent / "bin"
    out_dir.mkdir(parents=True, exist_ok=True)
    dst_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    dst = out_dir / dst_name
    shutil.copy2(src, dst)
    if os.name != "nt":
        dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Bundled ffmpeg: {src} -> {dst}")


if __name__ == "__main__":
    main()
