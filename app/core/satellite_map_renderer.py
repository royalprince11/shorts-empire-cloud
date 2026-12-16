"""Ultra-Fast Full-World Google Earth 3D Satellite Fly-In Map (Zero Watermarks, Vectorized Borders, Clip Cache)."""
from __future__ import annotations

import concurrent.futures
import hashlib
import io
import json
import logging
import math
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

log = logging.getLogger(__name__)

W, H = 1080, 1920
TILE_SIZE = 256
GEO_DIR = Path(__file__).resolve().parent.parent / "assets" / "geo"
CACHE_DIR = GEO_DIR / "tile_cache"
CLIP_CACHE_DIR = CACHE_DIR / "clips_v3"
GEOCACHE_PATH = GEO_DIR / "geocache.json"

ESRI_SAT_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"

_GEOCACHE_MEM: Optional[Dict[str, Any]] = None
_VALID_PLACE_CLASSES = {"boundary", "place", "natural", "waterway"}
_VALID_PLACE_TYPES = {
    "country", "state", "province", "region", "county", "district", "municipality",
    "city", "town", "village", "hamlet", "suburb", "island", "archipelago", "administrative",
    "sea", "strait", "bay", "gulf", "ocean", "peninsula", "mountain", "peak", "valley", "river",
}


def _load_geocache() -> Dict[str, Any]:
    global _GEOCACHE_MEM
    if _GEOCACHE_MEM is not None:
        return _GEOCACHE_MEM
    if GEOCACHE_PATH.exists():
        try:
            _GEOCACHE_MEM = json.loads(GEOCACHE_PATH.read_text(encoding="utf-8"))
            return _GEOCACHE_MEM
        except Exception:
            pass
    _GEOCACHE_MEM = {}
    return _GEOCACHE_MEM


def _save_geocache(cache: Dict[str, Any]) -> None:
    try:
        GEO_DIR.mkdir(parents=True, exist_ok=True)
        GEOCACHE_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def geocode_global_place(place_name: str) -> Optional[Tuple[float, float, str, str]]:
    """Strict Live Global Geocoder (OSM Nominatim, free) — accepts ONLY real places/boundaries."""
    q = " ".join(str(place_name or "").strip().split())
    if len(q) < 3 or len(q) > 64 or q.isupper():
        return None
    key = "v2:" + q.casefold()
    cache = _load_geocache()
    if key in cache:
        rec = cache[key]
        return tuple(rec) if rec else None

    url = (
        "https://nominatim.openstreetmap.org/search?"
        + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 3, "addressdetails": 1, "accept-language": "en"})
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "EmpireShortsMapEngine/3.0 (global-geo)"})
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            rows = json.loads(resp.read().decode("utf-8", errors="replace"))
        hit = None
        for cand in (rows or []):
            cls_n = str(cand.get("category") or cand.get("class") or "").lower()
            typ_n = str(cand.get("type") or cand.get("addresstype") or "").lower()
            if cls_n in _VALID_PLACE_CLASSES or typ_n in _VALID_PLACE_TYPES:
                hit = cand
                break
        if not hit:
            cache[key] = None
            _save_geocache(cache)
            return None
        lon = float(hit["lon"])
        lat = float(hit["lat"])
        addr = hit.get("address") or {}
        country = str(addr.get("country") or "").strip()
        kind = str(hit.get("addresstype") or hit.get("type") or "place").lower()
        res = (round(lon, 5), round(lat, 5), country, kind)
        cache[key] = list(res)
        _save_geocache(cache)
        return res
    except Exception:
        return None


def _lon_to_tx(lon: float, z: int) -> float:
    return (lon + 180.0) / 360.0 * (2 ** z)


def _lat_to_ty(lat: float, z: int) -> float:
    lat_c = max(-82.0, min(82.0, lat))
    rad = math.radians(lat_c)
    return (1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) / 2.0 * (2 ** z)


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def _fetch_sat_tile(z: int, x: int, y: int) -> Optional[Image.Image]:
    n = 2 ** z
    wx = x % n
    if y < 0 or y >= n:
        return None
    cdir = CACHE_DIR / "sat"
    cdir.mkdir(parents=True, exist_ok=True)
    cfile = cdir / f"{z}_{wx}_{y}.jpg"
    if cfile.exists() and cfile.stat().st_size > 400:
        try:
            return Image.open(cfile).convert("RGB")
        except Exception:
            pass
    url = ESRI_SAT_URL.format(z=z, x=wx, y=y)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            raw = resp.read()
        if len(raw) < 400:
            return None
        cfile.write_bytes(raw)
        return Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        return None


def _stitch_sat(lon_min: float, lon_max: float, lat_min: float, lat_max: float, z: int, max_tiles: int = 56):
    tx0 = int(math.floor(_lon_to_tx(lon_min, z)))
    tx1 = int(math.floor(_lon_to_tx(lon_max, z)))
    ty0 = int(math.floor(_lat_to_ty(lat_max, z)))
    ty1 = int(math.floor(_lat_to_ty(lat_min, z)))
    n = 2 ** z
    ty0 = max(0, min(n - 1, ty0))
    ty1 = max(0, min(n - 1, ty1))
    nx = max(1, tx1 - tx0 + 1)
    ny = max(1, ty1 - ty0 + 1)
    if nx * ny > max_tiles:
        return None, tx0, ty0

    canvas = Image.new("RGB", (nx * TILE_SIZE, ny * TILE_SIZE), (8, 18, 36))
    coords = [(x, y) for x in range(tx0, tx1 + 1) for y in range(ty0, ty1 + 1)]
    sat_ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(_fetch_sat_tile, z, x, y): (x, y) for x, y in coords}
        for fut, (x, y) in futs.items():
            img = fut.result()
            if img is not None:
                canvas.paste(img, ((x - tx0) * TILE_SIZE, (y - ty0) * TILE_SIZE))
                sat_ok += 1
    if sat_ok < max(1, int(len(coords) * 0.5)):
        return None, tx0, ty0
    bgr = cv2.cvtColor(np.array(canvas), cv2.COLOR_RGB2BGR)
    # Dark Navy-Slate Cinema Grade (Johnny Harris / Vox editorial satellite look)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 0.58, 0, 255)   # tame muddy brown saturation
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 0.72, 0, 255)   # deepen terrain shadows
    graded = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    # Subtle midnight-blue cinema tint (B+, G=, R-)
    graded[:, :, 0] = np.clip(graded[:, :, 0] * 1.16 + 14.0, 0, 255)
    graded[:, :, 1] = np.clip(graded[:, :, 1] * 1.00 + 4.0, 0, 255)
    graded[:, :, 2] = np.clip(graded[:, :, 2] * 0.86, 0, 255)
    return cv2.convertScaleAbs(graded.astype(np.uint8), alpha=1.12, beta=-4), tx0, ty0


def _precompute_layer_vectors(
    world_features: List[Dict[str, Any]],
    tx0: int,
    ty0: int,
    z: int,
    hi_set: set,
    marker_labels: set,
    lon_min: float,
    lon_max: float,
    lat_min: float,
    lat_max: float,
) -> Tuple[List[Tuple[bool, bool, np.ndarray]], List[Tuple[str, np.ndarray]]]:
    """
    Vectorized ONCE per layer before frame loop:
    Filters only countries inside the visible viewport & converts lon/lat -> master float32 arrays.
    Makes per-frame border projection ~50x faster!
    """
    scale = float((2 ** z) * TILE_SIZE)
    off_x = float(tx0 * TILE_SIZE)
    off_y = float(ty0 * TILE_SIZE)
    rings_out: List[Tuple[bool, bool, np.ndarray]] = []
    labels_out: List[Tuple[str, np.ndarray]] = []

    for feat in world_features:
        name = str(feat.get("name", "")).strip()
        name_cf = name.casefold()
        is_hi = name_cf in hi_set
        is_india = name_cf == "india"
        feat_vis = False

        for ring in (feat.get("rings") or []):
            if len(ring) < 3:
                continue
            arr_ll = np.asarray(ring, dtype=np.float64)
            if arr_ll[:, 0].max() < lon_min - 6.0 or arr_ll[:, 0].min() > lon_max + 6.0:
                continue
            if arr_ll[:, 1].max() < lat_min - 6.0 or arr_ll[:, 1].min() > lat_max + 6.0:
                continue
            feat_vis = True
            max_pts = 700 if (is_hi or is_india) else 240
            if len(arr_ll) > max_pts:
                step = max(1, len(arr_ll) // max_pts)
                arr_ll = arr_ll[::step]
            lons = arr_ll[:, 0]
            lats = np.clip(arr_ll[:, 1], -82.0, 82.0)
            rads = np.radians(lats)
            mx = ((lons + 180.0) / 360.0) * scale - off_x
            my = ((1.0 - np.log(np.tan(rads) + 1.0 / np.cos(rads)) / math.pi) * 0.5) * scale - off_y
            pts_m = np.stack([mx, my], axis=1).astype(np.float32).reshape(-1, 1, 2)
            rings_out.append((is_hi, is_india, pts_m))

        if feat_vis and name and name_cf not in marker_labels:
            cent = feat.get("centroid")
            if cent and (lon_min - 4.0 <= cent[0] <= lon_max + 4.0) and (lat_min - 4.0 <= cent[1] <= lat_max + 4.0):
                cx = ((cent[0] + 180.0) / 360.0) * scale - off_x
                lat_c = max(-82.0, min(82.0, cent[1]))
                rad_c = math.radians(lat_c)
                cy = ((1.0 - math.log(math.tan(rad_c) + 1.0 / math.cos(rad_c)) / math.pi) * 0.5) * scale - off_y
                labels_out.append((name.upper()[:16], np.array([[[cx, cy]]], dtype=np.float32)))

    return rings_out, labels_out


def _draw_precomputed_borders_and_labels(
    frame: np.ndarray,
    M: np.ndarray,
    precomp_rings: List[Tuple[bool, bool, np.ndarray]],
    precomp_labels: List[Tuple[str, np.ndarray]],
) -> None:
    """Projects precomputed float32 polygons into screen space in <1ms/frame (zero full-frame copies unless highlighted)."""
    hi_polys = []
    for is_hi, is_india, pts_m in precomp_rings:
        pts_s = cv2.perspectiveTransform(pts_m, M).reshape(-1, 2)
        if pts_s[:, 0].max() < -30 or pts_s[:, 0].min() > W + 30:
            continue
        if pts_s[:, 1].max() < -30 or pts_s[:, 1].min() > H + 30:
            continue
        arr = np.round(pts_s).astype(np.int32).reshape((-1, 1, 2))
        if is_hi:
            hi_polys.append(arr)
            cv2.polylines(frame, [arr], True, (255, 175, 45), 7, cv2.LINE_AA)
            cv2.polylines(frame, [arr], True, (255, 230, 95), 2, cv2.LINE_AA)
        elif is_india:
            cv2.polylines(frame, [arr], True, (215, 235, 255), 2, cv2.LINE_AA)
        else:
            cv2.polylines(frame, [arr], True, (125, 145, 170), 1, cv2.LINE_AA)

    if hi_polys:
        hi_ov = frame.copy()
        cv2.fillPoly(hi_ov, hi_polys, (245, 175, 40))
        cv2.addWeighted(hi_ov, 0.22, frame, 0.78, 0, frame)

    placed_pts = []
    for lbl, pt_m in precomp_labels:
        pt = cv2.perspectiveTransform(pt_m, M)[0][0]
        sx, sy = int(round(pt[0])), int(round(pt[1]))
        if not (90 <= sx <= W - 140 and 320 <= sy <= H - 400):
            continue
        if any(math.hypot(sx - px, sy - py) < 165.0 for px, py in placed_pts):
            continue
        placed_pts.append((sx, sy))
        cv2.putText(frame, lbl, (sx - 35, sy + 1), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (6, 10, 20), 4, cv2.LINE_AA)
        cv2.putText(frame, lbl, (sx - 36, sy), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (225, 236, 248), 1, cv2.LINE_AA)


def _draw_pin_and_label(frame: np.ndarray, wx: float, wy: float, label: str, is_primary: bool, pulse_u: float) -> None:
    ix, iy = int(round(wx)), int(round(wy))
    if ix < 40 or ix > W - 40 or iy < 160 or iy > H - 240:
        return
    accent = (55, 75, 255) if is_primary else (40, 200, 255)
    r_pulse = int(16 + (pulse_u % 1.0) * 42)
    alpha = max(0.0, 1.0 - (pulse_u % 1.0))
    # Blend only local ROI around pin instead of copying full 1080x1920 frame!
    rad_box = r_pulse + 8
    x0, y0 = max(0, ix - rad_box), max(0, iy - rad_box)
    x1, y1 = min(W, ix + rad_box), min(H, iy + rad_box)
    if x1 > x0 and y1 > y0:
        roi = frame[y0:y1, x0:x1]
        roi_ov = roi.copy()
        cv2.circle(roi_ov, (ix - x0, iy - y0), r_pulse, accent, 3, cv2.LINE_AA)
        cv2.addWeighted(roi_ov, alpha * 0.85, roi, 1.0 - alpha * 0.85, 0, roi)

    cv2.circle(frame, (ix, iy + 3), 14, (0, 0, 0), -1, cv2.LINE_AA)
    cv2.circle(frame, (ix, iy), 13, (255, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(frame, (ix, iy), 9, accent, -1, cv2.LINE_AA)

    txt = str(label or "").strip().upper()[:24]
    if not txt:
        return
    font = cv2.FONT_HERSHEY_DUPLEX
    scale, thick = 0.82, 2
    (tw, th), _ = cv2.getTextSize(txt, font, scale, thick)
    pad_x, pad_y = 16, 11
    bx0 = max(24, min(W - tw - pad_x * 2 - 24, ix - (tw // 2) - pad_x))
    by0 = max(130, iy - th - pad_y * 2 - 22)
    bx1 = min(W - 8, bx0 + tw + pad_x * 2)
    by1 = min(H - 8, by0 + th + pad_y * 2)
    roi_p = frame[by0:by1, bx0:bx1]
    if roi_p.size > 0:
        dark_box = np.full_like(roi_p, (14, 18, 30))
        cv2.addWeighted(dark_box, 0.86, roi_p, 0.14, 0, roi_p)
    cv2.rectangle(frame, (bx0, by0), (bx1, by1), accent, 2, cv2.LINE_AA)
    cv2.rectangle(frame, (bx0, by0), (bx0 + 7, by1), accent, -1)
    cv2.putText(frame, txt, (bx0 + pad_x + 4, by1 - pad_y), font, scale, (248, 250, 252), thick, cv2.LINE_AA)


def render_satellite_map_clip(
    output_mp4_path: Path,
    map_spec: Dict[str, Any],
    world_features: List[Dict[str, Any]],
    *,
    duration_sec: float = 3.2,
    fps: int = 30,
) -> Optional[Path]:
    markers = list(map_spec.get("markers") or [])
    c1 = map_spec.get("center_end")
    if not markers or not c1:
        return None
    c0 = map_spec.get("center_start") or c1
    hi_set = {str(h).casefold() for h in (map_spec.get("highlight_countries") or [])}

    # Instant clip cache: if same map is requested 4x in one video, copy in 0.01s!
    out_path = Path(output_mp4_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sig_obj = {
        "m": [(m.get("label"), m.get("coord"), m.get("icon"), m.get("kind")) for m in markers],
        "c0": c0, "c1": c1, "hi": sorted(hi_set), "d": round(float(duration_sec), 1), "fps": int(fps),
    }
    sig_hash = hashlib.md5(json.dumps(sig_obj, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    CLIP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached_mp4 = CLIP_CACHE_DIR / f"sat_{sig_hash}.mp4"
    if cached_mp4.is_file() and cached_mp4.stat().st_size > 15_000:
        shutil.copy2(cached_mp4, out_path)
        return out_path

    is_single_place = len(markers) == 1 and markers[0].get("icon") == "pin"
    is_village_or_town = is_single_place and str(markers[0].get("kind") or "").lower() in (
        "village", "town", "hamlet", "suburb", "district", "municipality", "locality"
    )

    if is_village_or_town:
        span0, span1 = 36.0, 0.75
    elif is_single_place:
        span0, span1 = 44.0, 3.2
    else:
        lons = [m["coord"][0] for m in markers]
        lats = [m["coord"][1] for m in markers]
        d_m = max(max(lons) - min(lons), max(lats) - min(lats))
        span1 = max(6.5, min(42.0, d_m * 1.85 + 3.5))
        span0 = max(46.0, span1 * 2.1)

    all_lons = [c0[0], c1[0]] + [m["coord"][0] for m in markers]
    all_lats = [c0[1], c1[1]] + [m["coord"][1] for m in markers]
    pad_lon = max(span0 * 0.65, 14.0)
    pad_lat = max(span0 * 0.72, 12.0)
    lon_min = max(-179.0, min(all_lons) - pad_lon)
    lon_max = min(179.0, max(all_lons) + pad_lon)
    lat_min = max(-78.0, min(all_lats) - pad_lat)
    lat_max = min(78.0, max(all_lats) + pad_lat)

    wide_z = 3
    for cand_z in (6, 5, 4, 3):
        nx = int(math.floor(_lon_to_tx(lon_max, cand_z))) - int(math.floor(_lon_to_tx(lon_min, cand_z))) + 1
        ny = int(math.floor(_lat_to_ty(lat_min, cand_z))) - int(math.floor(_lat_to_ty(lat_max, cand_z))) + 1
        if 1 <= nx * ny <= 49:
            wide_z = cand_z
            break

    master_wide, tx0_w, ty0_w = _stitch_sat(lon_min, lon_max, lat_min, lat_max, wide_z)
    if master_wide is None:
        return None

    marker_lbls = {str(m.get("label") or "").casefold() for m in markers}
    wide_rings, wide_labels = _precompute_layer_vectors(
        world_features, tx0_w, ty0_w, wide_z, hi_set, marker_lbls, lon_min, lon_max, lat_min, lat_max
    )

    detail_pack = None
    if is_single_place and span1 <= 4.0:
        det_z = 11 if is_village_or_town else 9
        det_span = max(span1 * 2.0, 1.2 if det_z == 11 else 3.5)
        d_lmin, d_lmax = c1[0] - det_span, c1[0] + det_span
        d_bmin, d_bmax = c1[1] - det_span, c1[1] + det_span
        det_bgr, tx0_d, ty0_d = _stitch_sat(d_lmin, d_lmax, d_bmin, d_bmax, det_z, max_tiles=36)
        if det_bgr is not None:
            det_rings, det_labels = _precompute_layer_vectors(
                world_features, tx0_d, ty0_d, det_z, hi_set, marker_lbls, d_lmin, d_lmax, d_bmin, d_bmax
            )
            detail_pack = (det_bgr, tx0_d, ty0_d, det_z, det_rings, det_labels)

    dst_pts = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    def _warp_layer(canvas, tx0, ty0, z, cam_lon, cam_lat, cur_span, tilt):
        cx = (_lon_to_tx(cam_lon, z) - tx0) * TILE_SIZE
        cy = (_lat_to_ty(cam_lat, z) - ty0) * TILE_SIZE
        px_per_deg = (2 ** z) * TILE_SIZE / 360.0
        cos_lat = max(0.25, math.cos(math.radians(cam_lat)))
        cur_hh = (cur_span * 0.52) * (px_per_deg / cos_lat)
        mh, mw = canvas.shape[:2]
        cur_hh = max(90.0, min(cur_hh, mh * 0.49))
        cur_hw = cur_hh * (W / float(H))
        if cur_hw > mw * 0.49:
            cur_hw = mw * 0.49
            cur_hh = cur_hw * (H / float(W))
        src_pts = np.float32([
            [cx - cur_hw * (1.0 + tilt), cy - cur_hh * (1.0 + tilt * 0.25)],
            [cx + cur_hw * (1.0 + tilt), cy - cur_hh * (1.0 + tilt * 0.25)],
            [cx + cur_hw * (1.0 - tilt * 0.35), cy + cur_hh * (1.0 - tilt * 0.15)],
            [cx - cur_hw * (1.0 - tilt * 0.35), cy + cur_hh * (1.0 - tilt * 0.15)],
        ])
        M = cv2.getPerspectiveTransform(src_pts, dst_pts)
        warped = cv2.warpPerspective(canvas, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return warped, M

    # Fast integer/float top & bottom gradient LUT (only touches top 260 & bottom 460 rows instead of all 1920!)
    top_fade = (0.48 + 0.52 * np.linspace(0.0, 1.0, 260, dtype=np.float32))[:, None, None]
    bot_fade = (1.0 - 0.54 * np.linspace(0.0, 1.0, H - 1460, dtype=np.float32))[:, None, None]

    from app.core.audio_engine import ffmpeg_bin
    total_frames = max(24, int(round(max(1.2, duration_sec) * fps)))
    proc, writer = None, None
    if ffmpeg_bin:
        proc = subprocess.Popen(
            [
                ffmpeg_bin, "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
                "-s", f"{W}x{H}", "-r", str(fps), "-i", "pipe:0",
                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p",
                str(out_path),
            ],
            stdin=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    else:
        writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (W, H))

    try:
        for f in range(total_frames):
            u = f / max(1, total_frames - 1)
            e = _ease_in_out_cubic(u)
            dlon = ((c1[0] - c0[0] + 180.0) % 360.0) - 180.0
            cam_lon = ((c0[0] + dlon * e + 180.0) % 360.0) - 180.0
            cam_lat = c0[1] + (c1[1] - c0[1]) * e
            cur_span = span0 * ((span1 / max(0.1, span0)) ** e)
            tilt = 0.02 + 0.13 * e

            frame, M = _warp_layer(master_wide, tx0_w, ty0_w, wide_z, cam_lon, cam_lat, cur_span, tilt)
            active_tx0, active_ty0, active_z = tx0_w, ty0_w, wide_z
            active_rings, active_labels = wide_rings, wide_labels

            if detail_pack is not None and e > 0.52:
                det_bgr, tx0_d, ty0_d, det_z, det_rings, det_labels = detail_pack
                det_frame, det_M = _warp_layer(det_bgr, tx0_d, ty0_d, det_z, cam_lon, cam_lat, cur_span, tilt)
                blend = min(1.0, (e - 0.52) / 0.24)
                frame = cv2.addWeighted(det_frame, blend, frame, 1.0 - blend, 0)
                if blend >= 0.5:
                    M, active_tx0, active_ty0, active_z = det_M, tx0_d, ty0_d, det_z
                    active_rings, active_labels = det_rings, det_labels

            _draw_precomputed_borders_and_labels(frame, M, active_rings, active_labels)
            frame[:260] = (frame[:260].astype(np.float32) * top_fade).astype(np.uint8)
            frame[1460:] = (frame[1460:].astype(np.float32) * bot_fade).astype(np.uint8)

            screen_pts = []
            for m_obj in markers:
                mx = (_lon_to_tx(m_obj["coord"][0], active_z) - active_tx0) * TILE_SIZE
                my = (_lat_to_ty(m_obj["coord"][1], active_z) - active_ty0) * TILE_SIZE
                pt = cv2.perspectiveTransform(np.array([[[mx, my]]], dtype=np.float32), M)[0][0]
                screen_pts.append((float(pt[0]), float(pt[1]), m_obj))

            if len(screen_pts) >= 2:
                x0, y0, _ = screen_pts[0]
                x1, y1, _ = screen_pts[1]
                arc_u = min(1.0, max(0.0, (u - 0.10) / 0.65))
                steps = max(2, int(48 * arc_u))
                mid_x = (x0 + x1) * 0.5
                mid_y = (y0 + y1) * 0.5 - min(180.0, math.hypot(x1 - x0, y1 - y0) * 0.28)
                arc_pts = [[int(round((1 - s/48.0)**2 * x0 + 2*(1 - s/48.0)*(s/48.0)*mid_x + (s/48.0)**2 * x1)),
                            int(round((1 - s/48.0)**2 * y0 + 2*(1 - s/48.0)*(s/48.0)*mid_y + (s/48.0)**2 * y1))]
                           for s in range(steps + 1)]
                if len(arc_pts) >= 2:
                    arr_a = np.array(arc_pts, dtype=np.int32).reshape((-1, 1, 2))
                    cv2.polylines(frame, [arr_a], False, (30, 80, 255), 10, cv2.LINE_AA)
                    cv2.polylines(frame, [arr_a], False, (90, 235, 255), 4, cv2.LINE_AA)
                    cv2.circle(frame, (arc_pts[-1][0], arc_pts[-1][1]), 8, (255, 255, 255), -1, cv2.LINE_AA)

            for idx, (wx, wy, m_obj) in enumerate(screen_pts):
                _draw_pin_and_label(frame, wx, wy, m_obj.get("label", ""), idx == 0, (f / 22.0) + idx * 0.35)

            if proc and proc.stdin:
                proc.stdin.write(frame.tobytes())
            elif writer is not None:
                writer.write(frame)
    finally:
        if proc:
            if proc.stdin:
                proc.stdin.close()
            proc.wait()
        if writer is not None:
            writer.release()

    if out_path.exists() and out_path.stat().st_size > 10_000:
        try:
            shutil.copy2(out_path, cached_mp4)
        except Exception:
            pass
        return out_path
    return None
