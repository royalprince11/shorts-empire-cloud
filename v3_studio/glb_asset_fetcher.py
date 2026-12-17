"""
V9.2 Strict On-Topic Real 3D .glb Fetcher (NASA-3D-Resources + Poly Haven CC0 + Khronos/Three.js)
- Zero off-topic random objects: requires strong keyword match (score >= 3), else returns None
  so media_director renders bespoke GSAP cutaway or real NASA video instead of irrelevant models.
"""
import os
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import quote

import httpx

from .config import ROOT_DIR

PUBLIC_MODELS_DIR = ROOT_DIR / "engines" / "remotion_studio" / "public" / "v9_models"
UA = "ShortsEmpireV92-3DFetcher/1.0"
MAX_GLB_BYTES = 14_000_000

CURATED_GLB_CATALOG: List[Dict] = [
    {
        "id": "three_robot",
        "tags": ["robot", "humanoid", "android", "ai agent", "robotics", "automation", "rover"],
        "url": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/RobotExpressive/RobotExpressive.glb",
    },
    {
        "id": "khronos_damaged_helmet",
        "tags": ["cybersecurity", "cyber attack", "hacker", "armor", "helmet", "military", "warfare"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/DamagedHelmet/glTF-Binary/DamagedHelmet.glb",
    },
    {
        "id": "khronos_antique_camera",
        "tags": ["camera", "lens", "optics", "sensor", "photography", "shutter", "cinema"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/AntiqueCamera/glTF-Binary/AntiqueCamera.glb",
    },
    {
        "id": "khronos_boombox",
        "tags": ["speaker", "audio", "radio", "sound wave", "music", "broadcast", "electronics"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BoomBox/glTF-Binary/BoomBox.glb",
    },
    {
        "id": "khronos_cesium_milk_truck",
        "tags": ["truck", "supply chain", "logistics", "delivery", "cargo", "freight", "transport"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CesiumMilkTruck/glTF-Binary/CesiumMilkTruck.glb",
    },
    {
        "id": "khronos_toy_car",
        "tags": ["car", "tesla", "electric vehicle", "automobile", "driving", "traffic", "sedan"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/ToyCar/glTF-Binary/ToyCar.glb",
    },
    {
        "id": "khronos_barramundi",
        "tags": ["fish", "marine", "underwater", "ocean life", "aquatic", "coral", "sea creature"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BarramundiFish/glTF-Binary/BarramundiFish.glb",
    },
    {
        "id": "khronos_brainstem",
        "tags": ["mechanical", "cyborg", "machinery", "engine core", "reactor", "industrial robot"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BrainStem/glTF-Binary/BrainStem.glb",
    },
]

_LIVE_NASA_GLBS: Optional[List[Tuple[str, str]]] = None
_POLYHAVEN_CACHE: Optional[Dict[str, Dict]] = None


def reset_staged_models_dir() -> Path:
    if PUBLIC_MODELS_DIR.exists():
        shutil.rmtree(PUBLIC_MODELS_DIR, ignore_errors=True)
    PUBLIC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    return PUBLIC_MODELS_DIR


def _is_valid_glb_bytes(data: bytes) -> Tuple[bool, str]:
    if not data or len(data) < 8_000:
        return False, f"too_small({len(data)}B)"
    if len(data) > MAX_GLB_BYTES:
        return False, f"too_large({len(data)//1024}KB)"
    if data[:4] != b"glTF":
        return False, "invalid_glb_magic"
    if b"KHR_draco_mesh_compression" in data[:200_000]:
        return False, "draco_unsupported"
    return True, "valid_glb"


def _download_glb(url: str, out_path: Path) -> Tuple[bool, str]:
    try:
        r = httpx.get(url, headers={"User-Agent": UA}, follow_redirects=True, timeout=22)
        if r.status_code != 200:
            return False, f"http_{r.status_code}"
        data = r.content
        if data.startswith(b"version https://git-lfs.github.com") and "raw.githubusercontent.com/" in url:
            lfs_url = url.replace("https://raw.githubusercontent.com/", "https://media.githubusercontent.com/media/", 1)
            r2 = httpx.get(lfs_url, headers={"User-Agent": UA}, follow_redirects=True, timeout=30)
            if r2.status_code != 200:
                return False, f"lfs_http_{r2.status_code}"
            data = r2.content
        ok, why = _is_valid_glb_bytes(data)
        if not ok:
            return False, why
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(data)
        return True, f"ok({len(data)//1024}KB)"
    except Exception as exc:
        return False, f"err:{str(exc)[:55]}"


def _discover_live_nasa_glbs() -> List[Tuple[str, str]]:
    global _LIVE_NASA_GLBS
    if _LIVE_NASA_GLBS is not None:
        return _LIVE_NASA_GLBS
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    gh_tok = (os.getenv("GITHUB_TOKEN") or "").strip()
    if gh_tok:
        headers["Authorization"] = f"Bearer {gh_tok}"
    found: List[Tuple[str, str]] = []
    for branch in ("master", "main"):
        try:
            r = httpx.get(
                f"https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/{branch}?recursive=1",
                headers=headers,
                timeout=14,
            )
            if r.status_code != 200:
                continue
            for item in (r.json().get("tree") or []):
                path = str(item.get("path") or "")
                sz = int(item.get("size") or 0)
                if path.lower().endswith(".glb") and sz <= MAX_GLB_BYTES:
                    enc = quote(path, safe="/")
                    found.append((path.lower(), f"https://raw.githubusercontent.com/nasa/NASA-3D-Resources/{branch}/{enc}"))
            if found:
                break
        except Exception:
            continue
    _LIVE_NASA_GLBS = found
    return found


def _search_polyhaven_glb(tokens: Set[str], used_ids: Set[str], out_path: Path) -> Tuple[bool, str]:
    global _POLYHAVEN_CACHE
    try:
        if _POLYHAVEN_CACHE is None:
            r = httpx.get("https://api.polyhaven.com/assets?t=models", headers={"User-Agent": UA}, timeout=12)
            _POLYHAVEN_CACHE = r.json() if r.status_code == 200 and isinstance(r.json(), dict) else {}
        hits = []
        for aid, meta in (_POLYHAVEN_CACHE or {}).items():
            if f"ph_{aid}" in used_ids or not isinstance(meta, dict):
                continue
            blob = " ".join([aid, str(meta.get("name") or ""), " ".join(meta.get("tags") or [])]).lower()
            sc = sum(1 for tk in tokens if len(tk) > 3 and tk in blob)
            if sc >= 2:
                hits.append((sc, aid))
        hits.sort(reverse=True)
        for _, aid in hits[:3]:
            rf = httpx.get(f"https://api.polyhaven.com/files/{aid}", headers={"User-Agent": UA}, timeout=10)
            if rf.status_code != 200:
                continue
            glb_u = (((rf.json().get("gltf") or {}).get("1k") or {}).get("gltf") or {}).get("url") or ""
            if glb_u.lower().endswith(".glb"):
                ok, why = _download_glb(glb_u, out_path)
                if ok:
                    used_ids.add(f"ph_{aid}")
                    return True, f"v92_polyhaven({aid},{why})"
    except Exception:
        pass
    return False, "polyhaven_no_match"


def fetch_real_glb_model(
    query_text: str,
    beat_id: int,
    media_dir: Path,
    used_model_ids: Set[str],
) -> Tuple[Optional[str], str]:
    q_low = (query_text or "").lower()
    tokens = set(re.findall(r"[a-z0-9]+", q_low))
    PUBLIC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"beat_{beat_id:02d}_model.glb"
    pub_path = PUBLIC_MODELS_DIR / fname
    local_copy = media_dir / fname

    def _finalize(tag: str) -> Tuple[str, str]:
        try:
            local_copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pub_path, local_copy)
        except Exception:
            pass
        return f"v9_models/{fname}", tag

    # 1. Space/Science topics -> ONLY real NASA 3D models (never random helmets/lanterns!)
    space_hints = {"nasa", "space", "roman", "hubble", "jwst", "webb", "telescope", "supernova", "galaxy", "planet", "rocket", "spacex", "moon", "mars", "orbit", "meteor", "asteroid", "satellite", "voyager", "iss", "saturn", "cosmos", "star", "nebula"}
    if tokens & space_hints:
        nasa_tree = _discover_live_nasa_glbs()
        nasa_hits: List[Tuple[int, str, str]] = []
        for path_low, url in nasa_tree:
            if url in used_model_ids:
                continue
            sc = sum(3 for tk in tokens if len(tk) > 3 and tk in path_low)
            if sc == 0 and any(k in path_low for k in ("roman", "hubble", "webb", "jwst", "voyager", "cassini", "ingenuity", "iss", "deep_space", "orion")):
                sc = 2
            if sc >= 2:
                nasa_hits.append((sc, path_low, url))
        nasa_hits.sort(key=lambda x: x[0], reverse=True)
        for _, path_low, url in nasa_hits[:5]:
            ok, why = _download_glb(url, pub_path)
            if ok:
                used_model_ids.add(url)
                return _finalize(f"v92_nasa_glb({Path(path_low).stem[:24]},{why})")
        return None, "no_ontopic_nasa_glb"

    # 2. Non-space topics -> Strict high-relevance curated GLBs (score >= 3) -> Poly Haven CC0
    scored: List[Tuple[int, Dict]] = []
    for entry in CURATED_GLB_CATALOG:
        if entry["id"] in used_model_ids:
            continue
        score = 0
        for tg in entry["tags"]:
            if tg in q_low:
                score += 4 if " " in tg else 3
            elif tg in tokens:
                score += 3
        if score >= 3:
            scored.append((score, entry))
    scored.sort(key=lambda x: x[0], reverse=True)

    for _, entry in scored[:3]:
        ok, why = _download_glb(entry["url"], pub_path)
        if ok:
            used_model_ids.add(entry["id"])
            return _finalize(f"v92_glb({entry['id']},{why})")

    ok_ph, ph_src = _search_polyhaven_glb(tokens, used_model_ids, pub_path)
    if ok_ph:
        return _finalize(ph_src)

    return None, "no_ontopic_glb"