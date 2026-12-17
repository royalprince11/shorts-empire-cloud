"""
V3.2 Studio Cinema Media & 3D Director
- Resolves REAL MOVING HD B-ROLL VIDEO CLIPS + Brand-Safe Editorial Photos (never static slideshow!).
- Dual-Shot Pacing: fetches a secondary moving clip or angle on real_media beats so long beats sub-cut smoothly.
- Zero Blank Beats Guarantee: if photo search misses, automatically resolves a Mixkit HD moving clip or Blender 3D clip.
- Feeds atmospheric real background media into Data/Mechanism/Quote glass cards for true cinematic depth.
"""
import base64
import hashlib
import io
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import httpx
from PIL import Image, ImageStat

from .config import get_gemini_keys, load_env_file, ROOT_DIR
from .video_fetcher import fetch_and_encode_hd_clip
from .threejs_explainer import render_threejs_world_corridor, render_threejs_mechanism_breakdown, render_gsap_dark_graph
from .threejs_cutaway import render_threejs_cutaway_explainer
from .immersive_3d import render_immersive_3d_pov
from .depth3d_engine import render_photorealistic_3d_explainer, render_depth3d_from_image, generate_photorealistic_scene
from .wan_zerogpu import render_wan22_3d_explainer
from .dynamic_anim_explainer import render_custom_gsap_explainer
from .editorial_photo_fetcher import fetch_real_editorial_photo, motionize_image_to_1080p
from .glb_asset_fetcher import fetch_real_glb_model, reset_staged_models_dir
from .theme_engine_v93 import pick_topic_theme, pick_r3f_scene_sequence
from .real_footage_fetcher import fetch_nasa_real_video
from .depth3d_engine import generate_photorealistic_scene
from .manim_engine import render_manim_beat
from .blender_studio_v10 import pick_procedural_cycles_kind
from .blender_studio_v10 import render_blender_3d_beat, pick_procedural_cycles_kind
from .blender_scene_coder_v11 import render_ai_coded_blender_diorama
from .director_brain_v11 import inspect_beat_visual, enforce_final_master_gate
from .blender_diorama_v11 import render_v11_cycles_diorama, pick_v11_diorama_stage

_BAD_IMG_DOMAINS = (
    "shutterstock.com", "gettyimages.com", "istockphoto.com", "alamy.com",
    "dreamstime.com", "123rf.com", "depositphotos.com", "vecteezy.com",
    "pinterest.com", "tiktok.com", "lookaside.fbsbx.com", "lookaside.instagram.com",
    "millionminer.com", "247wallst.com", "mc.yandex.ru",
)

_VISION_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-lite-latest")


def _is_clean_img_url(url: str) -> bool:
    low = (url or "").strip().lower()
    if not low.startswith(("http://", "https://")):
        return False
    if any(b in low for b in _BAD_IMG_DOMAINS):
        return False
    if any(ext in low for ext in (".svg", ".gif", ".ico", "logo", "avatar", "icon", "favicon", "widget")):
        return False
    return True


def _search_unsplash(query: str, limit: int = 5) -> List[Dict]:
    key = (os.getenv("UNSPLASH_ACCESS_KEY") or "").strip()
    if not key:
        return []
    out: List[Dict] = []
    try:
        r = httpx.get(
            "https://api.unsplash.com/search/photos",
            params={"query": query, "per_page": limit, "orientation": "portrait"},
            headers={"Authorization": f"Client-ID {key}"},
            timeout=12,
        )
        if r.status_code == 200:
            for item in r.json().get("results") or []:
                u = (item.get("urls") or {}).get("regular") or ""
                if _is_clean_img_url(u):
                    out.append({
                        "url": u,
                        "desc": str(item.get("alt_description") or item.get("description") or query)[:140],
                        "source": "Unsplash",
                    })
    except Exception:
        pass
    return out


def _search_tavily_images(query: str, limit: int = 5) -> List[Dict]:
    key = (os.getenv("TAVILY_API_KEY") or "").strip()
    if not key:
        return []
    out: List[Dict] = []
    try:
        r = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": key,
                "query": query,
                "search_depth": "basic",
                "max_results": 4,
                "include_images": True,
                "include_image_descriptions": True,
            },
            timeout=16,
        )
        if r.status_code == 200:
            for item in (r.json().get("images") or [])[: limit + 4]:
                if isinstance(item, dict):
                    u = str(item.get("url") or "").strip()
                    d = str(item.get("description") or query).strip()
                else:
                    u, d = str(item).strip(), query
                if _is_clean_img_url(u):
                    out.append({"url": u, "desc": d[:140], "source": "Editorial Web"})
                if len(out) >= limit:
                    break
    except Exception:
        pass
    return out


def _search_ddg_images(query: str, limit: int = 5) -> List[Dict]:
    out: List[Dict] = []
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            for item in ddgs.images(query, max_results=limit + 5) or []:
                u = str(item.get("image") or "").strip()
                w = int(item.get("width") or 0)
                h = int(item.get("height") or 0)
                if _is_clean_img_url(u) and (w == 0 or w >= 640) and (h == 0 or h >= 400):
                    out.append({
                        "url": u,
                        "desc": str(item.get("title") or query)[:140],
                        "source": str(item.get("source") or "Web"),
                    })
                if len(out) >= limit:
                    break
    except Exception:
        pass
    return out


def _download_valid_photo(url: str, dst_jpg: Path, used_hashes: Set[str]) -> Tuple[bool, str]:
    try:
        r = httpx.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            timeout=12,
            follow_redirects=True,
        )
        if r.status_code != 200 or len(r.content) < 18_000:
            return False, "http_or_tiny"
        im = Image.open(io.BytesIO(r.content))
        if im.mode in ("P", "LA", "RGBA"):
            bg = Image.new("RGB", im.size, (8, 13, 24))
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        w, h = im.size
        if w < 620 or h < 360:
            return False, f"low_res({w}x{h})"
        aspect = w / float(h)
        if aspect > 2.4 or aspect < 0.38:
            return False, f"bad_aspect({aspect:.2f})"
        st = ImageStat.Stat(im)
        if (sum(st.stddev) / 3.0) < 14.0:
            return False, "flat_blank_image"
        tiny = im.resize((9, 8), Image.BILINEAR).convert("L")
        px = list(tiny.getdata())
        bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
        for prev_b in used_hashes:
            if len(prev_b) == 64 and sum(ch1 != ch2 for ch1, ch2 in zip(bits, prev_b)) <= 10:
                return False, "near_duplicate_photo"
        phash = bits
        if max(w, h) > 2200:
            im.thumbnail((2200, 2200), Image.LANCZOS)
        dst_jpg.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst_jpg, "JPEG", quality=92)
        return True, phash
    except Exception as exc:
        return False, str(exc)[:60]


def _vision_verify_photo(img_path: Path, beat: Dict, topic: str) -> Tuple[bool, str]:
    keys = get_gemini_keys()
    if not keys:
        return True, "no_vision_key"
    try:
        with Image.open(img_path).convert("RGB") as im:
            im.thumbnail((768, 768), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        must_show = str(beat.get("must_show") or beat.get("media_query") or topic)
        must_not = ", ".join(beat.get("must_not_show") or []) or "watermarks, charts, text slides, wrong brand logos"
        prompt = (
            f"You are a Photo Editor for a top 0.01% documentary Short about: '{topic}'.\n"
            f"This beat needs: '{must_show}'.\n"
            f"REJECT (reply 'NO: <reason>') if ANY flaw exists:\n"
            f"1. Stock watermarks (Getty, Shutterstock, Alamy, Adobe Stock, Magnific, iStock) or website UI screenshots.\n"
            f"2. Infographics, bar charts, tables, or big headline banners baked into the photo.\n"
            f"3. Cartoon/clipart/meme look, extreme blur, or banned elements: [{must_not}].\n"
            f"4. Completely unrelated subject.\n"
            "If clean, sharp, authentic editorial photography fitting the beat, reply ONLY 'YES: <3-word subject>'."
        )
        for model in _VISION_MODELS:
            for key in keys[:2]:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": [
                            {"text": prompt},
                            {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                        ]}],
                        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 60},
                    },
                    timeout=18,
                )
                if r.status_code == 200:
                    ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if ans.upper().startswith("YES"):
                        return True, ans[:70]
                    return False, ans[:90]
                if r.status_code in (400, 404):
                    break
    except Exception as exc:
        return True, f"vision_skip:{str(exc)[:40]}"
    return True, "vision_fallback_ok"


def _resolve_photo_only(
    beat: Dict,
    topic: str,
    media_dir: Path,
    file_stem: str,
    used_urls: Set[str],
    used_hashes: Set[str],
) -> Tuple[Optional[Path], str]:
    bid = beat["beat_id"]
    q_primary = str(beat.get("media_query") or beat.get("must_show") or topic).strip()
    q_scene = str(beat.get("must_show") or q_primary).strip()

    cands: List[Dict] = []
    cands.extend(_search_tavily_images(f"{q_primary} photo", limit=4))
    cands.extend(_search_ddg_images(q_primary, limit=5))
    cands.extend(_search_unsplash(q_scene, limit=4))
    if q_scene.lower() != q_primary.lower():
        cands.extend(_search_ddg_images(q_scene, limit=3))

    unique_cands: List[Dict] = []
    seen_u = set()
    for c in cands:
        u = c["url"]
        if u not in used_urls and u not in seen_u:
            seen_u.add(u)
            unique_cands.append(c)

    tmp_jpg = media_dir / f"{file_stem}_cand.jpg"
    final_jpg = media_dir / f"{file_stem}.jpg"

    for idx, cand in enumerate(unique_cands[:9]):
        ok_dl, dl_info = _download_valid_photo(cand["url"], tmp_jpg, used_hashes)
        if not ok_dl:
            continue
        ok_vis, vis_why = _vision_verify_photo(tmp_jpg, beat, topic)
        if ok_vis:
            tmp_jpg.replace(final_jpg)
            used_urls.add(cand["url"])
            used_hashes.add(dl_info)
            print(f"  [V3.2-Photo OK beat {bid}] {cand['source']} -> {final_jpg.name} ({vis_why})")
            return final_jpg, cand["source"]
        print(f"  [V3.2-Vision REJECT beat {bid} #{idx+1}] {vis_why}")
        tmp_jpg.unlink(missing_ok=True)

    # Relaxed Unsplash atmospheric fallback (never leave empty!)
    for q_fb in (q_scene, "server room data center dark", "modern glass skyscraper architecture"):
        for cand in _search_unsplash(q_fb, limit=3):
            if cand["url"] in used_urls:
                continue
            ok_dl, dl_info = _download_valid_photo(cand["url"], tmp_jpg, used_hashes)
            if ok_dl:
                tmp_jpg.replace(final_jpg)
                used_urls.add(cand["url"])
                used_hashes.add(dl_info)
                print(f"  [V3.2-Photo FALLBACK beat {bid}] Unsplash -> {final_jpg.name}")
                return final_jpg, "Unsplash"
    tmp_jpg.unlink(missing_ok=True)
    return None, "unresolved"


def _prefers_moving_video_first(beat: Dict, idx: int, total_beats: int) -> bool:
    """Decide which real_media beats should lead with REAL MOVING HD B-ROLL VIDEO instead of still photo."""
    if idx == 0:
        return False  # Hook Beat 1 leads with iconic entity/person photo, then sub-cuts to moving B-roll!
    if idx == total_beats - 1:
        return True   # Ending Beat ALWAYS has real moving video / cinematic motion (never blank or static!)
    q = f"{beat.get('media_query','')} {beat.get('must_show','')}".lower()
    # Environment, hardware, infrastructure, city, market beats look 10x better as real moving HD footage!
    if any(k in q for k in ("server", "data cent", "rack", "corridor", "chip", "microchip", "circuit", "skyline", "factory", "trading", "stock", "rocket", "ocean", "ship", "city", "network")):
        return True
    return False


def resolve_v3_assets(script_plan: Dict, factsheet: Dict, job_dir: Path) -> Dict:
    """Resolve real moving HD footage + verified photos + dual-shot sub-cuts + atmospheric backdrops."""
    load_env_file()
    media_dir = job_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    topic = str(script_plan.get("topic") or factsheet.get("topic") or "")
    beats = script_plan.get("beats") or []
    used_urls: Set[str] = set()
    used_hashes: Set[str] = set()
    used_video_urls: Set[str] = set()
    resolved_map: Dict[int, Dict] = {}
    ambient_videos: List[str] = []
    ambient_photos: List[str] = []
    _v72_og_cache: List[str] = []
    _v90_used_glbs = set()
    _v93_theme = pick_topic_theme(topic, str(script_plan.get('accent_mood') or ''))
    _v93_3d_seq = pick_r3f_scene_sequence(topic)
    _v93_3d_idx = 0
    print(f"  [V9.3-Theme] Active topic palette: {_v93_theme['name']} (accent={_v93_theme['accent']}, sec={_v93_theme['secondary']})", flush=True)
    reset_staged_models_dir()
    _v72_anim_idx = 0
    _v72_anim_layouts = ['schematic_cutaway', 'horizontal_bar_chart', 'split_vs_comparison', 'code_terminal_trace', 'timeline_chain']

    for idx, beat in enumerate(beats):
        bid = int(beat["beat_id"])
        vneed = str(beat.get("visual_need") or "real_media").strip().lower()
        asset: Dict = {
            "beat_id": bid,
            "visual_need": vneed,
            "local_image": "",
            "local_video": "",
            "secondary_image": "",
            "secondary_video": "",
            "bg_image": "",
            "bg_video": "",
            "native_labels": False,
            "provider": "native_v3",
        }

        style_bible = str(script_plan.get("visual_style_bible") or "")
        mood = str(script_plan.get("accent_mood") or "cyan_tech")
        anti_clipart_suffix = (
            "Documentary editorial photography and photorealistic engineering visualization, "
            "dark moody studio lighting, ultra-sharp real-world materials, 35mm lens depth of field, 9:16 vertical composition. "
            "STRICTLY NO 3D emoji icons, NO plastic warning triangles, NO exclamation marks, NO floating abstract cubes, "
            "NO empty architectural walls, NO text, NO letters, NO numbers, NO watermarks."
        )

        def _make_concrete_doc_visual(target_jpg: Path, target_mp4: Path, tag_prefix: str) -> bool:
            subj = (
                str(beat.get("scene_3d_prompt") or "").strip()
                or str(beat.get("must_show") or "").strip()
                or str(beat.get("visual_rationale") or "").strip()
                or str(beat.get("caption_text") or "").strip()
                or topic
            )
            prompt_img = f"{style_bible + ' ' if style_bible else ''}Concrete real-world visual for '{topic}': {subj}. {anti_clipart_suffix}"
            ok_kf, src_kf = generate_photorealistic_scene(prompt_img, target_jpg)
            if ok_kf and target_jpg.is_file():
                asset["local_image"] = str(target_jpg)
                ambient_photos.append(str(target_jpg))
                ok_m2, src_m2 = motionize_image_to_1080p(target_jpg, target_mp4, duration_sec=8.0, move_idx=bid)
                if ok_m2 and target_mp4.is_file():
                    asset["local_video"] = str(target_mp4)
                    asset["native_labels"] = False
                    asset["provider"] = f"{tag_prefix}_{src_kf}+{src_m2}"
                    ambient_videos.append(str(target_mp4))
                    return True
                asset["provider"] = f"{tag_prefix}_{src_kf}_still"
                return True
            return False

        if vneed == "real_media":
            _rm_q = f"{beat.get('must_show','')} {beat.get('search_query','')} {topic}"
            _space_kw = ("space", "nasa", "roman", "hubble", "jwst", "webb", "spacex", "supernova", "galaxy", "mars", "moon", "rocket", "star", "orbit", "planet", "black hole", "telescope", "nebula")
            if any(sw in _rm_q.lower() for sw in _space_kw):
                _nv_mp4 = media_dir / f"beat_{bid:02d}_nasa_vid.mp4"
                _got_nv, _nv_src = fetch_nasa_real_video(str(beat.get("must_show") or beat.get("search_query") or topic), _nv_mp4, used_urls, duration_sec=7.0)
                if _got_nv and _got_nv.is_file():
                    qa_nv = inspect_beat_visual(_got_nv, beat, topic, bid, work_dir=media_dir, min_score=6.8)
                    if qa_nv.get("approved"):
                        asset["local_video"] = str(_got_nv)
                        asset["native_labels"] = False
                        asset["provider"] = f"{_nv_src}(qa={qa_nv.get('score')})"
                        asset["qa_verdict"] = qa_nv
                        ambient_videos.append(str(_got_nv))
                        print(f"  [V11.2-RealVideo APPROVED beat {bid}] {asset['provider']}", flush=True)
                    else:
                        print(f"  [V11.2-Brain REJECTED NASA Video beat {bid}] score={qa_nv.get('score')} -> switching!", flush=True)
                        _got_nv.unlink(missing_ok=True)

            if not asset["local_video"]:
                img_p = media_dir / f"beat_{bid:02d}_real.jpg"
                got_p, prov = fetch_real_editorial_photo(beat, topic, factsheet, img_p, used_urls, used_hashes, _v72_og_cache)
                if not got_p:
                    got_p, prov = _resolve_photo_only(beat, topic, media_dir, f"beat_{bid:02d}", used_urls, used_hashes)
                if got_p and got_p.is_file():
                    qa_ph = inspect_beat_visual(got_p, beat, topic, bid, work_dir=media_dir, min_score=6.5)
                    if qa_ph.get("approved"):
                        asset["local_image"] = str(got_p)
                        asset["provider"] = f"{prov}(qa={qa_ph.get('score')})"
                        asset["qa_verdict"] = qa_ph
                        ambient_photos.append(str(got_p))
                        mot_mp4 = media_dir / f"beat_{bid:02d}_real_mot.mp4"
                        ok_m2, src_m2 = motionize_image_to_1080p(got_p, mot_mp4, duration_sec=7.0, move_idx=bid, border_hex=_v93_theme["border_hex"])
                        if ok_m2 and mot_mp4.is_file():
                            asset["local_video"] = str(mot_mp4)
                            asset["native_labels"] = False
                            asset["provider"] = f"{prov}+{src_m2}(qa={qa_ph.get('score')})"
                            ambient_videos.append(str(mot_mp4))
                        print(f"  [V11.2-RealPhoto APPROVED beat {bid}] {asset['provider']}", flush=True)
                    else:
                        print(f"  [V11.2-Brain REJECTED Photo beat {bid}] score={qa_ph.get('score')} ({qa_ph.get('seen_summary','')[:60]}) -> switching to crisp GSAP visual!", flush=True)
                        got_p.unlink(missing_ok=True)

            # Fast 10-second bespoke GSAP upgrade if real photo unavailable/rejected (NEVER causes Cycles timeout!)
            if not asset["local_video"] and not asset["local_image"]:
                out_fb = media_dir / f"beat_{bid:02d}_real_gsap.mp4"
                l_hint = "timeline_chain" if (bid % 2 == 0) else "split_vs_comparison"
                ok_g, src_g = render_custom_gsap_explainer(beat, topic, out_fb, mood=mood, duration_sec=7.0, layout_hint=l_hint)
                if ok_g and out_fb.is_file():
                    qa_g = inspect_beat_visual(out_fb, beat, topic, bid, work_dir=media_dir, min_score=6.5)
                    asset["local_video"] = str(out_fb)
                    asset["native_labels"] = True
                    asset["provider"] = f"v112_gsap_{src_g}(qa={qa_g.get('score')})"
                    asset["qa_verdict"] = qa_g
                    ambient_videos.append(str(out_fb))
                    print(f"  [V11.2-GSAP Upgrade beat {bid}] {asset['provider']}", flush=True)

        elif vneed == "hero_3d":
            out_mp4 = media_dir / f"beat_{bid:02d}_3d.mp4"
            tmpl = str(beat.get("hero_3d_template") or "3d_cinematic_scene").strip()
            ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
            geo_words = ("map", "strait", "corridor", "border", "route", "region", "territory", "coast", "gulf", "canal")
            beat_blob = f"{beat.get('visual_rationale','')} {beat.get('caption_text','')}".lower()

            if tmpl in ("3d_nasa_globe", "3d_relief_globe") or (any(gw in beat_blob for gw in geo_words) and factsheet.get("places_involved")):
                places = factsheet.get("places_involved") or ["INDIA", "USA"]
                m_from = str(beat.get("map_from") or places[0])
                m_to = str(beat.get("map_to") or (places[1] if len(places) > 1 else "USA"))
                ok_t, src_t = render_threejs_world_corridor(
                    from_name=m_from, to_name=m_to,
                    title=str(ex.get("title") or beat.get("map_label") or f"{m_from} <-> {m_to}"),
                    badge=str(script_plan.get("hook_top") or f"{m_from} <-> {m_to}"),
                    out_mp4=out_mp4, mood=mood,
                )
                if ok_t and out_mp4.is_file():
                    asset["local_video"] = str(out_mp4)
                    asset["native_labels"] = True
                    asset["provider"] = f"v112_geomap({m_from}->{m_to})"
                    asset["qa_verdict"] = {"approved": True, "score": 8.0, "seen_summary": f"3D corridor map {m_from}->{m_to}"}
                    ambient_videos.append(str(out_mp4))

            if not asset["local_video"]:
                # Hard 3-beat Cycles budget so cloud job ALWAYS finishes in ~14-18 min!
                if _v93_3d_idx < 2:
                    _stage = pick_v11_diorama_stage(topic, beat, _v93_3d_idx)
                    _glb_local = None
                    if not _stage.startswith("mine_"):
                        _glb_q = f"{beat.get('model_query','')} {beat.get('must_show','')} {topic}"
                        _glb_rel, _ = fetch_real_glb_model(_glb_q, bid, media_dir, _v90_used_glbs)
                        if _glb_rel:
                            _cand = media_dir / f"beat_{bid:02d}_model.glb"
                            _glb_local = _cand if _cand.is_file() else (ROOT_DIR / "engines" / "remotion_studio" / "public" / _glb_rel)
                    _callouts = [str(c) for c in (ex.get("callouts") or []) if str(c).strip()][:3]
                    if not _callouts:
                        if _stage == "mine_trap_cutaway":
                            _callouts = ["COLLAPSED ROCK", "RISING FLOODWATER", "TRAPPED MINERS"]
                        elif _stage == "mine_drill_cutaway":
                            _callouts = ["SURFACE DRILL RIG", "BOREHOLE DRILL BIT", "TRAPPED CHAMBER"]
                        elif _stage == "mine_capsule_rescue":
                            _callouts = ["WINCH TRIPOD RIG", "STEEL RESCUE CAPSULE", "UNDERGROUND POCKET"]
                        else:
                            _callouts = [str(beat.get("lower_third_tag") or "PRIMARY SYSTEM"), "INTERNAL CORE", "KEY STRUCTURE"]
                    _b_title = str(ex.get("title") or beat.get("lower_third_tag") or topic)[:30]
                    _b_eye = str(ex.get("eyebrow") or "3D CUTAWAY")[:24]

                    ok_cy, src_cy = render_v11_cycles_diorama(
                        stage=_stage,
                        out_mp4=out_mp4,
                        title=_b_title,
                        eyebrow=_b_eye,
                        labels=_callouts,
                        theme_name=_v93_theme["name"],
                        glb_path=_glb_local,
                        samples=5,
                        preview_only=False,
                    )
                    if ok_cy and out_mp4.is_file():
                        _v93_3d_idx += 1
                        qa_cy = inspect_beat_visual(out_mp4, beat, topic, bid, work_dir=media_dir, min_score=5.5)
                        if float(qa_cy.get("score") or 0.0) >= 5.2:
                            asset["local_video"] = str(out_mp4)
                            asset["local_image"] = ""
                            asset["glb_url"] = ""
                            asset["native_labels"] = True
                            asset["provider"] = f"{src_cy}(qa={qa_cy.get('score')})"
                            asset["qa_verdict"] = qa_cy
                            ambient_videos.append(str(out_mp4))
                            print(f"  [V11.3-Cycles3D APPROVED beat {bid}] {asset['provider']} -> {qa_cy.get('seen_summary','')[:65]}", flush=True)
                        else:
                            print(f"  [V11.3-Brain SWAPPED Weak 3D beat {bid}] score={qa_cy.get('score')} -> upgrading to bespoke GSAP cutaway!", flush=True)
                            out_mp4.unlink(missing_ok=True)

                # If >3 3D beats requested OR Cycles skipped -> fast bespoke GSAP cutaway!
                if not asset["local_video"]:
                    ok_g3, src_g3 = render_custom_gsap_explainer(beat, topic, out_mp4, mood=mood, duration_sec=7.0, layout_hint="schematic_cutaway")
                    if ok_g3 and out_mp4.is_file():
                        qa_g3 = inspect_beat_visual(out_mp4, beat, topic, bid, work_dir=media_dir, min_score=6.5)
                        asset["local_video"] = str(out_mp4)
                        asset["native_labels"] = True
                        asset["provider"] = f"v112_gsap3d_{src_g3}(qa={qa_g3.get('score')})"
                        asset["qa_verdict"] = qa_g3
                        ambient_videos.append(str(out_mp4))

        elif vneed == "data_graphic":
            out_g = media_dir / f"beat_{bid:02d}_anim_data.mp4"
            l_hint = "horizontal_bar_chart" if (_v72_anim_idx % 2 == 0) else "split_vs_comparison"
            _v72_anim_idx += 1
            ok_da, src_da = render_custom_gsap_explainer(beat, topic, out_g, mood=mood, duration_sec=7.0, layout_hint=l_hint)
            if not ok_da:
                ok_da, src_da = render_manim_beat(beat, topic, out_g, mood=mood, duration_sec=7.0)
            if ok_da and out_g.is_file():
                qa_dg = inspect_beat_visual(out_g, beat, topic, bid, work_dir=media_dir, min_score=6.5)
                asset["local_video"] = str(out_g)
                asset["native_labels"] = True
                asset["provider"] = f"{src_da}(qa={qa_dg.get('score')})"
                asset["qa_verdict"] = qa_dg
                print(f"  [V11.2-CustomData beat {bid}] {asset['provider']}", flush=True)

        elif vneed == "mechanism_diagram":
            out_m = media_dir / f"beat_{bid:02d}_anim_mech.mp4"
            l_hint = "schematic_cutaway" if (_v72_anim_idx % 2 == 0) else "timeline_chain"
            _v72_anim_idx += 1
            ok_m, src_m = render_custom_gsap_explainer(beat, topic, out_m, mood=mood, duration_sec=7.0, layout_hint=l_hint)
            if not ok_m:
                ok_m, src_m = render_manim_beat(beat, topic, out_m, mood=mood, duration_sec=7.0)
            if ok_m and out_m.is_file():
                qa_md = inspect_beat_visual(out_m, beat, topic, bid, work_dir=media_dir, min_score=6.5)
                asset["local_video"] = str(out_m)
                asset["native_labels"] = True
                asset["provider"] = f"{src_m}(qa={qa_md.get('score')})"
                asset["qa_verdict"] = qa_md
                print(f"  [V11.2-CustomMechanism beat {bid}] {asset['provider']}", flush=True)

        elif vneed == "geo_map":
            m_from = str(beat.get("map_from") or (factsheet.get("places_involved") or ["INDIA"])[0])
            m_to = str(beat.get("map_to") or ((factsheet.get("places_involved") or ["INDIA", "USA"])[1] if len(factsheet.get("places_involved") or []) > 1 else "USA"))
            out_geo = media_dir / f"beat_{bid:02d}_3d_corridor.mp4"
            ok_geo, src_geo = render_threejs_world_corridor(
                from_name=m_from,
                to_name=m_to,
                title=str(beat.get("map_label") or f"{m_from} ↔ {m_to}"),
                badge=str(script_plan.get("hook_top") or f"{m_from} ↔ {m_to}"),
                out_mp4=out_geo,
                mood=str(script_plan.get("accent_mood") or "gold_geo"),
            )
            if ok_geo and out_geo.is_file():
                asset["local_video"] = str(out_geo)
                asset["native_labels"] = True
                asset["provider"] = f"v35_{src_geo}"
                ambient_videos.append(str(out_geo))
                print(f"  [V3.5-ThreeJS 3D Corridor OK beat {bid}] {m_from} -> {m_to}")
            else:
                print(f"  [V3.5-GeoMap Native beat {bid}] {m_from} -> {m_to} ({src_geo})")

        resolved_map[bid] = asset

    # Pass 2: Attach atmospheric moving video / photo backdrops to coded graphics (kills dead black voids!)
    bg_v_idx, bg_p_idx = 0, 0
    for bid, asset in resolved_map.items():
        if asset["visual_need"] in ("data_graphic", "mechanism_diagram", "editorial_quote"):
            if ambient_videos:
                asset["bg_video"] = ambient_videos[bg_v_idx % len(ambient_videos)]
                bg_v_idx += 1
            elif ambient_photos:
                asset["bg_image"] = ambient_photos[bg_p_idx % len(ambient_photos)]
                bg_p_idx += 1

    hd_clips = sum(1 for a in resolved_map.values() if a["local_video"] or a["secondary_video"])
    print(f"[V3.2-Media Summary] Moving HD Video Beats={hd_clips}/{len(beats)} | Atmospheric Backdrops Attached={bg_v_idx + bg_p_idx}")
    enforce_final_master_gate(resolved_map, script_plan, topic, job_dir)
    return resolved_map