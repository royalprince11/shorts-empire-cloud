"""
V9.1 Real 3D .glb Asset Fetcher (0 Paid APIs, 100% GitHub Actions CPU Safe <= 5MB)
- Sources:
  1. `nasa/NASA-3D-Resources` (Hubble, JWST, Mars Rover, ISS, Voyager, Bennu, Cassini)
  2. `mrdoob/three.js` & `KhronosGroup/glTF-Sample-Assets` (Ion Drive, Robot, Helmet, Electronics, Vehicles)
  3. `Poly Haven Open CC0 API` (`api.polyhaven.com/assets?t=models` — thousands of real-world 3D props, 0 API key)
- Strict `<= 5.5 MB` cap + binary `b'glTF'` magic check + non-Draco check so Ubuntu CPU `--gl=swangle` renders fast.
"""
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import httpx

from .config import ROOT_DIR

PUBLIC_MODELS_DIR = ROOT_DIR / "engines" / "remotion_studio" / "public" / "v9_models"
UA = "ShortsEmpireV91-3DFetcher/1.0"
MAX_GLB_BYTES = 5_800_000  # Keeps software WebGL fast on GitHub Actions CPU

CURATED_GLB_CATALOG: List[Dict] = [
    {
        "id": "nasa_hubble",
        "tags": ["hubble", "telescope", "supernova", "star", "galaxy", "space", "cosmos", "observatory", "orbit", "universe", "nebula"],
        "url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Hubble%20Space%20Telescope%20(A)/Hubble.glb",
    },
    {
        "id": "nasa_jwst",
        "tags": ["jwst", "webb", "james webb", "telescope", "infrared", "red dots", "galaxy", "deep field", "cosmos", "space", "mirror"],
        "url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/James%20Webb%20Space%20Telescope%20(B)/James%20Webb%20Space%20Telescope%20(B).glb",
    },
    {
        "id": "nasa_voyager",
        "tags": ["voyager", "probe", "satellite", "deep space", "interstellar", "signal", "radio", "antenna", "nasa", "spacecraft"],
        "url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Voyager%20Probe%20(A)/Voyager%20Probe%20(A).glb",
    },
    {
        "id": "nasa_iss",
        "tags": ["iss", "space station", "orbit", "satellite", "astronaut", "solar", "spacecraft", "earth", "gravity"],
        "url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/International%20Space%20Station%20(ISS)%20(A)/ISS_stationary.glb",
    },
    {
        "id": "nasa_ingenuity",
        "tags": ["drone", "helicopter", "mars", "flight", "rotor", "aerodynamics", "ingenuity", "aircraft", "blade"],
        "url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Ingenuity%20Mars%20Helicopter/Ingenuity_v3.glb",
    },
    {
        "id": "nasa_cassini",
        "tags": ["saturn", "cassini", "rings", "probe", "planet", "jupiter", "gravity", "orbit", "spacecraft", "meteor", "geminid", "asteroid"],
        "url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Cassini%20(A)/Cassini.glb",
    },
    {
        "id": "three_ion_drive",
        "tags": ["engine", "reactor", "core", "turbine", "thruster", "energy", "plasma", "fusion", "quantum", "power", "battery", "machine", "hardware", "chip", "processor"],
        "url": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/PrimaryIonDrive.glb",
    },
    {
        "id": "three_robot",
        "tags": ["ai", "robot", "agent", "automation", "humanoid", "machine", "algorithm", "software", "android", "tech", "future"],
        "url": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/RobotExpressive/RobotExpressive.glb",
    },
    {
        "id": "khronos_damaged_helmet",
        "tags": ["cyber", "security", "hack", "vulnerability", "defense", "armor", "helmet", "military", "war", "apple", "tech", "firmware", "code", "device"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/DamagedHelmet/glTF-Binary/DamagedHelmet.glb",
    },
    {
        "id": "khronos_boombox",
        "tags": ["audio", "sound", "speaker", "tv", "display", "electronics", "consumer", "device", "signal", "radio", "broadcast", "lg", "samsung"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BoomBox/glTF-Binary/BoomBox.glb",
    },
    {
        "id": "khronos_cesium_milk_truck",
        "tags": ["supply", "truck", "transport", "logistics", "delivery", "economy", "trade", "fuel", "oil", "petrol", "price", "market", "business"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CesiumMilkTruck/glTF-Binary/CesiumMilkTruck.glb",
    },
    {
        "id": "khronos_antique_camera",
        "tags": ["camera", "lens", "optics", "sensor", "video", "photo", "capture", "motion", "test", "lab", "rtings", "screen"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/AntiqueCamera/glTF-Binary/AntiqueCamera.glb",
    },
    {
        "id": "khronos_barramundi",
        "tags": ["ocean", "sea", "marine", "underwater", "biology", "fish", "nature", "climate", "water", "deep"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/BarramundiFish/glTF-Binary/BarramundiFish.glb",
    },
    {
        "id": "khronos_lantern",
        "tags": ["mystery", "history", "ancient", "dark", "secret", "discovery", "hidden", "light", "energy"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/Lantern/glTF-Binary/Lantern.glb",
    },
    {
        "id": "khronos_toy_car",
        "tags": ["car", "ev", "tesla", "vehicle", "auto", "motor", "speed", "traffic", "electric", "transport"],
        "url": "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/ToyCar/glTF-Binary/ToyCar.glb",
    },
]

_POLYHAVEN_CACHE: Optional[Dict[str, Dict]] = None


def reset_staged_models_dir() -> Path:
    if PUBLIC_MODELS_DIR.exists():
        shutil.rmtree(PUBLIC_MODELS_DIR, ignore_errors=True)
    PUBLIC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    return PUBLIC_MODELS_DIR


def _is_valid_glb_bytes(data: bytes) -> Tuple[bool, str]:
    if not data or len(data) < 12_000:
        return False, "too_small"
    if len(data) > MAX_GLB_BYTES:
        return False, f"too_large({len(data)//1024}KB)"
    if data[:4] != b"glTF":
        return False, "invalid_glb_magic"
    if b"KHR_draco_mesh_compression" in data[:120_000]:
        return False, "draco_unsupported"
    return True, "valid_glb"


def _download_glb(url: str, out_path: Path) -> Tuple[bool, str]:
    try:
        r = httpx.get(url, headers={"User-Agent": UA}, follow_redirects=True, timeout=22)
        if r.status_code != 200:
            return False, f"http_{r.status_code}"
        ok, why = _is_valid_glb_bytes(r.content)
        if not ok:
            return False, why
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(r.content)
        return True, f"ok({len(r.content)//1024}KB)"
    except Exception as exc:
        return False, f"err:{str(exc)[:55]}"


def _search_polyhaven_glb(tokens: Set[str], used_ids: Set[str], out_path: Path) -> Tuple[bool, str]:
    """Query Poly Haven Open CC0 3D Model API (100% free, 0 API key) for real-world objects."""
    global _POLYHAVEN_CACHE
    try:
        if _POLYHAVEN_CACHE is None:
            r = httpx.get("https://api.polyhaven.com/assets?t=models", headers={"User-Agent": UA}, timeout=12)
            _POLYHAVEN_CACHE = r.json() if r.status_code == 200 and isinstance(r.json(), dict) else {}
        if not _POLYHAVEN_CACHE:
            return False, "polyhaven_empty"
        hits = []
        for aid, meta in _POLYHAVEN_CACHE.items():
            if f"ph_{aid}" in used_ids or not isinstance(meta, dict):
                continue
            blob = " ".join([aid, str(meta.get("name") or ""), " ".join(meta.get("tags") or []), " ".join(meta.get("categories") or [])]).lower()
            sc = sum(1 for tk in tokens if len(tk) > 3 and tk in blob)
            if sc >= 2:
                hits.append((sc, aid))
        hits.sort(reverse=True)
        for _, aid in hits[:3]:
            rf = httpx.get(f"https://api.polyhaven.com/files/{aid}", headers={"User-Agent": UA}, timeout=10)
            if rf.status_code != 200:
                continue
            gltf_info = (rf.json().get("gltf") or {}).get("1k") or {}
            glb_u = ((gltf_info.get("gltf") or {}).get("url") or "")
            if glb_u.lower().endswith(".glb"):
                ok, why = _download_glb(glb_u, out_path)
                if ok:
                    used_ids.add(f"ph_{aid}")
                    return True, f"v91_polyhaven({aid},{why})"
    except Exception:
        pass
    return False, "polyhaven_no_match"


def fetch_real_glb_model(
    query_text: str,
    beat_id: int,
    media_dir: Path,
    used_model_ids: Set[str],
) -> Tuple[Optional[str], str]:
    """Match and download a unique, verified real `.glb` 3D model (<= 5.5MB) staged for Remotion R3F."""
    tokens = set(re.findall(r"[a-z0-9]+", (query_text or "").lower()))
    scored: List[Tuple[int, Dict]] = []
    for entry in CURATED_GLB_CATALOG:
        if entry["id"] in used_model_ids:
            continue
        score = 0
        for tg in entry["tags"]:
            if tg in (query_text or "").lower():
                score += 3 if " " in tg else 2
            elif tg in tokens:
                score += 2
        scored.append((score, entry))
    scored.sort(key=lambda x: x[0], reverse=True)

    PUBLIC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"beat_{beat_id:02d}_model.glb"
    pub_path = PUBLIC_MODELS_DIR / fname
    local_copy = media_dir / fname

    # 1. Top-scoring verified curated GLBs (NASA / Three.js / Khronos)
    for sc, entry in scored[:4]:
        if sc <= 0:
            break
        ok, why = _download_glb(entry["url"], pub_path)
        if ok:
            used_model_ids.add(entry["id"])
            try:
                local_copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(pub_path, local_copy)
            except Exception:
                pass
            return f"v9_models/{fname}", f"v91_glb({entry['id']},{why})"

    # 2. Poly Haven Open CC0 API for real-world non-space objects
    ok_ph, ph_src = _search_polyhaven_glb(tokens, used_model_ids, pub_path)
    if ok_ph:
        return f"v9_models/{fname}", ph_src

    # 3. Clean unused PBR fallback so no hero_3d beat is ever bare
    for _, entry in scored[:3]:
        ok, why = _download_glb(entry["url"], pub_path)
        if ok:
            used_model_ids.add(entry["id"])
            return f"v9_models/{fname}", f"v91_glb_pbr({entry['id']},{why})"

    return None, "glb_unavailable"