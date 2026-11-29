#!/usr/bin/env python3
"""
inject_gfx.py - Quantize custom 2026/2027 .png logos, kits, and faces back into
exact FIFA 11 NDS BGR555 + A2I6/8bpp + zlib archive format and rebuild the offset table.

Custom PNG naming convention inside data_26_27/gfx_custom/:
  - logos/logo_<NNNN>.png   (70x70 RGBA -> 64-color BGR555 + A2I6)
  - kits/kit_<NNNN>.png     (128x128 RGB/RGBA -> 256-color BGR555 + 8bpp)
  - faces/face_<NNNN>.png   (48x48 RGBA -> 64-color BGR555 + A2I6)
"""

import argparse
import re
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

from extract_gfx import get_entry_bytes, read_archive_entries

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CUSTOM_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom"
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"


def rgb888_to_bgr555(r: int, g: int, b: int, opaque: bool = True) -> int:
    """Convert 8-bit (R, G, B) to Nintendo DS 15-bit BGR555 with optional bit 15."""
    val = ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3)
    return (val | 0x8000) if opaque else val


def encode_a2i6_image(png_path: Path, width: int, height: int) -> bytes:
    """Quantize an RGBA PNG to 64-color BGR555 palette + linear A2I6 pixel array."""
    img = Image.open(png_path).convert("RGBA")
    if img.size != (width, height):
        img = img.resize((width, height), Image.Resampling.LANCZOS)

    rgba = np.array(img, dtype=np.uint8)
    alpha = rgba[..., 3]
    alpha_2b = np.clip(np.round(alpha.astype(np.float32) / 85.0), 0, 3).astype(np.uint8)

    # Quantize RGB to 63 colors (reserve slot 0 for transparent 0x0000)
    rgb_img = Image.fromarray(rgba[..., :3], mode="RGB")
    quant = rgb_img.quantize(colors=63, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw_pal = quant.getpalette()[: 63 * 3]
    if len(raw_pal) < 63 * 3:
        raw_pal = raw_pal + [0] * (63 * 3 - len(raw_pal))
    pal_u16 = [0x0000]
    for i in range(63):
        r, g, b = raw_pal[i * 3 : i * 3 + 3]
        pal_u16.append(rgb888_to_bgr555(r, g, b, opaque=True))

    idx_arr = np.array(quant, dtype=np.uint8) + 1  # shift to 1..63
    idx_arr = np.where(alpha_2b == 0, 0, idx_arr)
    a2i6 = ((alpha_2b << 6) | (idx_arr & 0x3F)).astype(np.uint8)

    header = struct.pack("<4I", width, height, 1, 0)
    pal_bytes = struct.pack("<64H", *pal_u16)
    return header + pal_bytes + a2i6.tobytes()


def encode_kit_image(png_path: Path) -> bytes:
    """Quantize an RGB/RGBA PNG to 128x128 256-color BGR555 palette + linear 8bpp pixels."""
    img = Image.open(png_path).convert("RGB")
    if img.size != (128, 128):
        img = img.resize((128, 128), Image.Resampling.LANCZOS)

    quant = img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw_pal = quant.getpalette()[: 256 * 3]
    if len(raw_pal) < 256 * 3:
        raw_pal = raw_pal + [0] * (256 * 3 - len(raw_pal))

    pal_u16 = [
        rgb888_to_bgr555(raw_pal[i * 3], raw_pal[i * 3 + 1], raw_pal[i * 3 + 2], opaque=True)
        for i in range(256)
    ]
    pal_bytes = struct.pack("<256H", *pal_u16)
    pix_bytes = np.array(quant, dtype=np.uint8).tobytes()
    return pal_bytes + pix_bytes


def rebuild_archive(
    archive_path: Path,
    kind: str,
    custom_dir: Path,
) -> int:
    if not custom_dir.is_dir():
        return 0

    prefix = kind[:-1]  # logo / kit / face
    pattern = re.compile(rf"^{prefix}_(\d+)\.png$", re.IGNORECASE)
    replacements: dict[int, Path] = {}
    for p in sorted(custom_dir.iterdir()):
        m = pattern.match(p.name)
        if m:
            replacements[int(m.group(1))] = p

    if not replacements:
        return 0

    count, offsets, payload = read_archive_entries(archive_path)
    pay_len = len(payload)

    # Detect exact active entry range and sentinel offset:
    #   logos.dat: 533 active entries (0..532), offsets[533] == pay_len (sentinel), 534..1023 unused tail
    #   kits.dat:  1066 active entries (0..1065), offsets[1066] == pay_len (sentinel), 1067..2047 unused tail
    #   faces.dat: 355 active entries (0..354), no sentinel (last entry ends at pay_len)
    valid_n = 0
    has_sentinel = False
    while valid_n < count:
        off = offsets[valid_n]
        if off == pay_len:
            has_sentinel = True
            break
        if off > pay_len or (valid_n > 0 and off < offsets[valid_n - 1]):
            break
        valid_n += 1

    # Rebuild strictly monotonically (the DS computes compressed size as offsets[i+1] - offsets[i]!)
    new_offsets = list(offsets)
    new_payload = bytearray()
    replaced_count = 0

    for idx in range(valid_n):
        new_offsets[idx] = len(new_payload)
        if idx in replacements:
            png_path = replacements[idx]
            if kind == "kits":
                raw = encode_kit_image(png_path)
            elif kind == "logos":
                raw = encode_a2i6_image(png_path, 70, 70)
            else:
                raw = encode_a2i6_image(png_path, 48, 48)
            comp = zlib.compress(raw, level=6)
            new_payload.extend(comp)
            replaced_count += 1
        else:
            start = offsets[idx]
            end = offsets[idx + 1] if (idx + 1 < valid_n or has_sentinel) else pay_len
            new_payload.extend(payload[start:end])

    if has_sentinel:
        new_offsets[valid_n] = len(new_payload)

    # Strict monotonicity guard so the game never computes a negative/wrapped chunk size
    check_end = valid_n if has_sentinel else (valid_n - 1)
    for i in range(check_end):
        if new_offsets[i + 1] <= new_offsets[i]:
            raise RuntimeError(f"{archive_path.name}: non-monotonic offset at index {i}")

    header = struct.pack("<I", count) + struct.pack(f"<{count}I", *new_offsets)
    archive_path.write_bytes(header + bytes(new_payload))
    return replaced_count


def inject_all(custom_root: Path, target_data_dir: Path) -> None:
    total = 0
    for kind in ("logos", "kits", "faces"):
        archive_path = target_data_dir / f"{kind}.dat"
        if not archive_path.is_file():
            continue
        n = rebuild_archive(archive_path, kind, custom_root / kind)
        if n > 0:
            print(f"[inject_gfx] Replaced {n} entry(ies) in {archive_path.name}")
            total += n
    if total == 0:
        print(f"[inject_gfx] No custom PNGs found in {custom_root} (skipped).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject custom 2026/2027 PNG assets into FIFA 11 NDS.")
    parser.add_argument("--custom-dir", type=Path, default=DEFAULT_CUSTOM_DIR)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    args = parser.parse_args()
    inject_all(args.custom_dir.resolve(), args.target.resolve())


if __name__ == "__main__":
    main()
