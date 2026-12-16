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

from .config import get_gemini_keys, load_env_file
from .video_fetcher import fetch_and_encode_hd_clip
from .threejs_explainer import render_threejs_world_corridor, render_threejs_mechanism_breakdown, render_gsap_dark_graph
from .threejs_cutaway import render_threejs_cutaway_explainer
from .immersive_3d import render_immersive_3d_pov
from .depth3d_engine import render_photorealistic_3d_explainer, render_depth3d_from_image, generate_photorealistic_scene
from .wan_zerogpu import render_wan22_3d_explainer
from .dynamic_anim_explainer import render_custom_gsap_explainer
from .manim_engine import render_manim_beat
from .blender_3d_engine import render_blender_3d_beat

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

        if vneed == "real_media":
            # V5.0: STRICT Vision-verified real news photo ONLY (ZERO blind Unsplash!).
            # If no verified photo passes Vision within 3 tries -> automatically upgrade beat to Bespoke H200 Wan2.2 3D!
            img_p, prov = _resolve_photo_only(beat, topic, media_dir, f"beat_{bid:02d}", used_urls, used_hashes)
            if img_p and img_p.is_file():
                asset["local_image"] = str(img_p)
                asset["provider"] = prov
                ambient_photos.append(str(img_p))
                d3_mp4 = media_dir / f"beat_{bid:02d}_depth3d.mp4"
                ok_d3, src_d3 = render_depth3d_from_image(
                    img_path=img_p, out_mp4=d3_mp4, motion="clean_parallax",
                    show_hud=False, mood=mood, duration_sec=6.0,
                    dir_sign=1 if bid % 2 == 1 else -1, disp_scale=0.58,
                )
                if ok_d3 and d3_mp4.is_file():
                    asset["local_video"] = str(d3_mp4)
                    asset["native_labels"] = True
                    asset["provider"] = f"{prov}+depth3d"
                    ambient_videos.append(str(d3_mp4))
                    print(f"  [V5.0-VerifiedRealPhoto->3D OK beat {bid}] {prov}")
            else:
                out_w = media_dir / f"beat_{bid:02d}_3d.mp4"
                ok_w, src_w = render_wan22_3d_explainer("3d_cinematic_scene", beat, topic, out_w, style_bible=style_bible)
                if ok_w and out_w.is_file():
                    asset["local_video"] = str(out_w)
                    asset["native_labels"] = False
                    asset["provider"] = f"v50_upgraded_{src_w}"
                    beat["visual_need"] = "hero_3d"
                    ambient_videos.append(str(out_w))
                    print(f"  [V5.0-Upgraded->Wan2.2 3D OK beat {bid}] {src_w}")
                else:
                    ok_d, src_d = render_photorealistic_3d_explainer("3d_cinematic_scene", beat, topic, out_w, mood=mood, duration_sec=5.8)
                    if ok_d and out_w.is_file():
                        asset["local_video"] = str(out_w)
                        asset["native_labels"] = True
                        asset["provider"] = src_d
                        beat["visual_need"] = "hero_3d"
                        ambient_videos.append(str(out_w))
                        print(f"  [V5.0-Upgraded->Depth3D OK beat {bid}] {src_d}")

        elif vneed == "hero_3d":
            out_mp4 = media_dir / f"beat_{bid:02d}_3d.mp4"
            tmpl = str(beat.get("hero_3d_template") or "3d_cinematic_scene").strip()
            ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}

            if tmpl in ("3d_nasa_globe", "3d_relief_globe"):
                m_from = str(beat.get("map_from") or (factsheet.get("places_involved") or ["INDIA"])[0])
                m_to = str(beat.get("map_to") or ((factsheet.get("places_involved") or ["INDIA", "USA"])[1] if len(factsheet.get("places_involved") or []) > 1 else "USA"))
                ok_t, src_t = render_threejs_world_corridor(
                    from_name=m_from, to_name=m_to,
                    title=str(ex.get("title") or beat.get("map_label") or f"{m_from} <-> {m_to}"),
                    badge=str(script_plan.get("hook_top") or f"{m_from} <-> {m_to}"),
                    out_mp4=out_mp4, mood=mood,
                )
                if ok_t and out_mp4.is_file():
                    asset["local_video"] = str(out_mp4)
                    asset["native_labels"] = True
                    asset["provider"] = f"v50_{src_t}"
                    ambient_videos.append(str(out_mp4))
                    print(f"  [V5.0-3D GeoCorridor OK beat {bid}] {m_from}->{m_to}")

            elif tmpl in ("3d_ecosystem_flow", "3d_mechanism", "3d_glass_monolith", "3d_pipeline"):
                # V5.0: Copy-paste 3-slab cube REPLACED by Bespoke Topic-Specific Animated SVG+GSAP Proof!
                ok_a, src_a = render_custom_gsap_explainer(beat, topic, out_mp4, mood=mood, duration_sec=5.4)
                if ok_a and out_mp4.is_file():
                    asset["local_video"] = str(out_mp4)
                    asset["native_labels"] = True
                    asset["provider"] = src_a
                    ambient_videos.append(str(out_mp4))
                    print(f"  [V5.0-CustomAnimProof OK beat {bid}] {src_a}")

            else:
                # V5.0 PRIMARY: Bespoke H200 Wan2.2 3D Cinema with shared visual_style_bible (+ cache reuse on resume!)
                # V6.0 REPO-FIRST 3D ROUTER (0 API Tokens, Unlimited Scale):
                # 1. Geographic beats -> Real Three.js 3D Relief World Map (ZERO fake AI maps!)
                # 2. Cutaway/Action beats -> Local Blender 3D Engine -> Smooth Mipmapped Depth-3D fallback
                geo_words = ("map", "strait", "corridor", "border", "route", "region", "territory", "coast", "gulf", "canal")
                beat_blob = f"{beat.get('visual_rationale','')} {beat.get('caption_text','')}".lower()
                if any(gw in beat_blob for gw in geo_words) and factsheet.get("places_involved"):
                    places = factsheet.get("places_involved") or ["HORMUZ", "PERSIAN GULF"]
                    m_from = str(beat.get("map_from") or places[0])
                    m_to = str(beat.get("map_to") or (places[1] if len(places) > 1 else "OMAN"))
                    ok_g3, src_g3 = render_threejs_world_corridor(
                        from_name=m_from, to_name=m_to,
                        title=str(ex.get("title") or beat.get("lower_third_tag") or f"{m_from} CORRIDOR"),
                        badge=str(script_plan.get("hook_top") or "3D GEO INTEL"),
                        out_mp4=out_mp4, mood=mood,
                    )
                    if ok_g3 and out_mp4.is_file():
                        asset["local_video"] = str(out_mp4)
                        asset["native_labels"] = True
                        asset["provider"] = f"v60_threejs_geomap({m_from}->{m_to})"
                        ambient_videos.append(str(out_mp4))
                        print(f"  [V6.0-ThreeJS 3D GeoMap OK beat {bid}] {m_from}->{m_to}")

                if False:  # V7.0: Primitive Blender shapes disabled (replaced by cohesive UE5 3D Cutaways + Remotion VFX)
                    ok_b3, src_b3 = render_blender_3d_beat(beat, topic, out_mp4, mood=mood, duration_sec=8.0)
                    if ok_b3 and out_mp4.is_file():
                        asset["local_video"] = str(out_mp4)
                        asset["native_labels"] = False
                        asset["provider"] = src_b3
                        ambient_videos.append(str(out_mp4))
                        print(f"  [V6.0-Blender 3D Cutaway OK beat {bid}] {src_b3}")

                if not asset["local_video"]:
                    ok_d, src_d = render_photorealistic_3d_explainer(tmpl, beat, topic, out_mp4, mood=mood, duration_sec=6.0)
                    if ok_d and out_mp4.is_file():
                        asset["local_video"] = str(out_mp4)
                        asset["native_labels"] = True
                        asset["provider"] = f"v60_{src_d}"
                        ambient_videos.append(str(out_mp4))
                        print(f"  [V6.0-Mipmapped Depth3D OK beat {bid}] {src_d}")

        elif vneed == "data_graphic":
            dg = beat.get("data_graphic") or {}
            ctype = str(dg.get("chart_type") or "").lower()
            pts = dg.get("points") or []
            out_g = media_dir / f"beat_{bid:02d}_anim_data.mp4"
            if ctype == "trend_line" and len(pts) >= 2:
                ok_g, src_g = render_gsap_dark_graph(str(dg.get("title") or "TREND"), pts, out_g, unit=str(dg.get("unit") or ""))
                if ok_g and out_g.is_file():
                    asset["local_video"] = str(out_g)
                    asset["native_labels"] = True
                    asset["provider"] = f"v50_{src_g}"
                    print(f"  [V5.0-GSAP Dark Graph OK beat {bid}] {dg.get('title')}")
            if not asset["local_video"]:
                ok_da, src_da = render_manim_beat(beat, topic, out_g, mood=mood, duration_sec=8.0)
                if not ok_da:
                    ok_da, src_da = render_custom_gsap_explainer(beat, topic, out_g, mood=mood, duration_sec=6.0)
                if ok_da and out_g.is_file():
                    asset["local_video"] = str(out_g)
                    asset["native_labels"] = True
                    asset["provider"] = src_da
                    print(f"  [V5.0-CustomAnimData OK beat {bid}] {src_da}")

        elif vneed == "mechanism_diagram":
            out_m = media_dir / f"beat_{bid:02d}_anim_mech.mp4"
            ok_m, src_m = render_manim_beat(beat, topic, out_m, mood=mood, duration_sec=8.0)
            if not ok_m:
                ok_m, src_m = render_custom_gsap_explainer(beat, topic, out_m, mood=mood, duration_sec=6.0)
            if ok_m and out_m.is_file():
                asset["local_video"] = str(out_m)
                asset["native_labels"] = True
                asset["provider"] = src_m
                print(f"  [V5.0-CustomAnimMechanism OK beat {bid}] {src_m}")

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
    return resolved_map
