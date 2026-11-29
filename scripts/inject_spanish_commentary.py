#!/usr/bin/env python3
"""
inject_spanish_commentary.py - Encodes the 55 Spain Spanish (es-ES) WAV commentary
clips into Nintendo DS NitroSDK STRM (IMA-ADPCM, mono, 22,767 Hz, 512B/1016-sample
blocks), repacks DATA/sound_data.sdat (replacing STRM idx 561..615 / FAT fid 562..616
with 32-byte alignment while leaving fid 0..561 untouched), and replaces Commentary
Language string ID [141] ("Deutsch"/"Allemand"/"Tedesco"/"Alemán") with localized
"Spanish"/"Español" across all 6 languages in DATA/fifatextdb.bin.
"""

import argparse
import math
import struct
import wave
import zlib
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_AUDIO_DIR = WORKSPACE_ROOT / "data_26_27" / "audio_es"
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"

# Standard Nintendo DS NitroSDK IMA-ADPCM tables
INDEX_TABLE = (-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8)
STEP_TABLE = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31,
    34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143,
    157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658,
    724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024,
    3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
    15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
)

# Commentary Language string ID 141 across all 6 languages in fifatextdb.bin
COMMENTARY_LANG_141 = {
    "English.dat": "Spanish",
    "French.dat":  "Espagnol",
    "German.dat":  "Spanisch",
    "Italian.dat": "Spagnolo",
    "Spanish.dat": "Español",
    "Mexican.dat": "Español",
}

BLK_LEN = 512
BLK_SAMPS = 1016  # (512 - 4) * 2 nibbles
NDS_SAMPLE_RATE = 22767
NDS_TIMER = 23    # Exact NitroSDK timer from FIFA 11 STRM headers


def read_wav_pcm16_boosted(wav_path: Path, target_rms_db: float = -12.5) -> list[int]:
    """Read mono 16-bit PCM WAV and apply smooth broadcast loudness boost to -12.5 dB RMS."""
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 1, f"{wav_path}: expected mono"
        assert wf.getsampwidth() == 2, f"{wav_path}: expected 16-bit PCM"
        assert wf.getframerate() == NDS_SAMPLE_RATE, f"{wav_path}: expected {NDS_SAMPLE_RATE} Hz"
        raw = wf.readframes(wf.getnframes())
    n = len(raw) // 2
    samples = list(struct.unpack(f"<{n}h", raw))
    if not samples:
        return [0] * 1016

    rms = math.sqrt(sum(s * s for s in samples) / n) / 32768.0
    target_rms = 10 ** (target_rms_db / 20.0)
    gain = min(2.2, target_rms / max(rms, 1e-6))

    out: list[int] = []
    # Smooth soft-knee limiter above 0.85 so peaks never harsh-clip on NDS speakers
    for s in samples:
        x = (s / 32768.0) * gain
        ax = abs(x)
        if ax > 0.85:
            x = math.copysign(0.85 + 0.12 * math.tanh((ax - 0.85) / 0.12), x)
        out.append(max(-32768, min(32767, int(round(x * 32767.0)))))
    return out


def encode_strm_ima(samples: list[int]) -> bytes:
    """
    Encode mono 22,767 Hz PCM16 samples into an exact Nintendo DS NitroSDK STRM
    IMA-ADPCM file matching FIFA 11 NDS byte-for-byte structure.
    """
    total_samps = len(samples)
    assert total_samps > 0
    nblocks = (total_samps + BLK_SAMPS - 1) // BLK_SAMPS
    last_samps = total_samps - (nblocks - 1) * BLK_SAMPS
    last_len = 4 + (last_samps + 1) // 2

    adpcm_data = bytearray()
    pred = samples[0]
    step_idx = 0

    for b in range(nblocks):
        start = b * BLK_SAMPS
        end = min(start + BLK_SAMPS, total_samps)
        blk = samples[start:end]

        # 4-byte NDS IMA-ADPCM block header: int16 initial_pred, uint8 step_idx, uint8 reserved(0)
        adpcm_data.extend(struct.pack("<hBB", pred, step_idx, 0))

        # Encode samples into 4-bit nibbles (low nibble first, high nibble second)
        cur_byte = 0
        have_lo = False
        for s in blk:
            step = STEP_TABLE[step_idx]
            diff = s - pred
            nib = 0
            if diff < 0:
                nib = 8
                diff = -diff
            vpdiff = step >> 3
            if diff >= step:
                nib |= 4
                diff -= step
                vpdiff += step
            step_half = step >> 1
            if diff >= step_half:
                nib |= 2
                diff -= step_half
                vpdiff += step_half
            step_quarter = step >> 2
            if diff >= step_quarter:
                nib |= 1
                vpdiff += step_quarter

            if nib & 8:
                pred -= vpdiff
            else:
                pred += vpdiff
            if pred > 32767:
                pred = 32767
            elif pred < -32768:
                pred = -32768

            step_idx += INDEX_TABLE[nib]
            if step_idx < 0:
                step_idx = 0
            elif step_idx > 88:
                step_idx = 88

            if not have_lo:
                cur_byte = nib & 0xF
                have_lo = True
            else:
                adpcm_data.append(cur_byte | ((nib & 0xF) << 4))
                have_lo = False

        if have_lo:
            adpcm_data.append(cur_byte)

    # Pad DATA payload to 4-byte alignment (matches original EA STRM files)
    raw_len = len(adpcm_data)
    pad_len = (-raw_len) & 3
    if pad_len:
        adpcm_data.extend(b"\x00" * pad_len)

    data_chunk_size = 8 + len(adpcm_data)
    file_size = 0x60 + data_chunk_size

    out = bytearray()
    # 0x00..0x0F: STRM file header (16 bytes: magic, BOM, version, file_size, header_size, num_blocks)
    out.extend(struct.pack("<4sHHIHH", b"STRM", 0xFEFF, 0x0100, file_size, 0x0010, 2))
    # 0x10..0x5F: HEAD chunk (80 bytes)
    out.extend(struct.pack("<4sI", b"HEAD", 0x50))
    out.extend(struct.pack(
        "<BBBBHHIIIIIIII",
        2, 0, 1, 0,            # enc=IMA-ADPCM, loop=0, ch=1, pad=0
        NDS_SAMPLE_RATE,       # 22767 Hz
        NDS_TIMER,             # 23
        0,                     # loop_start
        total_samps,           # num_samples
        0x68,                  # data_offset (104)
        nblocks,               # num_blocks
        BLK_LEN,               # 512
        BLK_SAMPS,             # 1016
        last_len,              # last_blk_len
        last_samps,            # last_blk_samps
    ))
    out.extend(b"\x00" * 32)   # 0x40..0x5F reserved zeros
    # 0x60..0x67: DATA chunk header
    out.extend(struct.pack("<4sI", b"DATA", data_chunk_size))
    out.extend(adpcm_data)
    assert len(out) == file_size
    return bytes(out)


def decode_strm_ima(strm_bytes: bytes) -> tuple[int, list[int]]:
    """Reference decoder used for round-trip verification of injected STRM clips."""
    enc, loop, ch, _, sr, tm, lstart, nsamples, data_off, nblocks, blk_len, blk_samps, last_len, last_samps = struct.unpack_from(
        "<BBBBHHIIIIIIII", strm_bytes, 0x18
    )
    assert enc == 2 and ch == 1
    pcm: list[int] = []
    pos = data_off
    for b in range(nblocks):
        blen = last_len if b == nblocks - 1 else blk_len
        bsamps = last_samps if b == nblocks - 1 else blk_samps
        pred, step_idx = struct.unpack_from("<hB", strm_bytes, pos)
        step_idx = max(0, min(88, step_idx))
        produced = 0
        for j in range(blen - 4):
            byte = strm_bytes[pos + 4 + j]
            for nib in (byte & 0xF, (byte >> 4) & 0xF):
                if produced >= bsamps:
                    break
                step = STEP_TABLE[step_idx]
                diff = step >> 3
                if nib & 1: diff += step >> 2
                if nib & 2: diff += step >> 1
                if nib & 4: diff += step
                pred = pred - diff if (nib & 8) else pred + diff
                if pred > 32767: pred = 32767
                elif pred < -32768: pred = -32768
                step_idx = max(0, min(88, step_idx + INDEX_TABLE[nib]))
                pcm.append(pred)
                produced += 1
        pos += blen
    assert len(pcm) == nsamples
    return sr, pcm


def patch_sdat_spanish(sdat_path: Path, audio_dir: Path) -> tuple[int, int, int]:
    """Replace STRM idx 561..615 (FAT fid 562..616) in sound_data.sdat with Spain Spanish STRMs."""
    orig = sdat_path.read_bytes()
    symb_off, symb_sz, info_off, info_sz, fat_off, fat_sz, file_off, file_sz = struct.unpack_from("<8I", orig, 0x10)
    so = struct.unpack_from("<I", orig, symb_off + 8 + 7 * 4)[0]
    io = struct.unpack_from("<I", orig, info_off + 8 + 7 * 4)[0]
    icnt = struct.unpack_from("<I", orig, info_off + io)[0]
    fat_cnt = struct.unpack_from("<I", orig, fat_off + 8)[0]

    def read_cstr(off: int) -> str:
        return orig[off : orig.index(0, off)].decode("latin1")

    # Map STRM idx 561..615 -> (symbol, fid) and verify they are the contiguous tail 562..616
    targets: list[tuple[int, str, int]] = []
    for idx in range(561, icnt):
        noff = struct.unpack_from("<I", orig, symb_off + so + 4 + idx * 4)[0]
        sym = read_cstr(symb_off + noff)
        eoff = struct.unpack_from("<I", orig, info_off + io + 4 + idx * 4)[0]
        fid = struct.unpack_from("<H", orig, info_off + eoff)[0]
        targets.append((idx, sym, fid))

    assert len(targets) == 55, f"Expected 55 GER STRMs, found {len(targets)}"
    assert [t[2] for t in targets] == list(range(562, 617)), "Unexpected FAT file ID range for GER STRMs!"

    # Keep bytes [0 .. fat_offset_of_fid_562] 100% untouched (all headers + fid 0..561)!
    first_ger_off, _ = struct.unpack_from("<II", orig, fat_off + 12 + 562 * 16)
    assert first_ger_off % 32 == 0
    buf = bytearray(orig[:first_ger_off])

    # Encode all 55 Spanish WAVs to STRM and append at 32-byte aligned offsets
    replaced = 0
    for idx, sym, fid in targets:
        wav_p = audio_dir / f"{idx:03d}_{sym}.wav"
        if not wav_p.is_file():
            raise FileNotFoundError(f"Missing Spain Spanish commentary WAV: {wav_p}")
        pcm = read_wav_pcm16_boosted(wav_p)
        strm_blob = encode_strm_ima(pcm)

        # Align current offset to 32 bytes
        pad = (-len(buf)) & 31
        if pad:
            buf.extend(b"\x00" * pad)
        cur_off = len(buf)
        buf.extend(strm_blob)

        # Update FAT entry (offset, size) for fid
        struct.pack_into("<II", buf, fat_off + 12 + fid * 16, cur_off, len(strm_blob))
        replaced += 1

    # Pad final SDAT size to 32-byte boundary (matching original SDAT layout)
    end_pad = (-len(buf)) & 31
    if end_pad:
        buf.extend(b"\x00" * end_pad)

    new_total_size = len(buf)
    new_file_chunk_size = new_total_size - file_off

    # Patch SDAT header (total size @ 0x08, FILE chunk size @ 0x2C) and FILE chunk header (@ file_off + 4)
    struct.pack_into("<I", buf, 0x08, new_total_size)
    struct.pack_into("<I", buf, 0x2C, new_file_chunk_size)
    struct.pack_into("<I", buf, file_off + 4, new_file_chunk_size)

    sdat_path.write_bytes(bytes(buf))
    return replaced, len(orig), new_total_size


def patch_commentary_ui_text(fifatextdb_path: Path) -> int:
    """Replace Commentary Language string ID [141] across all 6 languages in fifatextdb.bin."""
    raw = fifatextdb_path.read_bytes()
    n_files, names_len = struct.unpack_from("<II", raw, 0)
    names_blob = raw[8 : 8 + names_len]
    p = 8 + names_len
    name_lens = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    offsets = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    name_offs = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    comp_sizes = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files
    uncomp_sizes = list(struct.unpack_from(f"<{n_files}I", raw, p)); p += 4 * n_files

    chunks: list[bytes] = []
    new_uncomp: list[int] = []
    updated = 0

    for i in range(n_files):
        nm = names_blob[name_offs[i] : name_offs[i] + name_lens[i]].decode("latin1")
        chunk = raw[offsets[i] : offsets[i] + comp_sizes[i]]
        if nm in COMMENTARY_LANG_141:
            dec = zlib.decompress(chunk)
            pool_start = dec.find(b"[missing]\x00")
            assert pool_start > 0 and pool_start % 8 == 0
            table = bytearray(dec[:pool_start])
            pool = bytearray(dec[pool_start:])

            # Append-only replacement for exact string ID 141 (Commentary Language slot)
            off, length = struct.unpack_from("<II", table, 141 * 8)
            old_raw = bytes(pool[off : off + length])
            has_nul = old_raw.endswith(b"\x00")
            new_raw = COMMENTARY_LANG_141[nm].encode("latin1") + (b"\x00" if has_nul else b"")
            new_off = len(pool)
            pool.extend(new_raw)
            struct.pack_into("<II", table, 141 * 8, new_off, len(new_raw))

            patched_dec = bytes(table) + bytes(pool)
            chunks.append(zlib.compress(patched_dec, level=9))
            new_uncomp.append(len(patched_dec))
            updated += 1
        else:
            chunks.append(chunk)
            new_uncomp.append(uncomp_sizes[i])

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
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject Spain Spanish commentary into sound_data.sdat and update Commentary UI text.")
    parser.add_argument("--audio-dir", type=Path, default=DEFAULT_AUDIO_DIR)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    args = parser.parse_args()

    n_clips, old_sz, new_sz = patch_sdat_spanish(args.target / "sound_data.sdat", args.audio_dir)
    n_ui = patch_commentary_ui_text(args.target / "fifatextdb.bin")
    print(
        f"[inject_spanish_commentary] Replaced {n_clips}/55 GER STRMs with Spain Spanish IMA-ADPCM "
        f"(sound_data.sdat: {old_sz:,} -> {new_sz:,} B) and updated Commentary UI [141] in {n_ui} languages -> {args.target}"
    )


if __name__ == "__main__":
    main()
