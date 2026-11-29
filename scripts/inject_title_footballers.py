#!/usr/bin/env python3
"""
inject_title_footballers.py - Chroma-keys, despills, frames, quantizes, and injects
the 5 stylized 2026/2027 title-screen footballers into FIFA 26 NDS:
  1. fe_title_footballer_1.bmp.zl -> Lamine Yamal (FC Barcelona)
  2. fe_title_footballer_2.bmp.zl -> Kylian Mbappé (Real Madrid)
  3. fe_title_footballer_3.bmp.zl -> Harry Kane (Bayern Munich)
  4. fe_title_footballer_4.bmp.zl -> Erling Haaland (Manchester City)
  5. fe_title_footballer_5.bmp.zl -> Ousmane Dembélé (Paris Saint-Germain)

Preserves exact FIFA 11 NDS 8bpp BMP format:
  - 172x192 dimensions, 8-bit indexed, 129-entry palette (33,596 bytes uncompressed)
  - Palette index 0 = #FF00FF transparent key
  - Palette indices 1..127 = 127 quantized opaque colors (guaranteed != #FF00FF)
  - Palette index 128 = (0, 0, 0, 0) unused trailing slot
"""

import argparse
import io
import struct
import zlib
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "footballers_raw"
DEFAULT_ORIGINALS_DIR = WORKSPACE_ROOT / "extracted" / "data" / "DATA" / "frontend"
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"
PREVIEW_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "footballers"
BG_TOP_PREVIEW = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "backgrounds" / "fifa11bg_plain_top.png"

PLAYER_SPECS = [
    # (slot_idx, raw_filename, display_name, x_shift_px, y_top_px, slash_x_top, slash_x_bot, slash_y_start)
    (1, "footballer_1_yamal.jpg",   "Lamine Yamal",    24, 4,  58, 12, 82.0),
    (2, "footballer_2_mbappe.jpg",  "Kylian Mbappe",   24, 4,  58, 12, 82.0),
    (3, "footballer_3_kane.jpg",    "Harry Kane",      24, 4,  58, 12, 82.0),
    (4, "footballer_4_haaland.jpg", "Erling Haaland",  22, 4,  56, 12, 82.0),
    (5, "footballer_5_dembele.jpg", "Ousmane Dembele", 22, 4,  62, 16, 48.0),
]


def chroma_key_green_to_rgba(raw_img: Image.Image) -> Image.Image:
    """
    Remove solid #00FF00 chroma-key green background using border flood-fill
    plus green-channel despill along edges. Safe for cyan, blue, pink, red,
    white, and golden-blonde hair because g_excess = G - max(R, B) is <= 0
    on all non-green hues.
    """
    rgb = np.array(raw_img.convert("RGB"), dtype=np.float32)
    H, W, _ = rgb.shape
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    max_rb = np.maximum(r, b)
    g_excess = g - max_rb

    # Candidate green background pixels (generous threshold for flood-fill reachability)
    bg_cand = (g_excess > 26.0) & (g > 70.0)

    # Border-connected flood fill so interior dark/tinted pixels can never accidentally vanish
    visited = np.zeros((H, W), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(W):
        if bg_cand[0, x] and not visited[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if bg_cand[H - 1, x] and not visited[H - 1, x]:
            visited[H - 1, x] = True
            q.append((H - 1, x))
    for y in range(H):
        if bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if bg_cand[y, W - 1] and not visited[y, W - 1]:
            visited[y, W - 1] = True
            q.append((y, W - 1))

    while q:
        cy, cx = q.popleft()
        if cy > 0 and bg_cand[cy - 1, cx] and not visited[cy - 1, cx]:
            visited[cy - 1, cx] = True
            q.append((cy - 1, cx))
        if cy + 1 < H and bg_cand[cy + 1, cx] and not visited[cy + 1, cx]:
            visited[cy + 1, cx] = True
            q.append((cy + 1, cx))
        if cx > 0 and bg_cand[cy, cx - 1] and not visited[cy, cx - 1]:
            visited[cy, cx - 1] = True
            q.append((cy, cx - 1))
        if cx + 1 < W and bg_cand[cy, cx + 1] and not visited[cy, cx + 1]:
            visited[cy, cx + 1] = True
            q.append((cy, cx + 1))

    # Also catch any pure enclosed chroma-green holes (e.g. between arm and torso)
    pure_holes = (g_excess > 95.0) & (g > 150.0)
    is_bg = visited | pure_holes

    # Smooth soft matte on immediate boundary + clean erosion of 1px JPEG fringe
    alpha = (~is_bg).astype(np.float32) * 255.0
    alpha_img = Image.fromarray(alpha.astype(np.uint8), mode="L")
    # Slight shrink + feather removes JPEG chroma ringing cleanly before downscaling
    alpha_img = alpha_img.filter(ImageFilter.MinFilter(size=3))
    alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=1.0))
    alpha_arr = np.array(alpha_img, dtype=np.float32)

    # Despill green channel on all foreground pixels that picked up subtle green bounce/JPEG spill
    spill = np.clip(g_excess, 0.0, 255.0)
    despill_g = np.where(spill > 0.0, max_rb, g)
    # Slightly darken despilled boundary pixels so dark outlines stay crisp (no grey fringe)
    edge_factor = np.clip(1.0 - (spill / 160.0) * 0.35, 0.65, 1.0)
    out_r = np.clip(r * edge_factor, 0, 255)
    out_g = np.clip(despill_g * edge_factor, 0, 255)
    out_b = np.clip(b * edge_factor, 0, 255)

    rgba = np.stack([out_r, out_g, out_b, alpha_arr], axis=-1).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def apply_diagonal_drybrush_slash(
    canvas_rgba: Image.Image,
    slash_x_top: float,
    slash_x_bot: float,
    slash_y_start: float,
    seed: int,
) -> Image.Image:
    """
    Apply a crisp stylized diagonal dry-brush slash along the left edge of the
    torso/shoulder (mirroring both the original FIFA 11 title cutouts and the
    reference illustration's diagonal bristle-rake edges) so the left edge never
    shows a flat vertical crop line.
    """
    arr = np.array(canvas_rgba, dtype=np.float32)
    H, W, _ = arr.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Diagonal line from (slash_x_top, y=0) down-left to (slash_x_bot, y=H-1),
    # only active on the lower torso/shoulder region (where the raw image clipped x=0)
    t = yy / float(H - 1)
    cut_x = slash_x_top * (1.0 - t) + slash_x_bot * t

    # Add authentic painterly bristle-rake streaks running diagonally along the cut edge
    rng = np.random.default_rng(seed)
    # Periodic diagonal bristle bands
    diag_coord = (xx * 0.55 + yy * 0.85)
    bristle = (
        np.sin(diag_coord * 0.95) * 2.2
        + np.sin(diag_coord * 2.3 + 1.1) * 1.6
        + np.cos(diag_coord * 4.1 - 0.7) * 1.1
        + rng.normal(0.0, 0.7, (H, W))
    )

    # Only trim pixels near/left of the diagonal slash line (leave head completely untouched!)
    signed_dist = (xx - (cut_x + bristle))
    # Smooth transition across ~2.5px at 172x192 resolution (will be thresholded cleanly to 1-bit)
    slash_mask = np.clip((signed_dist + 1.0) / 2.2, 0.0, 1.0)

    # Apply only below slash_y_start so hair & ears are 100% preserved
    y_blend = np.clip((yy - slash_y_start) / 18.0, 0.0, 1.0)
    effective_mask = 1.0 - y_blend * (1.0 - slash_mask)

    arr[..., 3] *= effective_mask
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")


def build_172x192_cutout(
    raw_path: Path,
    x_shift_px: int,
    y_top_px: int,
    slash_x_top: float,
    slash_x_bot: float,
    slash_y_start: float,
    seed: int,
) -> Image.Image:
    """Convert a high-res chroma-keyed player portrait into a framed 172x192 RGBA cutout."""
    raw = Image.open(raw_path).convert("RGB")
    rgba = chroma_key_green_to_rgba(raw)

    # Crop vertical bounds tightly to top of head (keeping bottom edge flush with torso exit)
    alpha_np = np.array(rgba)[..., 3]
    ys = np.where(alpha_np.max(axis=1) > 40)[0]
    y0 = max(0, int(ys[0]) - 6) if len(ys) else 0
    y1 = rgba.height
    cropped = rgba.crop((0, y0, rgba.width, y1))

    # Scale so height fills (192 - y_top_px) cleanly with premultiplied-alpha resampling
    target_h = 192 - y_top_px
    scale = target_h / float(cropped.height)
    target_w = int(round(cropped.width * scale))

    # Premultiply RGB by alpha before Lanczos resize to prevent dark/colored halos
    c_arr = np.array(cropped, dtype=np.float32)
    a_norm = c_arr[..., 3:4] / 255.0
    pm_rgb = np.clip(c_arr[..., :3] * a_norm, 0, 255).astype(np.uint8)
    pm_r = Image.fromarray(pm_rgb, mode="RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)
    rs_a = Image.fromarray(c_arr[..., 3].astype(np.uint8), mode="L").resize((target_w, target_h), Image.Resampling.LANCZOS)

    r_arr = np.array(pm_r, dtype=np.float32)
    a_arr = np.array(rs_a, dtype=np.float32)
    unpm = np.where(a_arr[..., None] > 8.0, np.clip(r_arr / np.maximum(a_arr[..., None] / 255.0, 1e-4), 0, 255), 0.0)
    resized = Image.fromarray(np.concatenate([unpm, a_arr[..., None]], axis=-1).astype(np.uint8), mode="RGBA")

    # Place onto 172x192 DS sprite canvas
    canvas = Image.new("RGBA", (172, 192), (0, 0, 0, 0))
    paste_x = x_shift_px
    canvas.paste(resized, (paste_x, y_top_px), resized)

    # Apply diagonal dry-brush slash if torso touches left boundary of pasted image
    canvas = apply_diagonal_drybrush_slash(
        canvas,
        slash_x_top=max(slash_x_top, paste_x + 28),
        slash_x_bot=max(slash_x_bot, paste_x + 2),
        slash_y_start=slash_y_start,
        seed=seed,
    )

    # Clean 1-bit DS alpha threshold (crisp edges, zero murky fringe)
    final_arr = np.array(canvas, dtype=np.uint8)
    opaque = final_arr[..., 3] >= 140
    # Final safety despill on any remaining 1px edge pixel
    r8 = final_arr[..., 0].astype(np.int16)
    g8 = final_arr[..., 1].astype(np.int16)
    b8 = final_arr[..., 2].astype(np.int16)
    max_rb8 = np.maximum(r8, b8)
    final_arr[..., 1] = np.where(opaque & (g8 > max_rb8 + 12), max_rb8, g8).astype(np.uint8)
    final_arr[..., 3] = np.where(opaque, 255, 0).astype(np.uint8)
    return Image.fromarray(final_arr, mode="RGBA")


def encode_footballer_bmp_like_template(rgba_img: Image.Image, template_bmp: bytes) -> bytes:
    """
    Encode a 172x192 RGBA cutout into the exact FIFA 11 NDS 8bpp BMP format:
      - Exact 54-byte header + 129-entry palette + bottom-up pixels + trailing pad
      - Index 0 = (255, 0, 255, 0) transparent magenta key
      - Indices 1..127 = 127 optimal colors (median-cut + Floyd-Steinberg on opaque pixels)
      - Index 128 = (0, 0, 0, 0) unused trailing slot
    """
    assert template_bmp[:2] == b"BM", "Template is not a valid BMP"
    bfOffBits = struct.unpack_from("<I", template_bmp, 10)[0]
    biW, biH, _planes, biBpp = struct.unpack_from("<iiHH", template_bmp, 18)
    assert (abs(biW), abs(biH), biBpp) == (172, 192, 8), "Unexpected footballer template format"

    w, h = abs(biW), abs(biH)
    top_down = biH < 0
    n_pal = (bfOffBits - 54) // 4
    assert n_pal == 129, f"Expected 129 palette slots, got {n_pal}"

    arr = np.array(rgba_img.convert("RGBA"), dtype=np.uint8)
    opaque_mask = arr[..., 3] >= 128
    rgb_arr = arr[..., :3]

    # Build a palette strictly from opaque pixels (ignoring transparent background so
    # transparent pixels don't waste any of our 127 palette entries!)
    opaque_pixels = rgb_arr[opaque_mask]
    # Pack opaque pixels into a temporary 2D strip for PIL median-cut quantization
    n_op = len(opaque_pixels)
    side_w = 128
    side_h = (n_op + side_w - 1) // side_w
    strip = np.zeros((side_h * side_w, 3), dtype=np.uint8)
    strip[:n_op] = opaque_pixels
    if n_op < len(strip):
        strip[n_op:] = opaque_pixels[0]
    strip_img = Image.fromarray(strip.reshape((side_h, side_w, 3)), mode="RGB")

    # 127 opaque colors (indices 1..127)
    pal_ref = strip_img.quantize(colors=127, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)

    # Quantize the full RGB image against the 127-color opaque palette with Floyd-Steinberg dithering
    # Fill transparent pixels with median opaque color first so error diffusion doesn't bleed black into edges
    med_col = np.median(opaque_pixels, axis=0).astype(np.uint8)
    rgb_for_quant = np.where(opaque_mask[..., None], rgb_arr, med_col[None, None, :])
    quant = Image.fromarray(rgb_for_quant, mode="RGB").quantize(
        palette=pal_ref,
        dither=Image.Dither.FLOYDSTEINBERG,
    )

    raw_pal = pal_ref.getpalette() or []
    pal_bytes = bytearray()
    # Slot 0: transparent magenta key (B=255, G=0, R=255, A=0)
    pal_bytes.extend(struct.pack("<4B", 255, 0, 255, 0))
    # Slots 1..127: opaque colors (guard against exact #FF00FF collision)
    for i in range(127):
        if i * 3 + 2 < len(raw_pal):
            r, g, b = raw_pal[i * 3], raw_pal[i * 3 + 1], raw_pal[i * 3 + 2]
        else:
            r, g, b = 0, 0, 0
        if r >= 248 and g <= 12 and b >= 248:
            g = 16
        pal_bytes.extend(struct.pack("<4B", b, g, r, 0))
    # Slot 128: unused trailing black entry (exact match to original)
    pal_bytes.extend(struct.pack("<4B", 0, 0, 0, 0))

    # Map quantized indices 0..126 -> 1..127, and transparent pixels -> 0
    idx = (np.array(quant, dtype=np.uint8) + 1)
    idx = np.where(opaque_mask, idx, 0).astype(np.uint8)

    if not top_down:
        idx = np.flipud(idx)

    row_stride = (w + 3) & ~3
    assert row_stride == w, "172 is already 4-byte aligned"
    pix_bytes = idx.tobytes()

    trailing = template_bmp[bfOffBits + row_stride * h :]
    out = template_bmp[:54] + bytes(pal_bytes) + pix_bytes + trailing
    assert len(out) == len(template_bmp), f"BMP size mismatch: {len(out)} != {len(template_bmp)}"
    return out


def inject_title_footballers(
    target_data_dir: Path,
    raw_dir: Path = DEFAULT_RAW_DIR,
    originals_dir: Path = DEFAULT_ORIGINALS_DIR,
    save_previews: bool = False,
) -> None:
    target_fe_dir = target_data_dir / "frontend"
    if not target_fe_dir.is_dir():
        raise FileNotFoundError(f"Missing target frontend directory: {target_fe_dir}")

    if save_previews:
        PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bg_top = Image.open(BG_TOP_PREVIEW).convert("RGBA") if (save_previews and BG_TOP_PREVIEW.is_file()) else None
    mockups: list[Image.Image] = []

    for slot_idx, raw_name, display_name, x_shift, y_top, sx_top, sx_bot, sy_start in PLAYER_SPECS:
        raw_path = raw_dir / raw_name
        if not raw_path.is_file():
            raise FileNotFoundError(f"Missing raw footballer illustration: {raw_path}")

        fname = f"fe_title_footballer_{slot_idx}.bmp.zl"
        template_bmp = zlib.decompress((originals_dir / fname).read_bytes())

        cutout = build_172x192_cutout(
            raw_path=raw_path,
            x_shift_px=x_shift,
            y_top_px=y_top,
            slash_x_top=sx_top,
            slash_x_bot=sx_bot,
            slash_y_start=sy_start,
            seed=2600 + slot_idx,
        )
        new_bmp = encode_footballer_bmp_like_template(cutout, template_bmp)
        (target_fe_dir / fname).write_bytes(zlib.compress(new_bmp, level=9))

        if save_previews:
            # Exact quantized DS BMP decoded back to RGB (magenta background)
            dec_bmp = Image.open(io.BytesIO(new_bmp))
            dec_bmp.convert("RGB").save(PREVIEW_DIR / f"footballer_{slot_idx}_{raw_name.split('_')[2].split('.')[0]}_ds.png")

            # Also build a 256x192 in-game screen mockup over the new FC 27 top background
            if bg_top is not None:
                # Reconstruct exact 1-bit transparency from BMP index 0
                idx_img = np.array(dec_bmp, dtype=np.uint8)
                rgb_img = np.array(dec_bmp.convert("RGB"), dtype=np.uint8)
                alpha_ds = np.where(idx_img == 0, 0, 255).astype(np.uint8)
                ds_rgba = Image.fromarray(np.concatenate([rgb_img, alpha_ds[..., None]], axis=-1), mode="RGBA")
                screen = bg_top.copy()
                screen.paste(ds_rgba, (256 - 172, 0), ds_rgba)
                mockups.append(screen.convert("RGB"))

    if save_previews and mockups:
        # Save a horizontal 5-panel DS title-screen preview strip (scaled 2x nearest for crisp viewing)
        strip = Image.new("RGB", (256 * len(mockups), 192))
        for i, m in enumerate(mockups):
            strip.paste(m, (i * 256, 0))
        strip.save(PREVIEW_DIR / "all_5_title_mockups.png")

    print(f"[inject_title_footballers] Replaced {len(PLAYER_SPECS)} title footballers -> {target_fe_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inject 5 stylized 2026/2027 title-screen footballers into FIFA 26 NDS."
    )
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--originals-dir", type=Path, default=DEFAULT_ORIGINALS_DIR)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    parser.add_argument(
        "--save-previews",
        action="store_true",
        help="Also save quantized DS previews and 256x192 screen mockups to data_26_27/gfx_custom/footballers/",
    )
    args = parser.parse_args()
    inject_title_footballers(
        target_data_dir=args.target.resolve(),
        raw_dir=args.raw_dir.resolve(),
        originals_dir=args.originals_dir.resolve(),
        save_previews=args.save_previews,
    )


if __name__ == "__main__":
    main()
