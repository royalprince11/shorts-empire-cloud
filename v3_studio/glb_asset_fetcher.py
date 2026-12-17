"""
V9.1.4 Real 3D .glb Asset Fetcher (0 Paid APIs, Auto Git-LFS + Live NASA Tree + Khronos/Three.js PBR)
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
UA = "ShortsEmpireV914-3DFetcher/1.0"
MAX_GLB_BYTES = 12_000_000

# Verified non-LFS, non-Draco binary GLB models from KhronosGroup & mrdoob/three.js
CURATED_GLB_CATALOG: List[Dict] = [
    {
        "id": "khronos_damaged_helmet",
        "tags": ["space", "astronaut", "cyber", "security", "hack", "defense", "armor", "helmet", "military", "war", "tech", "firmware", "code", "device", "apple", "ai"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/DamagedHelmet/glTF-Binary/DamagedHelmet.glb",
    },
    {
        "id": "three_robot",
        "tags": ["ai", "robot", "agent", "automation", "humanoid", "machine", "algorithm", "software", "android", "tech", "future", "science", "rover"],
        "url": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/RobotExpressive/RobotExpressive.glb",
    },
    {
        "id": "khronos_antique_camera",
        "tags": ["telescope", "hubble", "jwst", "webb", "optics", "lens", "camera", "sensor", "video", "photo", "capture", "motion", "test", "lab", "science", "supernova", "star"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/AntiqueCamera/glTF-Binary/AntiqueCamera.glb",
    },
    {
        "id": "khronos_boombox",
        "tags": ["audio", "sound", "speaker", "tv", "display", "electronics", "consumer", "device", "signal", "radio", "broadcast", "lg", "samsung", "wave"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BoomBox/glTF-Binary/BoomBox.glb",
    },
    {
        "id": "khronos_cesium_milk_truck",
        "tags": ["supply", "truck", "transport", "logistics", "delivery", "economy", "trade", "fuel", "oil", "petrol", "price", "market", "business", "vehicle"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CesiumMilkTruck/glTF-Binary/CesiumMilkTruck.glb",
    },
    {
        "id": "khronos_toy_car",
        "tags": ["car", "ev", "tesla", "vehicle", "auto", "motor", "speed", "traffic", "electric", "transport", "engine"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/ToyCar/glTF-Binary/ToyCar.glb",
    },
    {
        "id": "khronos_lantern",
        "tags": ["mystery", "history", "ancient", "dark", "secret", "discovery", "hidden", "light", "energy", "cosmos", "star", "supernova"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/Lantern/glTF-Binary/Lantern.glb",
    },
    {
        "id": "khronos_barramundi",
        "tags": ["ocean", "sea", "marine", "underwater", "biology", "fish", "nature", "climate", "water", "deep", "life"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BarramundiFish/glTF-Binary/BarramundiFish.glb",
    },
    {
        "id": "khronos_water_bottle",
        "tags": ["health", "water", "chemistry", "liquid", "bottle", "plastic", "environment", "climate", "biology", "lab"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/WaterBottle/glTF-Binary/WaterBottle.glb",
    },
    {
        "id": "khronos_brainstem",
        "tags": ["mechanical", "machine", "engine", "reactor", "core", "robotics", "hardware", "chip", "processor", "cyber", "system"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BrainStem/glTF-Binary/BrainStem.glb",
    },
    {
        "id": "three_soldier",
        "tags": ["human", "military", "war", "defense", "body", "astronaut", "security", "geopolitics", "army"],
        "url": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/Soldier.glb",
    },
    {
        "id": "khronos_fox",
        "tags": ["animal", "wildlife", "nature", "evolution", "biology", "earth", "forest"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/Fox/glTF-Binary/Fox.glb",
    },
]

_LIVE_NASA_TREE_CACHE: Optional[List[Tuple[str, str]]] = None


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
        # Auto-resolve GitHub Git-LFS pointer files via media.githubusercontent.com!
        if data.startswith(b"version https://git-lfs.github.com") and "raw.githubusercontent.com/" in url:
            lfs_url = url.replace("https://raw.githubusercontent.com/", "https://media.githubusercontent.com/media/", 1)
            r2 = httpx.get(lfs_url, headers={"User-Agent": UA}, follow_redirects=True, timeout=28)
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
    """Query live nasa/NASA-3D-Resources tree (supports both normal and Git-LFS .glb files)."""
    global _LIVE_NASA_TREE_CACHE
    if _LIVE_NASA_TREE_CACHE is not None:
        return _LIVE_NASA_TREE_CACHE
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    gh_tok = (os.getenv("GITHUB_TOKEN") or "").strip()
    if gh_tok:
        headers["Authorization"] = f"Bearer {gh_tok}"
    found: List[Tuple[str, str]] = []
    try:
        r = httpx.get(
            "https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/master?recursive=1",
            headers=headers,
            timeout=14,
        )
        if r.status_code == 200:
            for item in (r.json().get("tree") or []):
                path = str(item.get("path") or "")
                sz = int(item.get("size") or 0)
                if path.lower().endswith(".glb") and (sz <= MAX_GLB_BYTES):
                    enc = quote(path, safe="/")
                    url = f"https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/{enc}"
                    found.append((path.lower(), url))
    except Exception:
        pass
    _LIVE_NASA_TREE_CACHE = found
    return found


def fetch_real_glb_model(
    query_text: str,
    beat_id: int,
    media_dir: Path,
    used_model_ids: Set[str],
) -> Tuple[Optional[str], str]:
    """Match and download a unique, verified real `.glb` 3D model staged for Remotion R3F."""
    q_low = (query_text or "").lower()
    tokens = set(re.findall(r"[a-z0-9]+", q_low))

    PUBLIC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"beat_{beat_id:02d}_model.glb"
    pub_path = PUBLIC_MODELS_DIR / fname
    local_copy = media_dir / fname
    fail_notes: List[str] = []

    def _finalize(tag: str) -> Tuple[str, str]:
        try:
            local_copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pub_path, local_copy)
        except Exception:
            pass
        return f"v9_models/{fname}", tag

    # 1. Live NASA-3D-Resources matching for space/science topics (exact real paths + auto-LFS!)
    space_hints = {"nasa", "space", "hubble", "jwst", "webb", "telescope", "supernova", "galaxy", "planet", "rocket", "moon", "mars", "orbit", "meteor", "asteroid", "satellite", "voyager", "iss", "saturn", "cosmos", "star"}
    if tokens & space_hints:
        nasa_tree = _discover_live_nasa_glbs()
        nasa_hits: List[Tuple[int, str, str]] = []
        for path_low, url in nasa_tree:
            if url in used_model_ids:
                continue
            sc = sum(2 for tk in tokens if len(tk) > 3 and tk in path_low)
            if sc == 0 and any(k in path_low for k in ("hubble", "webb", "voyager", "cassini", "ingenuity", "iss", "bennu")):
                sc = 1
            if sc > 0:
                nasa_hits.append((sc, path_low, url))
        nasa_hits.sort(key=lambda x: x[0], reverse=True)
        for _, path_low, url in nasa_hits[:4]:
            ok, why = _download_glb(url, pub_path)
            if ok:
                used_model_ids.add(url)
                return _finalize(f"v914_nasa_glb({Path(path_low).stem[:24]},{why})")
            fail_notes.append(f"nasa:{Path(path_low).stem[:14]}={why}")

    # 2. Score all unused curated Khronos & Three.js binary GLBs and iterate cleanly (never retry failed!)
    scored: List[Tuple[int, Dict]] = []
    for entry in CURATED_GLB_CATALOG:
        if entry["id"] in used_model_ids:
            continue
        score = 0
        for tg in entry["tags"]:
            if tg in q_low:
                score += 3 if " " in tg else 2
            elif tg in tokens:
                score += 2
        scored.append((score, entry))
    scored.sort(key=lambda x: x[0], reverse=True)

    for _, entry in scored:
        ok, why = _download_glb(entry["url"], pub_path)
        if ok:
            used_model_ids.add(entry["id"])
            return _finalize(f"v914_glb({entry['id']},{why})")
        fail_notes.append(f"{entry['id']}={why}")

    return None, "glb_unavailable:" + ";".join(fail_notes[-4:])