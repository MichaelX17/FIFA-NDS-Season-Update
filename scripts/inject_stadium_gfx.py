#!/usr/bin/env python3
"""
inject_stadium_gfx.py - Modernizes 2026/2027 stadium ad-boards, crowd banners,
LED scoreboards, and lush broadcast-grade pitch turf textures in FIFA 26 NDS.

Preserves exact DST1 headers, dimensions, bit-depth (4bpp / 8bpp), palette counts,
and file sizes for 100% safe Nintendo DS rendering.
"""

import argparse
import math
import random
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"
PREVIEW_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "stadiums"


def rgb_to_bgr555(r: int, g: int, b: int) -> int:
    return ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3)


def encode_dst(img: Image.Image, template_raw: bytes) -> bytes:
    """
    Encode an RGB PIL Image into EA's DST1 format using the exact header,
    dimensions, bpp (fmt=3: 4bpp, fmt=4: 8bpp), and palette entry count of template_raw.
    """
    assert template_raw[:4] == b"DST1", "Template is not a valid DST1 texture"
    fmt = template_raw[8]
    w, h, npal = struct.unpack_from("<HHH", template_raw, 12)

    rgb = img.convert("RGB")
    if rgb.size != (w, h):
        rgb = rgb.resize((w, h), Image.Resampling.LANCZOS)

    max_colors = min(npal, 16 if fmt == 3 else 256)
    quant = rgb.quantize(colors=max_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)

    raw_pal = quant.getpalette() or []
    pal_out = bytearray()
    for i in range(npal):
        if i * 3 + 2 < len(raw_pal) and i < max_colors:
            r, g, b = raw_pal[i * 3], raw_pal[i * 3 + 1], raw_pal[i * 3 + 2]
        else:
            r, g, b = 0, 0, 0
        pal_out.extend(struct.pack("<H", rgb_to_bgr555(r, g, b)))

    idx_bytes = quant.tobytes()
    if fmt == 4:
        pix_out = idx_bytes
    elif fmt == 3:
        pix_out = bytearray((w * h) // 2)
        for i in range(0, w * h, 2):
            lo = idx_bytes[i] & 0x0F
            hi = idx_bytes[i + 1] & 0x0F
            pix_out[i // 2] = lo | (hi << 4)
        pix_out = bytes(pix_out)
    else:
        raise ValueError(f"Unsupported DST1 format: {fmt}")

    out = template_raw[:18] + bytes(pal_out) + pix_out
    assert len(out) == len(template_raw), f"DST1 size mismatch: {len(out)} != {len(template_raw)}"
    return out


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/LiberationSans-Bold.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_centered_text(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
                       text: str, font, fill: tuple[int, int, int]) -> None:
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = x0 + (x1 - x0 - tw) // 2 - bbox[0]
    ty = y0 + (y1 - y0 - th) // 2 - bbox[1]
    draw.text((tx, ty), text, fill=fill, font=font)


def render_main_adboards_512x32() -> Image.Image:
    """
    Modern 2026/27 LED perimeter ad-boards (512x32, rendered at 4x supersampling).
    5 crisp panels: EA SPORTS FC 26 | LALIGA EA SPORTS | UEFA CHAMPIONS | NO ROOM FOR RACISM | FIFA WORLD CUP 26
    """
    S = 4
    W, H = 512 * S, 32 * S
    img = Image.new("RGB", (W, H), (12, 16, 22))
    draw = ImageDraw.Draw(img)

    panels = [
        # (bg, accent_bar, top_text, main_text, main_col, accent_col)
        ((12, 16, 22),   (0, 232, 110),  "EA SPORTS",   "FC 26",            (255, 255, 255), (0, 232, 110)),
        ((242, 56, 56),  (255, 255, 255),"LALIGA",      "EA SPORTS",        (255, 255, 255), (255, 225, 225)),
        ((10, 24, 78),   (40, 175, 255), "UEFA",        "CHAMPIONS",        (255, 255, 255), (90, 200, 255)),
        ((18, 22, 28),   (248, 212, 32), "RESPECT",     "NO TO RACISM",     (248, 212, 32),  (255, 255, 255)),
        ((0, 76, 178),   (246, 200, 42), "FIFA 2026",   "WORLD CUP 26",     (255, 255, 255), (246, 200, 42)),
    ]

    pw = W // len(panels)
    f_top = load_font(22)
    f_main = load_font(44)

    for i, (bg, bar, top_txt, main_txt, main_col, acc_col) in enumerate(panels):
        x0 = i * pw
        x1 = W if i == len(panels) - 1 else (i + 1) * pw
        draw.rectangle([x0, 0, x1, H], fill=bg)
        # Subtle LED top & bottom glow strip
        draw.rectangle([x0, 0, x1, 10], fill=bar)
        draw.rectangle([x0, H - 10, x1, H], fill=bar)
        # Sleek angled divider
        draw.rectangle([x0, 0, x0 + 6, H], fill=(10, 10, 14))
        draw_centered_text(draw, (x0 + 8, 12, x1 - 4, 46), top_txt, f_top, acc_col)
        draw_centered_text(draw, (x0 + 8, 44, x1 - 4, H - 12), main_txt, f_main, main_col)

    return img.resize((512, 32), Image.Resampling.LANCZOS)


def render_div2_adboards_256x32() -> Image.Image:
    """Modern 2026/27 Segunda / Div 2 LED ad-boards (256x32, clean high-contrast 16-color design)."""
    S = 4
    W, H = 256 * S, 32 * S
    img = Image.new("RGB", (W, H), (14, 18, 26))
    draw = ImageDraw.Draw(img)

    panels = [
        ((14, 18, 26),  (0, 224, 108),  "EA SPORTS", "FC 26",       (255, 255, 255)),
        ((232, 52, 52), (255, 255, 255),"LALIGA",    "HYPERMOTION", (255, 255, 255)),
        ((12, 42, 124), (248, 204, 36), "FIFA",      "WORLD CUP",   (255, 255, 255)),
        ((248, 204, 36),(14, 18, 26),   "RESPECT",   "FAIR PLAY",   (14, 18, 26)),
    ]
    pw = W // len(panels)
    f_top = load_font(20)
    f_main = load_font(26)

    for i, (bg, bar, t1, t2, fg) in enumerate(panels):
        x0 = i * pw
        x1 = W if i == len(panels) - 1 else (i + 1) * pw
        draw.rectangle([x0, 0, x1, H], fill=bg)
        draw.rectangle([x0, 0, x1, 10], fill=bar)
        draw.rectangle([x0, H - 10, x1, H], fill=bar)
        draw_centered_text(draw, (x0 + 4, 14, x1 - 4, 48), t1, f_top, bar if bg != (248, 204, 36) else fg)
        draw_centered_text(draw, (x0 + 4, 48, x1 - 4, H - 12), t2, f_main, fg)

    return img.resize((256, 32), Image.Resampling.LANCZOS)


def render_sideads_128x16() -> Image.Image:
    """Modern 2026/27 upper-tier / side LED boards (128x16)."""
    S = 4
    W, H = 128 * S, 16 * S
    img = Image.new("RGB", (W, H), (12, 16, 22))
    draw = ImageDraw.Draw(img)
    f = load_font(30)

    # Panel 1: EA FC 26
    draw.rectangle([0, 0, W // 2, H], fill=(12, 18, 26))
    draw.rectangle([0, 0, W // 2, 6], fill=(0, 232, 110))
    draw.rectangle([0, H - 6, W // 2, H], fill=(0, 232, 110))
    draw_centered_text(draw, (4, 6, W // 2 - 4, H - 6), "EA FC 26", f, (255, 255, 255))

    # Panel 2: LALIGA
    draw.rectangle([W // 2, 0, W, H], fill=(238, 54, 54))
    draw.rectangle([W // 2, 0, W, 6], fill=(255, 255, 255))
    draw.rectangle([W // 2, H - 6, W, H], fill=(255, 255, 255))
    draw_centered_text(draw, (W // 2 + 4, 6, W - 4, H - 6), "LALIGA", f, (255, 255, 255))

    return img.resize((128, 16), Image.Resampling.LANCZOS)


def render_modern_crowd_with_banners(has_yellow_stairs: bool = True, seed: int = 26) -> Image.Image:
    """
    Modernized 64x64 stadium crowd + vibrant front-tier club/supporter banners.
    Replaces flat muddy grey seating rows with lively modern stadium stands,
    sharp terrace seating, colorful supporter dots, and bold horizontal supporter banners
    along the front rail.
    """
    rng = random.Random(seed)
    img = Image.new("RGB", (64, 64), (24, 30, 44))
    px = img.load()

    # Supporter shirt palette (modern lively stadium crowd)
    shirt_colors = [
        (215, 36, 48),   # red
        (24, 88, 196),   # royal blue
        (244, 244, 248), # white
        (244, 198, 32),  # gold/yellow
        (36, 44, 62),    # dark navy
        (168, 28, 48),   # crimson
        (48, 148, 224),  # sky blue
        (218, 174, 136), # skin/face highlight
    ]

    x_start = 5 if has_yellow_stairs else 0
    x_end = 59 if has_yellow_stairs else 64

    # Draw 12 terraced crowd rows (y = 0..53)
    for y in range(54):
        row_in_tier = y % 4
        for x in range(x_start, x_end):
            if row_in_tier == 0:
                # Concrete step / shadow divider between rows
                px[x, y] = (20, 24, 34)
            elif row_in_tier == 1:
                # Heads / scarves
                if rng.random() < 0.78:
                    px[x, y] = (212, 168, 132) if rng.random() < 0.55 else (34, 30, 28)
                else:
                    px[x, y] = (32, 42, 62)
            else:
                # Supporter jerseys / seats
                if rng.random() < 0.85:
                    px[x, y] = rng.choice(shirt_colors[:7])
                else:
                    px[x, y] = (34, 52, 92)  # modern navy stadium seat

    # Draw crisp modern supporter banners along bottom tier rail (y = 54..63)
    draw = ImageDraw.Draw(img)
    draw.rectangle([x_start, 54, x_end - 1, 55], fill=(235, 238, 244))  # top white rail
    # 3 colorful draped supporter banners across the tier front
    bw = (x_end - x_start) // 3
    banner_specs = [
        ((18, 46, 132), (246, 204, 32)),   # Navy & Gold banner
        ((204, 24, 38), (248, 248, 250)),  # Red & White banner
        ((16, 24, 38),  (0, 224, 108)),    # Dark & FC Lime banner
    ]
    for i, (bg, stripe) in enumerate(banner_specs):
        bx0 = x_start + i * bw
        bx1 = x_end - 1 if i == 2 else bx0 + bw - 1
        draw.rectangle([bx0, 56, bx1, 62], fill=bg)
        draw.rectangle([bx0 + 2, 58, bx1 - 2, 60], fill=stripe)
    draw.rectangle([x_start, 63, x_end - 1, 63], fill=(16, 20, 28))

    # Crisp safety-yellow concrete stairs on left/right margins (matching original UV layout)
    if has_yellow_stairs:
        for y in range(64):
            col = (232, 194, 32) if (y % 2 == 0) else (62, 58, 42)
            for x in range(0, 5):
                px[x, y] = col
            for x in range(59, 64):
                px[x, y] = col

    return img


def render_modern_scoreboard_32x16() -> Image.Image:
    """Modern crisp dark LED stadium jumbotron/scoreboard (32x16)."""
    img = Image.new("RGB", (32, 16), (10, 14, 22))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 31, 15], outline=(40, 190, 255))
    draw.rectangle([2, 2, 29, 4], fill=(0, 224, 110))
    # Minimal crisp LED score blocks ("0 - 0" / "FC 26")
    draw.rectangle([5, 7, 11, 12], fill=(248, 248, 252))
    draw.rectangle([7, 9, 9, 10], fill=(10, 14, 22))
    draw.rectangle([14, 9, 17, 10], fill=(246, 204, 32))
    draw.rectangle([20, 7, 26, 12], fill=(248, 248, 252))
    draw.rectangle([22, 9, 24, 10], fill=(10, 14, 22))
    return img


def render_modern_pitch(lighting_idx: int, pattern_idx: int) -> Image.Image:
    """
    Generate a seamlessly tileable 128x128 broadcast-quality 2026/27 stadium turf texture.
      lighting_idx:
        0 = Sunny Day (vibrant rich emerald)
        1 = Bright / Overcast (fresh luminous green)
        2 = Floodlit Night (deep saturated stadium emerald)
      pattern_idx:
        0 = Horizontal mow stripes
        1 = Checkered mow pattern
        2 = Vertical mow stripes
        3 = Uniform lush turf
        4 = Diagonal mow stripes
    """
    W = H = 128
    rng = np.random.default_rng(1000 + lighting_idx * 17 + pattern_idx * 31)

    # Base lush emerald RGB tones (dark mow vs light mow)
    palettes = {
        0: (np.array([46.0, 118.0, 36.0]), np.array([62.0, 142.0, 44.0])),  # Day
        1: (np.array([58.0, 134.0, 42.0]), np.array([76.0, 156.0, 52.0])),  # Overcast/Bright
        2: (np.array([34.0,  96.0, 32.0]), np.array([46.0, 116.0, 40.0])),  # Night floodlit
    }
    c_dark, c_light = palettes[lighting_idx]

    yy, xx = np.mgrid[0:H, 0:W]

    # Seamless mow mask in [0.0, 1.0] with gentle 2px anti-aliased edge
    if pattern_idx == 0:
        # Horizontal stripes (top half light, bottom half dark)
        mask = (yy < 64).astype(np.float32)
    elif pattern_idx == 1:
        # Checkered squares (64x64 quadrants)
        mask = (((xx < 64) ^ (yy < 64))).astype(np.float32)
    elif pattern_idx == 2:
        # Vertical stripes (left half dark, right half light)
        mask = (xx >= 64).astype(np.float32)
    elif pattern_idx == 3:
        # Uniform lush turf
        mask = np.full((H, W), 0.5, dtype=np.float32)
    else:
        # Diagonal stripes (seamless across 128x128)
        mask = ((((xx + yy) % 128) < 64)).astype(np.float32)

    # Smooth the stripe edge slightly so it looks like real mowed grass blades
    mask = 0.25 * mask + 0.25 * np.roll(mask, 1, axis=0) + 0.25 * np.roll(mask, 1, axis=1) + 0.25 * np.roll(mask, -1, axis=0)

    # Multi-scale seamless grass blade texture (fine grain + subtle organic tufts)
    fine = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    # Periodic low-frequency organic variation
    u = 2.0 * math.pi * xx / W
    v = 2.0 * math.pi * yy / H
    organic = (
        np.sin(2 * u + 0.7) * np.cos(2 * v - 0.4) * 0.45
        + np.sin(4 * u - v + 1.3) * 0.30
        + np.cos(3 * u + 3 * v) * 0.25
    ).astype(np.float32)

    # Combine base color + mow contrast + realistic micro-grain
    base = c_dark[None, None, :] * (1.0 - mask[:, :, None]) + c_light[None, None, :] * mask[:, :, None]
    # Add subtle blade brightness & slight warm/cool hue variation per pixel
    grain = (fine * 5.5 + organic * 3.5)[:, :, None]
    hue_var = np.stack([fine * 1.2, fine * 2.2, fine * 0.6], axis=-1)

    rgb = np.clip(base + grain + hue_var, 0, 255).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def inject_stadium_graphics(target_data_dir: Path, save_previews: bool = False) -> None:
    if save_previews:
        PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    replaced = 0

    def patch_dst(rel_path: str, img: Image.Image) -> None:
        nonlocal replaced
        p = target_data_dir / rel_path
        if not p.is_file():
            raise FileNotFoundError(f"Missing target stadium texture: {p}")
        orig = p.read_bytes()
        encoded = encode_dst(img, orig)
        p.write_bytes(encoded)
        replaced += 1
        if save_previews:
            safe = rel_path.replace("/", "__").replace(".dst", ".png")
            img.save(PREVIEW_DIR / safe)

    # 1. Modern 2026/27 LED Ad-Boards
    main_ads = render_main_adboards_512x32()
    div2_ads = render_div2_adboards_256x32()
    side_ads = render_sideads_128x16()

    patch_dst("NewTex/adboards.dst", main_ads)
    patch_dst("model/stadiums/DivTwoEuro/adboards.dst", div2_ads)
    patch_dst("model/stadiums/DivOneEuro/sideads.dst", side_ads)
    patch_dst("model/stadiums/DivThreeEuro/sideads.dst", side_ads)

    # 2. Modern Crowd Textures with Supporter Banners + LED Scoreboard
    crowd_with_stairs = render_modern_crowd_with_banners(has_yellow_stairs=True, seed=26)
    crowd_no_stairs = render_modern_crowd_with_banners(has_yellow_stairs=False, seed=27)

    for rel in [
        "model/stadiums/DivOneEuro/crowd_tex.dst",
        "model/stadiums/DivOneUK/crowd_tex.dst",
        "model/stadiums/DivThreeEuro/crowd_tex.dst",
        "model/stadiums/DivTwoEuro/crowd_tex.dst",
        "model/stadiums/GenOlympic/crowd_tex.dst",
        "model/stadiums/GenOval/crowd_tex.dst",
        "model/stadiums/GenSqClosed/crowd_tex.dst",
        "model/stadiums/GenSqOpen/crowd_tex.dst",
    ]:
        patch_dst(rel, crowd_with_stairs)

    patch_dst("model/stadiums/crowd_tex.dst", crowd_no_stairs)
    patch_dst("model/stadiums/GenSqClosed/scoreboard.dst", render_modern_scoreboard_32x16())

    # 3. Modern 2026/27 Lush Emerald Pitch Turf Textures (3 lighting x 5 mow patterns = 15)
    for lighting in range(3):
        for pattern in range(5):
            pitch_img = render_modern_pitch(lighting, pattern)
            patch_dst(f"texture/pitch/pitch{lighting}_{pattern}.dst", pitch_img)

    print(f"[inject_stadium_gfx] Replaced {replaced} DST1 stadium textures (ad-boards, crowd banners, scoreboard, pitch turf) -> {target_data_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject modernized 2026/27 stadium ad-boards, crowd banners, and pitch turf into FIFA 26 NDS.")
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    parser.add_argument("--save-previews", action="store_true", help="Also save generated PNG previews to data_26_27/gfx_custom/stadiums/")
    args = parser.parse_args()
    inject_stadium_graphics(args.target.resolve(), save_previews=args.save_previews)


if __name__ == "__main__":
    main()
