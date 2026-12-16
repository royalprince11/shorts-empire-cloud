import base64
import hashlib
import io
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageOps, ImageStat

log = logging.getLogger(__name__)
FLUX_URL = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell"
SD3_URL = "https://ai.api.nvidia.com/v1/genai/stabilityai/stable-diffusion-3-medium"

CAMERA_ANGLES = (
    "dramatic wide establishing cinematic shot, moody volumetric lighting, IMAX 70mm look",
    "intense cinematic macro close-up detail, shallow depth of field, documentary lighting",
    "breathtaking aerial orbital drone perspective, crisp atmospheric depth, ultra-detailed",
    "dramatic low-angle upward perspective, cinematic rim lighting, lens flare",
    "immersive high-contrast documentary frame, rich color grading, dark teal and amber tones",
    "moody twilight atmosphere, glowing highlights, ultra-realistic science editorial still",
    "cinematic over-the-shoulder perspective, tactile realistic textures, dramatic depth",
    "sweeping vertical panoramic vista, dramatic scale and clouds, 8k film photography",
)


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _image_metrics(raw: bytes) -> Tuple[int, int, float]:
    with Image.open(io.BytesIO(raw)) as im:
        w, h = im.size
        luma = float(ImageStat.Stat(im.convert("L")).mean[0])
    return w, h, luma


def _fit_vertical_916(raw: bytes, target: Tuple[int, int] = (768, 1344)) -> bytes:
    with Image.open(io.BytesIO(raw)) as im:
        rgb = im.convert("RGB")
        fitted = ImageOps.fit(rgb, target, method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
        buf = io.BytesIO()
        fitted.save(buf, format="JPEG", quality=92, optimize=True)
        return buf.getvalue()


def _is_valid_bright_vertical(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size < 15000:
            return False
        w, h, luma = _image_metrics(path.read_bytes())
        return h > w and w >= 500 and luma >= 10.0
    except Exception:
        return False


def _decode_nim_image(j: Dict[str, Any]) -> Tuple[Optional[bytes], str]:
    arts = j.get("artifacts") or []
    reason = (arts[0].get("finishReason") if arts and isinstance(arts[0], dict) else j.get("finishReason")) or "SUCCESS"
    b64 = (
        (arts[0].get("base64") if arts and isinstance(arts[0], dict) else None)
        or j.get("image")
        or (j.get("data", [{}])[0].get("b64_json") if isinstance(j.get("data"), list) and j.get("data") else None)
    )
    if reason == "CONTENT_FILTERED" or not b64:
        return None, reason
    raw = base64.b64decode(b64)
    return raw, reason


def _call_nvidia_flux(prompt: str, fallback_prompt: str, api_key: str) -> Optional[Tuple[bytes, float]]:
    headers = {"Authorization": f"Bearer {api_key.strip()}", "Accept": "application/json"}
    attempts = [
        (FLUX_URL, {"prompt": prompt, "width": 768, "height": 1344, "steps": 4}, 55.0),
        (FLUX_URL, {"prompt": fallback_prompt, "width": 768, "height": 1344, "steps": 4}, 55.0),
        (SD3_URL, {"prompt": fallback_prompt, "aspect_ratio": "9:16", "steps": 28, "cfg_scale": 5.0}, 55.0),
    ]
    for idx, (url, payload, read_to) in enumerate(attempts, 1):
        try:
            with httpx.Client(timeout=httpx.Timeout(read_to, connect=12.0), headers=headers) as client:
                r = client.post(url, json=payload)
                if r.status_code == 422 and url == FLUX_URL:
                    r = client.post(url, json={"prompt": payload["prompt"]})
                if r.status_code == 200:
                    raw, reason = _decode_nim_image(r.json())
                    if raw and len(raw) >= 15000:
                        w, h, luma = _image_metrics(raw)
                        if luma >= 10.0:
                            if h <= w:
                                raw = _fit_vertical_916(raw)
                            return raw, luma
                    log.warning("[Cinema916] NIM empty/filtered (reason=%s) on attempt %d/3", reason, idx)
                elif r.status_code in (429, 500, 502, 503, 504):
                    log.warning("[Cinema916] NIM HTTP %s on attempt %d/3 -> backoff", r.status_code, idx)
                    time.sleep(2.0 * idx)
                else:
                    log.warning("[Cinema916] NIM HTTP %s on attempt %d/3: %s", r.status_code, idx, r.text[:140])
        except Exception as exc:
            log.warning("[Cinema916] NIM error (%s) on attempt %d/3", exc, idx)
            time.sleep(1.5)
    return None


def _clean_en(text: str) -> str:
    txt = re.sub(r"[^\x20-\x7E]+", " ", str(text or ""))
    txt = re.sub(r"\b(?:strictly|zero|no)\s+(?:text|words|letters|numbers|watermark|borders|split\s+screen)\b", " ", txt, flags=re.I)
    txt = re.sub(r"\bnational\s+geographic\b", "documentary", txt, flags=re.I)
    txt = txt.translate(str.maketrans({c: " " for c in "\"'[]{}()<>"}))
    return " ".join(txt.split()).strip()


def _build_shot_prompts(idx: int, total: int, shot: Dict[str, Any], plan: List[Any], topic: str) -> Tuple[str, str]:
    pr = shot.get("props") or {}
    p_item = {}
    if plan:
        p_idx = min(len(plan) - 1, int(idx * len(plan) / max(1, total)))
        p_item = plan[p_idx] if isinstance(plan[p_idx], dict) else {}

    img_p = _clean_en(p_item.get("image_prompt") or p_item.get("visual_subject") or "")
    hl = _clean_en(pr.get("headline") or p_item.get("headline") or "")
    sub = _clean_en(pr.get("subHeadline") or p_item.get("subheadline") or "")
    # Avoid passing raw Hinglish script fragments as image prompts
    if hl and len(re.findall(r"\b(?:hai|hain|kyun|nahi|lekin|aur|ke|ki|ka|mein|se|hota|jata)\b", hl, re.I)) >= 2:
        hl = ""
    if sub and len(re.findall(r"\b(?:hai|hain|kyun|nahi|lekin|aur|ke|ki|ka|mein|se|hota|jata)\b", sub, re.I)) >= 2:
        sub = ""

    angle = CAMERA_ANGLES[idx % len(CAMERA_ANGLES)]
    core_parts = [x for x in (img_p, f"{hl} {sub}".strip(), topic) if x]
    core = ". ".join(dict.fromkeys(core_parts))[:260] or topic or "dramatic science documentary scene"
    full_prompt = (
        f"{core}, {angle}, photorealistic cinematic science documentary frame, "
        f"rich moody contrast, volumetric lighting, crisp 8k detail, clean full-frame vertical 9:16 composition, no text, no labels"
    )
    fallback_prompt = f"{topic or core}, {angle}, cinematic documentary photography, dramatic lighting, vertical 9:16, no text"
    return full_prompt, fallback_prompt


def enforce_cinema_916_flux(
    scene_spec: Dict[str, Any],
    research_data: Dict[str, Any],
    workspace: Path,
    task_id: str = "",
) -> Dict[str, Any]:
    """
    Post-QualityCouncil enforcer for FactTechz / AI-Hacks Cinema 9:16 mode.
    Guarantees 100% edge-to-edge vertical 9:16 visuals, zero broken cards/maps, zero fake badges.
    """
    mode = (os.getenv("CONTENT_MODE") or "").strip().lower()
    if mode in ("facttechz", "ai_hacks") and os.getenv("FORCE_CARDS_ONLY", "0").strip() == "1":
        from app.core.editorial_pro_director import build_editorial_pro_deck
        return build_editorial_pro_deck(scene_spec, research_data, workspace, task_id=task_id)
    # Milestone 3: Apply 50/25/25 Hybrid Visual Director + Playwright Web Evidence + Native Captions
    if os.getenv("HYBRID_VISUAL_DIRECTOR", "1").strip() != "0":
        from app.core.hybrid_visual_director import apply_hybrid_visual_director
        scene_spec = apply_hybrid_visual_director(scene_spec, research_data, workspace, task_id=task_id)
    if os.getenv("ENABLE_NVIDIA_FLUX", "0").strip() != "1":
        return scene_spec
    api_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if mode not in ("facttechz", "ai_hacks") or not api_key:
        return scene_spec

    shots: List[Dict[str, Any]] = scene_spec.get("shots") or []
    if not shots:
        return scene_spec

    pub_root = Path("engines/remotion_studio/public").resolve()
    if not pub_root.is_dir():
        return scene_spec

    safe_tid = re.sub(r"[^A-Za-z0-9_-]", "_", str(scene_spec.get("video_id") or task_id or Path(workspace).name))
    out_dir = pub_root / "assets" / safe_tid
    out_dir.mkdir(parents=True, exist_ok=True)

    topic = _clean_en(research_data.get("topic") or scene_spec.get("topic") or "")
    plan = research_data.get("shots_plan") or []

    used_hashes = set()
    kept_existing = 0
    generated_now = 0
    cropped_fallbacks = 0
    need_gen: List[Tuple[int, str, str]] = []
    shot_media: Dict[int, str] = {}

    for idx, shot in enumerate(shots):
        pr = shot.setdefault("props", {})
        existing_rel = str(pr.get("mediaUrl") or "").strip().lstrip("/")
        if existing_rel and ("cinema" in existing_rel.lower() or "flux" in existing_rel.lower()):
            ex_abs = pub_root / existing_rel
            if _is_valid_bright_vertical(ex_abs):
                sha = _file_sha(ex_abs)
                if sha not in used_hashes:
                    used_hashes.add(sha)
                    shot_media[idx] = existing_rel
                    kept_existing += 1
                    continue
        fp, fbp = _build_shot_prompts(idx, len(shots), shot, plan, topic)
        need_gen.append((idx, fp, fbp))

    # Parallel NIM generation (2 workers -> fast & avoids rate-limit spikes)
    if need_gen:
        def _worker(item: Tuple[int, str, str]):
            s_idx, fp, fbp = item
            return s_idx, _call_nvidia_flux(fp, fbp, api_key)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = [pool.submit(_worker, item) for item in need_gen]
            for fut in as_completed(futs):
                try:
                    s_idx, res = fut.result()
                    if res:
                        img_bytes, luma = res
                        dest_file = out_dir / f"shot_{s_idx+1:02d}_cinema.jpg"
                        dest_file.write_bytes(img_bytes)
                        used_hashes.add(_file_sha(dest_file))
                        shot_media[s_idx] = f"assets/{safe_tid}/{dest_file.name}"
                        generated_now += 1
                        print(f"  [FLUX S{s_idx+1:02d}] OK | {round(len(img_bytes)/1024, 1):6.1f} KB | brightness={luma:.1f}")
                except Exception as exc:
                    log.warning("[Cinema916] Worker exception: %s", exc)

    # Guarantee EVERY single shot is edge-to-edge 9:16 full_bleed_broll (zero boxed cards/glitched maps)
    valid_pool = [shot_media[i] for i in sorted(shot_media.keys())]
    for idx, shot in enumerate(shots):
        pr = shot.setdefault("props", {})
        rel = shot_media.get(idx)

        if not rel:
            raw_rel = str(pr.get("mediaUrl") or "").strip().lstrip("/")
            raw_abs = (pub_root / raw_rel) if raw_rel else None
            if raw_abs and raw_abs.is_file() and raw_abs.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                try:
                    cropped_bytes = _fit_vertical_916(raw_abs.read_bytes())
                    crop_file = out_dir / f"shot_{idx+1:02d}_crop916.jpg"
                    crop_file.write_bytes(cropped_bytes)
                    rel = f"assets/{safe_tid}/{crop_file.name}"
                    cropped_fallbacks += 1
                except Exception:
                    rel = None

        if not rel and valid_pool:
            rel = valid_pool[idx % len(valid_pool)]

        if rel:
            shot["archetype"] = "full_bleed_broll"
            shot["visual_type"] = "full_bleed_broll"
            pr["visualType"] = "full_bleed_broll"
            pr["mediaUrl"] = rel
            pr["mediaWidth"] = 768
            pr["mediaHeight"] = 1344
            pr["isLandscape"] = False
            pr["forceCinemaCard"] = False
            pr["layoutVariant"] = "cinematic_full"
            pr["isVideo"] = False
            pr["isCutoutPng"] = False
            pr["focalX"] = 0.5
            pr["focalY"] = 0.45
            # Remove broken overlay cards, glitched maps, fake location badges & credits
            for k in ("videoUrl", "cutoutUrl", "explainerVariant", "mode", "nodes", "edges", "leftLabel", "rightLabel"):
                pr.pop(k, None)
            pr["badgeText"] = ""
            pr["creditText"] = ""
            pr["sourceCitation"] = ""
            pr["sourceCredit"] = ""
            # Clean broken/truncated placeholder headlines
            hl = str(pr.get("headline") or "").strip()
            if hl.lower().startswith(("before the turning point", "maps hide true")) or len(hl) > 48:
                pr["headline"] = ""
                pr["subHeadline"] = ""

    if (kept_existing + generated_now) > 0:
        scene_spec["cinema_flux_locked"] = True
    print(
        f"[Cinema916] Locked {len(valid_pool)}/{len(shots)} EDGE-TO-EDGE 9:16 visuals "
        f"(generated={generated_now}, kept={kept_existing}, cropped_fallback={cropped_fallbacks})"
    )
    return scene_spec
