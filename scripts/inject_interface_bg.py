#!/usr/bin/env python3
"""
inject_interface_bg.py - Recreates the FIFA 27 / FC studio interface menu background
(from references/FIFA_27_Interface_BG.jpg) for Nintendo DS 256x192 top & bottom screens,
composites the original paint-editor toolbar onto bgpaint.bmp.zl, and injects exact
zlib-compressed 8-bit indexed BMPs into FIFA 26 NDS.

Preserves exact BMP headers, dimensions (256x192), bit-depth (8bpp), palette entry
counts (65 for top, 66 for bottom, 256 for bgpaint), and uncompressed byte sizes for
100% safe Nintendo DS VRAM/palette loading.
"""

import argparse
import io
import math
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORIGINALS_DIR = WORKSPACE_ROOT / "extracted" / "data" / "DATA" / "frontend" / "backgrounds"
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"
PREVIEW_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "backgrounds"


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _draw_glow_line(
    base: Image.Image,
    p0: tuple[float, float],
    p1: tuple[float, float],
    core_col: tuple[int, int, int],
    glow_col: tuple[int, int, int],
    core_w: int = 5,
    glow_w: int = 16,
    blur_r: float = 8.0,
) -> Image.Image:
    """Draw a crisp neon-lit geometric line with soft outer glow onto an RGBA image."""
    glow_layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow_layer)
    dg.line([p0, p1], fill=(*glow_col, 180), width=glow_w)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=blur_r))

    core_layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(core_layer)
    dc.line([p0, p1], fill=(*core_col, 245), width=core_w)
    core_layer = core_layer.filter(ImageFilter.GaussianBlur(radius=1.0))

    out = Image.alpha_composite(base, glow_layer)
    out = Image.alpha_composite(out, core_layer)
    return out


def render_fc27_studio_bg(variant: str = "top") -> Image.Image:
    """
    Recreate the sleek FC 27 dark studio curved emerald-green geometric LED wall
    and glossy reflective floor at 4x supersampling (1024x768 -> 256x192).

    variant:
      - "top":    Full iconic studio view (curved ceiling bezel, glowing side-wall
                  neon struts, vibrant curved emerald geometric LED wall with
                  indigo lower-right glow, and glossy reflective emerald studio floor).
      - "bottom": Cohesive slightly deeper studio continuation tailored for DS
                  touch-screen menu legibility (darker emerald geometric backdrop,
                  matching side struts, and subtle glossy floor horizon at the base).
    """
    S = 4
    W, H = 256 * S, 192 * S  # 1024 x 768
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W)  # 0..1 left->right
    v = yy / float(H)  # 0..1 top->bottom

    is_top = variant == "top"

    # Curved screen geometry (matching the curved ultra-wide studio wall in reference)
    cx = (u - 0.5) * 2.0  # -1..1
    if is_top:
        screen_top = 0.085 + 0.042 * (1.0 - cx * cx)
        screen_bot = 0.725 - 0.022 * (1.0 - cx * cx)
        screen_left = 0.085 - 0.008 * v
        screen_right = 0.915 + 0.008 * v
    else:
        screen_top = 0.030 + 0.018 * (1.0 - cx * cx)
        screen_bot = 0.855 - 0.018 * (1.0 - cx * cx)
        screen_left = 0.065 - 0.006 * v
        screen_right = 0.935 + 0.006 * v

    # 1. Base dark studio room & side walls
    # Subtle vertical & horizontal metallic gradient on left/right dark side panels
    side_shade = 22.0 + 18.0 * (1.0 - np.abs(v - 0.45) * 1.3) + 8.0 * np.exp(-((np.abs(cx) - 0.88) / 0.12) ** 2)
    side_shade = np.clip(side_shade, 10.0, 44.0)
    rgb = np.stack([side_shade * 0.88, side_shade * 1.02, side_shade * 0.96], axis=-1)

    # Dark curved ceiling bezel & lower screen bezel
    in_x = (u >= screen_left) & (u <= screen_right)
    in_screen = in_x & (v >= screen_top) & (v <= screen_bot)

    # 2. Curved LED Wall base gradient (exact reference color story)
    # Normalized coordinates inside the LED wall
    su = np.clip((u - screen_left) / (screen_right - screen_left + 1e-6), 0.0, 1.0)
    sv = np.clip((v - screen_top) / (screen_bot - screen_top + 1e-6), 0.0, 1.0)

    # Deep dark teal-emerald on left/top-left -> luminous vibrant emerald in upper-center/right
    c_dark_teal = np.array([8.0, 38.0, 34.0], dtype=np.float32)
    c_mid_teal = np.array([22.0, 96.0, 74.0], dtype=np.float32)
    c_bright_em = np.array([56.0, 178.0, 108.0], dtype=np.float32)
    c_indigo = np.array([38.0, 56.0, 152.0], dtype=np.float32)

    # Smooth diagonal emerald luminance sweep from lower-left to upper-right
    diag_sweep = np.clip(su * 0.78 + (1.0 - sv) * 0.42 - 0.08, 0.0, 1.0)
    wall = c_dark_teal[None, None, :] * (1.0 - diag_sweep[:, :, None]) + c_mid_teal[None, None, :] * diag_sweep[:, :, None]

    # Brighter emerald glow concentrated in upper-right / center-right region
    em_glow = np.exp(-(((su - 0.72) / 0.42) ** 2 + ((sv - 0.28) / 0.48) ** 2))
    wall = wall * (1.0 - em_glow[:, :, None] * 0.65) + c_bright_em[None, None, :] * (em_glow[:, :, None] * 0.65)

    # Signature teal-cyan lift along the bottom-left edge of the LED wall
    bl_glow = np.exp(-(((su - 0.08) / 0.24) ** 2 + ((sv - 0.85) / 0.36) ** 2))
    wall += np.array([16.0, 62.0, 54.0], dtype=np.float32)[None, None, :] * (bl_glow[:, :, None] * 0.65)

    # Signature deep indigo-violet glow in lower-right corner (soft wide blend, matching reference)
    indigo_mask = np.exp(-(((su - 0.96) / 0.30) ** 2 + ((sv - 0.96) / 0.34) ** 2))
    wall = wall * (1.0 - indigo_mask[:, :, None] * 0.62) + c_indigo[None, None, :] * (indigo_mask[:, :, None] * 0.62)

    # Subtle edge vignette on left/right edges of curved screen
    edge_vig = 1.0 - 0.45 * (_smoothstep(0.42, 0.50, np.abs(su - 0.5)))
    top_vig = 1.0 - 0.30 * (1.0 - _smoothstep(0.0, 0.14, sv))
    wall *= (edge_vig * top_vig)[:, :, None]

    if not is_top:
        # Calmer, slightly deeper emerald tone for bottom-screen touch menu contrast
        wall *= 0.74

    # Composite LED wall onto room
    rgb = np.where(in_screen[:, :, None], wall, rgb)

    # 3. Convert to RGBA PIL image to render crisp anti-aliased geometric emerald facets & light beams
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

    # Helper to map screen-normalized (su, sv) -> pixel (x, y)
    def sp(sx: float, sy: float) -> tuple[float, float]:
        x = (0.085 + sx * 0.83) * W if is_top else (0.065 + sx * 0.87) * W
        y_top = (0.085 + 0.042 * (1.0 - ((x / W - 0.5) * 2) ** 2)) * H if is_top else (0.030 + 0.018 * (1.0 - ((x / W - 0.5) * 2) ** 2)) * H
        y_bot = (0.725 - 0.022 * (1.0 - ((x / W - 0.5) * 2) ** 2)) * H if is_top else (0.855 - 0.018 * (1.0 - ((x / W - 0.5) * 2) ** 2)) * H
        return (x, y_top + sy * (y_bot - y_top))

    # Build faceted geometric overlay clipped strictly to the LED wall mask
    facets = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    df = ImageDraw.Draw(facets)

    alpha_scale = 1.0 if is_top else 0.72

    # Large translucent geometric emerald polygons (recreating the FC 27 glass/stadium roof facets)
    polys = [
        # Upper-center bright emerald wedge
        ([sp(0.42, 0.00), sp(0.68, 0.00), sp(0.79, 0.30), sp(0.32, 0.42)], (92, 212, 134, int(92 * alpha_scale))),
        # Upper-right luminous shard
        ([sp(0.70, 0.00), sp(0.98, 0.00), sp(0.84, 0.28)], (104, 224, 142, int(84 * alpha_scale))),
        # Mid-right sweeping facet
        ([sp(0.79, 0.30), sp(1.00, 0.16), sp(1.00, 0.42), sp(0.54, 0.62)], (66, 186, 114, int(74 * alpha_scale))),
        # Lower-right diagonal bright ribbon bar
        ([sp(0.56, 1.00), sp(0.64, 1.00), sp(0.99, 0.46), sp(0.95, 0.38)], (82, 214, 126, int(112 * alpha_scale))),
        # Center-left subtle shadowed geometric wedge
        ([sp(0.08, 0.00), sp(0.42, 0.00), sp(0.32, 0.42), sp(0.46, 0.72), sp(0.20, 1.00), sp(0.00, 1.00)], (8, 42, 34, int(72 * alpha_scale))),
    ]
    for pts, fill in polys:
        df.polygon(pts, fill=fill)

    # Dark architectural seam grooves between facets (subtle depth lines)
    seams = [
        (sp(0.59, 0.00), sp(0.74, 0.34), 10),
        (sp(0.74, 0.34), sp(0.98, 0.18), 8),
        (sp(0.34, 0.44), sp(0.76, 0.33), 9),
        (sp(0.54, 0.62), sp(0.98, 0.37), 8),
    ]
    for p0, p1, w_px in seams:
        df.line([p0, p1], fill=(12, 62, 44, int(115 * alpha_scale)), width=w_px)

    facets = facets.filter(ImageFilter.GaussianBlur(radius=3.5))

    # Iconic diagonal glowing emerald light beam slicing from upper-left to bottom-center
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(beam)
    db.line([sp(0.11, 0.02), sp(0.52, 1.00)], fill=(64, 216, 118, int(135 * alpha_scale)), width=26)
    beam = beam.filter(ImageFilter.GaussianBlur(radius=14.0))

    beam_core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dbc = ImageDraw.Draw(beam_core)
    dbc.line([sp(0.12, 0.02), sp(0.52, 1.00)], fill=(116, 242, 154, int(140 * alpha_scale)), width=8)
    beam_core = beam_core.filter(ImageFilter.GaussianBlur(radius=4.0))

    # Secondary soft diagonal glow along the lower-right ribbon
    beam2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db2 = ImageDraw.Draw(beam2)
    db2.line([sp(0.60, 1.00), sp(0.97, 0.42)], fill=(72, 224, 124, int(95 * alpha_scale)), width=22)
    beam2 = beam2.filter(ImageFilter.GaussianBlur(radius=12.0))

    # Clip all LED-wall overlays cleanly to the curved screen mask
    screen_mask_img = Image.fromarray((in_screen.astype(np.uint8) * 255), mode="L").filter(
        ImageFilter.GaussianBlur(radius=1.2)
    )
    led_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    led_overlay = Image.alpha_composite(led_overlay, facets)
    led_overlay = Image.alpha_composite(led_overlay, beam)
    led_overlay = Image.alpha_composite(led_overlay, beam_core)
    led_overlay = Image.alpha_composite(led_overlay, beam2)

    clipped_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    clipped_overlay.paste(led_overlay, (0, 0), screen_mask_img)
    img = Image.alpha_composite(img, clipped_overlay)

    # 4. Dark curved studio ceiling & lower screen bezel frames
    arr = np.array(img.convert("RGB"), dtype=np.float32)

    # Curved dark ceiling bezel above screen_top
    above_screen = v < screen_top
    ceil_grad = np.clip(10.0 + 18.0 * (v / np.maximum(screen_top, 1e-4)), 8.0, 26.0)
    ceil_rgb = np.stack([ceil_grad * 0.92, ceil_grad * 1.0, ceil_grad * 0.95], axis=-1)
    arr = np.where(above_screen[:, :, None], ceil_rgb, arr)

    # Curved dark floor-border bezel band right beneath the LED wall
    bezel_h = 0.028 if is_top else 0.022
    in_bezel = (v >= screen_bot) & (v < screen_bot + bezel_h)
    arr = np.where(in_bezel[:, :, None], np.array([12.0, 16.0, 15.0], dtype=np.float32), arr)

    # 5. Glossy dark reflective emerald studio floor below bezel
    floor_start = screen_bot + bezel_h
    in_floor = v >= floor_start
    fv = np.clip((v - floor_start) / (1.0 - floor_start + 1e-6), 0.0, 1.0)

    # Floor receives soft diffused green light from the curved LED wall above
    center_refl = np.exp(-((u - 0.5) / 0.44) ** 2)
    rim_light = np.exp(-(fv / 0.16) ** 2) * np.exp(-((u - 0.5) / 0.52) ** 2)
    floor_base = np.stack([
        8.0 + 16.0 * center_refl * (1.0 - 0.55 * fv),
        14.0 + 48.0 * center_refl * (1.0 - 0.50 * fv),
        12.0 + 34.0 * center_refl * (1.0 - 0.50 * fv),
    ], axis=-1)
    # Soft glossy emerald rim highlight right at the horizon seam
    floor_base += np.array([28.0, 96.0, 68.0], dtype=np.float32)[None, None, :] * (rim_light[:, :, None] * (0.75 if is_top else 0.55))

    # Subtle glossy specular streaks on left and right floor edges (matching reference)
    spec_l = np.exp(-(((u - 0.06) / 0.05) ** 2)) * (0.5 + 0.5 * np.sin(fv * 16.0)) * (1.0 - fv * 0.4)
    spec_r = np.exp(-(((u - 0.94) / 0.05) ** 2)) * (0.5 + 0.5 * np.sin(fv * 14.0 + 1.0)) * (1.0 - fv * 0.4)
    floor_base += np.array([14.0, 42.0, 32.0], dtype=np.float32)[None, None, :] * ((spec_l + spec_r)[:, :, None] * 0.6)

    # Subtle micro-texture on polished studio floor
    rng = np.random.default_rng(2027 if is_top else 2028)
    floor_noise = rng.normal(0.0, 1.8, (H, W, 1)).astype(np.float32)
    floor_base = np.clip(floor_base + floor_noise, 0.0, 255.0)

    arr = np.where(in_floor[:, :, None], floor_base, arr)

    # Subtle etched geometric triangle watermark on the glossy top-screen floor (like FC emblem)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    if is_top:
        wm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dw = ImageDraw.Draw(wm)
        # Perspective-foreshortened sleek inverted triangle emblem on the floor
        tri_outer = [(W * 0.34, H * 0.81), (W * 0.66, H * 0.81), (W * 0.50, H * 0.955)]
        tri_inner = [(W * 0.41, H * 0.835), (W * 0.59, H * 0.835), (W * 0.50, H * 0.915)]
        dw.polygon(tri_outer, fill=(110, 175, 145, 26))
        dw.polygon(tri_inner, fill=(14, 34, 28, 30))
        wm = wm.filter(ImageFilter.GaussianBlur(radius=2.0))
        img = Image.alpha_composite(img, wm)

    # 6. Sleek glowing mint-emerald geometric neon struts on left & right dark studio side walls
    # (exact chevron/diagonal lines seen on both flanks of FIFA_27_Interface_BG.jpg!)
    core_col = (162, 252, 200) if is_top else (130, 232, 176)
    glow_col = (44, 196, 118)

    y_bot_wall = (0.715 if is_top else 0.845) * H
    y_top_wall = (0.125 if is_top else 0.055) * H
    x_l_edge = (0.083 if is_top else 0.063) * W
    x_r_edge = (0.917 if is_top else 0.937) * W

    # Left side wall neon struts (clean Y-junction matching reference, no overshoot)
    l_p0 = (x_l_edge, y_top_wall + 0.02 * H)
    l_p1 = (0.0, y_top_wall + 0.34 * H)
    # Point along l_p0 -> l_p1 at t = 0.62
    l_mid = (l_p0[0] + 0.62 * (l_p1[0] - l_p0[0]), l_p0[1] + 0.62 * (l_p1[1] - l_p0[1]))
    img = _draw_glow_line(img, l_p0, l_p1, core_col, glow_col, core_w=5, glow_w=14, blur_r=6.0)
    img = _draw_glow_line(img, (0.0, y_top_wall + 0.13 * H), l_mid, core_col, glow_col, core_w=4, glow_w=12, blur_r=5.0)
    img = _draw_glow_line(img, (0.0, y_bot_wall - 0.14 * H), (x_l_edge * 0.62, y_bot_wall), core_col, glow_col, core_w=5, glow_w=14, blur_r=6.0)

    # Right side wall neon struts (mirrored clean Y-junction)
    r_p0 = (x_r_edge, y_top_wall + 0.02 * H)
    r_p1 = (W, y_top_wall + 0.34 * H)
    r_mid = (r_p0[0] + 0.62 * (r_p1[0] - r_p0[0]), r_p0[1] + 0.62 * (r_p1[1] - r_p0[1]))
    img = _draw_glow_line(img, r_p0, r_p1, core_col, glow_col, core_w=5, glow_w=14, blur_r=6.0)
    img = _draw_glow_line(img, (W, y_top_wall + 0.13 * H), r_mid, core_col, glow_col, core_w=4, glow_w=12, blur_r=5.0)
    img = _draw_glow_line(img, (W, y_bot_wall - 0.14 * H), (W - (W - x_r_edge) * 0.62, y_bot_wall), core_col, glow_col, core_w=5, glow_w=14, blur_r=6.0)

    # Thin crisp dark architectural vertical seam separating side walls from curved LED screen
    d_seam = ImageDraw.Draw(img)
    d_seam.line([(x_l_edge, y_top_wall - 12), (x_l_edge, y_bot_wall + 8)], fill=(8, 12, 12, 220), width=4)
    d_seam.line([(x_r_edge, y_top_wall - 12), (x_r_edge, y_bot_wall + 8)], fill=(8, 12, 12, 220), width=4)

    # Downsample cleanly to native Nintendo DS 256x192
    return img.convert("RGB").resize((256, 192), Image.Resampling.LANCZOS)


def composite_paint_toolbar(new_bottom: Image.Image, orig_bottom_zl: Path, orig_paint_zl: Path) -> Image.Image:
    """
    Extract the exact paint-editor toolbar buttons (left column + bottom row) by
    diffing original bgpaint.bmp.zl against original fifa11bg_plain_bottom.bmp.zl,
    and composite them cleanly onto the new bottom menu background.
    """
    orig_bot = np.array(Image.open(io.BytesIO(zlib.decompress(orig_bottom_zl.read_bytes()))).convert("RGB"))
    orig_paint = np.array(Image.open(io.BytesIO(zlib.decompress(orig_paint_zl.read_bytes()))).convert("RGB"))
    new_bot = np.array(new_bottom.convert("RGB"))

    diff = np.abs(orig_paint.astype(np.int16) - orig_bot.astype(np.int16)).max(axis=2)
    H, W = diff.shape
    yy, xx = np.mgrid[0:H, 0:W]

    # Exclude any yellow-tinted OG background bleed-through between button gaps:
    # Left & bottom-left UI buttons are neutral grayscale (low saturation);
    # bottom-right (x >= 205, y >= 165) has the green checkmark and red X.
    r = orig_paint[..., 0].astype(np.int16)
    g = orig_paint[..., 1].astype(np.int16)
    b = orig_paint[..., 2].astype(np.int16)
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)

    in_left_col = (xx >= 2) & (xx <= 37) & (yy >= 3) & (yy <= 165) & (diff > 18) & (sat < 22)
    in_bot_buttons = (xx >= 7) & (xx <= 204) & (yy >= 170) & (yy <= 189) & (diff > 18) & (sat < 22)
    in_check_x = (xx >= 206) & (xx <= 254) & (yy >= 166) & (yy <= 190) & (diff > 22)
    toolbar_mask = in_left_col | in_bot_buttons | in_check_x

    out = np.where(toolbar_mask[:, :, None], orig_paint, new_bot)
    return Image.fromarray(out.astype(np.uint8), mode="RGB")


def encode_indexed_bmp_like_template(img: Image.Image, template_bmp: bytes) -> bytes:
    """
    Quantize an RGB PIL Image into an 8-bit indexed Windows BMP matching the exact
    header, dimensions, palette entry count, and byte length of template_bmp.
    """
    assert template_bmp[:2] == b"BM", "Template is not a valid BMP"
    bfOffBits = struct.unpack_from("<I", template_bmp, 10)[0]
    biW, biH, _biPlanes, biBpp = struct.unpack_from("<iiHH", template_bmp, 18)
    assert biBpp == 8, f"Expected 8bpp BMP template, got {biBpp}bpp"

    w, h = abs(biW), abs(biH)
    top_down = biH < 0
    n_pal = (bfOffBits - 54) // 4

    rgb = img.convert("RGB")
    if rgb.size != (w, h):
        rgb = rgb.resize((w, h), Image.Resampling.LANCZOS)

    # Preserve the trailing unused black slot on 65/66-color DS menu backgrounds
    # so pixel indices stay within [0 .. n_pal - 2] just like EA's originals.
    active_colors = n_pal if n_pal == 256 else (n_pal - 1)

    # Two-pass quantization so Pillow actually applies Floyd-Steinberg dithering
    # against the optimal median-cut palette (eliminates gradient banding at 64 colors).
    pal_ref = rgb.quantize(colors=active_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    quant = rgb.quantize(palette=pal_ref, dither=Image.Dither.FLOYDSTEINBERG)
    raw_pal = pal_ref.getpalette() or []

    pal_bytes = bytearray()
    for i in range(n_pal):
        if i < active_colors and (i * 3 + 2) < len(raw_pal):
            r, g, b = raw_pal[i * 3], raw_pal[i * 3 + 1], raw_pal[i * 3 + 2]
        else:
            r, g, b = 0, 0, 0
        pal_bytes.extend(struct.pack("<4B", b, g, r, 0))

    idx = np.array(quant, dtype=np.uint8)
    if not top_down:
        idx = np.flipud(idx)

    row_stride = (w + 3) & ~3
    if row_stride == w:
        pix_bytes = idx.tobytes()
    else:
        pad = np.zeros((h, row_stride - w), dtype=np.uint8)
        pix_bytes = np.hstack([idx, pad]).tobytes()

    trailing = template_bmp[bfOffBits + row_stride * h :]
    out = template_bmp[:54] + bytes(pal_bytes) + pix_bytes + trailing
    assert len(out) == len(template_bmp), f"BMP size mismatch: {len(out)} != {len(template_bmp)}"
    return out


def inject_interface_backgrounds(
    target_data_dir: Path,
    originals_dir: Path = DEFAULT_ORIGINALS_DIR,
    save_previews: bool = False,
) -> None:
    target_bg_dir = target_data_dir / "frontend" / "backgrounds"
    if not target_bg_dir.is_dir():
        raise FileNotFoundError(f"Missing target backgrounds directory: {target_bg_dir}")

    if save_previews:
        PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    top_img = render_fc27_studio_bg("top")
    bot_img = render_fc27_studio_bg("bottom")
    paint_img = composite_paint_toolbar(
        bot_img,
        originals_dir / "fifa11bg_plain_bottom.bmp.zl",
        originals_dir / "bgpaint.bmp.zl",
    )

    jobs = [
        ("fifa11bg_plain_top.bmp.zl", top_img),
        ("fifa11bg_plain_bottom.bmp.zl", bot_img),
        ("bgpaint.bmp.zl", paint_img),
    ]

    for filename, img in jobs:
        orig_path = originals_dir / filename
        dst_path = target_bg_dir / filename
        template_bmp = zlib.decompress(orig_path.read_bytes())
        new_bmp = encode_indexed_bmp_like_template(img, template_bmp)
        dst_path.write_bytes(zlib.compress(new_bmp, level=9))

        if save_previews:
            # Save the exact quantized DS result so previews match in-game rendering 1:1
            dec_preview = Image.open(io.BytesIO(new_bmp)).convert("RGB")
            dec_preview.save(PREVIEW_DIR / filename.replace(".bmp.zl", ".png"))

    print(f"[inject_interface_bg] Replaced {len(jobs)} interface menu backgrounds -> {target_bg_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recreate and inject FIFA 27 studio interface menu backgrounds into FIFA 26 NDS."
    )
    parser.add_argument("--originals-dir", type=Path, default=DEFAULT_ORIGINALS_DIR)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    parser.add_argument(
        "--save-previews",
        action="store_true",
        help="Also save quantized 256x192 PNG previews to data_26_27/gfx_custom/backgrounds/",
    )
    args = parser.parse_args()
    inject_interface_backgrounds(
        target_data_dir=args.target.resolve(),
        originals_dir=args.originals_dir.resolve(),
        save_previews=args.save_previews,
    )


if __name__ == "__main__":
    main()
