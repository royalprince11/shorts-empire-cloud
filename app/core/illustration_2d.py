"""
Zero-Latency Local 2D Editorial Vector Illustration Engine (9:16 — 1080x1920).
Generates crisp Kurzgesagt / Vox-style minimalist dark-mode 2D geometric artwork
with strictly ZERO text, ZERO letters, and ZERO watermarks whenever real-time
photos are unavailable or external AI image APIs time out.
"""
from __future__ import annotations

import hashlib
import io
import math
import re
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920


def _classify_domain(text: str) -> str:
    t = (text or "").lower()
    if re.search(r"\b(?:stock|market|trader|trading|nifty|sensex|kwala|fintech|bank|gdp|tax|economy|rupee|dollar|billion|crore|profit|margin|invest|ipo|startup|revenue|inflation|rbi|demat)\b", t):
        return "finance_market"
    if re.search(r"\b(?:ai|gpu|chip|nvidia|amd|semiconductor|software|app|code|robot|cyber|cloud|data|server|algorithm|tech|digital|internet|silicon|model)\b", t):
        return "tech_ai"
    if re.search(r"\b(?:court|supreme|high\s+court|legal|notice|contract|clause|law|bill|parliament|constitution|policy|justice|ban|judge|verdict|rule|police|scam|fraud)\b", t):
        return "legal_policy"
    if re.search(r"\b(?:cricket|ipl|bcci|pandya|kohli|rohit|dhoni|stadium|match|trophy|world\s+cup|sport|olympic|football|athlete|player|franchise|captain)\b", t):
        return "sports_arena"
    if re.search(r"\b(?:psycholog|mind|brain|emotion|habit|focus|stress|dark\s+triad|gaslight|social|human|behavior|behaviour|women|workforce|family|society|care)\b", t):
        return "psychology_mind"
    if re.search(r"\b(?:border|geopolit|missile|defence|defense|military|war|china|pakistan|usa|russia|global|world|ocean|maritime|corridor|space|isro|nasa|satellite)\b", t):
        return "geopolitics_global"
    return "economy_city"


def _make_bg_gradient(top_rgb: Tuple[int, int, int], bot_rgb: Tuple[int, int, int], glow_rgb: Tuple[int, int, int], seed: int) -> Image.Image:
    y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    arr = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = top_rgb[c] * (1.0 - y) + bot_rgb[c] * y

    # Radial editorial spotlight glow
    gx = 0.35 + (seed % 31) / 100.0
    gy = 0.34 + ((seed >> 4) % 16) / 100.0
    dist2 = ((x - gx) * 1.1) ** 2 + ((y - gy) * 1.55) ** 2
    glow = np.exp(-dist2 * 5.2) * 0.42
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + glow * glow_rgb[c], 0, 255)

    # Subtle editorial film grain so gradients never band & sharpness stays crisp
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 3.2, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _draw_subtle_grid(draw: ImageDraw.ImageDraw, color: Tuple[int, int, int, int], step: int = 72):
    for gx in range(0, W, step):
        draw.line([(gx, 0), (gx, H)], fill=color, width=1)
    for gy in range(0, H, step):
        draw.line([(0, gy), (W, gy)], fill=color, width=1)


def _draw_finance_market(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Clean 2D editorial rising area wave + minimalist candlesticks + glowing coin discs
    base_y = 1220
    pts = []
    n_pts = 9
    for i in range(n_pts):
        px = 90 + i * 112
        lift = int((i / (n_pts - 1)) * 420)
        wave = int(math.sin(i * 1.15 + (seed % 7)) * 58)
        pts.append((px, base_y - lift - wave))

    poly = [(pts[0][0], 1320)] + pts + [(pts[-1][0], 1320)]
    draw.polygon(poly, fill=(accent[0], accent[1], accent[2], 42))
    draw.line(pts, fill=(accent[0], accent[1], accent[2], 235), width=9, joint="curve")

    # Candlesticks & glowing data nodes
    for i, (px, py) in enumerate(pts):
        bar_h = 85 + ((seed + i * 37) % 110)
        is_up = (i % 3 != 1)
        col = (accent[0], accent[1], accent[2], 210) if is_up else (gold[0], gold[1], gold[2], 210)
        draw.line([(px, py - 44), (px, py + bar_h + 32)], fill=(col[0], col[1], col[2], 140), width=4)
        draw.rounded_rectangle([px - 20, py, px + 20, py + bar_h], radius=10, fill=col)
        draw.ellipse([px - 14, py - 14, px + 14, py + 14], fill=(248, 250, 252, 255), outline=accent + (255,), width=4)

    # Floating minimalist geometric coin rings in upper stage
    cx, cy = 790, 560
    for r, alpha in ((145, 36), (110, 85), (78, 210)):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(gold[0], gold[1], gold[2], alpha), width=6)
    draw.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], fill=(gold[0], gold[1], gold[2], 190))


def _draw_tech_ai(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Minimalist 2D processor core + radial PCB circuit traces + orbital rings
    cx, cy = 540, 820
    for r, a in ((410, 38), (320, 62), (235, 110)):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(accent[0], accent[1], accent[2], a), width=4)

    # Circuit traces radiating from center chip
    for angle_deg in range(0, 360, 30):
        rad = math.radians(angle_deg + (seed % 15))
        x1 = cx + int(math.cos(rad) * 165)
        y1 = cy + int(math.sin(rad) * 165)
        x2 = cx + int(math.cos(rad) * 365)
        y2 = cy + int(math.sin(rad) * 365)
        col = gold if angle_deg % 90 == 0 else accent
        draw.line([(x1, y1), (x2, y2)], fill=col + (165,), width=5)
        draw.ellipse([x2 - 12, y2 - 12, x2 + 12, y2 + 12], fill=col + (240,))

    # Central frosted silicon die
    draw.rounded_rectangle([cx - 150, cy - 150, cx + 150, cy + 150], radius=34, fill=(15, 23, 42, 240), outline=accent + (255,), width=7)
    draw.rounded_rectangle([cx - 95, cy - 95, cx + 95, cy + 95], radius=22, fill=(accent[0], accent[1], accent[2], 55), outline=gold + (230,), width=4)
    # Inner geometric core diamond
    draw.polygon([(cx, cy - 48), (cx + 48, cy), (cx, cy + 48), (cx - 48, cy)], fill=gold + (235,))


def _draw_legal_policy(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Minimalist 2D Scales of Justice + architectural pillars
    cx, cy = 540, 820
    # Background classical dome arc & pillars
    draw.pieslice([190, 420, 890, 960], 180, 360, fill=(30, 41, 59, 120), outline=(gold[0], gold[1], gold[2], 120), width=4)
    for px in (250, 390, 690, 830):
        draw.rounded_rectangle([px - 24, 690, px + 24, 1240], radius=8, fill=(30, 41, 59, 175), outline=(148, 163, 184, 75), width=2)
    draw.rounded_rectangle([180, 1230, 900, 1275], radius=12, fill=(gold[0], gold[1], gold[2], 180))

    # Central Balance Scale
    draw.line([(cx, 540), (cx, 1210)], fill=gold + (245,), width=12)
    draw.rounded_rectangle([cx - 110, 1180, cx + 110, 1225], radius=14, fill=gold + (235,))
    tilt = 22 if (seed % 2 == 0) else -22
    lx, ly = cx - 235, 650 + tilt
    rx, ry = cx + 235, 650 - tilt
    draw.line([(lx, ly), (rx, ry)], fill=gold + (255,), width=11)
    draw.ellipse([cx - 24, 626, cx + 24, 674], fill=accent + (255,), outline=(255, 255, 255, 255), width=4)
    for sx, sy, col in ((lx, ly, accent), (rx, ry, gold)):
        draw.line([(sx, sy), (sx - 85, sy + 210)], fill=(226, 232, 240, 180), width=4)
        draw.line([(sx, sy), (sx + 85, sy + 210)], fill=(226, 232, 240, 180), width=4)
        draw.chord([sx - 105, sy + 160, sx + 105, sy + 260], 0, 180, fill=col + (225,), outline=(255, 255, 255, 190), width=4)


def _draw_sports_arena(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Dramatic 2D stadium floodlight beams + pitch oval + geometric trophy emblem
    # Floodlight cones
    draw.polygon([(120, 260), (490, 1250), (690, 1250)], fill=(accent[0], accent[1], accent[2], 34))
    draw.polygon([(960, 260), (390, 1250), (590, 1250)], fill=(gold[0], gold[1], gold[2], 28))
    for fx in (120, 960):
        draw.ellipse([fx - 34, 226, fx + 34, 294], fill=(248, 250, 252, 240), outline=accent + (255,), width=6)

    # Pitch arcs
    draw.ellipse([90, 960, 990, 1420], fill=(16, 185, 129, 44), outline=(52, 211, 153, 180), width=5)
    draw.ellipse([260, 1040, 820, 1340], outline=(248, 250, 252, 95), width=3)

    # Central minimalist 2D Trophy Silhouette
    cx, cy = 540, 770
    draw.chord([cx - 150, cy - 170, cx + 150, cy + 120], 0, 180, fill=gold + (235,), outline=(255, 255, 255, 210), width=5)
    draw.rectangle([cx - 150, cy - 125, cx + 150, cy - 25], fill=gold + (235,))
    draw.arc([cx - 220, cy - 110, cx - 105, cy + 35], 90, 270, fill=gold + (220,), width=14)
    draw.arc([cx + 105, cy - 110, cx + 220, cy + 35], 270, 90, fill=gold + (220,), width=14)
    draw.rectangle([cx - 26, cy + 115, cx + 26, cy + 235], fill=gold + (230,))
    draw.rounded_rectangle([cx - 115, cy + 225, cx + 115, cy + 280], radius=14, fill=(15, 23, 42, 245), outline=gold + (255,), width=5)


def _draw_psychology_mind(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Minimalist concentric mind waves + geometric prism refraction
    cx, cy = 540, 820
    for r in range(110, 480, 68):
        alpha = max(35, 180 - r // 3)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=accent + (alpha,), width=4)

    # Light beam entering & refracting through prism
    draw.line([(80, 900), (410, 820)], fill=(248, 250, 252, 220), width=12)
    for idx, col in enumerate(((56, 189, 248), (168, 85, 247), (250, 204, 21), (244, 63, 94))):
        y_end = 670 + idx * 95
        draw.line([(650, 820), (1000, y_end)], fill=col + (210,), width=10)

    # Glass Prism Triangle
    tri = [(cx, 560), (cx + 220, 980), (cx - 220, 980)]
    draw.polygon(tri, fill=(15, 23, 42, 215), outline=gold + (245,), width=7)
    inner_tri = [(cx, 650), (cx + 125, 920), (cx - 125, 920)]
    draw.polygon(inner_tri, fill=(accent[0], accent[1], accent[2], 70), outline=(255, 255, 255, 180), width=3)


def _draw_geopolitics_global(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Stylized 2D meridian globe + orbital radar arcs + beacon nodes
    cx, cy, R = 540, 830, 320
    draw.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(15, 23, 42, 220), outline=accent + (240,), width=6)
    for rx in (110, 220):
        draw.ellipse([cx - rx, cy - R, cx + rx, cy + R], outline=accent + (100,), width=3)
    for dy in (-180, -90, 0, 90, 180):
        w_lat = int(math.sqrt(max(1, R * R - dy * dy)))
        draw.line([(cx - w_lat, cy + dy), (cx + w_lat, cy + dy)], fill=accent + (95,), width=3)

    # Orbital flight arc + glowing beacon pins
    draw.arc([cx - 430, cy - 220, cx + 430, cy + 220], 195, 345, fill=gold + (235,), width=7)
    for bx, by, col in ((cx - 140, cy - 75, gold), (cx + 165, cy - 110, accent), (cx + 45, cy + 120, gold)):
        draw.ellipse([bx - 30, by - 30, bx + 30, by + 30], fill=col + (55,), outline=col + (220,), width=3)
        draw.ellipse([bx - 12, by - 12, bx + 12, by + 12], fill=(255, 255, 255, 255))


def _draw_economy_city(draw: ImageDraw.ImageDraw, accent, gold, seed: int):
    # Layered minimalist 2D geometric skyline + rising sun/moon halo
    cx, cy = 540, 690
    for r, a in ((280, 45), (210, 90), (150, 180)):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=gold + (a,))

    # Layered skyscrapers
    buildings = [
        (80, 860, 220, 1340), (235, 720, 385, 1340), (405, 590, 565, 1340),
        (585, 670, 745, 1340), (765, 790, 910, 1340), (925, 920, 1020, 1340),
    ]
    for idx, (x0, y0, x1, y1) in enumerate(buildings):
        shade = 18 + (idx % 3) * 10
        draw.rounded_rectangle([x0, y0, x1, y1], radius=12, fill=(shade, shade + 12, shade + 30, 240), outline=accent + (155,), width=3)
        # Glowing lit window grid
        for wy in range(y0 + 36, y1 - 45, 44):
            for wx in range(x0 + 24, x1 - 24, 34):
                if (wx + wy + seed) % 3 != 0:
                    wcol = gold if (wx + wy) % 5 == 0 else accent
                    draw.rectangle([wx, wy, wx + 16, wy + 22], fill=wcol + (185,))
    draw.line([(40, 1340), (1040, 1340)], fill=accent + (235,), width=6)


def render_2d_editorial_illustration(prompt: str, topic: str = "") -> bytes:
    """Renders a crisp 9:16 (1080x1920) 2D flat editorial illustration as JPEG bytes (<0.25s, zero text)."""
    blob = f"{topic} {prompt}".strip()
    domain = _classify_domain(blob)
    seed = int(hashlib.sha256(blob.encode("utf-8", errors="ignore")).hexdigest()[:8], 16)

    palettes = {
        "finance_market": ((6, 15, 28), (10, 28, 46), (16, 185, 129), (250, 204, 21)),
        "tech_ai": ((5, 10, 26), (14, 22, 54), (56, 189, 248), (168, 85, 247)),
        "legal_policy": ((14, 11, 24), (28, 18, 36), (244, 63, 94), (251, 191, 36)),
        "sports_arena": ((4, 14, 32), (10, 30, 62), (56, 189, 248), (250, 204, 21)),
        "psychology_mind": ((10, 8, 26), (22, 16, 48), (168, 85, 247), (56, 189, 248)),
        "geopolitics_global": ((5, 12, 26), (12, 26, 48), (56, 189, 248), (245, 158, 11)),
        "economy_city": ((6, 12, 24), (16, 26, 44), (56, 189, 248), (251, 191, 36)),
    }
    top_rgb, bot_rgb, accent, gold = palettes.get(domain, palettes["economy_city"])

    base = _make_bg_gradient(top_rgb, bot_rgb, accent, seed).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    _draw_subtle_grid(draw, (148, 163, 184, 22), step=72)

    drawers = {
        "finance_market": _draw_finance_market,
        "tech_ai": _draw_tech_ai,
        "legal_policy": _draw_legal_policy,
        "sports_arena": _draw_sports_arena,
        "psychology_mind": _draw_psychology_mind,
        "geopolitics_global": _draw_geopolitics_global,
        "economy_city": _draw_economy_city,
    }
    drawers[domain](draw, accent, gold, seed)

    # Soft bloom pass + crisp foreground composite
    bloom = layer.filter(ImageFilter.GaussianBlur(radius=14))
    out = Image.alpha_composite(base, bloom)
    out = Image.alpha_composite(out, layer).convert("RGB")

    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=92, optimize=True)
    return buf.getvalue()
