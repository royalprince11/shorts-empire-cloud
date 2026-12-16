"""
6-Brain Parallel Async Orchestrator (`OrchestratorBrain`).

Coordinates:
- Brain 1 (Showrunner & Router): Classifies topic -> picks 10x10 niche theme ->
  plans 14-18 rapid beats (2.5-4.0s) with zero back-to-back layout repeats ->
  assigns primary + fallback engines per beat from `REPO_REGISTRY`.
- Brain 2 (Storyteller): Conversational Hinglish script refinement & hygiene via
  `ResearchEngine` (zero newsreader clichés, clean currency/decimal normalization).
- Brain 3 (Audio & Alignment): `AudioEngine.narrate_plan` (`edge-tts` + alignment).
- Brain 4 (Web / YT Media): `RealMediaSourcer` (articles, photos, YouTube B-roll,
  OpenCV Haar/saliency focal points, automatic relaxed fallback).
- Brain 5 (GPU 3D Visuals): `KaggleBridge` Flux/LTX + `rembg` 4D cutouts when live;
  instant reroute to Brain 4 if Kaggle GPU is offline or times out.
- Brain 6 (Tactical Maps): `TacticalMapRenderer` Natural Earth 110m GeoJSON clips.

Brains 3, 4, 5, and 6 run simultaneously inside one `asyncio.gather` barrier.
"""
from __future__ import annotations

import asyncio
import copy
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.block_c_t2v import BlockCT2VError, BlockCVideoClient
from app.core.kaggle_bridge import KaggleBridge
from app.core.repo_registry import (
    REPO_REGISTRY,
    check_all_engines,
    select_best_engine_for_beat,
)
from app.core.template_matrix import (
    STRUCTURAL_LAYOUTS,
    TEMPLATE_MATRIX,
    TemplateDirector,
    select_template_for_video,
)

log = logging.getLogger(__name__)

_BEAT_LAYOUT_ROTATION: Tuple[str, ...] = (
    "full_bleed_doc",
    "three_d_explainer",
    "rapid_broll_montage",
    "stat_plaque_focus",
    "tilted_proof_card",
    "tactical_geo_map",
    "four_d_portrait_depth",
    "split_versus",
    "timeline_sequence",
    "before_after_reveal",
)


_BLOCK_A_LAYOUT_ROTATION: Tuple[str, ...] = (
    "full_bleed_doc",
    "rapid_broll_montage",
    "tilted_proof_card",
    "four_d_portrait_depth",
    "stat_plaque_focus",
    "split_versus",
    "timeline_sequence",
    "before_after_reveal",
)


def _extract_t2v_keyframe(mp4_path: Path, jpg_path: Path) -> Optional[Path]:
    """Extracts the middle frame of a validated Block C MP4 clip as a JPEG thumbnail for Remotion props."""
    import cv2

    cap = cv2.VideoCapture(str(mp4_path))
    try:
        if not cap.isOpened():
            return None
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total > 2:
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, total // 2))
        ok, frame = cap.read()
        if not ok or frame is None or frame.size == 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = cap.read()
        if ok and frame is not None and frame.size > 0:
            jpg_path.parent.mkdir(parents=True, exist_ok=True)
            if cv2.imwrite(str(jpg_path), frame):
                return jpg_path
    finally:
        cap.release()
    return None


class OrchestratorBrain:
    """Multi-Brain, Multi-Repo asynchronous video production coordinator."""

    @classmethod
    def plan_and_route(
        cls,
        topic: str,
        niche: str = "",
        shots_plan: Optional[List[Dict[str, Any]]] = None,
        visual_style: str = "smart_hybrid",
        check_network: bool = False,
        simulate_kaggle_offline: bool = False,
        production_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Brain 1 (Showrunner & Hybrid Mixer):
        - Resolves mode cleanly: `smart_hybrid` | `pure_documentary` | `pure_3d_explainer`
        - Assigns deterministic Block A / Block B / Block C routes per beat from `fact_vault` signals
        - Guarantees zero consecutive identical static-photo layouts across all beats.
        """
        try:
            from app.core.director_brain import DirectorBrain
            eff_mode = DirectorBrain.resolve_production_mode(production_mode, visual_style)
            effective_style = DirectorBrain.resolve_effective_style(visual_style or eff_mode, topic, niche)
        except Exception:
            eff_mode = "smart_hybrid"
            effective_style = (visual_style or "smart_hybrid").lower()
            DirectorBrain = None

        is_3d_mode = eff_mode == "pure_3d_explainer"
        is_pure_doc = eff_mode == "pure_documentary"

        health_map = check_all_engines(check_network=False if is_pure_doc else check_network)

        if is_pure_doc or simulate_kaggle_offline:
            health_map["flux_schnell_3d"] = {
                **health_map.get("flux_schnell_3d", {}),
                "online": False if is_pure_doc else bool(os.getenv("NVIDIA_API_KEY")),
                "details": "Disabled in pure_documentary mode" if is_pure_doc else "Simulated Kaggle GPU OFFLINE",
            }
            health_map["ltx_video_3d"] = {
                **health_map.get("ltx_video_3d", {}),
                "online": False,
                "details": "Disabled in pure_documentary mode" if is_pure_doc else "Simulated Kaggle GPU OFFLINE",
            }
        elif check_network:
            try:
                bc_health = BlockCVideoClient.check_readiness()
                live_ok = bool(bc_health.get("online"))
                bc_url = bc_health.get("url") or ""
                if not bc_url:
                    w_url = KaggleBridge.get_worker_url()
                    if w_url:
                        kh = KaggleBridge.check_worker_health(url=w_url, timeout=4.0, use_cache=False)
                        live_ok = bool(kh.get("online"))
                        bc_url = w_url
                if bc_url:
                    status_lbl = bc_health.get("reason") if not live_ok else "online"
                    health_map["flux_schnell_3d"] = {
                        **health_map.get("flux_schnell_3d", {}),
                        "online": live_ok or bool(os.getenv("NVIDIA_API_KEY")),
                        "details": f"{status_lbl or bc_url} ({bc_url})",
                    }
                    health_map["ltx_video_3d"] = {
                        **health_map.get("ltx_video_3d", {}),
                        "online": live_ok,
                        "details": f"{status_lbl or bc_url} ({bc_url})",
                    }
            except Exception:
                pass

        kaggle_online = bool(health_map.get("ltx_video_3d", {}).get("online")) and not simulate_kaggle_offline and not is_pure_doc

        look = select_template_for_video(topic=topic, niche=niche, visual_style=visual_style)
        theme_id = look["theme_id"]

        raw_beats = [dict(b) for b in (shots_plan or []) if isinstance(b, dict)]
        if not raw_beats:
            roles = ["hook"] + ["setup"] * 6 + ["twist"] + ["proof"] * 5 + ["cta"]
            raw_beats = [
                {
                    "role": r,
                    "headline": f"{topic} Part {idx + 1}",
                    "subheadline": f"Key beat {idx + 1} breakdown",
                    "caption_hinglish": f"{topic} ka point {idx + 1} dekho.",
                    "search_query": topic,
                    "visual_subject": topic,
                }
                for idx, r in enumerate(roles)
            ]

        beat_routes: List[Dict[str, Any]] = []
        prev_layout: Optional[str] = None
        seed_val = int(look.get("seed", 0) or 0)

        for idx, beat in enumerate(raw_beats):
            role = str(beat.get("role") or "setup").lower()
            has_geo = bool(beat.get("location") or beat.get("geo_focus") or (DirectorBrain and DirectorBrain.beat_has_geo(beat)))
            has_stat = bool(beat.get("stat_value"))
            has_comp = bool(beat.get("comparison"))
            has_quote = len(str(beat.get("evidence_quote") or "").strip()) >= 12
            block_assignment = (
                DirectorBrain.classify_beat_block(beat, production_mode=eff_mode)
                if DirectorBrain is not None
                else ("BLOCK_C" if is_3d_mode else ("BLOCK_B" if has_geo else "BLOCK_A"))
            )

            if is_3d_mode:
                block_assignment = "BLOCK_C"
                cand = "three_d_explainer" if prev_layout != "three_d_explainer" else "before_after_reveal"
            elif block_assignment == "BLOCK_B" and prev_layout != "tactical_geo_map":
                cand = "tactical_geo_map"
            elif block_assignment == "BLOCK_C" and not is_pure_doc:
                cand = "three_d_explainer" if prev_layout != "three_d_explainer" else "before_after_reveal"
            else:
                if block_assignment == "BLOCK_B" and prev_layout == "tactical_geo_map":
                    # Preserve Block B geo route without back-to-back map UI duplication
                    cand = "timeline_sequence" if prev_layout != "timeline_sequence" else "full_bleed_doc"
                elif has_comp and prev_layout != "split_versus":
                    cand = "split_versus"
                elif has_quote and prev_layout != "tilted_proof_card":
                    cand = "tilted_proof_card"
                elif has_stat and prev_layout != "stat_plaque_focus":
                    cand = "stat_plaque_focus"
                elif beat.get("_wants_cutout") and prev_layout != "four_d_portrait_depth":
                    cand = "four_d_portrait_depth"
                elif idx == 0 or role == "hook":
                    cand = "full_bleed_doc"
                else:
                    cand = next(
                        (
                            alt
                            for off in range(len(_BLOCK_A_LAYOUT_ROTATION))
                            for alt in (_BLOCK_A_LAYOUT_ROTATION[(idx + seed_val + off) % len(_BLOCK_A_LAYOUT_ROTATION)],)
                            if alt != prev_layout
                        ),
                        "full_bleed_doc" if prev_layout != "full_bleed_doc" else "rapid_broll_montage",
                    )

            if cand == prev_layout:
                fallback_alts = _BLOCK_A_LAYOUT_ROTATION if is_pure_doc else ("full_bleed_doc", "three_d_explainer", "rapid_broll_montage")
                for alt in fallback_alts:
                    if alt != prev_layout:
                        cand = alt
                        break
            prev_layout = cand

            matrix_key = f"{theme_id}__{cand}"
            matrix_entry = TEMPLATE_MATRIX.get(matrix_key) or TEMPLATE_MATRIX[f"{theme_id}__full_bleed_doc"]

            if is_3d_mode:
                wants_ltx = (idx == 0) or (idx in (3, 6, 9, 12))
                primary_eng = "ltx_video_3d" if (wants_ltx or not kaggle_online) else "flux_schnell_3d"
                fallback_engs = ["flux_schnell_3d"] if primary_eng == "ltx_video_3d" else ["ltx_video_3d"]
            elif is_pure_doc:
                wants_ltx = False
                if block_assignment == "BLOCK_B":
                    primary_eng, fallback_engs = "world_tactical_map", ["web_photo_vision", "yt_broll_cutter"]
                else:
                    primary_eng, fallback_engs = select_best_engine_for_beat(
                        cand, visual_style="paper_documentary", health_map=health_map, has_geo=False
                    )
                    if primary_eng in ("flux_schnell_3d", "ltx_video_3d"):
                        primary_eng = "web_photo_vision"
                    fallback_engs = [f for f in fallback_engs if f not in ("flux_schnell_3d", "ltx_video_3d")]
            else:
                # smart_hybrid mode: exact Block A / Block B / Block C assignment
                if block_assignment == "BLOCK_B":
                    primary_eng, fallback_engs = "world_tactical_map", ["web_photo_vision", "yt_broll_cutter"]
                    wants_ltx = False
                elif block_assignment == "BLOCK_C":
                    wants_ltx = True
                    primary_eng = "ltx_video_3d"
                    fallback_engs = ["yt_broll_cutter", "web_photo_vision"]
                else:
                    wants_ltx = False
                    primary_eng, fallback_engs = select_best_engine_for_beat(
                        cand, visual_style="auto_director", health_map=health_map, has_geo=False
                    )
                    if primary_eng in ("flux_schnell_3d", "ltx_video_3d"):
                        primary_eng = "yt_broll_cutter" if cand == "rapid_broll_montage" else "web_photo_vision"
                    fallback_engs = [f for f in fallback_engs if f not in ("flux_schnell_3d", "ltx_video_3d")]

            beat_routes.append({
                "slot_index": idx,
                "role": role,
                "block_assignment": block_assignment,
                "layout_id": cand,
                "template_id": matrix_entry["template_id"],
                "archetype": matrix_entry["archetype"],
                "primary_engine": primary_eng,
                "fallback_engines": fallback_engs,
                "animate_ltx": wants_ltx,
                "target_duration_sec": 3.0 if role == "hook" else 3.4,
            })

        return {
            "topic": topic,
            "niche": niche,
            "production_mode": eff_mode,
            "effective_style": effective_style,
            "is_3d_mode": is_3d_mode,
            "is_pure_documentary": is_pure_doc,
            "look": look,
            "theme_id": theme_id,
            "template_id": look["template_id"],
            "health_map": health_map,
            "beat_routes": beat_routes,
            "kaggle_online": kaggle_online,
        }

    @classmethod
    def _run_brain4_web_yt(
        cls,
        topic: str,
        niche: str,
        shots_plan: List[Dict[str, Any]],
        web_slots: List[int],
        task_raw_dir: Path,
        relaxed_vision: bool = False,
        timeout_sec: float = 38.0,
    ) -> Tuple[Dict[int, Dict[str, Any]], List[Dict[str, Any]]]:
        from app.core.media_sourcer import RealMediaSourcer

        media_by_slot: Dict[int, Dict[str, Any]] = {}
        extra_pool: List[Dict[str, Any]] = []
        if not web_slots:
            return media_by_slot, extra_pool

        reqs = [dict(shots_plan[i], _force_web_search=True) for i in web_slots if i < len(shots_plan)]
        if not reqs:
            return media_by_slot, extra_pool

        fetched = RealMediaSourcer.download_multi_topic_visuals(
            topic=topic,
            niche=niche,
            count=len(reqs),
            visual_prompts=reqs,
            timeout_sec=timeout_sec,
            task_dir=task_raw_dir,
            relaxed_vision=relaxed_vision,
        )
        for asset in fetched:
            p_idx = int(asset.get("plan_index") or 0)
            if 0 <= p_idx < len(web_slots):
                slot_i = web_slots[p_idx]
                media_by_slot[slot_i] = asset
            else:
                extra_pool.append(asset)
        return media_by_slot, extra_pool

    @classmethod
    def _run_brain5_gpu(
        cls,
        topic: str,
        shots_plan: List[Dict[str, Any]],
        gpu_slots: List[int],
        ltx_slots: List[int],
        dest_dir: Path,
        kaggle_online: bool,
        is_3d_mode: bool = False,
        timeout_sec: float = 300.0,
    ) -> Tuple[Dict[int, Dict[str, Any]], bool]:
        """
        Executes Phase 3 Block C Direct Text-to-Video (`BlockCVideoClient.generate_clip` -> `POST /gpu/generate-t2v`)
        for motion/3D explainer beats and Kaggle Flux.1-Schnell 3D stills for non-T2V Kaggle beats.
        - `is_3d_mode=True`: NEVER silently downgrades to web photos; raises `BlockCT2VError` on failure.
        - `is_3d_mode=False`: Hybrid mode logs `BLOCK_C_OFFLINE_SKIP` / hands missing beats cleanly to Block A/B.
        """
        from app.core.media_sourcer import analyze_image_framing

        try:
            from app.core.director_brain import UNIFIED_3D_STYLE_BIBLE
        except Exception:
            UNIFIED_3D_STYLE_BIBLE = (
                "stylized 3D explainer animation still, Blender Cycles Octane render, "
                "smooth clay-matte 3D, clean cinematic studio lighting, 9:16 vertical composition, "
                "strictly no text, no letters, no numbers, no watermark"
            )

        ai_visuals: Dict[int, Dict[str, Any]] = {}
        if not gpu_slots:
            return ai_visuals, False

        dest_dir.mkdir(parents=True, exist_ok=True)
        provider, _ = BlockCVideoClient.resolve_provider_and_endpoint()

        if not kaggle_online:
            if not is_3d_mode and ltx_slots:
                BlockCVideoClient.generate_clip(
                    entity=topic,
                    style="3d_explainer",
                    strict=False,
                    out_path=dest_dir / "brain5_offline_probe.mp4",
                )
            return ai_visuals, not is_3d_mode

        bc_health = BlockCVideoClient.check_readiness()
        if not bc_health.get("online"):
            reason = bc_health.get("reason", "offline")
            if is_3d_mode:
                log.warning("Block C GPU offline in 3D Explainer mode (%s): %s — auto-falling back to Hybrid Visual Library!", provider, reason)
            log.info("BLOCK_C_OFFLINE_SKIP (%s: %s) -> routing beats cleanly to Block A/B", provider, reason)
            return ai_visuals, True

        def _run_t2v_slot(s_idx: int) -> Optional[Dict[str, Any]]:
            shot = shots_plan[s_idx] if s_idx < len(shots_plan) else {}
            entity = str(shot.get("entity") or shot.get("visual_subject") or shot.get("headline") or topic).strip()
            context_txt = str(shot.get("context") or shot.get("subheadline") or shot.get("visual_query") or "").strip()
            action_txt = str(shot.get("action") or shot.get("image_prompt") or shot.get("caption_hinglish") or "").strip()
            beat_style = (
                "2d_motion"
                if str(shot.get("block_c_style") or shot.get("animation_style") or "").strip().lower()
                in ("2d", "2d_motion", "motion_2d")
                else "3d_explainer"
            )
            t2v_dest = dest_dir / f"brain5_shot_{s_idx + 1:02}_t2v.mp4"
            res = BlockCVideoClient.generate_clip(
                entity=entity,
                context=context_txt,
                action=action_txt,
                topic=topic,
                style=beat_style,
                duration_sec=float(shot.get("target_duration_sec") or 3.2),
                out_path=t2v_dest,
                strict=is_3d_mode,
            )
            if res.get("status") != "OK" or not res.get("video_path"):
                return None
            vp = Path(res["video_path"])
            thumb_p = _extract_t2v_keyframe(vp, dest_dir / f"brain5_shot_{s_idx + 1:02}_thumb.jpg")
            meta = analyze_image_framing(thumb_p) if (thumb_p and thumb_p.is_file()) else {
                "is_landscape": False,
                "focal_x": 0.5,
                "focal_y": 0.5,
                "object_position": "50% 50%",
            }
            return {
                "local_path": str(thumb_p) if (thumb_p and thumb_p.is_file()) else str(vp),
                "video_path": str(vp),
                "source_name": res.get("engine_used") or "LTX-Video Direct T2V",
                "credit_domain": res.get("provider") or provider,
                "t2v_prompt": res.get("prompt"),
                "t2v_validation": res.get("validation"),
                **meta,
            }

        deadline = time.monotonic() + max(180.0, float(timeout_sec or 300.0))

        # 1. Execute Direct Text-to-Video FIRST for T2V/hero beats (cap Hybrid to 4 action clips so budget stays <150s)
        t2v_raw = gpu_slots if (provider != "kaggle_t2v" or is_3d_mode) else (ltx_slots or gpu_slots)
        t2v_slots = list(dict.fromkeys(t2v_raw if is_3d_mode else t2v_raw[:4]))
        for s_idx in t2v_slots:
            if time.monotonic() >= deadline:
                log.error("[Brain5-GPU] Hit overall %.0fs GPU budget during Block C T2V", timeout_sec)
                if is_3d_mode and s_idx == 0:
                    raise BlockCT2VError("Block C Direct T2V exceeded GPU budget before Beat 0")
                break
            try:
                entry = _run_t2v_slot(s_idx)
                if entry:
                    ai_visuals[s_idx] = entry
            except BlockCT2VError as bc_exc:
                if is_3d_mode:
                    raise
                log.warning("[Brain5-T2V] Hybrid slot %d Block C error (%s); routing to Block A/B", s_idx + 1, bc_exc)

        # 2. Execute Kaggle Flux.1-Schnell 3D stills for remaining slots; never silent-fallback to web in 3D mode
        flux_slots = [s for s in gpu_slots if s not in ai_visuals]
        failures = 0
        for s_idx in flux_slots:
            if time.monotonic() >= deadline:
                log.error("[Brain5-GPU] Hit overall %.0fs GPU budget after %d shots", timeout_sec, len(ai_visuals))
                break
            shot = shots_plan[s_idx] if s_idx < len(shots_plan) else {}
            raw_p = str(shot.get("image_prompt") or shot.get("headline") or topic).strip()
            subj_p = f"{topic}. {raw_p}" if topic.lower() not in raw_p.lower() else raw_p
            prompt = (
                f"{subj_p}, consistent 3D world and character continuity, {UNIFIED_3D_STYLE_BIBLE}"
                if is_3d_mode
                else f"{subj_p}, no text, no letters, no numbers, no watermark, photorealistic editorial photography"
            )
            out_img = dest_dir / f"brain5_shot_{s_idx + 1:02}.jpg"
            res_p: Optional[Path] = None
            for attempt in range(2):
                try:
                    res_p = KaggleBridge.gpu_generate_image(
                        prompt,
                        out_path=out_img,
                        timeout_sec=140.0 if len(ai_visuals) == 0 else 95.0,
                    )
                    if res_p and Path(res_p).is_file():
                        break
                except Exception as exc:
                    log.error("[Brain5-GPU] Slot %d attempt %d exception (%s: %s)", s_idx + 1, attempt + 1, type(exc).__name__, exc)
            if res_p and Path(res_p).is_file():
                meta = analyze_image_framing(res_p)
                ai_visuals[s_idx] = {
                    "local_path": str(res_p),
                    "source_name": "Kaggle GPU Flux.1-Schnell",
                    "credit_domain": "Flux.1-Schnell GPU",
                    **meta,
                }
                failures = 0
            else:
                if is_3d_mode:
                    t2v_entry = _run_t2v_slot(s_idx)
                    if t2v_entry:
                        ai_visuals[s_idx] = t2v_entry
                        continue
                    raise BlockCT2VError(f"Block C Slot {s_idx + 1} failed in 3D Explainer mode")
                failures += 1
                log.warning("[Brain5-GPU] Hybrid slot %d GPU still failed (failures=%d); rerouting to Block A/B", s_idx + 1, failures)
                if failures >= 4:
                    break

        reroute_needed = (not is_3d_mode) and (len(ai_visuals) < len(gpu_slots))
        return ai_visuals, reroute_needed

    @classmethod
    def _run_brain6_maps(
        cls,
        topic: str,
        shots_plan: List[Dict[str, Any]],
        map_slots: List[int],
        dest_dir: Path,
    ) -> Dict[int, Dict[str, Any]]:
        maps_out: Dict[int, Dict[str, Any]] = {}
        if not map_slots:
            return maps_out
        try:
            from app.core.tactical_map_renderer import TacticalMapRenderer, extract_tactical_map_spec
        except Exception:
            return maps_out

        dest_dir.mkdir(parents=True, exist_ok=True)
        for s_idx in map_slots[:4]:
            try:
                mspec = extract_tactical_map_spec(topic, shots_plan, s_idx)
                if not mspec:
                    continue
                mp4_out = dest_dir / f"brain6_map_{s_idx + 1:02}.mp4"
                rendered = TacticalMapRenderer.render_clip(mp4_out, mspec, duration_sec=3.4)
                if rendered and Path(rendered).is_file():
                    thumb_p = _extract_t2v_keyframe(Path(rendered), dest_dir / f"brain6_map_{s_idx + 1:02}_thumb.jpg")
                    maps_out[s_idx] = {
                        "local_path": str(thumb_p) if (thumb_p and thumb_p.is_file()) else str(rendered),
                        "video_path": str(rendered),
                        "source_name": "Natural Earth Tactical Map",
                        "credit_domain": "Natural Earth 110m",
                        "map_spec": mspec,
                        "is_landscape": False,
                        "focal_x": 0.5,
                        "focal_y": 0.5,
                        "object_position": "50% 50%",
                    }
            except Exception as exc:
                log.info("[Brain6-Map] Slot %d skipped cleanly (%s)", s_idx + 1, exc)
        return maps_out

    @classmethod
    async def execute_parallel_brains_async(
        cls,
        topic: str,
        niche: str,
        shots_plan: List[Dict[str, Any]],
        voice: str,
        workspace: Path,
        visual_style: str = "smart_hybrid",
        check_network: bool = True,
        simulate_kaggle_offline: bool = False,
        run_audio: bool = True,
        production_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes Brain 1 Hybrid Mixer routing followed by Brains 3 (Audio), 4 (Block A Web/YT),
        5 (Block C Direct T2V), and 6 (Block B GeoJSON Maps) in parallel via `asyncio.gather`.
        """
        route_plan = cls.plan_and_route(
            topic=topic,
            niche=niche,
            shots_plan=shots_plan,
            visual_style=visual_style,
            check_network=check_network,
            simulate_kaggle_offline=simulate_kaggle_offline,
            production_mode=production_mode,
        )
        eff_mode = route_plan["production_mode"]
        kaggle_live = route_plan["kaggle_online"]
        is_3d_mode = bool(route_plan.get("is_3d_mode"))
        is_pure_doc = bool(route_plan.get("is_pure_documentary"))
        strict_3d_kaggle = is_3d_mode and kaggle_live
        beat_routes = route_plan["beat_routes"]

        if is_3d_mode and check_network and not simulate_kaggle_offline and not kaggle_live:
            details = route_plan.get("health_map", {}).get("ltx_video_3d", {}).get("details", "GPU offline")
            log.warning("pure_3d_explainer GPU offline (%s) — auto-falling back to Hybrid Visual Engine!", details)

        if is_pure_doc:
            gpu_slots = []
            ltx_slots = []
            map_slots = [r["slot_index"] for r in beat_routes if r["primary_engine"] == "world_tactical_map"][:1]
            web_slots = [r["slot_index"] for r in beat_routes if r["slot_index"] not in map_slots]
            block_c_status = "DISABLED_PURE_DOC"
        else:
            all_gpu_slots = [r["slot_index"] for r in beat_routes if r["primary_engine"] in ("flux_schnell_3d", "ltx_video_3d")]
            gpu_slots = all_gpu_slots if is_3d_mode else all_gpu_slots[:4]
            ltx_slots = [r["slot_index"] for r in beat_routes if (r.get("animate_ltx") or r["primary_engine"] == "ltx_video_3d") and r["slot_index"] in gpu_slots]
            all_map_slots = [r["slot_index"] for r in beat_routes if r["primary_engine"] == "world_tactical_map"]
            map_slots = all_map_slots[:1]
            hybrid_t2v_slots = [
                r["slot_index"]
                for r in beat_routes
                if r.get("block_assignment") == "BLOCK_C" or r["layout_id"] == "three_d_explainer" or r["primary_engine"] == "ltx_video_3d"
            ]
            web_slots = [] if strict_3d_kaggle else [
                r["slot_index"] for r in beat_routes if r["slot_index"] not in gpu_slots and r["slot_index"] not in map_slots
            ]
            block_c_status = "OK" if gpu_slots else "NOT_NEEDED"
            if not kaggle_live:
                if not is_3d_mode and hybrid_t2v_slots:
                    block_c_status = "BLOCK_C_OFFLINE_SKIP"
                    log.info("BLOCK_C_OFFLINE_SKIP -> routing Hybrid beat(s) %s cleanly to Block A/B", hybrid_t2v_slots)
                web_slots = sorted(set(web_slots + gpu_slots))
                gpu_slots = []
                ltx_slots = []

        raw_media_dir = workspace / "raw_media"
        raw_media_dir.mkdir(parents=True, exist_ok=True)

        async def _audio_coro():
            if not run_audio:
                return None
            from app.core.audio_engine import AudioEngine
            return await asyncio.to_thread(AudioEngine.narrate_plan, shots_plan, voice, workspace)

        async def _noop_pair():
            return {}, []

        async def _noop_gpu():
            return {}, False

        async def _noop_map():
            return {}

        audio_task = _audio_coro()
        web_task = _noop_pair() if (strict_3d_kaggle or not web_slots) else asyncio.to_thread(
            cls._run_brain4_web_yt,
            topic,
            niche,
            shots_plan,
            web_slots,
            raw_media_dir,
            not kaggle_live,
            48.0,
        )
        gpu_task = _noop_gpu() if (is_pure_doc or not gpu_slots) else asyncio.to_thread(
            cls._run_brain5_gpu,
            topic,
            shots_plan,
            gpu_slots,
            ltx_slots,
            raw_media_dir,
            kaggle_live,
            is_3d_mode,
            max(280.0, len(gpu_slots) * 35.0) if strict_3d_kaggle else max(180.0, len(gpu_slots) * 45.0),
        )
        map_task = _noop_map() if not map_slots else asyncio.to_thread(
            cls._run_brain6_maps,
            topic,
            shots_plan,
            map_slots,
            raw_media_dir,
        )

        audio_res, web_res, gpu_res, map_res = await asyncio.gather(
            audio_task, web_task, gpu_task, map_task, return_exceptions=True
        )

        narration = None if isinstance(audio_res, BaseException) else audio_res
        if isinstance(audio_res, BaseException):
            raise audio_res

        media_by_slot: Dict[int, Dict[str, Any]] = {}
        extra_pool: List[Dict[str, Any]] = []
        if not isinstance(web_res, BaseException):
            media_by_slot, extra_pool = web_res
        else:
            log.warning("[Brain4-Web/YT] Parallel fetch issue (%s)", web_res)

        ai_visuals: Dict[int, Dict[str, Any]] = {}
        reroute_needed = (not kaggle_live) and (not is_pure_doc)
        if isinstance(gpu_res, BlockCT2VError):
            if strict_3d_kaggle or is_3d_mode:
                raise gpu_res
            log.warning("[Brain5-T2V] Hybrid Block C error (%s); handing beats cleanly to Block A/B", gpu_res)
            block_c_status = "BLOCK_C_OFFLINE_SKIP"
            reroute_needed = True
        elif not isinstance(gpu_res, BaseException):
            ai_visuals, gpu_reroute = gpu_res
            reroute_needed = reroute_needed or gpu_reroute
            if not is_3d_mode and not is_pure_doc and gpu_reroute and not ai_visuals:
                block_c_status = "BLOCK_C_OFFLINE_SKIP"
        else:
            log.error("[Brain5-GPU] Unhandled async exception (%s)", gpu_res)
            reroute_needed = not strict_3d_kaggle

        tactical_maps: Dict[int, Dict[str, Any]] = {}
        if not isinstance(map_res, BaseException):
            tactical_maps = map_res

        # Dynamic Web reroute ONLY when not in strict 3D mode and not pure documentary
        missing_after_gpu = [i for i in gpu_slots if i not in ai_visuals and i not in media_by_slot]
        if reroute_needed and missing_after_gpu and not strict_3d_kaggle and not is_pure_doc:
            try:
                reroute_media, reroute_extra = await asyncio.to_thread(
                    cls._run_brain4_web_yt,
                    topic,
                    niche,
                    shots_plan,
                    missing_after_gpu,
                    raw_media_dir,
                    True,
                    28.0,
                )
                media_by_slot.update(reroute_media)
                extra_pool.extend(reroute_extra)
            except Exception as exc:
                log.warning("[OrchestratorBrain] Dynamic web reroute warning: %s", exc)

        return {
            "route_plan": route_plan,
            "template_look": route_plan["look"],
            "narration": narration,
            "orchestrator_assets": {
                "production_mode": eff_mode,
                "beat_routes": beat_routes,
                "kaggle_online": kaggle_live,
                "strict_3d_kaggle": strict_3d_kaggle,
                "block_c_status": block_c_status,
                "media_by_slot": media_by_slot,
                "ai_visuals": ai_visuals,
                "tactical_maps": tactical_maps,
                "extra_pool": extra_pool,
            },
        }

    @classmethod
    def run_parallel_production(
        cls,
        topic: str,
        niche: str,
        shots_plan: List[Dict[str, Any]],
        voice: str,
        workspace: Path,
        visual_style: str = "smart_hybrid",
        check_network: bool = True,
        simulate_kaggle_offline: bool = False,
        run_audio: bool = True,
        production_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Thread-safe synchronous entrypoint running all parallel async brains."""
        coro = cls.execute_parallel_brains_async(
            topic=topic,
            niche=niche,
            shots_plan=shots_plan,
            voice=voice,
            workspace=workspace,
            visual_style=visual_style,
            check_network=check_network,
            simulate_kaggle_offline=simulate_kaggle_offline,
            run_audio=run_audio,
            production_mode=production_mode,
        )
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(lambda: asyncio.run(coro)).result()
        return asyncio.run(coro)
