#!/usr/bin/env python3
"""
inject_leagues.py - Updates official 2026/27 league names in DATA/fifatextdb.bin
and official 2026/27 league logos in DATA/frontend/leagues/*.dsb.zl.
"""

import argparse
import struct
import sys
import zlib
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inject_gfx import encode_a2i6_image

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"
DEFAULT_LEAGUE_LOGOS_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "league_logos"

LEAGUE_NAME_REPLACEMENTS = {
    "Barclays PL": "Premier League",
    "npower League Championship": "EFL Championship",
    "npower League One": "EFL League One",
    "npower League Two": "EFL League Two",
    "Liga BBVA": "LaLiga EA Sports",
    "Liga Adelante": "LaLiga Hypermotion",
    "Ligue 1": "Ligue 1 McDonald's",
    "Ligue 2": "Ligue 2 BKT",
    "Serie A": "Serie A Enilive",
    "Serie B": "Serie BKT",
}


def patch_language_dat(dec: bytes, replacements: dict[str, str]) -> tuple[bytes, int]:
    """
    Parse a FIFA 11 NDS language .dat file:
      - Leading array of N (offset, length) uint32 pairs where offset[0] == 0
        and string 0 is "[missing]\\x00" (or similar).
      - Because EA suffix-deduplicates strings inside the pool, we NEVER shift
        existing pool bytes: we append replacement strings to the end of the pool
        and update only the matching (offset, length) table entries!
    """
    # Locate the exact start of the string pool: first "[missing]" or find N where
    # all N pairs have (off + length <= len(dec) - N*8) and pool starts at N*8.
    pool_start = dec.find(b"[missing]\x00")
    assert pool_start > 0 and pool_start % 8 == 0, f"Could not locate string pool start (got {pool_start})"
    n_pairs = pool_start // 8

    table = bytearray(dec[:pool_start])
    pool = bytearray(dec[pool_start:])

    replaced = 0
    for i in range(n_pairs):
        off, length = struct.unpack_from("<II", table, i * 8)
        raw_str = bytes(pool[off : off + length])
        has_nul = raw_str.endswith(b"\x00")
        text = raw_str[:-1].decode("latin1") if has_nul else raw_str.decode("latin1")
        if text in replacements:
            new_raw = replacements[text].encode("latin1") + (b"\x00" if has_nul else b"")
            new_off = len(pool)
            pool.extend(new_raw)
            struct.pack_into("<II", table, i * 8, new_off, len(new_raw))
            replaced += 1

    return bytes(table) + bytes(pool), replaced


def patch_fifatextdb(fifatextdb_path: Path) -> int:
    raw = fifatextdb_path.read_bytes()
    n_files, names_len = struct.unpack_from("<II", raw, 0)
    names_blob = raw[8 : 8 + names_len]
    p = 8 + names_len
    name_lens = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    offsets = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    name_offs = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    comp_sizes = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    uncomp_sizes = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    assert p == offsets[0], f"Unexpected fifatextdb header end 0x{p:x} != 0x{offsets[0]:x}"

    chunks: list[bytes] = []
    new_uncomp: list[int] = []
    total_replaced = 0

    for i in range(n_files):
        nm = names_blob[name_offs[i] : name_offs[i] + name_lens[i]].decode("latin1")
        chunk = raw[offsets[i] : offsets[i] + comp_sizes[i]]
        if nm in ("English.dat", "French.dat", "German.dat", "Italian.dat", "Spanish.dat", "Mexican.dat"):
            dec = zlib.decompress(chunk)
            patched_dec, cnt = patch_language_dat(dec, LEAGUE_NAME_REPLACEMENTS)
            total_replaced += cnt
            chunks.append(zlib.compress(patched_dec, level=9))
            new_uncomp.append(len(patched_dec))
        else:
            chunks.append(chunk)
            new_uncomp.append(uncomp_sizes[i])

    # Rebuild archive
    new_offsets: list[int] = []
    new_comp: list[int] = []
    cur = p
    for ch in chunks:
        new_offsets.append(cur)
        new_comp.append(len(ch))
        cur += len(ch)

    out = bytearray()
    out.extend(struct.pack("<II", n_files, names_len))
    out.extend(names_blob)
    out.extend(struct.pack(f"<{n_files}I", *name_lens))
    out.extend(struct.pack(f"<{n_files}I", *new_offsets))
    out.extend(struct.pack(f"<{n_files}I", *name_offs))
    out.extend(struct.pack(f"<{n_files}I", *new_comp))
    out.extend(struct.pack(f"<{n_files}I", *new_uncomp))
    for ch in chunks:
        out.extend(ch)

    fifatextdb_path.write_bytes(bytes(out))
    return total_replaced


def patch_league_logos(target_data_dir: Path, league_logos_dir: Path) -> int:
    leagues_dir = target_data_dir / "frontend" / "leagues"
    count = 0
    if not league_logos_dir.is_dir():
        return 0
    for png_path in sorted(league_logos_dir.glob("*.png")):
        dsb_zl = leagues_dir / f"{png_path.stem}.dsb.zl"
        if not dsb_zl.is_file():
            continue
        raw_dsb = encode_a2i6_image(png_path, 70, 70)
        dsb_zl.write_bytes(zlib.compress(raw_dsb, level=9))
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject 2026/27 league names and logos into FIFA 26 NDS.")
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    parser.add_argument("--logos-dir", type=Path, default=DEFAULT_LEAGUE_LOGOS_DIR)
    args = parser.parse_args()

    target = args.target.resolve()
    name_hits = patch_fifatextdb(target / "fifatextdb.bin")
    logo_hits = patch_league_logos(target, args.logos_dir.resolve())
    print(f"[inject_leagues] Updated {name_hits} league name string(s) in fifatextdb.bin and {logo_hits} league logo(s) in frontend/leagues/")


if __name__ == "__main__":
    main()
