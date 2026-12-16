"""Generate clean Sonar ID PNG and multi-size ICO icons using only Python stdlib."""
from __future__ import annotations

import math
from pathlib import Path
import struct
import zlib

_OUT_DIR = Path(__file__).resolve().parent
_BG = (11, 11, 12, 255)
_PANEL = (17, 17, 19, 255)
_ACCENT = (61, 214, 198, 255)
_ACCENT_SOFT = (61, 214, 198, 130)


def _blend(dst: tuple[int, int, int, int], src: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    sa = src[3] / 255.0
    da = dst[3] / 255.0
    out_a = sa + da * (1.0 - sa)
    if out_a <= 0.0:
        return (0, 0, 0, 0)
    r = int(round((src[0] * sa + dst[0] * da * (1.0 - sa)) / out_a))
    g = int(round((src[1] * sa + dst[1] * da * (1.0 - sa)) / out_a))
    b = int(round((src[2] * sa + dst[2] * da * (1.0 - sa)) / out_a))
    return (r, g, b, int(round(out_a * 255.0)))


def _inside_rounded_rect(x: float, y: float, size: int, radius: float) -> bool:
    margin = size * 0.06
    x0, y0 = margin, margin
    x1, y1 = size - margin, size - margin
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + radius), x1 - radius)
    cy = min(max(y, y0 + radius), y1 - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2


def _render_rgba(size: int) -> bytes:
    cx = size / 2.0
    cy = size / 2.0
    radius = size * 0.22
    outer_r = size * 0.34
    inner_r = size * 0.20
    ring_w = max(1.5, size * 0.045)
    bar_heights = (0.14, 0.28, 0.42, 0.28, 0.14)
    bar_w = max(1.5, size * 0.045)
    bar_gap = size * 0.095
    start_x = cx - ((len(bar_heights) - 1) * bar_gap) / 2.0

    rows = bytearray()
    for py in range(size):
        rows.append(0)
        y = py + 0.5
        for px in range(size):
            x = px + 0.5
            if not _inside_rounded_rect(x, y, size, radius):
                rows.extend((0, 0, 0, 0))
                continue

            col = _BG
            dist = math.hypot(x - cx, y - cy)
            if abs(dist - outer_r) <= ring_w * 0.55:
                col = _blend(col, _ACCENT_SOFT)
            elif dist <= outer_r and abs(dist - inner_r) <= ring_w * 0.45:
                col = _blend(col, _PANEL)

            for idx, frac in enumerate(bar_heights):
                bx = start_x + idx * bar_gap
                half_h = (size * frac) * 0.5
                if abs(x - bx) <= bar_w * 0.5 and abs(y - cy) <= half_h:
                    col = _ACCENT
                    break

            rows.extend(col)
    return bytes(rows)


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    body = tag + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def _encode_png(size: int) -> bytes:
    raw = _render_rgba(size)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw, level=9)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def _encode_ico(sizes: tuple[int, ...]) -> bytes:
    images = [(sz, _encode_png(sz)) for sz in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = []
    blobs = []
    for sz, png_bytes in images:
        dim = 0 if sz >= 256 else sz
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png_bytes), offset))
        blobs.append(png_bytes)
        offset += len(png_bytes)
    return header + b"".join(entries) + b"".join(blobs)


def main() -> None:
    (_OUT_DIR / "sonar_id.png").write_bytes(_encode_png(256))
    (_OUT_DIR / "sonar_id.ico").write_bytes(_encode_ico((256, 64, 48, 32, 16)))


if __name__ == "__main__":
    main()
