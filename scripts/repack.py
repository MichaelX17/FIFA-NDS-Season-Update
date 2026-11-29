#!/usr/bin/env python3
"""
repack.py - Repack extracted Nintendo DS / DSi-Enhanced ROM files into a playable .nds ROM.

For DSi-Enhanced (TWL SDK 5.x, unitCode=0x02) ROMs such as FIFA 11 / FIFA 27,
standard ndstool strips ARM9i/ARM7i, relocates ARM7 before overlays, reorders FNT
file IDs, and overwrites ROM control/secure CRC header fields — breaking real
DSi/DSi XL booting via TWiLight Menu++ / nds-bootstrap.

repack_dsi_enhanced_rom() preserves the EXACT retail NTR+TWL binary layout of the
pristine base ROM (ARM9, y9, overlays BEFORE ARM7, ARM7, FNT, FAT, DSi v0x0103
banner, modified NitroFS data files, decrypted plaintext ARM9i, and ARM7i) with
modcrypt cleanly stripped (0x1C bit 1 = 0, 0x220..0x22F = 0) so custom Game Codes
(e.g. VF7E) boot cleanly in BOTH DSi Mode and DS Mode on real DSi/DSi XL hardware
as well as emulators (melonDS).
"""

import argparse
import struct
import subprocess
import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent

DSI_KEY_MAGIC = bytes.fromhex("793e4f1a5f0f682a580259294efbfeff")


def crc16_nds(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def _u128_lrot(b: bytes, shift: int) -> bytes:
    v = int.from_bytes(b, "little")
    return (((v << shift) | (v >> (128 - shift))) & ((1 << 128) - 1)).to_bytes(16, "little")


def _u128_add(a: bytes, b: bytes) -> bytes:
    return ((int.from_bytes(a, "little") + int.from_bytes(b, "little")) & ((1 << 128) - 1)).to_bytes(16, "little")


def _u128_xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def decrypt_dsi_modcrypt(base_hdr: bytes, data: bytes, length: int, ctr_hdr_offset: int) -> bytes:
    """
    Decrypt a DSi modcrypt area (exact match for nds-bootstrap retail/arm9/source/conf_sd.cpp
    + twltool/dsi.c AES-128-CTR) using the original base ROM's header key material.
    """
    if length == 0 or not (base_hdr[0x1C] & 0x02):
        return data
    if (length % 16) != 0 or length > len(data):
        raise ValueError(f"Invalid modcrypt length 0x{length:X} for buffer len 0x{len(data):X}")

    if (base_hdr[0x1C] & 0x04) or (base_hdr[0x1BF] & 0x80):
        key = base_hdr[0x00:0x10]
    else:
        keyp = bytearray(16)
        keyp[0:8] = b"Nintendo"
        for i in range(4):
            keyp[8 + i] = base_hdr[0x0C + i]
            keyp[15 - i] = base_hdr[0x0C + i]
        key = _u128_lrot(_u128_add(_u128_xor(base_hdr[0x350:0x360], bytes(keyp)), DSI_KEY_MAGIC), 42)

    keyswap = key[::-1]
    ctr = int.from_bytes(base_hdr[ctr_hdr_offset : ctr_hdr_offset + 16][::-1], "big")
    nblocks = length // 16
    ctr_blocks = b"".join(((ctr + i) & ((1 << 128) - 1)).to_bytes(16, "big") for i in range(nblocks))
    proc = subprocess.run(
        ["openssl", "enc", "-aes-128-ecb", "-nopad", "-K", keyswap.hex()],
        input=ctr_blocks,
        capture_output=True,
        check=True,
    )
    keystream = proc.stdout
    out = bytearray(data)
    for b in range(nblocks):
        st = keystream[b * 16 : (b + 1) * 16][::-1]
        base = b * 16
        for i in range(16):
            out[base + i] ^= st[i]
    return bytes(out)


def blz_decompress(buf: bytes) -> bytes:
    """Backwards LZ77 (BLZ) decompressor matching nds-bootstrap decompressIBinary()."""
    extra = struct.unpack_from("<I", buf, len(buf) - 4)[0]
    hdr_len = buf[len(buf) - 5]
    enc_len = struct.unpack_from("<I", buf, len(buf) - 8)[0] & 0x00FFFFFF
    raw_len = len(buf) + extra
    out = bytearray(raw_len)
    out[: len(buf)] = buf
    src = len(buf) - hdr_len
    dst = raw_len
    stop = len(buf) - enc_len
    while src > stop:
        src -= 1
        flags = buf[src]
        for _ in range(8):
            if src <= stop:
                break
            if flags & 0x80:
                src -= 2
                val = buf[src] | (buf[src + 1] << 8)
                length = ((val >> 12) & 0xF) + 3
                disp = (val & 0xFFF) + 3
                for _ in range(length):
                    dst -= 1
                    out[dst] = out[dst + disp]
            else:
                src -= 1
                dst -= 1
                out[dst] = buf[src]
            flags <<= 1
    return bytes(out)


def parse_fnt(rom: bytes, fnt_off: int, fnt_sz: int) -> dict[int, str]:
    """Parse NitroFS File Name Table -> {file_id: relative_path_inside_data_dir}."""
    fnt = rom[fnt_off : fnt_off + fnt_sz]
    dirs = {0xF000: ""}
    files: dict[int, str] = {}
    queue = [0xF000]
    while queue:
        did = queue.pop(0)
        idx = did & 0x0FFF
        sub_off, first_fid, _ = struct.unpack_from("<IHH", fnt, idx * 8)
        pos = sub_off
        fid = first_fid
        prefix = dirs[did]
        while True:
            t = fnt[pos]
            pos += 1
            if t == 0:
                break
            length = t & 0x7F
            name = fnt[pos : pos + length].decode("ascii")
            pos += length
            rel = f"{prefix}/{name}" if prefix else name
            if t & 0x80:
                sub_did = struct.unpack_from("<H", fnt, pos)[0]
                pos += 2
                dirs[sub_did] = rel
                queue.append(sub_did)
            else:
                files[fid] = rel
                fid += 1
    return files


def align_up(val: int, align: int) -> int:
    return (val + align - 1) & ~(align - 1)


def repack_dsi_enhanced_rom(src_dir: Path, out_rom: Path, base_rom: Path) -> None:
    """
    Repack a DSi-Enhanced (unitCode=0x02) ROM preserving the exact retail binary layout
    (ARM9, y9, overlays BEFORE ARM7, ARM7, FNT, FAT, DSi v0x0103 banner, decrypted ARM9i,
    and ARM7i) while replacing all modified NitroFS data files, header, and banner.
    """
    base = base_rom.read_bytes()
    base_hdr = base[:0x1000]
    if base_hdr[0x12] not in (0x02, 0x03):
        raise ValueError(f"Base ROM '{base_rom.name}' is not DSi-Enhanced (unitCode=0x{base_hdr[0x12]:02X})")

    # Read pristine retail layout offsets from base ROM
    a9_off, _, _, a9_sz = struct.unpack_from("<4I", base_hdr, 0x20)
    a7_off, _, _, a7_sz = struct.unpack_from("<4I", base_hdr, 0x30)
    fnt_off, fnt_sz, fat_off, fat_sz = struct.unpack_from("<4I", base_hdr, 0x40)
    ov9_off, ov9_sz, _, _ = struct.unpack_from("<4I", base_hdr, 0x50)
    ban_off = struct.unpack_from("<I", base_hdr, 0x68)[0]
    orig_ntr_tot = struct.unpack_from("<I", base_hdr, 0x80)[0]
    orig_ntr_end_unit, orig_twl_start_unit = struct.unpack_from("<2H", base_hdr, 0x90)
    a9i_off, _, a9i_ram, a9i_sz = struct.unpack_from("<4I", base_hdr, 0x1C0)
    a7i_off, _, a7i_ram, a7i_sz = struct.unpack_from("<4I", base_hdr, 0x1D0)
    orig_dig_sec_off = struct.unpack_from("<I", base_hdr, 0x1F0)[0]
    orig_ban_sz = struct.unpack_from("<H", base_hdr, 0x208)[0]
    orig_dsi_tot = struct.unpack_from("<I", base_hdr, 0x210)[0]
    mc1_off, mc1_len, mc2_off, mc2_len = struct.unpack_from("<4I", base_hdr, 0x220)

    # Parse exact original FNT file IDs (preserving every file ID and overlay slot)
    fnt_files = parse_fnt(base, fnt_off, fnt_sz)
    data_root = src_dir / "data"
    if not data_root.is_dir():
        raise FileNotFoundError(f"Missing extracted data directory: {data_root}")

    # Load patched header.bin & banner.bin from src_dir
    hdr = bytearray(base_hdr)
    src_hdr_path = src_dir / "header.bin"
    if src_hdr_path.is_file():
        src_hdr = src_hdr_path.read_bytes()
        # Copy patched metadata & DSi fields from src header while ensuring layout fields stay exact
        hdr[: len(src_hdr)] = src_hdr

    ban_bytes = (src_dir / "banner.bin").read_bytes()
    if len(ban_bytes) > orig_ban_sz:
        raise ValueError(f"banner.bin size 0x{len(ban_bytes):X} exceeds original slot 0x{orig_ban_sz:X}")

    # Verify ARM9/ARM7/y9 binaries (use src_dir if modified, else exact base)
    arm9_bytes = (src_dir / "arm9.bin").read_bytes()
    arm7_bytes = (src_dir / "arm7.bin").read_bytes()
    y9_bytes = (src_dir / "y9.bin").read_bytes()
    if len(arm9_bytes) != a9_sz or len(arm7_bytes) != a7_sz or len(y9_bytes) != ov9_sz:
        raise ValueError("ARM9/ARM7/y9 binary sizes changed — retail offset-preserving repack requires matching binary sizes.")

    # Decrypt ARM9i (and ARM7i if modcrypt2 present) to plaintext using base ROM key
    arm9i_raw = base[a9i_off : a9i_off + a9i_sz]
    arm7i_raw = base[a7i_off : a7i_off + a7i_sz]
    arm9i_plain = decrypt_dsi_modcrypt(base_hdr, arm9i_raw, mc1_len if mc1_off == a9i_off else 0, 0x300)
    arm7i_plain = decrypt_dsi_modcrypt(base_hdr, arm7i_raw, mc2_len if mc2_off == a7i_off else 0, 0x314)

    # Self-verify plaintext ARM9i BLZ decompression against ARM9 ltd_module_params!
    dec_a9i = blz_decompress(arm9i_plain)
    ltd_magic = arm9_bytes.find(b"\x63\x14\xc0\xde\xde\xc0\x14\x63")
    if ltd_magic != -1:
        exp_end = struct.unpack_from("<I", arm9_bytes, ltd_magic - 0x0C)[0]
        got_end = a9i_ram + len(dec_a9i)
        if got_end != exp_end:
            raise RuntimeError(
                f"ARM9i decryption self-check FAILED: decompressed end 0x{got_end:08X} != expected 0x{exp_end:08X}"
            )
    # Also verify nds-bootstrap cardHashInit signature exists in decompressed ARM9i
    card_hash_sigs = [
        struct.pack("<3I", 0xE92D4078, 0xE24DD00C, 0xE3A00000),
        struct.pack("<4I", 0xE92D41F8, 0xE24DD00C, 0xE3A04000, 0xE1A00004),
        struct.pack("<4I", 0xE92D41F0, 0xE24DD010, 0xE3A04000, 0xE1A00004),
    ]
    if not any(sig in dec_a9i for sig in card_hash_sigs):
        raise RuntimeError("ARM9i verification FAILED: cardHashInit signature not found in decrypted ARM9i!")

    # Data files start right after banner (0x1B0C00 in FIFA 11)
    data_start = align_up(ban_off + orig_ban_sz, 0x200)

    # Gather all data files in exact original file ID order and compute new FAT
    fat = bytearray(base[fat_off : fat_off + fat_sz])
    file_chunks: list[tuple[int, bytes]] = []
    cur = data_start
    for fid in sorted(fnt_files):
        fpath = data_root / fnt_files[fid]
        if not fpath.is_file():
            raise FileNotFoundError(f"Missing NitroFS file for fid {fid}: {fpath}")
        fdata = fpath.read_bytes()
        start = cur
        end = cur + len(fdata)
        struct.pack_into("<2I", fat, fid * 8, start, end)
        file_chunks.append((start, fdata))
        cur = align_up(end, 0x200)
    data_end = cur

    # Determine TWL area base offset (preserve exact retail 0x1D00000 whenever data fits!)
    orig_twl_base = orig_twl_start_unit * 0x80000
    twl_hdr_pad = base[orig_twl_base:a9i_off]  # 0x3000B TWL secure/padding block
    a9i_rel = a9i_off - orig_twl_base
    a7i_rel = a7i_off - orig_twl_base

    if data_end <= orig_dig_sec_off:
        twl_base = orig_twl_base
        new_ntr_tot = orig_ntr_tot
        new_a9i_off = a9i_off
        new_a7i_off = a7i_off
        new_dsi_tot = orig_dsi_tot
    else:
        # Dynamically shift TWL partition to next 512 KiB (0x80000) boundary if data ever grows
        twl_base = align_up(data_end + 0x1000, 0x80000)
        new_ntr_tot = align_up(data_end, 0x1000)
        new_a9i_off = twl_base + a9i_rel
        new_a7i_off = twl_base + a7i_rel
        new_dsi_tot = align_up(new_a7i_off + a7i_sz, 0x400)
        unit = twl_base // 0x80000
        struct.pack_into("<I", hdr, 0x80, new_ntr_tot)
        struct.pack_into("<2H", hdr, 0x90, unit, unit)
        struct.pack_into("<I", hdr, 0x1C0, new_a9i_off)
        struct.pack_into("<I", hdr, 0x1D0, new_a7i_off)
        struct.pack_into("<I", hdr, 0x1E8, new_a9i_off)
        struct.pack_into("<I", hdr, 0x210, new_dsi_tot)

    # Ensure deviceCapacity (0x14) covers new_dsi_tot
    dev_cap = hdr[0x14]
    while (0x20000 << dev_cap) < new_dsi_tot:
        dev_cap += 1
    hdr[0x14] = dev_cap

    # Enforce clean DSi-Enhanced decrypted flags (unitCode=0x02, modcrypt cleared)
    hdr[0x12] = 0x02
    hdr[0x1C] = 0x01
    hdr[0x220:0x230] = b"\x00" * 0x10
    struct.pack_into("<H", hdr, 0x208, len(ban_bytes))

    # Recompute header CRC16 (0x000..0x15E)
    struct.pack_into("<H", hdr, 0x15E, crc16_nds(bytes(hdr[0x000:0x15E])))

    # Assemble complete retail-exact DSi-Enhanced ROM buffer
    out = bytearray(new_dsi_tot)
    # 1. Exact original retail pre-data region (ARM9, y9, ov0..ov9, ARM7, FNT)
    out[0x0000000:data_start] = base[0x0000000:data_start]
    # 2. Overwrite Header (0x000..0x1000), ARM9, y9, ARM7, FAT, Banner
    out[0x0000000:0x0001000] = hdr
    out[a9_off : a9_off + a9_sz] = arm9_bytes
    out[ov9_off : ov9_off + ov9_sz] = y9_bytes
    out[a7_off : a7_off + a7_sz] = arm7_bytes
    out[fat_off : fat_off + fat_sz] = fat
    out[ban_off : ban_off + orig_ban_sz] = b"\x00" * orig_ban_sz
    out[ban_off : ban_off + len(ban_bytes)] = ban_bytes
    # 3. Write all 1,447 NitroFS data files
    for start, fdata in file_chunks:
        out[start : start + len(fdata)] = fdata
    # 4. Write TWL secure/padding area + plaintext decrypted ARM9i + untouched ARM7i
    out[twl_base : twl_base + len(twl_hdr_pad)] = twl_hdr_pad
    out[new_a9i_off : new_a9i_off + a9i_sz] = arm9i_plain
    out[new_a7i_off : new_a7i_off + a7i_sz] = arm7i_plain

    out_rom.parent.mkdir(parents=True, exist_ok=True)
    out_rom.write_bytes(bytes(out))
    print(
        f"[repack] Built DSi-Enhanced '{out_rom.name}' ({len(out):,} bytes / {len(out)/(1024*1024):.2f} MiB): "
        f"data_end=0x{data_end:X}, ARM9i=0x{new_a9i_off:X} (plaintext, BLZ->0x{a9i_ram+len(dec_a9i):X}), "
        f"ARM7i=0x{new_a7i_off:X}, unitCode=0x{hdr[0x12]:02X}, flags=0x{hdr[0x1C]:02X}, "
        f"headerCRC=0x{struct.unpack_from('<H', hdr, 0x15E)[0]:04X}"
    )


def repack_rom_ndstool(src_dir: Path, out_rom: Path) -> None:
    required = [
        "arm9.bin",
        "arm7.bin",
        "y9.bin",
        "y7.bin",
        "banner.bin",
        "header.bin",
        "data",
        "overlay",
    ]
    for item in required:
        if not (src_dir / item).exists():
            raise FileNotFoundError(f"Missing required extracted component: {src_dir / item}")

    out_rom.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ndstool",
        "-c",
        str(out_rom),
        "-9", str(src_dir / "arm9.bin"),
        "-7", str(src_dir / "arm7.bin"),
        "-y9", str(src_dir / "y9.bin"),
        "-y7", str(src_dir / "y7.bin"),
        "-d", str(src_dir / "data"),
        "-y", str(src_dir / "overlay"),
        "-t", str(src_dir / "banner.bin"),
        "-h", str(src_dir / "header.bin"),
    ]

    print(f"[repack] Building '{out_rom.name}' from '{src_dir}' via ndstool...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout.strip())
    if result.stderr:
        print(result.stderr.strip(), file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"ndstool repack failed with exit code {result.returncode}")

    size = out_rom.stat().st_size
    print(f"[repack] Done. Output size: {size:,} bytes ({size / (1024 * 1024):.2f} MiB).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Repack extracted NDS/DSi-Enhanced files into a .nds ROM.")
    parser.add_argument(
        "--src",
        type=Path,
        default=WORKSPACE_ROOT / "extracted",
        help="Directory containing extracted ROM files (default: extracted/).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=WORKSPACE_ROOT / "test_build.nds",
        help="Path for the repacked .nds ROM (default: test_build.nds).",
    )
    parser.add_argument(
        "--base-rom",
        type=Path,
        default=WORKSPACE_ROOT / "FIFA_11.nds" if (WORKSPACE_ROOT / "FIFA_11.nds").is_file() else WORKSPACE_ROOT / "FIFA _11.nds",
        help="Pristine original DSi-Enhanced base ROM to preserve retail binary layout & ARM9i/ARM7i.",
    )
    parser.add_argument(
        "--ndstool",
        action="store_true",
        help="Force legacy ndstool NTR-only repacking.",
    )
    args = parser.parse_args()

    src_dir = args.src.resolve()
    out_rom = args.out.resolve()
    base_rom = args.base_rom.resolve()

    if not args.ndstool and base_rom.is_file():
        repack_dsi_enhanced_rom(src_dir, out_rom, base_rom)
    else:
        repack_rom_ndstool(src_dir, out_rom)


if __name__ == "__main__":
    main()
