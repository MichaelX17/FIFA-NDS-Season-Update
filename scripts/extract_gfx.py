#!/usr/bin/env python3
"""
extract_gfx.py - Extract club logos (logos.dat), kits (kits.dat), and faces (faces.dat)
from FIFA 11 NDS into standard RGBA/RGB .png files.

Binary Formats (verified):
  Archive container:
    - uint32 count
    - uint32 offsets[count] (relative to end of offset table = 4 + count * 4)
    - zlib-compressed payloads (repeated offsets indicate shared/empty slots)

  logos.dat (1,024 entries):
    - 16-byte header: uint32 width (70), uint32 height (70), uint32 flags (1), uint32 pad (0)
    - 128-byte palette: 64 x uint16 little-endian BGR555 (bit 15 = opaque flag)
    - 4,900-byte pixel array: 70 x 70 linear A2I6 (bits 7..6 = 2-bit alpha 0..3, bits 5..0 = palette idx 0..63)

  faces.dat (355 entries):
    - Same A2I6 format as logos.dat, with 48 x 48 dimensions (16 + 128 + 2,304 = 2,448 bytes)

  kits.dat (2,048 entries):
    - 512-byte palette: 256 x uint16 little-endian BGR555
    - 16,384-byte pixel array: 128 x 128 linear 8bpp indexed pixels
"""

import argparse
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = WORKSPACE_ROOT / "extracted" / "data" / "DATA"
DEFAULT_OUT_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_samples"


def bgr555_to_rgb888(val: int) -> tuple[int, int, int]:
    """Convert Nintendo DS 15-bit BGR555 (XBBBBBGGGGGRRRRR) to 8-bit (R, G, B)."""
    r5 = val & 0x1F
    g5 = (val >> 5) & 0x1F
    b5 = (val >> 10) & 0x1F
    return (
        (r5 << 3) | (r5 >> 2),
        (g5 << 3) | (g5 >> 2),
        (b5 << 3) | (b5 >> 2),
    )


def read_archive_entries(archive_path: Path) -> tuple[int, list[int], bytes]:
    data = archive_path.read_bytes()
    count = struct.unpack_from("<I", data, 0)[0]
    offsets = list(struct.unpack_from(f"<{count}I", data, 4))
    payload = data[4 + count * 4 :]
    return count, offsets, payload


def get_entry_bytes(offsets: list[int], payload: bytes, idx: int) -> bytes | None:
    count = len(offsets)
    start = offsets[idx]
    end = len(payload)
    for j in range(idx + 1, count):
        if offsets[j] > start:
            end = offsets[j]
            break
    if end <= start:
        return None
    blob = payload[start:end]
    return zlib.decompress(blob)


def decode_a2i6_image(raw: bytes) -> Image.Image:
    """Decode logos.dat / faces.dat A2I6 format into an RGBA PIL Image."""
    w, h, _flags, _pad = struct.unpack_from("<4I", raw, 0)
    pal_u16 = struct.unpack_from("<64H", raw, 16)
    pal_rgb = np.array([bgr555_to_rgb888(c) for c in pal_u16], dtype=np.uint8)

    pix = np.frombuffer(raw, dtype=np.uint8, count=w * h, offset=16 + 128).reshape((h, w))
    color_idx = pix & 0x3F
    alpha_2b = (pix >> 6) & 0x03
    alpha_8b = (alpha_2b * 85).astype(np.uint8)  # 0->0, 1->85, 2->170, 3->255

    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = pal_rgb[color_idx]
    rgba[..., 3] = alpha_8b
    return Image.fromarray(rgba, mode="RGBA")


def decode_kit_image(raw: bytes) -> Image.Image:
    """Decode kits.dat 128x128 8bpp indexed texture into an RGB PIL Image."""
    pal_u16 = struct.unpack_from("<256H", raw, 0)
    pal_rgb = np.array([bgr555_to_rgb888(c) for c in pal_u16], dtype=np.uint8)

    pix = np.frombuffer(raw, dtype=np.uint8, count=128 * 128, offset=512).reshape((128, 128))
    rgb = pal_rgb[pix]
    return Image.fromarray(rgb, mode="RGB")


def extract_archive(
    archive_path: Path,
    kind: str,
    out_dir: Path,
    indices: list[int] | None = None,
) -> int:
    count, offsets, payload = read_archive_entries(archive_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_indices = indices if indices is not None else list(range(count))

    exported = 0
    for idx in target_indices:
        if not (0 <= idx < count):
            continue
        raw = get_entry_bytes(offsets, payload, idx)
        if raw is None:
            continue
        img = decode_kit_image(raw) if kind == "kits" else decode_a2i6_image(raw)
        img.save(out_dir / f"{kind[:-1]}_{idx:04d}.png")
        exported += 1
    return exported


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract FIFA 11 NDS logos, kits, or faces to PNG.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        "--kind",
        choices=["logos", "kits", "faces", "all"],
        default="all",
        help="Which archive to extract (default: all).",
    )
    parser.add_argument(
        "--indices",
        type=int,
        nargs="+",
        default=None,
        help="Optional list of specific indices to extract (default: sample set 0,1,5,66,72,275,284; pass --all-entries for full dump).",
    )
    parser.add_argument(
        "--all-entries",
        action="store_true",
        help="Extract every entry in the selected archive(s).",
    )
    args = parser.parse_args()

    indices = None if args.all_entries else (args.indices or [0, 1, 5, 66, 72, 275, 284])
    kinds = ["logos", "kits", "faces"] if args.kind == "all" else [args.kind]

    for kind in kinds:
        archive = args.data_dir / f"{kind}.dat"
        n = extract_archive(archive, kind, args.out_dir / kind, indices=indices)
        print(f"[extract_gfx] Exported {n} {kind} PNG(s) -> {args.out_dir / kind}")


if __name__ == "__main__":
    main()
