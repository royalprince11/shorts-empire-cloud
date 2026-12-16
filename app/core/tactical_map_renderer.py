"""
Dynamic Worldwide 2.5D Tactical Map Clip Generator (`TacticalMapRenderer`).
Zero hardcoded single-country/single-city polygons or default fallback routes:
  - Powered by offline Natural Earth 110m World Countries GeoJSON (`app/assets/geo/world_countries.geojson`)
  - Resolves countries & global cities strictly from the current beat's text
  - Strict Abort Rule: returns `None` when the current beat contains no resolvable geographic entities
  - Fast OpenCV + NumPy 1080x1920 @ 30fps MP4 with smooth logarithmic camera fly-to & 2.5D perspective tilt
"""
from __future__ import annotations

import json
import logging
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from app.config import BASE_DIR

log = logging.getLogger(__name__)

W = 1080
H = 1920
FPS = 30
WORLD_GEOJSON_PATH = BASE_DIR / "app" / "assets" / "geo" / "world_countries.geojson"

# BGR palette (deep ocean slate, illuminated country fill, crimson target bars, bright gold accents)
C_SEA_TOP = (28, 13, 6)         # #060d1c
C_SEA_BOT = (44, 22, 10)        # #0a162c
C_GRID = (68, 38, 18)           # #122644
C_LAND_FILL = (56, 31, 16)      # #101f38
C_LAND_LINE = (118, 82, 46)     # #2e5276
C_HI_FILL = (92, 52, 24)        # #18345c highlighted country
C_HI_GLOW = (220, 145, 50)      # #3291dc cyan glow
C_HI_LINE = (248, 189, 56)      # #38bdf8 bright cyan border
C_ROUTE_CRIMSON = (42, 74, 255) # #ff4a2a
C_ROUTE_GOLD = (0, 230, 255)    # #ffe600 bright gold
C_TAG_BG = (22, 12, 7)
C_TAG_TEXT = (255, 255, 255)
C_WHITE = (255, 255, 255)

# Aliases mapping common textual variants -> GeoJSON properties.name
COUNTRY_ALIASES: Dict[str, str] = {
    "usa": "United States of America",
    "u.s.": "United States of America",
    "u.s.a.": "United States of America",
    "united states": "United States of America",
    "america": "United States of America",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "britain": "United Kingdom",
    "great britain": "United Kingdom",
    "england": "United Kingdom",
    "uae": "United Arab Emirates",
    "u.a.e.": "United Arab Emirates",
    "south korea": "South Korea",
    "north korea": "North Korea",
    "russia": "Russia",
    "russian federation": "Russia",
    "iran": "Iran",
    "vietnam": "Vietnam",
    "syria": "Syria",
    "venezuela": "Venezuela",
    "tanzania": "Tanzania",
    "congo": "Dem. Rep. Congo",
    "czech republic": "Czechia",
    "czechia": "Czechia",
    "ivory coast": "Côte d'Ivoire",
    "holland": "Netherlands",
    "burma": "Myanmar",
}

# Comprehensive neutral global city coordinate registry: city -> (lon, lat, host_country_name)
WORLD_CITIES: Dict[str, Tuple[float, float, str]] = {
    # East Asia
    "tokyo": (139.6503, 35.6762, "Japan"),
    "osaka": (135.5023, 34.6937, "Japan"),
    "kyoto": (135.7681, 35.0116, "Japan"),
    "yokohama": (139.6380, 35.4437, "Japan"),
    "seoul": (126.9780, 37.5665, "South Korea"),
    "busan": (129.0756, 35.1796, "South Korea"),
    "incheon": (126.7052, 37.4563, "South Korea"),
    "pyongyang": (125.7625, 39.0392, "North Korea"),
    "taipei": (121.5654, 25.0330, "Taiwan"),
    "kaohsiung": (120.3014, 22.6273, "Taiwan"),
    "hsinchu": (120.9675, 24.8138, "Taiwan"),
    "beijing": (116.4074, 39.9042, "China"),
    "shanghai": (121.4737, 31.2304, "China"),
    "shenzhen": (114.0579, 22.5431, "China"),
    "guangzhou": (113.2644, 23.1291, "China"),
    "hong kong": (114.1694, 22.3193, "China"),
    "wuhan": (114.3055, 30.5928, "China"),
    "chengdu": (104.0665, 30.5728, "China"),
    "chongqing": (106.5516, 29.5630, "China"),
    # South & Southeast Asia
    "singapore": (103.8198, 1.3521, "Singapore"),
    "bangkok": (100.5018, 13.7563, "Thailand"),
    "jakarta": (106.8456, -6.2088, "Indonesia"),
    "hanoi": (105.8342, 21.0278, "Vietnam"),
    "ho chi minh": (106.6297, 10.8231, "Vietnam"),
    "manila": (120.9842, 14.5995, "Philippines"),
    "kuala lumpur": (101.6869, 3.1390, "Malaysia"),
    "new delhi": (77.2090, 28.6139, "India"),
    "delhi": (77.2090, 28.6139, "India"),
    "mumbai": (72.8777, 19.0760, "India"),
    "bengaluru": (77.5946, 12.9716, "India"),
    "bangalore": (77.5946, 12.9716, "India"),
    "chennai": (80.2707, 13.0827, "India"),
    "kolkata": (88.3639, 22.5726, "India"),
    "hyderabad": (78.4867, 17.3850, "India"),
    "ahmedabad": (72.5714, 23.0225, "India"),
    "pune": (73.8567, 18.5204, "India"),
    "srinagar": (74.7973, 34.0837, "India"),
    "islamabad": (73.0479, 33.6844, "Pakistan"),
    "karachi": (67.0011, 24.8607, "Pakistan"),
    "lahore": (74.3587, 31.5204, "Pakistan"),
    "dhaka": (90.4125, 23.8103, "Bangladesh"),
    "kathmandu": (85.3240, 27.7172, "Nepal"),
    "colombo": (79.8612, 6.9271, "Sri Lanka"),
    "thimphu": (89.6393, 27.4728, "Bhutan"),
    "kabul": (69.2075, 34.5553, "Afghanistan"),
    # Middle East
    "dubai": (55.2708, 25.2048, "United Arab Emirates"),
    "abu dhabi": (54.3773, 24.4539, "United Arab Emirates"),
    "riyadh": (46.6753, 24.7136, "Saudi Arabia"),
    "jeddah": (39.1925, 21.4858, "Saudi Arabia"),
    "doha": (51.5310, 25.2854, "Qatar"),
    "tehran": (51.3890, 35.6892, "Iran"),
    "baghdad": (44.3661, 33.3152, "Iraq"),
    "tel aviv": (34.7818, 32.0853, "Israel"),
    "jerusalem": (35.2137, 31.7683, "Israel"),
    "istanbul": (28.9784, 41.0082, "Turkey"),
    "ankara": (32.8597, 39.9334, "Turkey"),
    # Europe
    "london": (-0.1276, 51.5072, "United Kingdom"),
    "manchester": (-2.2426, 53.4808, "United Kingdom"),
    "paris": (2.3522, 48.8566, "France"),
    "lyon": (4.8357, 45.7640, "France"),
    "berlin": (13.4050, 52.5200, "Germany"),
    "munich": (11.5820, 48.1351, "Germany"),
    "frankfurt": (8.6821, 50.1109, "Germany"),
    "rome": (12.4964, 41.9028, "Italy"),
    "milan": (9.1900, 45.4642, "Italy"),
    "madrid": (-3.7038, 40.4168, "Spain"),
    "barcelona": (2.1734, 41.3851, "Spain"),
    "amsterdam": (4.9041, 52.3676, "Netherlands"),
    "brussels": (4.3517, 50.8503, "Belgium"),
    "zurich": (8.5417, 47.3769, "Switzerland"),
    "geneva": (6.1432, 46.2044, "Switzerland"),
    "vienna": (16.3738, 48.2082, "Austria"),
    "stockholm": (18.0686, 59.3293, "Sweden"),
    "oslo": (10.7522, 59.9139, "Norway"),
    "warsaw": (21.0122, 52.2297, "Poland"),
    "kyiv": (30.5234, 50.4501, "Ukraine"),
    "moscow": (37.6173, 55.7558, "Russia"),
    "st petersburg": (30.3351, 59.9311, "Russia"),
    "athens": (23.7275, 37.9838, "Greece"),
    # Americas
    "new york": (-74.0060, 40.7128, "United States of America"),
    "washington": (-77.0369, 38.9072, "United States of America"),
    "san francisco": (-122.4194, 37.7749, "United States of America"),
    "los angeles": (-118.2437, 34.0522, "United States of America"),
    "chicago": (-87.6298, 41.8781, "United States of America"),
    "boston": (-71.0589, 42.3601, "United States of America"),
    "seattle": (-122.3321, 47.6062, "United States of America"),
    "austin": (-97.7431, 30.2672, "United States of America"),
    "miami": (-80.1918, 25.7617, "United States of America"),
    "houston": (-95.3698, 29.7604, "United States of America"),
    "toronto": (-79.3832, 43.6532, "Canada"),
    "vancouver": (-123.1207, 49.2827, "Canada"),
    "ottawa": (-75.6972, 45.4215, "Canada"),
    "mexico city": (-99.1332, 19.4326, "Mexico"),
    "sao paulo": (-46.6333, -23.5505, "Brazil"),
    "rio de janeiro": (-43.1729, -22.9068, "Brazil"),
    "buenos aires": (-58.3816, -34.6037, "Argentina"),
    "bogota": (-74.0721, 4.7110, "Colombia"),
    # Africa & Oceania
    "cairo": (31.2357, 30.0444, "Egypt"),
    "johannesburg": (28.0473, -26.2041, "South Africa"),
    "cape town": (18.4241, -33.9249, "South Africa"),
    "nairobi": (36.8219, -1.2921, "Kenya"),
    "lagos": (3.3792, 6.5244, "Nigeria"),
    "addis ababa": (38.7578, 8.9806, "Ethiopia"),
    "casablanca": (-7.5898, 33.5731, "Morocco"),
    "sydney": (151.2093, -33.8688, "Australia"),
    "melbourne": (144.9631, -37.8136, "Australia"),
    "perth": (115.8605, -31.9505, "Australia"),
    "auckland": (174.7633, -36.8485, "New Zealand"),
}

_SMALL_GENERIC_WORDS = frozenset({
    "oman",  # skip false triggers unless standalone title-case or longer query handles carefully
})


def _ring_bbox(ring: List[Tuple[float, float]]) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


@lru_cache(maxsize=1)
def load_world_geojson() -> Dict[str, Any]:
    """
    Loads `app/assets/geo/world_countries.geojson` once into memory, precomputing each
    country's polygon rings, bounding box, and main-landmass centroid for global resolution.
    """
    if not WORLD_GEOJSON_PATH.is_file():
        log.warning("[TacticalMap] Offline GeoJSON missing at %s", WORLD_GEOJSON_PATH)
        return {"features": [], "by_name": {}}

    raw = json.loads(WORLD_GEOJSON_PATH.read_text(encoding="utf-8"))
    features: List[Dict[str, Any]] = []
    by_name: Dict[str, Dict[str, Any]] = {}

    for feat in raw.get("features") or []:
        props = feat.get("properties") or {}
        name = str(props.get("name") or "").strip()
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        rings: List[List[Tuple[float, float]]] = []
        if gtype == "Polygon" and coords:
            if len(coords[0]) >= 3:
                rings.append([(float(x), float(y)) for x, y in coords[0]])
        elif gtype == "MultiPolygon":
            for p in coords:
                if p and len(p[0]) >= 3:
                    rings.append([(float(x), float(y)) for x, y in p[0]])
        if not name or not rings:
            continue

        # Pick largest contiguous ring by bbox area to represent mainland centroid (avoids island skew)
        main_ring = max(
            rings,
            key=lambda r: max(0.01, (_ring_bbox(r)[2] - _ring_bbox(r)[0]) * (_ring_bbox(r)[3] - _ring_bbox(r)[1])),
        )
        bx0, by0, bx1, by1 = _ring_bbox(main_ring)
        cx = sum(p[0] for p in main_ring) / len(main_ring)
        cy = sum(p[1] for p in main_ring) / len(main_ring)
        entry = {
            "id": str(feat.get("id") or ""),
            "name": name,
            "rings": rings,
            "centroid": (round(cx, 4), round(cy, 4)),
            "bbox": (bx0, by0, bx1, by1),
            "span": max(bx1 - bx0, by1 - by0),
        }
        features.append(entry)
        by_name[name.casefold()] = entry

    return {"features": features, "by_name": by_name}


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def _ease_out_expo(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 if t >= 0.999 else 1.0 - (2.0 ** (-10.0 * t))


def _project_os(
    lon: float,
    lat: float,
    center_lon: float,
    center_lat: float,
    px_per_deg_lat: float,
    pad_x: int,
    pad_y: int,
) -> Tuple[float, float]:
    """Longitude-wrapped Equirectangular projection with oversample offset (avoids antimeridian wrap artifacts)."""
    dlon = ((lon - center_lon + 180.0) % 360.0) - 180.0
    lon_scale = max(0.28, math.cos(math.radians(center_lat)))
    x = (W * 0.5) + dlon * px_per_deg_lat * lon_scale + pad_x
    y = (H * 0.5) - (lat - center_lat) * px_per_deg_lat + pad_y
    return x, y


def _oversampled_perspective(tilt_strength: float) -> Tuple[np.ndarray, int, int, int, int]:
    pad_x, pad_y = 260, 160
    cw, ch = W + 2 * pad_x, H + 2 * pad_y
    k = max(0.0, min(0.18, float(tilt_strength)))
    src = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    dst = np.float32([
        [pad_x - W * 0.04 + cw * k, pad_y * 0.4],
        [cw - pad_x + W * 0.04 - cw * k, pad_y * 0.4],
        [cw - pad_x + W * 0.16, H + pad_y],
        [pad_x - W * 0.16, H + pad_y],
    ])
    return cv2.getPerspectiveTransform(src, dst), pad_x, pad_y, cw, ch


def _warp_point(H_mat: np.ndarray, x: float, y: float) -> Tuple[int, int]:
    vec = np.array([x, y, 1.0], dtype=np.float64)
    out = H_mat @ vec
    if abs(out[2]) < 1e-6:
        return int(round(x)), int(round(y))
    return int(round(out[0] / out[2])), int(round(out[1] / out[2]))


def _draw_dashed_route(
    canvas: np.ndarray,
    pts: List[Tuple[int, int]],
    color: Tuple[int, int, int],
    progress: float,
    dashed: bool = True,
    thickness: int = 5,
):
    if len(pts) < 2 or progress <= 0.01:
        return
    dense: List[Tuple[float, float]] = []
    for a, b in zip(pts, pts[1:]):
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        steps = max(2, min(140, int(dist / 8.0)))
        for s in range(steps):
            u = s / steps
            dense.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
    dense.append(tuple(map(float, pts[-1])))

    max_idx = max(1, min(len(dense) - 1, int((len(dense) - 1) * progress)))
    vis = dense[: max_idx + 1]
    if len(vis) < 2:
        return
    arr_vis = np.array(vis, dtype=np.int32).reshape((-1, 1, 2))
    glow_col = tuple(min(255, int(c * 0.55 + 20)) for c in color)
    cv2.polylines(canvas, [arr_vis], False, glow_col, thickness + 7, cv2.LINE_AA)

    if dashed:
        dash_on, dash_off = 18.0, 12.0
        period = dash_on + dash_off
        acc = 0.0
        for p0, p1 in zip(vis, vis[1:]):
            seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            if (acc % period) < dash_on:
                cv2.line(
                    canvas,
                    (int(round(p0[0])), int(round(p0[1]))),
                    (int(round(p1[0])), int(round(p1[1]))),
                    color,
                    thickness,
                    cv2.LINE_AA,
                )
            acc += seg_len
    else:
        cv2.polylines(canvas, [arr_vis], False, color, thickness, cv2.LINE_AA)

    if len(vis) >= 3:
        tip = vis[-1]
        prev = vis[max(0, len(vis) - 4)]
        ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
        head_len = 22.0
        for sign in (1.0, -1.0):
            ax = tip[0] - head_len * math.cos(ang + sign * 0.52)
            ay = tip[1] - head_len * math.sin(ang + sign * 0.52)
            cv2.line(canvas, (int(round(tip[0])), int(round(tip[1]))), (int(round(ax)), int(round(ay))), C_WHITE, thickness + 1, cv2.LINE_AA)


def _draw_tactical_icon(canvas: np.ndarray, cx: int, cy: int, icon: str, accent: Tuple[int, int, int]):
    ic = (icon or "pin").strip().lower()
    cv2.circle(canvas, (cx, cy), 22, (14, 9, 6), -1, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 22, accent, 2, cv2.LINE_AA)
    if ic == "building":
        cv2.rectangle(canvas, (cx - 10, cy - 10), (cx + 10, cy + 10), C_WHITE, 2, cv2.LINE_AA)
        cv2.line(canvas, (cx - 4, cy + 10), (cx - 4, cy + 2), accent, 2, cv2.LINE_AA)
        cv2.line(canvas, (cx + 4, cy + 10), (cx + 4, cy + 2), accent, 2, cv2.LINE_AA)
    elif ic == "ship":
        hull = np.array([[cx - 13, cy + 2], [cx + 13, cy + 2], [cx + 8, cy + 10], [cx - 8, cy + 10]], dtype=np.int32)
        cv2.fillPoly(canvas, [hull], C_WHITE, cv2.LINE_AA)
        cv2.rectangle(canvas, (cx - 5, cy - 6), (cx + 5, cy + 2), accent, 2, cv2.LINE_AA)
    else:
        cv2.circle(canvas, (cx, cy - 3), 7, accent, 2, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy - 3), 3, C_WHITE, -1, cv2.LINE_AA)
        tri = np.array([[cx - 5, cy + 2], [cx + 5, cy + 2], [cx, cy + 11]], dtype=np.int32)
        cv2.fillPoly(canvas, [tri], accent, cv2.LINE_AA)


def _draw_red_bar_tag(canvas: np.ndarray, x: int, y: int, label: str, accent: Tuple[int, int, int] = C_ROUTE_CRIMSON):
    txt = (label or "").strip().upper()[:24]
    if not txt:
        return
    font = cv2.FONT_HERSHEY_DUPLEX
    scale = 0.72
    thick = 2
    (tw, th), _ = cv2.getTextSize(txt, font, scale, thick)
    bw, bh = tw + 26, th + 18
    bx = max(24, min(W - bw - 24, x - bw // 2))
    by = max(220, min(H - 460, y - bh - 34))
    cv2.rectangle(canvas, (bx + 4, by + 5), (bx + bw + 4, by + bh + 5), (4, 4, 8), -1)
    cv2.rectangle(canvas, (bx, by), (bx + bw, by + bh), C_TAG_BG, -1)
    cv2.rectangle(canvas, (bx, by), (bx + 6, by + bh), accent, -1)
    cv2.rectangle(canvas, (bx, by), (bx + bw, by + bh), (95, 102, 125), 1)
    cv2.putText(canvas, txt, (bx + 15, by + bh - 10), font, scale, C_TAG_TEXT, thick, cv2.LINE_AA)



# INDIA_GLOBAL_PRECISION_CITIES_V2
WORLD_CITIES.update({
    # Major Indian Cities, States, Expressways & Defence/Space Hubs (lon, lat, Country)
    "amritsar": (74.8723, 31.6340, "India"),
    "jamnagar": (70.0577, 22.4707, "India"),
    "gujarat": (71.1924, 22.2587, "India"),
    "punjab": (75.3412, 31.1471, "India"),
    "rajasthan": (74.2179, 27.0238, "India"),
    "ladakh": (77.5771, 34.1526, "India"),
    "leh": (77.5771, 34.1526, "India"),
    "srinagar": (74.7973, 34.0837, "India"),
    "jammu": (74.8570, 32.7266, "India"),
    "kashmir": (74.7973, 34.0837, "India"),
    "kargil": (76.1349, 34.5539, "India"),
    "siachen": (77.1095, 35.4212, "India"),
    "galwan": (78.2000, 34.7500, "India"),
    "chandipur": (87.0149, 21.4414, "India"),
    "odisha": (85.0985, 20.9517, "India"),
    "sriharikota": (80.2304, 13.7199, "India"),
    "dholera": (72.1929, 22.2484, "India"),
    "ahmedabad": (72.5714, 23.0225, "India"),
    "surat": (72.8311, 21.1702, "India"),
    "vadodara": (73.1812, 22.3072, "India"),
    "rajkot": (70.8022, 22.3039, "India"),
    "mumbai": (72.8777, 19.0760, "India"),
    "pune": (73.8567, 18.5204, "India"),
    "nagpur": (79.0882, 21.1458, "India"),
    "bengaluru": (77.5946, 12.9716, "India"),
    "bangalore": (77.5946, 12.9716, "India"),
    "hyderabad": (78.4867, 17.3850, "India"),
    "chennai": (80.2707, 13.0827, "India"),
    "kolkata": (88.3639, 22.5726, "India"),
    "new delhi": (77.2090, 28.6139, "India"),
    "delhi": (77.2090, 28.6139, "India"),
    "noida": (77.3910, 28.5355, "India"),
    "gurgaon": (77.0266, 28.4595, "India"),
    "gurugram": (77.0266, 28.4595, "India"),
    "chandigarh": (76.7794, 30.7333, "India"),
    "mohali": (76.7179, 30.7046, "India"),
    "jaipur": (75.7873, 26.9124, "India"),
    "jodhpur": (73.0243, 26.2389, "India"),
    "jaisalmer": (70.9083, 26.9157, "India"),
    "bikaner": (73.3119, 28.0229, "India"),
    "lucknow": (80.9462, 26.8467, "India"),
    "ayodhya": (82.1998, 26.7922, "India"),
    "varanasi": (82.9739, 25.3176, "India"),
    "patna": (85.1376, 25.5941, "India"),
    "bihar": (85.3131, 25.0961, "India"),
    "indore": (75.8577, 22.7196, "India"),
    "bhopal": (77.4126, 23.2599, "India"),
    "kochi": (76.2673, 9.9312, "India"),
    "visakhapatnam": (83.2185, 17.6868, "India"),
    "guwahati": (91.7362, 26.1445, "India"),
    "tawang": (91.8594, 27.5861, "India"),
    "arunachal": (94.7278, 28.2180, "India"),
    "andaman": (92.7265, 11.6234, "India"),
    "lakshadweep": (72.6369, 10.5667, "India"),
    "maharashtra": (75.7139, 19.7515, "India"),
    "karnataka": (75.7139, 15.3173, "India"),
    "tamil nadu": (78.6569, 11.1271, "India"),
    "kerala": (76.2711, 10.8505, "India"),
    "uttar pradesh": (80.9462, 26.8467, "India"),
    # Global Tech, Chip & Geopolitical Hubs
    "shenzhen": (114.0579, 22.5431, "China"),
    "hsinchu": (120.9675, 24.8138, "Taiwan"),
    "taipei": (121.5654, 25.0330, "Taiwan"),
    "beijing": (116.4074, 39.9042, "China"),
    "shanghai": (121.4737, 31.2304, "China"),
    "silicon valley": (-122.0322, 37.3875, "United States"),
    "washington": (-77.0369, 38.9072, "United States"),
    "new york": (-74.0060, 40.7128, "United States"),
    "london": (-0.1276, 51.5072, "United Kingdom"),
    "dubai": (55.2708, 25.2048, "United Arab Emirates"),
    "singapore": (103.8198, 1.3521, "Singapore"),
    "tokyo": (139.6917, 35.6895, "Japan"),
    "seoul": (126.9780, 37.5665, "South Korea"),
    "manila": (120.9842, 14.5995, "Philippines"),
    "moscow": (37.6173, 55.7558, "Russia"),
    "kyiv": (30.5234, 50.4501, "Ukraine"),
    "tel aviv": (34.7818, 32.0853, "Israel"),
    "tehran": (51.3890, 35.6892, "Iran"),
    "strait of hormuz": (56.2500, 26.5667, "Iran"),
    "red sea": (38.5000, 20.0000, "Saudi Arabia"),
})

def resolve_beat_locations(text: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Resolves geographic cities and countries strictly from `text` using offline `world_countries.geojson`
    + `WORLD_CITIES`. Returns `(markers, highlight_country_names)`; both empty when no geography exists.
    """
    blob = str(text or "").strip()
    if not blob:
        return [], []

    world = load_world_geojson()
    by_name = world["by_name"]
    resolved: List[Dict[str, Any]] = []
    highlight_countries: List[str] = []
    seen_coords: List[Tuple[float, float]] = []

    def _add_marker(label: str, coord: Tuple[float, float], country_name: str, icon: str = "pin"):
        for ox, oy in seen_coords:
            if abs(ox - coord[0]) < 0.25 and abs(oy - coord[1]) < 0.25:
                return
        seen_coords.append(coord)
        resolved.append({
            "coord": coord,
            "label": label.upper(),
            "icon": icon,
            "color": "crimson" if len(resolved) == 0 else "gold",
            "country": country_name,
        })
        if country_name and country_name not in highlight_countries:
            highlight_countries.append(country_name)

    # 1. Match global cities ordered longest-first
    for city_name in sorted(WORLD_CITIES.keys(), key=len, reverse=True):
        if re.search(rf"(?<![A-Za-z]){re.escape(city_name)}(?![A-Za-z])", blob, re.I):
            lon, lat, host_c = WORLD_CITIES[city_name]
            _add_marker(city_name, (lon, lat), host_c, icon="pin")
        if len(resolved) >= 4:
            break

    # 2. Match GeoJSON countries + canonical aliases
    for alias, canon in sorted(COUNTRY_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True):
        if re.search(rf"(?<![A-Za-z]){re.escape(alias)}(?![A-Za-z])", blob, re.I):
            entry = by_name.get(canon.casefold())
            if entry:
                if canon not in highlight_countries:
                    highlight_countries.append(canon)
                if len(resolved) < 4 and not any(m.get("country") == canon for m in resolved):
                    _add_marker(canon, entry["centroid"], canon, icon="building")

    for cname_low, entry in sorted(by_name.items(), key=lambda kv: len(kv[0]), reverse=True):
        if len(cname_low) < 4 or cname_low in _SMALL_GENERIC_WORDS:
            continue
        if re.search(rf"(?<![A-Za-z]){re.escape(entry['name'])}(?![A-Za-z])", blob, re.I):
            canon = entry["name"]
            if canon not in highlight_countries:
                highlight_countries.append(canon)
            if len(resolved) < 4 and not any(m.get("country") == canon for m in resolved):
                _add_marker(canon, entry["centroid"], canon, icon="building")

    # 3. LIVE GLOBAL GEOCODER: Resolve ANY village, town, district, city, or landmark worldwide via OSM Nominatim
    if len(resolved) < 2:
        try:
            from app.core.satellite_map_renderer import geocode_global_place
            _stop_geo = {
                "the", "this", "that", "today", "breaking", "report", "news", "video", "youtube",
                "india", "china", "indian", "chinese", "army", "government", "minister", "modi",
                "rohit", "virat", "sharma", "kohli", "hardik", "pandya", "jaishankar", "ambani",
                "akash", "cricket", "mumbai indians", "punjab kings", "upi", "paynow", "freight",
                "corridor", "border", "summit", "track", "train", "speed", "crore", "billion", "commissioning", "jesus", "christ", "christian", "bible", "church", "temple", "mosque", "allah", "buddha", "god", "court", "supreme", "bench", "justice", "privacy", "digital", "fraud", "scam", "psychology", "ipl", "bcci", "cricket", "trophy", "trophies", "captain", "captaincy", "match", "season", "seasons", "stadium", "auction", "squad", "bowling", "batting", "wicket",  "ministry", "defence", "defense", "industry", "technology", "missile", "contract", "procurement", "security", "strength", "powering", "transfer", "crisis", "war", "aid", "global", "covid", "economy", "market", "system", "forces", "nuclear",
            }
            # Look for explicit location preposition patterns: "in/at/near/to/from <Place Name>"
            _cands = re.findall(r"(?:\b(?:in|at|near|from|to|via|of)\s+)([A-Z][a-zA-Z]{2,}(?:\s+[A-Z][a-zA-Z]{2,})?)", blob)
            for _cand in dict.fromkeys(_cands):
                if len(resolved) >= 3:
                    break
                if _cand.casefold() in _stop_geo or any(m["label"].casefold() == _cand.casefold() for m in resolved):
                    continue
                _hit = geocode_global_place(_cand)
                if _hit:
                    _glon, _glat, _gcountry, _gkind = _hit
                    _add_marker(_cand, (_glon, _glat), _gcountry or _cand, icon="pin")
                    resolved[-1]["kind"] = _gkind
        except Exception:
            pass

    return resolved[:4], highlight_countries[:6]


def extract_tactical_map_spec(topic: str, shots_plan: Sequence[Dict[str, Any]], slot_idx: int) -> Optional[Dict[str, Any]]:
    """
    Resolves geographic coordinates strictly from the current beat's text against
    `world_countries.geojson` + global city index.
    STRICT ABORT RULE: returns `None` cleanly whenever the beat contains zero resolvable locations.
    """
    shot = shots_plan[slot_idx] if 0 <= slot_idx < len(shots_plan) else {}
    beat_text = " ".join(
        str(shot.get(k) or "")
        for k in ("location", "geo_region", "entity", "context", "visual_query", "headline", "subheadline", "sub_headline", "caption_hinglish", "caption_text", "narration", "search_query")
    ).strip()

    markers, highlight_countries = resolve_beat_locations(beat_text)
    if not markers:
        return None

    world = load_world_geojson()
    by_name = world["by_name"]

    lons = [m["coord"][0] for m in markers]
    lats = [m["coord"][1] for m in markers]
    # Center via vector average to handle international routes safely
    c_lon = sum(lons) / len(lons)
    c_lat = sum(lats) / len(lats)

    spread_lon = max(lons) - min(lons)
    spread_lat = max(lats) - min(lats)
    country_span = 0.0
    for hc in highlight_countries:
        entry = by_name.get(hc.casefold())
        if entry:
            country_span = max(country_span, min(42.0, float(entry["span"]) * 1.15))

    span_end = max(6.0, min(62.0, max(spread_lon * 1.85, spread_lat * 1.85, country_span, 12.0)))
    span_start = max(span_end * 1.65, min(88.0, span_end * 2.25))

    routes = []
    if len(markers) >= 2:
        routes.append({"points": [m["coord"] for m in markers], "dashed": True, "color": "crimson"})

    title_loc = " / ".join(highlight_countries[:2] or [m["label"] for m in markers[:2]]).upper()[:28]
    return {
        "title": title_loc,
        "center_start": [c_lon - span_start * 0.06, max(-60.0, min(72.0, c_lat + span_start * 0.04))],
        "span_start": span_start,
        "center_end": [c_lon, max(-60.0, min(72.0, c_lat))],
        "span_end": span_end,
        "routes": routes,
        "markers": markers,
        "highlight_countries": highlight_countries,
    }


class TacticalMapRenderer:
    """Fast worldwide OpenCV + NumPy 1080x1920 @ 30fps GeoJSON map video generator."""

    @classmethod
    def render_clip(
        cls,
        output_mp4_path: Path,
        map_spec: Optional[Dict[str, Any]],
        *,
        duration_sec: float = 3.2,
        fps: int = FPS,
    ) -> Optional[Path]:
        """Renders dynamic world GeoJSON clip when `map_spec` has resolved entities; otherwise returns `None`."""
        if not map_spec or not map_spec.get("markers") or not map_spec.get("center_end"):
            return None

        world = load_world_geojson()
        features = world["features"]
        if not features:
            return None

        # GOOGLE_EARTH_SATELLITE_HOOK_V1: Real satellite Earth 3D fly-in with official India border (vector fallback if offline)
        try:
            from app.core.satellite_map_renderer import render_satellite_map_clip
            _sat_out = render_satellite_map_clip(
                Path(output_mp4_path), map_spec, features, duration_sec=duration_sec, fps=fps
            )
            if _sat_out is not None:
                return _sat_out
        except Exception as _sat_exc:
            log.warning("[TacticalMap] Satellite renderer fallback to vector: %s", _sat_exc)

        out_path = Path(output_mp4_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        c0 = map_spec.get("center_start") or map_spec["center_end"]
        c1 = map_spec["center_end"]
        span0 = float(map_spec.get("span_start") or 24.0)
        span1 = float(map_spec.get("span_end") or 12.0)
        routes = list(map_spec.get("routes") or [])
        markers = list(map_spec.get("markers") or [])
        hi_set = {str(h).casefold() for h in (map_spec.get("highlight_countries") or [])}
        total_frames = max(24, int(round(max(1.2, duration_sec) * fps)))

        y_idx = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        bg_base = np.zeros((H, W, 3), dtype=np.uint8)
        for ch in range(3):
            col = C_SEA_TOP[ch] + (C_SEA_BOT[ch] - C_SEA_TOP[ch]) * y_idx
            bg_base[:, :, ch] = np.broadcast_to(col, (H, W)).astype(np.uint8)

        row_fade = np.ones((H, 1, 1), dtype=np.float32)
        top_band, bot_start = 300, 1400
        row_fade[:top_band, 0, 0] = 0.42 + 0.58 * (0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, top_band)))
        row_fade[bot_start:, 0, 0] = 1.0 - 0.50 * (0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, H - bot_start)))

        from app.core.audio_engine import ffmpeg_bin

        proc = None
        writer = None
        if ffmpeg_bin:
            proc = subprocess.Popen(
                [
                    ffmpeg_bin, "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
                    "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
                    "-s", f"{W}x{H}", "-r", str(fps), "-i", "pipe:0",
                    "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p",
                    str(out_path),
                ],
                stdin=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        else:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(out_path), fourcc, float(fps), (W, H))

        try:
            for f in range(total_frames):
                u = f / max(1, total_frames - 1)
                e_cam = _ease_in_out_cubic(u)
                cur_span = span0 * ((span1 / max(1e-4, span0)) ** e_cam)
                dlon_step = ((c1[0] - c0[0] + 180.0) % 360.0) - 180.0
                cur_lon = ((c0[0] + dlon_step * e_cam + 180.0) % 360.0) - 180.0
                cur_lat = c0[1] + (c1[1] - c0[1]) * e_cam
                px_per_deg = (H * 0.56) / max(0.5, cur_span)

                tilt = 0.05 + 0.045 * e_cam
                H_mat, pad_x, pad_y, cw, ch = _oversampled_perspective(tilt)
                terrain = np.full((ch, cw, 3), C_SEA_BOT, dtype=np.uint8)
                terrain[pad_y:pad_y + H, pad_x:pad_x + W] = bg_base

                step = 10.0 if cur_span > 35.0 else (5.0 if cur_span > 14.0 else 2.0)
                lon_start = math.floor((cur_lon - cur_span * 1.4) / step) * step
                g_lon = lon_start
                while g_lon <= cur_lon + cur_span * 1.4:
                    x0, y0 = _project_os(g_lon, max(-80.0, cur_lat - cur_span * 1.3), cur_lon, cur_lat, px_per_deg, pad_x, pad_y)
                    x1, y1 = _project_os(g_lon, min(80.0, cur_lat + cur_span * 1.3), cur_lon, cur_lat, px_per_deg, pad_x, pad_y)
                    cv2.line(terrain, (int(x0), int(y0)), (int(x1), int(y1)), C_GRID, 1, cv2.LINE_AA)
                    g_lon += step

                lat_start = max(-80.0, math.floor((cur_lat - cur_span * 1.3) / step) * step)
                g_lat = lat_start
                while g_lat <= min(80.0, cur_lat + cur_span * 1.3):
                    x0, y0 = _project_os(cur_lon - cur_span * 1.4, g_lat, cur_lon, cur_lat, px_per_deg, pad_x, pad_y)
                    x1, y1 = _project_os(cur_lon + cur_span * 1.4, g_lat, cur_lon, cur_lat, px_per_deg, pad_x, pad_y)
                    cv2.line(terrain, (int(x0), int(y0)), (int(x1), int(y1)), C_GRID, 1, cv2.LINE_AA)
                    g_lat += step

                # Render World GeoJSON polygons (highlighting only the actual countries mentioned in beat text)
                hi_rings_to_glow: List[np.ndarray] = []
                for feat in features:
                    is_hi = feat["name"].casefold() in hi_set
                    fill_c = C_HI_FILL if is_hi else C_LAND_FILL
                    for ring in feat["rings"]:
                        pts_list = [_project_os(lo, la, cur_lon, cur_lat, px_per_deg, pad_x, pad_y) for lo, la in ring]
                        # Skip seam jumps if ring straddles opposite edge of wrapped projection
                        if any(abs(b[0] - a[0]) > W * 1.1 for a, b in zip(pts_list, pts_list[1:])):
                            continue
                        pts = np.array(pts_list, dtype=np.int32)
                        if not np.any((pts[:, 0] >= -80) & (pts[:, 0] <= cw + 80) & (pts[:, 1] >= -80) & (pts[:, 1] <= ch + 80)):
                            continue
                        cv2.fillPoly(terrain, [pts], fill_c, cv2.LINE_AA)
                        if is_hi:
                            hi_rings_to_glow.append(pts)
                        else:
                            cv2.polylines(terrain, [pts], True, C_LAND_LINE, 1, cv2.LINE_AA)

                for hpts in hi_rings_to_glow:
                    cv2.polylines(terrain, [hpts], True, C_HI_GLOW, 6, cv2.LINE_AA)
                    cv2.polylines(terrain, [hpts], True, C_HI_LINE, 2, cv2.LINE_AA)

                route_prog = _ease_out_expo(max(0.0, (u - 0.08) / 0.72))
                for rt in routes:
                    r_pts = [_project_os(lo, la, cur_lon, cur_lat, px_per_deg, pad_x, pad_y) for lo, la in rt.get("points", [])]
                    r_col = C_ROUTE_GOLD if rt.get("color") == "gold" else C_ROUTE_CRIMSON
                    _draw_dashed_route(terrain, [(int(x), int(y)) for x, y in r_pts], r_col, route_prog, dashed=bool(rt.get("dashed", True)))

                warped_os = cv2.warpPerspective(terrain, H_mat, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=C_SEA_TOP)
                frame_bgr = warped_os[pad_y:pad_y + H, pad_x:pad_x + W].copy()
                frame_bgr = (frame_bgr.astype(np.float32) * row_fade).clip(0, 255).astype(np.uint8)

                for m_idx, m in enumerate(markers):
                    lo, la = m["coord"]
                    px, py = _project_os(lo, la, cur_lon, cur_lat, px_per_deg, pad_x, pad_y)
                    sx_os, sy_os = _warp_point(H_mat, px, py)
                    sx, sy = sx_os - pad_x, sy_os - pad_y
                    if not (24 <= sx <= W - 24 and 220 <= sy <= H - 380):
                        continue
                    accent = C_ROUTE_GOLD if m.get("color") == "gold" else C_ROUTE_CRIMSON
                    pulse_cycle = ((f + m_idx * 9) % 28) / 28.0
                    cv2.circle(frame_bgr, (sx, sy), int(18 + pulse_cycle * 44), accent, 2, cv2.LINE_AA)
                    _draw_tactical_icon(frame_bgr, sx, sy, str(m.get("icon") or "pin"), accent)
                    _draw_red_bar_tag(frame_bgr, sx, sy, str(m.get("label") or ""), accent)

                if proc is not None and proc.stdin is not None:
                    proc.stdin.write(frame_bgr.tobytes())
                elif writer is not None:
                    writer.write(frame_bgr)

            if proc is not None:
                if proc.stdin:
                    proc.stdin.close()
                _, stderr = proc.communicate(timeout=45)
                if proc.returncode != 0:
                    raise RuntimeError(f"FFmpeg tactical_map encode error: {stderr.decode(errors='replace')[-500:]}")
        finally:
            if writer is not None:
                writer.release()

        return out_path
