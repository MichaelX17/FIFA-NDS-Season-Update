#!/usr/bin/env python3
"""
inject_branding_27.py - Replaces all in-game FIFA 11 texts, logos, pack artwork,
ROM header title, and DS/DSi Home Menu banner text & icon with FIFA 27 branding.

Targets (inside build/extracted/):
  1. data/DATA/fifatextdb.bin          (all 6 languages: FIFA 11 -> FIFA 27, 2010/2011 -> 2026/2027, 2010 -> 2026)
  2. header.bin                        (0x00..0x0C: "FIFA 11" -> "FIFA 27")
  3. banner.bin                        (all 8 UTF-16LE title slots + static & DSi 32x32 icon + 4 CRC16s)
  4. data/DATA/frontend/fe_title_fifa11_big.dsb.zl
  5. data/DATA/frontend/fe_title_fifa11_small.dsb.zl
  6. data/DATA/frontend/fe_title_weare11.dsb.zl (+ _fre, _mex, _spa)
  7. data/DATA/frontend/u11_bronzepack.bmp.zl, u11_silverpack.bmp.zl, u11_goldpack.bmp.zl
  8. data/DATA/frontend/u11_welcome_screenshot1.bmp.zl
"""

import argparse
import io
import re
import struct
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_gfx import decode_a2i6_image
from inject_gfx import encode_a2i6_image
from inject_title_footballers import chroma_key_green_to_rgba

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXTRACTED_DIR = WORKSPACE_ROOT / "build" / "extracted"
BOXART_DIR = WORKSPACE_ROOT / "boxart"

NEW_GAME_TITLE = "FIFA 27"
NEW_GAME_CODE = "VF7E"  # Distinct from FIFA 11's "VELE" for unique Title ID / boxart / save separation
BANNER_TITLE_TEXT = "FIFA 27\nEA SPORTS"

FONT_NARROW_BOLD = "/usr/share/fonts/gsfonts/NimbusSansNarrow-Bold.otf"
FONT_BLACK = "/usr/share/fonts/adobe-source-sans/SourceSansPro-Black.otf"


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    p = Path(path)
    if p.is_file():
        return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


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


def encode_a2i6_from_pil(im: Image.Image) -> bytes:
    """Encode a PIL RGBA image to EA FIFA 11 NDS A2I6 DSB format via inject_gfx.encode_a2i6_image."""
    tmp = WORKSPACE_ROOT / "build" / "_tmp_a2i6.png"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    rgba = im.convert("RGBA")
    rgba.save(tmp)
    try:
        return encode_a2i6_image(tmp, rgba.width, rgba.height)
    finally:
        if tmp.exists():
            tmp.unlink()


def save_pal_bmp_zl(im_rgba: Image.Image, target_path: Path, n_colors: int = 256) -> None:
    """Convert RGBA image to 8-bit palettized BMP and write zlib-compressed .bmp.zl."""
    rgb = im_rgba.convert("RGB")
    pal = rgb.quantize(colors=n_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    buf = io.BytesIO()
    pal.save(buf, format="BMP")
    target_path.write_bytes(zlib.compress(buf.getvalue(), level=9))


# ---------------------------------------------------------------------------
# 1. Text DB patching (fifatextdb.bin)
# ---------------------------------------------------------------------------
def transform_text_27(text: str) -> str:
    out = re.sub(r"(FIFA[\s\xa0]+)11\b", r"\g<1>27", text)
    out = out.replace("2010/2011", "2026/2027")
    out = out.replace("2010 FIFA World Cup", "2026 FIFA World Cup")
    out = re.sub(r"([©®]\s*)2010\b", r"\g<1>2026", out)
    out = re.sub(r"(Ltd\s+)2010\b", r"\g<1>2026", out)
    out = re.sub(r"(SRL\s+)2010\b", r"\g<1>2026", out)
    return out


def patch_fifatextdb_27(fifatextdb_path: Path) -> int:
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
    total_replaced = 0

    for i in range(n_files):
        nm = names_blob[name_offs[i] : name_offs[i] + name_lens[i]].decode("latin1")
        chunk = raw[offsets[i] : offsets[i] + comp_sizes[i]]
        if nm in ("English.dat", "French.dat", "German.dat", "Italian.dat", "Spanish.dat", "Mexican.dat"):
            dec = zlib.decompress(chunk)
            pool_start = dec.find(b"[missing]\x00")
            assert pool_start > 0 and pool_start % 8 == 0
            n_pairs = pool_start // 8
            table = bytearray(dec[:pool_start])
            pool = bytearray(dec[pool_start:])
            cnt = 0
            for k in range(n_pairs):
                off, length = struct.unpack_from("<II", table, k * 8)
                raw_str = bytes(pool[off : off + length])
                has_nul = raw_str.endswith(b"\x00")
                text = raw_str[:-1].decode("latin1") if has_nul else raw_str.decode("latin1")
                new_text = transform_text_27(text)
                if new_text != text:
                    new_raw = new_text.encode("latin1") + (b"\x00" if has_nul else b"")
                    new_off = len(pool)
                    pool.extend(new_raw)
                    struct.pack_into("<II", table, k * 8, new_off, len(new_raw))
                    cnt += 1
            patched_dec = bytes(table) + bytes(pool)
            total_replaced += cnt
            chunks.append(zlib.compress(patched_dec, level=9))
            new_uncomp.append(len(patched_dec))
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
    return total_replaced


# ---------------------------------------------------------------------------
# 2. ROM Header & DS/DSi Banner patching (Brand-New FIFA 27 Icon + Metadata)
# ---------------------------------------------------------------------------
def rgb_to_bgr555(r: int, g: int, b: int) -> int:
    return ((r >> 3) & 31) | (((g >> 3) & 31) << 5) | (((b >> 3) & 31) << 10)


def patch_header_27(header_path: Path) -> None:
    """
    Update ROM metadata to FIFA 27 (Game Code VF7E) while preserving full
    DSi-Enhanced (unit_code=0x02, TWL SDK 5.4) compatibility for real DSi/DSi XL
    hardware (TWiLight Menu++ / nds-bootstrap) AND emulators (melonDS).

    Why unit_code=0x02 MUST be preserved:
      FIFA 11 is a TWL SDK 5.4 DSi-Enhanced binary (sdk=0x05047531, arm7=0x2909C).
      nds-bootstrap's ARM7 IRQ hook table (hook_arm7.c case 0x0002909C -> 0x2391A30),
      RAM-clear patches (patchRamClear / patchRamClearI), MPU/HiHeap patches, and
      TWL cardengine ALL require unit_code > 0 and valid ARM9i/ARM7i sections.
      Setting unit_code=0x00 causes nds-bootstrap to skip the SDK 5 ARM7 hook and
      hang on "Please wait...".

    Why modcrypt bit (0x1C bit 1) is cleared:
      repack.py decrypts the original ARM9i (0x4000B modcrypt1 region) to plaintext
      using FIFA 11's original VELE AES-128-CTR key and packs plaintext ARM9i/ARM7i
      at their exact retail offsets (0x1D03000 / 0x1D09800). Clearing 0x1C bit 1
      (0x03 -> 0x01) and zeroing 0x220..0x22F tells nds-bootstrap & melonDS to load
      plaintext ARM9i directly even with our new Game Code VF7E.
    """
    buf = bytearray(header_path.read_bytes())
    if len(buf) < 0x1000:
        buf.extend(b"\x00" * (0x1000 - len(buf)))

    # 0x00..0x0C: 12-byte Game Title ("FIFA 27")
    title_bytes = NEW_GAME_TITLE.encode("ascii")[:12]
    buf[0x00:0x0C] = title_bytes + b"\x00" * (12 - len(title_bytes))

    # 0x0C..0x10: 4-byte Game Code ("VF7E" -> TWL-VF7E-USA, separate from VELE)
    code_bytes = NEW_GAME_CODE.encode("ascii")[:4]
    buf[0x0C:0x10] = code_bytes

    # 0x12: Unit code -> 0x02 (DSi-Enhanced TWL/NTR hybrid cartridge)
    buf[0x12] = 0x02

    # 0x1C: TWL flags -> 0x01 (DSi-Enhanced bit 0 SET, modcrypt bit 1 CLEARED)
    buf[0x1C] = 0x01

    # 0x220..0x230: Clear modcrypt1/modcrypt2 region descriptors (ARM9i is decrypted)
    buf[0x220:0x230] = b"\x00" * 0x10

    # 0x230..0x238: Update DSi Title ID low 4 bytes (little-endian gameCode: "VF7E"[::-1])
    # Original FIFA 11: 0x0003000056454C45 (bytes: 45 4C 45 56 00 00 03 00)
    # New FIFA 27:      0x0003000056463745 (bytes: 45 37 46 56 00 00 03 00)
    buf[0x230:0x234] = code_bytes[::-1]

    # 0x15E: Recompute standard NDS Header CRC16-MODBUS over bytes 0x000..0x15E
    struct.pack_into("<H", buf, 0x15E, crc16_nds(bytes(buf[0x000:0x15E])))

    header_path.write_bytes(bytes(buf))


def decode_banner_icon(banner: bytes, tile_off: int = 0x20, pal_off: int = 0x220) -> tuple[list[list[int]], list[tuple[int, int, int, int]]]:
    tiles = banner[tile_off : tile_off + 0x200]
    pal_raw = banner[pal_off : pal_off + 0x20]
    pal = []
    for i in range(16):
        v = struct.unpack_from("<H", pal_raw, i * 2)[0]
        r = (v & 31) * 255 // 31
        g = ((v >> 5) & 31) * 255 // 31
        b = ((v >> 10) & 31) * 255 // 31
        pal.append((r, g, b, 0 if i == 0 else 255))
    grid = [[0] * 32 for _ in range(32)]
    for ty in range(4):
        for tx in range(4):
            tidx = ty * 4 + tx
            for y in range(8):
                for x in range(0, 8, 2):
                    byte = tiles[tidx * 32 + y * 4 + x // 2]
                    grid[ty * 8 + y][tx * 8 + x] = byte & 0xF
                    grid[ty * 8 + y][tx * 8 + x + 1] = (byte >> 4) & 0xF
    return grid, pal


def encode_banner_tiles(grid: list[list[int]]) -> bytes:
    tiles = bytearray(0x200)
    for ty in range(4):
        for tx in range(4):
            tidx = ty * 4 + tx
            for y in range(8):
                for x in range(0, 8, 2):
                    lo = grid[ty * 8 + y][tx * 8 + x] & 0xF
                    hi = grid[ty * 8 + y][tx * 8 + x + 1] & 0xF
                    tiles[tidx * 32 + y * 4 + x // 2] = (hi << 4) | lo
    return bytes(tiles)


def build_fifa27_ds_icon() -> tuple[list[list[int]], list[tuple[int, int, int, int]]]:
    """
    Build a brand-new, high-contrast 32x32 16-color DS/DSi Home Menu icon matching
    the FIFA 27 obsidian-emerald & neon-mint/crimson aesthetic.
    Index 0 = transparent (rounded corners).
    """
    pal = [
        (0, 0, 0, 0),          # 0: transparent
        (8, 16, 22, 255),      # 1: deep obsidian bg
        (12, 32, 36, 255),     # 2: dark emerald-slate
        (16, 56, 54, 255),     # 3: mid emerald bg
        (22, 92, 80, 255),     # 4: glowing emerald accent
        (40, 214, 152, 255),   # 5: neon mint frame / highlight
        (110, 248, 200, 255),  # 6: bright mint sparkle
        (248, 250, 252, 255),  # 7: pure crisp white ('FIFA')
        (188, 204, 214, 255),  # 8: cool silver shading
        (244, 34, 48, 255),    # 9: vibrant crimson top ('27')
        (210, 18, 34, 255),    # 10: FIFA red mid ('27')
        (146, 10, 22, 255),    # 11: deep crimson bottom/shadow
        (246, 204, 52, 255),   # 12: championship gold accent
        (6, 10, 14, 255),      # 13: drop shadow black
        (28, 142, 110, 255),   # 14: soft teal stripe
        (255, 96, 104, 255),   # 15: bright red highlight
    ]
    grid = [[0] * 32 for _ in range(32)]

    # 1. Rounded 32x32 obsidian-emerald badge with neon-mint border & diagonal stadium glow
    corners_cut = {
        (0, 0), (1, 0), (0, 1),
        (31, 0), (30, 0), (31, 1),
        (0, 31), (1, 31), (0, 30),
        (31, 31), (30, 31), (31, 30),
    }
    for y in range(32):
        for x in range(32):
            if (x, y) in corners_cut:
                grid[y][x] = 0
                continue
            # Outer neon-mint rim
            if x in (0, 31) or y in (0, 31) or (x, y) in {
                (1, 1), (2, 0), (0, 2), (30, 1), (29, 0), (31, 2),
                (1, 30), (2, 31), (0, 29), (30, 30), (29, 31), (31, 29),
            }:
                grid[y][x] = 6 if (y < 10 or x < 10) else 5
            elif x in (1, 30) or y in (1, 30):
                grid[y][x] = 1
            else:
                # Subtle diagonal emerald stadium light bands
                diag = x + y
                if 20 <= diag <= 25 or 36 <= diag <= 40:
                    grid[y][x] = 3
                elif y < 14:
                    grid[y][x] = 2
                else:
                    grid[y][x] = 1

    # Thin gold/mint divider bar between 'FIFA' and '27'
    for x in range(4, 28):
        grid[14][x] = 12 if 11 <= x <= 20 else 4

    # 2. Crisp pixel-art 'FIFA' (y=4..11, centered horizontally across x=4..27)
    FIFA_ROWS = [
        "11111.111.11111..1111.",
        "11....11..11....11..11",
        "11....11..11....11..11",
        "1111..11..1111..111111",
        "11....11..11....11..11",
        "11....11..11....11..11",
        "11....111.11....11..11",
    ]
    fx0, fy0 = 5, 5
    for dy, row in enumerate(FIFA_ROWS):
        for dx, ch in enumerate(row):
            if ch == "1":
                grid[fy0 + dy + 1][fx0 + dx + 1] = 13  # shadow
    for dy, row in enumerate(FIFA_ROWS):
        for dx, ch in enumerate(row):
            if ch == "1":
                grid[fy0 + dy][fx0 + dx] = 7 if dy < 5 else 8

    # 3. Large bold glowing '27' (y=17..27, centered horizontally across x=6..25)
    NUM27_ROWS = [
        ".111111...11111111",
        "11111111..11111111",
        "11....11.......111",
        ".....111......111.",
        "....111......111..",
        "..1111......111...",
        ".111.......111....",
        "111........111....",
        "11111111..111.....",
        "11111111..111.....",
    ]
    nx0, ny0 = 7, 17
    for dy, row in enumerate(NUM27_ROWS):
        for dx, ch in enumerate(row):
            if ch == "1":
                if ny0 + dy + 1 < 30 and nx0 + dx + 1 < 30:
                    grid[ny0 + dy + 1][nx0 + dx + 1] = 13  # drop shadow
    for dy, row in enumerate(NUM27_ROWS):
        for dx, ch in enumerate(row):
            if ch == "1":
                if dy == 0:
                    c = 15
                elif dy <= 3:
                    c = 9
                elif dy <= 7:
                    c = 10
                else:
                    c = 11
                grid[ny0 + dy][nx0 + dx] = c

    return grid, pal


def patch_banner_27(banner_path: Path) -> Image.Image:
    """
    Build a 100% compliant DSi v0x0103 banner (0x23C0 = 9,152 bytes, matching the
    original FIFA 11 banner size at header[0x208]=0x23C0) with our brand-new 32x32
    FIFA 27 icon injected into BOTH the standard NTR slot (0x0020..0x0240) AND the
    DSi animated icon slot (0x1240..0x23C0), all 8 UTF-16LE title slots
    ("FIFA 27 / EA SPORTS"), and all 4 valid CRC16-MODBUS checksums.
    """
    buf = bytearray(0x23C0)

    # 0x00: DSi-Enhanced v0x0103 banner (8 languages + DSi icon frame 0)
    struct.pack_into("<H", buf, 0x00, 0x0103)

    # 1. Write all 8 UTF-16LE title slots (0x240..0xA40) to "FIFA 27\nEA SPORTS"
    enc = BANNER_TITLE_TEXT.encode("utf-16le")
    padded = enc + b"\x00" * (0x100 - len(enc))
    for slot in range(8):
        off = 0x240 + slot * 0x100
        buf[off : off + 0x100] = padded

    # 2. Inject brand-new 32x32 FIFA 27 DS/DSi Home Menu Icon + 16-color BGR555 Palette
    grid, pal = build_fifa27_ds_icon()
    new_tiles = encode_banner_tiles(grid)
    new_pal_bytes = bytearray(0x20)
    for i, (r, g, b, _) in enumerate(pal):
        struct.pack_into("<H", new_pal_bytes, i * 2, rgb_to_bgr555(r, g, b))

    # Standard NTR icon + palette
    buf[0x0020:0x0220] = new_tiles
    buf[0x0220:0x0240] = new_pal_bytes

    # DSi animated icon Frame 0 (0x1240..0x1440) + Palette 0 (0x2240..0x2260)
    buf[0x1240:0x1440] = new_tiles
    buf[0x2240:0x2260] = new_pal_bytes
    # DSi animation sequence (0x2340): 0x003C = 60 frames of bitmap 0, palette 0; 0x0000 = loop
    struct.pack_into("<2H", buf, 0x2340, 0x003C, 0x0000)

    # 3. Recompute all 4 DSi v0x0103 Banner CRC16-MODBUS checksums
    struct.pack_into("<H", buf, 0x02, crc16_nds(bytes(buf[0x0020:0x0840])))
    struct.pack_into("<H", buf, 0x04, crc16_nds(bytes(buf[0x0020:0x0940])))
    struct.pack_into("<H", buf, 0x06, crc16_nds(bytes(buf[0x0020:0x0A40])))
    struct.pack_into("<H", buf, 0x08, crc16_nds(bytes(buf[0x1240:0x23C0])))

    banner_path.write_bytes(bytes(buf))

    # Return preview PIL image of updated 32x32 icon
    im = Image.new("RGBA", (32, 32))
    px = im.load()
    for y in range(32):
        for x in range(32):
            px[x, y] = pal[grid[y][x]]
    return im


def generate_console_boxart() -> Image.Image:
    """
    Generate official-style Nintendo DS box cover art for TWiLight Menu++ / console menus:
      - boxart/VF7E.png            (128x115 exact TWiLight Menu++ Game-Code boxart)
      - boxart/FIFA_27.nds.png     (128x115 filename-keyed console boxart)
      - boxart/FIFA_27_cover_hd.png (512x460 HD cover art)
    """
    BOXART_DIR.mkdir(parents=True, exist_ok=True)
    W, H = 512, 460
    spine_w = 54
    canvas = Image.new("RGBA", (W, H), (10, 18, 24, 255))

    # 1. Right main cover background (neon-emerald FIFA 27 stadium backdrop)
    bg_path = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "backgrounds" / "fifa11bg_plain_top.png"
    if bg_path.is_file():
        bg = Image.open(bg_path).convert("RGBA").resize((W - spine_w, H), Image.Resampling.LANCZOS)
        canvas.paste(bg, (spine_w, 0))

    # Subtle dark vignette at top & bottom for title legibility
    vig = Image.new("RGBA", (W - spine_w, H), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vig)
    for y in range(130):
        a = int(170 * (1 - y / 130))
        vdraw.line([(0, y), (W - spine_w, y)], fill=(6, 12, 18, a))
    for y in range(H - 90, H):
        a = int(200 * ((y - (H - 90)) / 90))
        vdraw.line([(0, y), (W - spine_w, y)], fill=(6, 12, 18, a))
    canvas.alpha_composite(vig, (spine_w, 0))

    # 2. Composite HD Mbappé (left), Haaland (right), and Lamine Yamal (center hero)
    raw_dir = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "footballers_raw"
    star_specs = [
        ("footballer_2_mbappe.jpg",  260, spine_w - 30, 155, 220),
        ("footballer_4_haaland.jpg", 265, W - 220,      155, 220),
        ("footballer_1_yamal.jpg",   320, spine_w + 68, 128, 255),
    ]
    for fn, target_h, px0, py0, alpha_mul in star_specs:
        p = raw_dir / fn
        if not p.is_file():
            continue
        cut = chroma_key_green_to_rgba(Image.open(p))
        bbox = cut.getbbox()
        if bbox:
            cut = cut.crop(bbox)
        scale = target_h / max(1, cut.height)
        tw, th = int(cut.width * scale), int(cut.height * scale)
        cut = cut.resize((tw, th), Image.Resampling.LANCZOS)
        if alpha_mul < 255:
            r, g, b, a = cut.split()
            a = a.point(lambda v: (v * alpha_mul) // 255)
            cut = Image.merge("RGBA", (r, g, b, a))
        canvas.alpha_composite(cut, (px0, py0))

    # 3. Bold FIFA 27 title header across upper cover
    title_fifa = render_gradient_text_27(220, 86, "FIFA", (255, 255, 255), (214, 226, 236), (10, 18, 24), FONT_NARROW_BOLD)
    title_27 = render_gradient_text_27(128, 86, "27", (255, 42, 56), (186, 14, 26), (16, 8, 12), FONT_NARROW_BOLD)
    canvas.alpha_composite(title_fifa, (spine_w + 46, 26))
    canvas.alpha_composite(title_27, (spine_w + 266, 26))

    draw = ImageDraw.Draw(canvas)
    # Neon-mint accent line & EA SPORTS / 2026-27 badge
    draw.rectangle([spine_w + 54, 114, W - 54, 119], fill=(40, 224, 160, 255))
    f_sub = load_font(FONT_NARROW_BOLD, 20)
    draw.text((spine_w + 150, 8), "EA SPORTS", fill=(40, 232, 168, 255), font=f_sub)

    # Bottom season ribbon
    draw.rectangle([spine_w, H - 36, W, H], fill=(10, 20, 26, 235))
    draw.rectangle([spine_w, H - 38, W, H - 36], fill=(40, 224, 160, 255))
    f_bot = load_font(FONT_NARROW_BOLD, 19)
    draw.text((spine_w + 122, H - 30), "2026 / 2027 SEASON EDITION", fill=(242, 248, 250, 255), font=f_bot)

    # 4. Classic white Nintendo DS left spine strip
    draw.rectangle([0, 0, spine_w, H], fill=(244, 246, 248, 255))
    draw.rectangle([spine_w - 2, 0, spine_w, H], fill=(185, 192, 198, 255))
    # Rotated 'NINTENDO DS' spine text
    spine_txt = Image.new("RGBA", (280, spine_w), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(spine_txt)
    f_sp = load_font(FONT_BLACK, 24)
    sdraw.text((22, 12), "NINTENDO", fill=(40, 44, 52, 255), font=f_sp)
    sdraw.text((156, 12), "DS", fill=(214, 24, 38, 255), font=f_sp)
    rot = spine_txt.rotate(90, expand=True)
    canvas.alpha_composite(rot, (0, (H - rot.height) // 2))

    # Save HD cover + exact 128x115 TWiLight Menu++ boxarts
    hd_path = BOXART_DIR / "FIFA_27_cover_hd.png"
    canvas.convert("RGB").save(hd_path)
    twl = canvas.convert("RGB").resize((128, 115), Image.Resampling.LANCZOS)
    twl.save(BOXART_DIR / f"{NEW_GAME_CODE}.png")
    twl.save(BOXART_DIR / "FIFA_27.nds.png")
    return canvas


# ---------------------------------------------------------------------------
# 3. Frontend Logos & Pack Artwork
# ---------------------------------------------------------------------------
def render_gradient_text_27(
    width: int,
    height: int,
    text: str,
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
    outline_rgb: tuple[int, int, int] | None = None,
    font_path: str = FONT_NARROW_BOLD,
) -> Image.Image:
    """Render 4x supersampled crisp bold text with vertical gradient fitted cleanly into (width, height)."""
    ss = 4
    sw, sh = width * ss, height * ss
    # Binary-search font size to fit target box cleanly
    lo, hi = 12, sh * 2
    best_font = load_font(font_path, sh)
    dummy = ImageDraw.Draw(Image.new("L", (sw, sh), 0))
    while lo <= hi:
        mid = (lo + hi) // 2
        f = load_font(font_path, mid)
        bbox = dummy.textbbox((0, 0), text, font=f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if tw <= sw - 4 * ss and th <= sh - 2 * ss:
            best_font = f
            lo = mid + 1
        else:
            hi = mid - 1

    bbox = dummy.textbbox((0, 0), text, font=best_font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    ox = (sw - tw) // 2 - bbox[0]
    oy = (sh - th) // 2 - bbox[1]

    mask = Image.new("L", (sw, sh), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.text((ox, oy), text, fill=255, font=best_font)

    # Vertical gradient fill
    grad = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gpx = grad.load()
    for y in range(sh):
        t = y / max(1, sh - 1)
        r = int(top_rgb[0] * (1 - t) + bot_rgb[0] * t)
        g = int(top_rgb[1] * (1 - t) + bot_rgb[1] * t)
        b = int(top_rgb[2] * (1 - t) + bot_rgb[2] * t)
        for x in range(sw):
            gpx[x, y] = (r, g, b, 255)

    out = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    if outline_rgb is not None:
        omask = Image.new("L", (sw, sh), 0)
        odraw = ImageDraw.Draw(omask)
        r_out = ss
        for dx in range(-r_out, r_out + 1):
            for dy in range(-r_out, r_out + 1):
                if dx * dx + dy * dy <= r_out * r_out:
                    odraw.text((ox + dx, oy + dy), text, fill=220, font=best_font)
        outline_img = Image.new("RGBA", (sw, sh), (*outline_rgb, 255))
        out.paste(outline_img, (0, 0), omask)

    out.paste(grad, (0, 0), mask)
    return out.resize((width, height), Image.Resampling.LANCZOS)


def render_fifa_geometric_27(
    width: int,
    height: int,
    top_rgb: tuple[int, int, int] = (231, 24, 33),
    bot_rgb: tuple[int, int, int] | None = None,
    gap_ratio: float = 0.08,
) -> Image.Image:
    """
    Draw a custom 8x-supersampled geometric '27' built to match the exact EA Sports
    FIFA display typeface (thick vertical stems, bold horizontal bars, flat top/bottom
    baselines, and EA's signature rounded outer corners — zero muddy outline).
    """
    if bot_rgb is None:
        bot_rgb = top_rgb
    ss = 8
    W, H = width * ss, height * ss
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)

    gap = max(ss, int(round(W * gap_ratio)))
    # Balanced 51% '2' / 49% '7' width so '7' has a bold, unmistakable top bar overhang!
    avail = W - gap
    w2 = int(round(avail * 0.51))
    w7 = avail - w2
    x2_0, x2_1 = 0, w2 - 1
    x7_0, x7_1 = w2 + gap, W - 1

    # Stroke proportions matched to EA's FIFA 'F', 'I', 'A' with crisp open counters:
    sw = max(ss, int(round(H * 0.21)))    # bold vertical stem thickness
    bh = max(ss, int(round(H * 0.185)))   # bold horizontal bar thickness
    r_out = max(ss, int(round(min(H * 0.22, w2 * 0.36))))
    r_mid = max(ss, int(round(r_out * 0.68)))

    # ------------------------------------------------------------------
    # DIGIT '2' — EA Sports squared-rounded geometric display '2'
    # ------------------------------------------------------------------
    mid_y0 = (H - bh) // 2
    mid_y1 = mid_y0 + bh - 1

    # Upper half of '2': outer rounded-top U-arch (top-left, top-right, mid-right rounded)
    d.rounded_rectangle([x2_0, 0, x2_1, mid_y1], radius=r_out, fill=255)
    # Carve out inner left cavity of upper '2' (leaving top bar bh, right stem sw, middle bar bh)
    # Also cut lower-left of top hook slightly cleanly (EA FIFA '2' open left mouth)
    inner_top_y0 = bh
    inner_top_y1 = mid_y0 - 1
    inner_top_x1 = x2_1 - sw
    if inner_top_y1 > inner_top_y0 and inner_top_x1 > x2_0:
        d.rectangle([x2_0, inner_top_y0, inner_top_x1, inner_top_y1], fill=0)
        # Small top-left hook drop (just like EA FIFA '2' / 'F' aesthetic — clean open top-left)
        # Actually keep clean flat top bar flush left like 'F' & 'A' — zero dangling spur!
        # Square off bottom-left of top bar cleanly:
        d.rectangle([x2_0, bh, x2_0 + r_out, mid_y0 - 1], fill=0)

    # Lower half of '2': rounded top-left transition at mid_y0, flat bottom flush at H-1!
    # Draw rounded-top-left box from mid_y0 to H-1, then square the bottom corners
    d.rounded_rectangle([x2_0, mid_y0, x2_1, H - 1], radius=r_mid, fill=255)
    # Square off bottom-left and bottom-right corners flush with FIFA baseline!
    d.rectangle([x2_0, H - bh, x2_1, H - 1], fill=255)
    # Carve out inner right cavity of lower '2' (leaving left stem sw and bottom bar bh)
    inner_bot_x0 = x2_0 + sw
    inner_bot_y0 = mid_y1 + 1
    inner_bot_y1 = H - bh - 1
    if inner_bot_y1 > inner_bot_y0 and x2_1 >= inner_bot_x0:
        d.rectangle([inner_bot_x0, inner_bot_y0, x2_1, inner_bot_y1], fill=0)
    # Round the outer bottom-right of middle bar & top-left of middle bar cleanly:
    # Carve top-left outer corner of middle bar (keep rounded radius r_mid)
    # Carve bottom-right of upper arch above mid_y1 is already rounded by upper rounded_rectangle,
    # ensure top-right of lower rounded_rectangle doesn't poke into cavity:
    d.rectangle([x2_1 - r_mid, mid_y1 + 1, x2_1, inner_bot_y1], fill=0)
    # Square off top-left corner of top bar? Wait: in FIFA 'F' and 'A', top-left IS rounded!
    # So top-left of '2' rounded AND top-right of '2' rounded matches 'A' perfectly!

    # ------------------------------------------------------------------
    # DIGIT '7' — EA Sports squared-rounded geometric display '7'
    # ------------------------------------------------------------------
    # Top bar flush at y=0, square top-left (like 'I'), rounded top-right (like 'A')
    d.rounded_rectangle([x7_0, 0, x7_1, bh + r_out], radius=r_out, fill=255)
    d.rectangle([x7_0, 0, x7_0 + r_out, bh - 1], fill=255)  # crisp square top-left
    # Carve below top bar on the left
    d.rectangle([x7_0, bh, x7_1 - sw, bh + r_out + 2], fill=0)
    # Bold right stem descending smoothly with unmistakable EA FIFA '7' diagonal sweep!
    slant = int(round(w7 * 0.30))
    stem_top_l = x7_1 - sw
    stem_top_r = x7_1
    stem_bot_l = max(x7_0 + int(w7 * 0.12), x7_1 - sw - slant)
    stem_bot_r = stem_bot_l + sw
    y_bend = int(round(bh * 1.15))
    d.polygon([
        (stem_top_l, bh - 1),
        (stem_top_r, r_out),
        (stem_top_r, y_bend),
        (stem_bot_r, H - 1),
        (stem_bot_l, H - 1),
        (stem_top_l, y_bend),
    ], fill=255)

    # Fill mask with crisp vertical color (pure EA red or subtle gradient, zero muddy outline)
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if top_rgb == bot_rgb:
        grad.paste((*top_rgb, 255), [0, 0, W, H])
    else:
        gpx = grad.load()
        for y in range(H):
            t = y / max(1, H - 1)
            col = (
                int(top_rgb[0] * (1 - t) + bot_rgb[0] * t),
                int(top_rgb[1] * (1 - t) + bot_rgb[1] * t),
                int(top_rgb[2] * (1 - t) + bot_rgb[2] * t),
                255,
            )
            for x in range(W):
                gpx[x, y] = col

    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out.resize((width, height), Image.Resampling.LANCZOS)


def patch_title_fifa_logo(path: Path, split_x: int, box: tuple[int, int, int, int]) -> Image.Image:
    im = decode_a2i6_image(zlib.decompress(path.read_bytes())).convert("RGBA")
    w, h = im.size
    px = im.load()
    # Erase old red '11' on the right side
    for y in range(h):
        for x in range(split_x, w):
            px[x, y] = (0, 0, 0, 0)

    bx0, by0, bx1, by1 = box
    num_img = render_fifa_geometric_27(
        bx1 - bx0,
        by1 - by0,
        top_rgb=(231, 24, 33),
        bot_rgb=(218, 20, 29),
    )
    im.alpha_composite(num_img, (bx0, by0))
    path.write_bytes(zlib.compress(encode_a2i6_from_pil(im), level=9))
    return im


def patch_weare11_logo(path: Path, is_french: bool = False) -> Image.Image:
    im = decode_a2i6_image(zlib.decompress(path.read_bytes())).convert("RGBA")
    w, h = im.size
    px = im.load()

    # Fill white '11' inside the red shield (x=139..173, y=28..64) with the shield's exact red
    for y in range(28, 65):
        # Sample clean red pixel from left edge of shield on this row
        red_sample = (224, 20, 30, 255)
        for sx in range(136, 145):
            r, g, b, a = px[sx, y]
            if a > 200 and r > 170 and g < 60:
                red_sample = (r, g, b, 255)
                break
        for x in range(141, 172):
            r, g, b, a = px[x, y]
            # Replace white/light-pink interior pixels of the '11' inside the shield
            if a > 80 and (g > 55 or b > 55):
                px[x, y] = red_sample

    # Draw crisp white EA FIFA geometric '27' centered inside the red shield
    num_img = render_fifa_geometric_27(
        28,
        28,
        top_rgb=(255, 255, 255),
        bot_rgb=(242, 245, 248),
    )
    im.alpha_composite(num_img, (143, 32))

    # For French variant: also replace tiny '11' in 'NOUS SOMMES 11' (bottom of 'WE ARE')
    if is_french:
        for y in range(54, 70):
            for x in range(114, 134):
                px[x, y] = (0, 0, 0, 0)
        small27 = render_gradient_text_27(
            15, 11, "27",
            top_rgb=(235, 28, 38),
            bot_rgb=(180, 14, 22),
            outline_rgb=None,
            font_path=FONT_NARROW_BOLD,
        )
        im.alpha_composite(small27, (114, 56))

    path.write_bytes(zlib.compress(encode_a2i6_from_pil(im), level=9))
    return im


def patch_u11_pack(path: Path, text_top: tuple[int, int, int], text_bot: tuple[int, int, int]) -> Image.Image:
    im = Image.open(io.BytesIO(zlib.decompress(path.read_bytes()))).convert("RGBA")
    px = im.load()

    # Smoothly erase the entire '11' on the pack (x=37..53, y=34..50) by interpolating top/bottom foil rows
    x0, x1, y0, y1 = 37, 53, 34, 50
    for x in range(x0, x1):
        c_top = px[x, y0 - 1]
        c_bot = px[x, y1]
        for y in range(y0, y1):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            r = int(c_top[0] * (1 - t) + c_bot[0] * t)
            g = int(c_top[1] * (1 - t) + c_bot[1] * t)
            b = int(c_top[2] * (1 - t) + c_bot[2] * t)
            px[x, y] = (r, g, b, 255)

    num_img = render_gradient_text_27(
        15, 14, "27",
        top_rgb=text_top,
        bot_rgb=text_bot,
        outline_rgb=None,
        font_path=FONT_NARROW_BOLD,
    )
    im.alpha_composite(num_img, (37, 35))
    save_pal_bmp_zl(im, path)
    return im


def patch_u11_welcome_shot(path: Path, packs: list[Image.Image]) -> Image.Image:
    im = Image.open(io.BytesIO(zlib.decompress(path.read_bytes()))).convert("RGBA")
    # Paste miniature updated Bronze, Silver, Gold FIFA 27 packs cleanly over the 3 pack areas
    # Original screenshot1 (110x64) has 3 packs at approx x=7, 41, 75, y=9, size 28x40
    positions = [(7, 9, 28, 40), (41, 9, 28, 40), (75, 9, 28, 40)]
    for pack, (x, y, pw, ph) in zip(packs, positions):
        mini = pack.resize((pw, ph), Image.Resampling.LANCZOS)
        # Paste only the inner 'FIFA 27' band so the original selection bracket stays untouched!
        band = mini.crop((3, 15, pw - 2, 28))
        im.paste(band, (x + 3, y + 15))
    save_pal_bmp_zl(im, path)
    return im


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject FIFA 27 branding (texts, logos, packs, header, banner).")
    parser.add_argument("--extracted-dir", type=Path, default=DEFAULT_EXTRACTED_DIR)
    parser.add_argument("--save-previews", type=Path, default=None)
    args = parser.parse_args()

    ext = args.extracted_dir
    data_dir = ext / "data" / "DATA"
    fe_dir = data_dir / "frontend"

    # 1. Text DB (all 6 languages)
    n_txt = patch_fifatextdb_27(data_dir / "fifatextdb.bin")

    # 2. ROM Header & Banner (new Game Title "FIFA 27", Game Code "VF7E", brand-new DS/DSi icon)
    patch_header_27(ext / "header.bin")
    banner_icon = patch_banner_27(ext / "banner.bin")
    generate_console_boxart()

    # 3. Frontend Title Logos (matched pixel-exact to FIFA white height: big y=0..38, small y=2..31!)
    previews: list[tuple[str, Image.Image]] = []
    previews.append(("fe_title_fifa11_big", patch_title_fifa_logo(fe_dir / "fe_title_fifa11_big.dsb.zl", 93, (96, 0, 133, 38))))
    previews.append(("fe_title_fifa11_small", patch_title_fifa_logo(fe_dir / "fe_title_fifa11_small.dsb.zl", 70, (73, 2, 103, 31))))

    for fn, is_fre in [
        ("fe_title_weare11.dsb.zl", False),
        ("fe_title_weare11_fre.dsb.zl", True),
        ("fe_title_weare11_mex.dsb.zl", False),
        ("fe_title_weare11_spa.dsb.zl", False),
    ]:
        previews.append((fn.replace(".dsb.zl", ""), patch_weare11_logo(fe_dir / fn, is_french=is_fre)))

    # 4. Ultimate 11 Pack Artwork + Welcome Screenshot
    p_bronze = patch_u11_pack(fe_dir / "u11_bronzepack.bmp.zl", (92, 46, 20), (54, 24, 10))
    p_silver = patch_u11_pack(fe_dir / "u11_silverpack.bmp.zl", (72, 78, 86), (38, 42, 48))
    p_gold = patch_u11_pack(fe_dir / "u11_goldpack.bmp.zl", (102, 74, 18), (58, 40, 8))
    p_shot = patch_u11_welcome_shot(fe_dir / "u11_welcome_screenshot1.bmp.zl", [p_bronze, p_silver, p_gold])

    previews.extend([
        ("u11_bronzepack", p_bronze),
        ("u11_silverpack", p_silver),
        ("u11_goldpack", p_gold),
        ("u11_welcome_shot1", p_shot),
        ("banner_icon_2x", banner_icon.resize((64, 64), Image.Resampling.NEAREST)),
    ])

    if args.save_previews:
        args.save_previews.parent.mkdir(parents=True, exist_ok=True)
        sheet = Image.new("RGBA", (860, 440), (35, 42, 54, 255))
        draw = ImageDraw.Draw(sheet)
        x, y, rh = 12, 12, 0
        for name, im in previews:
            w, h = im.size
            if x + max(w, 130) + 16 > 860:
                x = 12; y += rh + 26; rh = 0
            draw.rectangle([x - 1, y - 1, x + w, y + h], outline=(100, 115, 135, 255))
            sheet.paste(im, (x, y), im)
            draw.text((x, y + h + 3), name, fill=(235, 240, 245, 255))
            x += max(w, 130) + 18
            rh = max(rh, h)
        sheet.save(args.save_previews)

    print(
        f"[inject_branding_27] Patched {n_txt} text strings in fifatextdb.bin, header.bin, "
        f"banner.bin (8 titles + DS/DSi icon), and 10 frontend FIFA 27 logo/pack assets -> {ext}"
    )


if __name__ == "__main__":
    main()
