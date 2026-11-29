#!/usr/bin/env python3
"""
scan_rom.py - Phase 2 Filesystem Reconnaissance for FIFA 11 NDS.

Recursively scans extracted/data/:
  1. Categorizes all files by directory, extension, magic bytes (first 16 bytes), and size.
  2. Searches for ASCII and UTF-16LE/BE strings of 2010-era players and clubs.
  3. Probes for compressed streams (NDS LZ10/LZ11, zlib, EA RefPack) and searches inside decompressed data.
"""

import argparse
import collections
import os
import struct
import zlib
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = WORKSPACE_ROOT / "extracted" / "data"

SEARCH_TERMS = [
    "Rooney",
    "Messi",
    "Wayne",
    "Arsenal",
    "Barcelona",
    "Chelsea",
    "Liverpool",
    "Madrid",
    "Ronaldo",
    "Lampard",
]

KNOWN_MAGICS = {
    b"NARC": "Nitro Archive (NARC)",
    b"RGCN": "Nitro Character Graphic Resource (NCGR)",
    b"RLCN": "Nitro Color Palette Resource (NCLR)",
    b"RCSN": "Nitro Screen Resource (NSCR)",
    b"RECN": "Nitro Cell Resource (NCER)",
    b"RNAN": "Nitro Animation Resource (NANR)",
    b"BMD0": "Nitro 3D Model (NSBMD)",
    b"BTX0": "Nitro 3D Texture (NSBTX)",
    b"BCA0": "Nitro 3D Joint Animation (NSBCA)",
    b"BTA0": "Nitro 3D Texture SRT Animation (NSBTA)",
    b"BTP0": "Nitro 3D Texture Pattern Animation (NSBTP)",
    b"SDAT": "Nitro Sound Data (SDAT)",
    b"RTFN": "Nitro Font Resource (NFTR)",
    b"BIGF": "EA BIG Archive (BIGF)",
    b"BIG4": "EA BIG4 Archive (BIG4)",
    b"SHPI": "EA Shape/FSH Texture (SHPI)",
    b"SHPN": "EA NDS Shape Texture (SHPN)",
    b"SHPD": "EA DS Shape Texture (SHPD)",
    b"DB\x00\x08": "EA FIFA DB (TDB)",
    b"TDB": "EA TDB Database",
    b"PK\x03\x04": "ZIP Archive",
    b"LZ77": "LZ77 Header",
}


def decompress_nds_lz10(data: bytes, offset: int = 0, max_out: int = 4 * 1024 * 1024) -> bytes | None:
    """Decompress Nintendo DS LZ77 (Type 0x10)."""
    if offset + 4 > len(data) or data[offset] != 0x10:
        return None
    decomp_size = data[offset + 1] | (data[offset + 2] << 8) | (data[offset + 3] << 16)
    if decomp_size == 0 or decomp_size > max_out:
        return None

    out = bytearray()
    pos = offset + 4
    n = len(data)

    try:
        while len(out) < decomp_size:
            if pos >= n:
                return None
            flags = data[pos]
            pos += 1
            for bit in range(7, -1, -1):
                if len(out) >= decomp_size:
                    break
                if flags & (1 << bit):
                    if pos + 1 >= n:
                        return None
                    b1 = data[pos]
                    b2 = data[pos + 1]
                    pos += 2
                    length = ((b1 >> 4) & 0x0F) + 3
                    disp = (((b1 & 0x0F) << 8) | b2) + 1
                    if disp > len(out):
                        return None
                    for _ in range(length):
                        if len(out) >= decomp_size:
                            break
                        out.append(out[-disp])
                else:
                    if pos >= n:
                        return None
                    out.append(data[pos])
                    pos += 1
        return bytes(out)
    except Exception:
        return None


def decompress_ea_refpack(data: bytes, offset: int = 0, max_out: int = 4 * 1024 * 1024) -> bytes | None:
    """Decompress EA RefPack/QFS (0x10 0xFB / 0x11 0xFB / 0x90 0xFB)."""
    if offset + 5 > len(data):
        return None
    b0, b1 = data[offset], data[offset + 1]
    if b1 != 0xFB or (b0 & 0x3E) != 0x10:
        return None

    pos = offset + 2
    if b0 & 0x80:
        # 4-byte uncompressed size
        if pos + 4 > len(data):
            return None
        decomp_size = struct.unpack(">I", data[pos:pos + 4])[0]
        pos += 4
    else:
        # 3-byte uncompressed size
        if pos + 3 > len(data):
            return None
        decomp_size = (data[pos] << 16) | (data[pos + 1] << 8) | data[pos + 2]
        pos += 3

    if decomp_size == 0 or decomp_size > max_out:
        return None

    out = bytearray()
    n = len(data)
    try:
        while pos < n and len(out) < decomp_size:
            c0 = data[pos]
            pos += 1
            if not (c0 & 0x80):
                if pos >= n:
                    return None
                c1 = data[pos]
                pos += 1
                plain_len = c0 & 0x03
                copy_len = ((c0 & 0x1C) >> 2) + 3
                copy_off = ((c0 & 0x60) << 3) + c1 + 1
            elif not (c0 & 0x40):
                if pos + 1 >= n:
                    return None
                c1, c2 = data[pos], data[pos + 1]
                pos += 2
                plain_len = (c1 >> 6) & 0x03
                copy_len = (c0 & 0x3F) + 4
                copy_off = ((c1 & 0x3F) << 8) + c2 + 1
            elif not (c0 & 0x20):
                if pos + 2 >= n:
                    return None
                c1, c2, c3 = data[pos], data[pos + 1], data[pos + 2]
                pos += 3
                plain_len = c0 & 0x03
                copy_len = ((c0 & 0x0C) << 6) + c3 + 5
                copy_off = ((c0 & 0x10) << 12) + (c1 << 8) + c2 + 1
            else:
                plain_len = ((c0 & 0x1F) + 1) * 4
                if plain_len > 112:
                    plain_len = c0 & 0x03
                    out.extend(data[pos:pos + plain_len])
                    pos += plain_len
                    break
                copy_len = 0
                copy_off = 0

            if plain_len:
                if pos + plain_len > n:
                    return None
                out.extend(data[pos:pos + plain_len])
                pos += plain_len

            if copy_len:
                if copy_off > len(out):
                    return None
                for _ in range(copy_len):
                    out.append(out[-copy_off])

        return bytes(out) if len(out) == decomp_size else None
    except Exception:
        return None


def search_terms_in_bytes(blob: bytes) -> dict[str, list[str]]:
    """Search for ASCII, UTF-16LE, and UTF-16BE occurrences of SEARCH_TERMS."""
    hits: dict[str, list[str]] = {}
    blob_lower = blob.lower()
    for term in SEARCH_TERMS:
        found_encodings = []
        # ASCII (case-insensitive)
        if term.lower().encode("ascii") in blob_lower:
            found_encodings.append("ASCII")
        # UTF-16LE (exact case + lower)
        if term.encode("utf-16-le") in blob or term.upper().encode("utf-16-le") in blob:
            found_encodings.append("UTF-16LE")
        # UTF-16BE
        if term.encode("utf-16-be") in blob or term.upper().encode("utf-16-be") in blob:
            found_encodings.append("UTF-16BE")
        if found_encodings:
            hits[term] = found_encodings
    return hits


def identify_magic(first16: bytes) -> str:
    for sig, label in KNOWN_MAGICS.items():
        if first16.startswith(sig):
            return label
    if len(first16) >= 2 and first16[0] == 0x78 and first16[1] in (0x01, 0x5E, 0x9C, 0xDA):
        return "zlib stream"
    if len(first16) >= 2 and first16[1] == 0xFB and (first16[0] & 0x3E) == 0x10:
        return "EA RefPack compressed"
    if len(first16) >= 4 and first16[0] == 0x10:
        return "Possible NDS LZ10 (0x10)"
    if len(first16) >= 4 and first16[0] == 0x11:
        return "Possible NDS LZ11 (0x11)"
    # Printable 4-byte ASCII tag?
    if len(first16) >= 4 and all(32 <= b <= 126 for b in first16[:4]):
        return f"ASCII tag '{first16[:4].decode('ascii')}'"
    return "Unknown/Binary"


def scan_directory(data_dir: Path) -> None:
    files = sorted(p for p in data_dir.rglob("*") if p.is_file())
    print(f"=== FIFA 11 NDS Filesystem Scan: {data_dir} ===")
    print(f"Total files: {len(files)}")
    total_bytes = sum(f.stat().st_size for f in files)
    print(f"Total size:  {total_bytes:,} bytes ({total_bytes / (1024 * 1024):.2f} MiB)\n")

    ext_stats = collections.defaultdict(lambda: [0, 0])  # count, bytes
    dir_stats = collections.defaultdict(lambda: [0, 0])
    magic_stats = collections.Counter()
    magic_examples: dict[str, list[tuple[str, int, str]]] = collections.defaultdict(list)

    raw_hits = []
    comp_hits = []

    for fpath in files:
        rel = str(fpath.relative_to(data_dir))
        size = fpath.stat().st_size
        ext = fpath.suffix.lower() if fpath.suffix else "<no ext>"
        top_dir = rel.split("/")[0] if "/" in rel else "<root>"

        ext_stats[ext][0] += 1
        ext_stats[ext][1] += size
        dir_stats[top_dir][0] += 1
        dir_stats[top_dir][1] += size

        data = fpath.read_bytes()
        first16 = data[:16]
        magic_hex = first16.hex(" ")
        magic_label = identify_magic(first16)

        magic_stats[magic_label] += 1
        if len(magic_examples[magic_label]) < 4:
            magic_examples[magic_label].append((rel, size, magic_hex))

        # 1. Raw string search
        hits = search_terms_in_bytes(data)
        if hits:
            raw_hits.append((rel, size, magic_label, hits))

        # 2. Try decompression if no raw hits (or always probe header-based compression)
        decomp = None
        comp_type = None
        if len(data) >= 4:
            if data[0] == 0x78 and data[1] in (0x01, 0x5E, 0x9C, 0xDA):
                try:
                    decomp = zlib.decompress(data)
                    comp_type = "zlib"
                except Exception:
                    pass
            elif data[1] == 0xFB and (data[0] & 0x3E) == 0x10:
                decomp = decompress_ea_refpack(data)
                if decomp:
                    comp_type = "EA RefPack"
            elif data[0] == 0x10:
                decomp = decompress_nds_lz10(data)
                if decomp:
                    comp_type = "NDS LZ10"

        if decomp:
            chits = search_terms_in_bytes(decomp)
            if chits:
                comp_hits.append((rel, size, len(decomp), comp_type, chits))

    print("--- 1. Top-Level Directory Breakdown ---")
    for d, (cnt, sz) in sorted(dir_stats.items(), key=lambda x: -x[1][1]):
        print(f"  {d:<30} {cnt:>5} files  {sz:>11,} bytes ({sz/(1024*1024):6.2f} MiB)")

    print("\n--- 2. File Extension Breakdown ---")
    for ext, (cnt, sz) in sorted(ext_stats.items(), key=lambda x: -x[1][1]):
        print(f"  {ext:<16} {cnt:>5} files  {sz:>11,} bytes ({sz/(1024*1024):6.2f} MiB)")

    print("\n--- 3. Magic Byte Categories ---")
    for label, cnt in magic_stats.most_common(40):
        print(f"  {label:<45} ({cnt:>4} files)")
        for rel, sz, mhex in magic_examples[label][:2]:
            print(f"      e.g. {rel} ({sz:,} B) | {mhex}")

    print("\n--- 4. Largest 30 Files ---")
    for fpath in sorted(files, key=lambda p: -p.stat().st_size)[:30]:
        rel = str(fpath.relative_to(data_dir))
        sz = fpath.stat().st_size
        with fpath.open("rb") as fp:
            mhex = fp.read(16).hex(" ")
        print(f"  {sz:>10,} B  {rel:<55}  {mhex}")

    print(f"\n--- 5. Plain-Text Roster/Club Search Hits ({len(raw_hits)} files) ---")
    for rel, sz, mlabel, hits in raw_hits[:50]:
        hit_str = ", ".join(f"{k}({'/'.join(v)})" for k, v in hits.items())
        print(f"  {rel} ({sz:,} B, {mlabel}): {hit_str}")
    if len(raw_hits) > 50:
        print(f"  ... and {len(raw_hits) - 50} more files.")

    print(f"\n--- 6. Decompressed Roster/Club Search Hits ({len(comp_hits)} files) ---")
    for rel, sz, dsz, ctype, hits in comp_hits[:50]:
        hit_str = ", ".join(f"{k}({'/'.join(v)})" for k, v in hits.items())
        print(f"  {rel} ({sz:,} B -> {dsz:,} B via {ctype}): {hit_str}")
    if len(comp_hits) > 50:
        print(f"  ... and {len(comp_hits) - 50} more files.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan extracted FIFA 11 NDS filesystem.")
    parser.add_argument(
        "--dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="Path to extracted/data directory.",
    )
    args = parser.parse_args()
    scan_directory(args.dir.resolve())


if __name__ == "__main__":
    main()
