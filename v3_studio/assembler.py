"""
V3 Studio Assembler (Phase 4)
- Builds exact frame-synced V3SceneSpec from `script_v3.json` + `voice_timeline.json` + resolved assets.
- Generates an 8-beat Pre-Render Storyboard Contact Sheet (`storyboard.jpg`) so every frame is auditable.
- Renders full 1080x1920 30fps H.264 MP4 via Remotion `V3ShortStudio` and muxes studio master audio via FFmpeg.
"""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

from .config import ROOT_DIR, V3_OUTPUT_DIR

REM_DIR = ROOT_DIR / "engines" / "remotion_studio"


def _find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    from v2_studio.voice_engine import find_ffmpeg
    return find_ffmpeg()


def _extract_timings_and_captions(script_plan: Dict, voice_tl: Dict, fps: int = 30) -> Tuple[int, List[Tuple[int, int]], List[Dict]]:
    beats = script_plan.get("beats") or []
    n = max(1, len(beats))
    total_frames = int(voice_tl.get("total_frames") or 0)
    dur_sec = float(voice_tl.get("duration_sec") or voice_tl.get("total_sec") or 0.0)
    if total_frames <= 0 and dur_sec > 0:
        total_frames = int(round(dur_sec * fps))
    if total_frames <= 0:
        total_frames = n * 120

    # Try exact beat timings from voice_timeline.json first
    ranges: List[Tuple[int, int]] = []
    raw_bt = voice_tl.get("beat_timings") or voice_tl.get("beats") or voice_tl.get("timings") or []
    if isinstance(raw_bt, list) and len(raw_bt) == n:
        for item in raw_bt:
            if not isinstance(item, dict):
                continue
            sf = item.get("start_frame")
            ef = item.get("end_frame")
            if sf is None and "start_sec" in item:
                sf = int(round(float(item["start_sec"]) * fps))
            if ef is None and "end_sec" in item:
                ef = int(round(float(item["end_sec"]) * fps))
            if sf is not None and ef is not None:
                ranges.append((int(sf), max(int(sf) + 15, int(ef))))

    # Fallback: exact word-weight proportional timing covering 0..total_frames with 0 gaps!
    if len(ranges) != n:
        weights = [max(4, len(str(b.get("caption_text") or "").split())) for b in beats]
        tot_w = sum(weights)
        ranges = []
        cursor = 0
        for i, w in enumerate(weights):
            if i == n - 1:
                end_f = total_frames
            else:
                end_f = min(total_frames - (n - 1 - i) * 15, cursor + max(24, int(round(total_frames * (w / tot_w)))))
            ranges.append((cursor, max(cursor + 15, end_f)))
            cursor = end_f
    else:
        # Ensure continuous gap-free handoff & final beat hits total_frames cleanly
        fixed = []
        for i, (s, e) in enumerate(ranges):
            if i > 0:
                s = fixed[-1][1]
            if i == n - 1:
                e = max(s + 15, total_frames)
            fixed.append((s, max(s + 15, e)))
        ranges = fixed
        total_frames = max(total_frames, ranges[-1][1])

    # Normalize captions into V3CaptionSegment
    captions: List[Dict] = []
    for c in voice_tl.get("captions") or []:
        if not isinstance(c, dict):
            continue
        txt = str(c.get("text") or "").strip()
        if not txt:
            continue
        sf = c.get("start_frame")
        ef = c.get("end_frame")
        if sf is None and "start" in c:
            sf = int(round(float(c["start"]) * fps))
        if ef is None and "end" in c:
            ef = int(round(float(c["end"]) * fps))
        if sf is not None and ef is not None and int(ef) > int(sf):
            captions.append({"text": txt, "start_frame": int(sf), "end_frame": int(ef)})

    if not captions:
        # Clean 3-word karaoke chunking fallback
        for b, (sf, ef) in zip(beats, ranges):
            words = str(b.get("caption_text") or "").split()
            chunks = [" ".join(words[k : k + 3]) for k in range(0, len(words), 3)] or [""]
            span = max(1, ef - sf)
            for ci, ch in enumerate(chunks):
                cs = sf + int(round((ci / len(chunks)) * span))
                ce = sf + int(round(((ci + 1) / len(chunks)) * span))
                if ch.strip():
                    captions.append({"text": ch.strip(), "start_frame": cs, "end_frame": max(cs + 4, ce)})

    return total_frames, ranges, captions


def _stage_media_to_remotion(job_dir: Path, script_plan: Dict, resolved_map: Dict[int, Dict], voice_tl: Dict) -> Tuple[Dict, Path]:
    stage_rel = f"v3_stage/{job_dir.name}"
    stage_dir = REM_DIR / "public" / stage_rel
    if stage_dir.exists():
        shutil.rmtree(stage_dir, ignore_errors=True)
    stage_dir.mkdir(parents=True, exist_ok=True)

    total_frames, ranges, captions = _extract_timings_and_captions(script_plan, voice_tl, fps=30)

    spec_beats: List[Dict] = []
    for b, (sf, ef) in zip(script_plan.get("beats") or [], ranges):
        bid = int(b["beat_id"])
        ast_info = resolved_map.get(bid) or {}
        def _stage_file(key: str) -> str:
            raw_p = ast_info.get(key)
            if raw_p and Path(str(raw_p)).is_file():
                src_f = Path(str(raw_p))
                dst_f = stage_dir / src_f.name
                if not dst_f.exists():
                    shutil.copy2(src_f, dst_f)
                return f"{stage_rel}/{dst_f.name}"
            return ""

        img_url = _stage_file("local_image")
        vid_url = _stage_file("local_video")
        sec_img_url = _stage_file("secondary_image")
        sec_vid_url = _stage_file("secondary_video")
        bg_img_url = _stage_file("bg_image")
        bg_vid_url = _stage_file("bg_video")

        spec_beats.append({
            "beat_id": bid,
            "role": b.get("role", "body"),
            "caption_text": b.get("caption_text", ""),
            "visual_need": b.get("visual_need", "real_media"),
            "start_frame": sf,
            "end_frame": ef,
            "duration_frames": max(15, ef - sf),
            "image_url": img_url,
            "video_url": vid_url,
            "secondary_image_url": sec_img_url,
            "secondary_video_url": sec_vid_url,
            "bg_image_url": bg_img_url,
            "bg_video_url": bg_vid_url,
            "native_labels": bool(ast_info.get("native_labels")),
            "lower_third_tag": b.get("lower_third_tag", ""),
            "source_credit": b.get("source_credit", ""),
            "hero_3d_template": b.get("hero_3d_template", ""),
            "map_from": b.get("map_from", ""),
            "map_to": b.get("map_to", ""),
            "map_label": b.get("map_label", ""),
            "data_graphic": b.get("data_graphic") or {},
            "mechanism_diagram": b.get("mechanism_diagram") or {},
            "editorial_quote": b.get("editorial_quote") or {},
            "explainer_3d": b.get("explainer_3d") or {},
        })

    spec = {
        "title": script_plan.get("title") or script_plan.get("topic") or "V3 Short",
        "domain": script_plan.get("domain", "general"),
        "hook_top": script_plan.get("hook_top") or "BREAKING SHIFT",
        "hook_accent": script_plan.get("hook_accent") or "KEY INSIGHT",
        "accent_mood": script_plan.get("accent_mood") or "cyan_tech",
        "fps": 30,
        "total_frames": total_frames,
        "beats": spec_beats,
        "captions": captions,
    }
    return spec, stage_dir




def _v70_apply_cinema_sfx(props_dict: dict, audio_path: Path) -> Path:
    try:
        from .cinema_audio import inject_cinema_sfx_into_wav
        beats = props_dict.get("beats") or (props_dict.get("timeline") or {}).get("beats") or []
        fps = float(props_dict.get("fps") or 30.0)
        starts = []
        cur = 0.0
        for b in beats:
            starts.append(cur)
            df = float(b.get("duration_frames") or 0)
            cur += (df / fps) if df > 0 else float(b.get("duration_sec") or 4.0)
        out_sfx = audio_path.with_name("v7_cinema_mix.wav")
        return inject_cinema_sfx_into_wav(audio_path, starts, out_sfx)
    except Exception as _exc:
        print(f"  [V7.0-SFX WARN] {_exc}", flush=True)
        return audio_path

def _v50_sanitize_staged_videos(props_dict: dict, remotion_public: Path) -> None:
    """Recursively sanitize & auto-extend every staged MP4 (<7.5s -> 8s+) so Remotion NEVER stalls or crashes."""
    import shutil as _sh
    import subprocess as _sp

    ff = _sh.which("ffmpeg")
    fp = _sh.which("ffprobe")
    if not ff:
        try:
            from v2_studio.voice_engine import find_ffmpeg
            ff = find_ffmpeg()
        except Exception:
            ff = None
    if not fp and ff:
        cand = Path(ff).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if cand.is_file():
            fp = str(cand)

    def _iter_media_dicts(obj):
        if isinstance(obj, dict):
            if "video_url" in obj or "bg_video_url" in obj:
                yield obj
            for v in obj.values():
                yield from _iter_media_dicts(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from _iter_media_dicts(v)

    checked: dict = {}
    for b in _iter_media_dicts(props_dict):
        for key in ("video_url", "bg_video_url"):
            rel = str(b.get(key) or "").strip().lstrip("/")
            if not rel:
                continue
            if rel.startswith("public/"):
                rel = rel[7:]
            if rel in checked:
                if not checked[rel]:
                    b[key] = ""
                continue

            fpath = remotion_public / rel
            if not fpath.is_file() or fpath.stat().st_size < 20_000:
                print(f"  [V5.2-Sanitizer] Clearing missing/empty {key}: {rel}", flush=True)
                b[key] = ""
                checked[rel] = False
                continue

            if ff:
                tmp_out = fpath.with_suffix(".san.mp4")
                r_remux = _sp.run(
                    [ff, "-y", "-fflags", "+genpts", "-i", str(fpath), "-c", "copy", "-movflags", "+faststart", str(tmp_out)],
                    capture_output=True, text=True, timeout=45,
                )
                if r_remux.returncode == 0 and tmp_out.is_file() and tmp_out.stat().st_size > 20_000:
                    tmp_out.replace(fpath)
                else:
                    tmp_out.unlink(missing_ok=True)

            ok_v = True
            dur_s = 8.0
            if fp:
                ok_v = False
                r_pr = _sp.run(
                    [fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,duration", "-of", "json", str(fpath)],
                    capture_output=True, text=True, timeout=20,
                )
                if r_pr.returncode == 0:
                    try:
                        streams = (json.loads(r_pr.stdout).get("streams") or [])
                        if streams and int(streams[0].get("width") or 0) >= 320:
                            dur_s = float(streams[0].get("duration") or 2.0)
                            if dur_s >= 1.2:
                                ok_v = True
                    except Exception:
                        ok_v = False

            if not ok_v:
                print(f"  [V5.2-Sanitizer] Dropping corrupt clip {rel} -> safe fallback!", flush=True)
                b[key] = ""
                checked[rel] = False
                continue

            if ff and 1.2 <= dur_s < 7.5:
                reps = max(2, int(8.0 // dur_s) + 1)
                lst_p = fpath.with_suffix(".concat.txt")
                ext_p = fpath.with_suffix(".ext.mp4")
                lst_p.write_text("\n".join([f"file '{fpath.as_posix()}'" for _ in range(reps)]) + "\n", encoding="utf-8")
                r_ext = _sp.run(
                    [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(lst_p), "-c", "copy", "-fflags", "+genpts", "-movflags", "+faststart", str(ext_p)],
                    capture_output=True, text=True, timeout=45,
                )
                lst_p.unlink(missing_ok=True)
                if r_ext.returncode == 0 and ext_p.is_file() and ext_p.stat().st_size > 20_000:
                    ext_p.replace(fpath)
                    print(f"  [V5.2-Sanitizer] Extended {fpath.name} ({dur_s:.2f}s -> {dur_s * reps:.1f}s) for zero-deadlock playback!", flush=True)
                else:
                    ext_p.unlink(missing_ok=True)

            checked[rel] = True

    # V9.3 Dynamic Topic Theme + Guaranteed Distinct 3D R3F + GLB Passthrough + Audit
    from .theme_engine_v93 import pick_topic_theme as _v93_pick_th, pick_r3f_scene_sequence as _v93_pick_3d
    _topic_str = str(props_dict.get("title") or props_dict.get("topic") or props_dict.get("hook_top") or "")
    _th = _v93_pick_th(_topic_str, str(props_dict.get("accent_mood") or ""))
    _seq3d = _v93_pick_3d(_topic_str)
    _idx3d = 0
    if not props_dict.get("accent_mood") or props_dict.get("accent_mood") == "cyan_tech":
        props_dict["accent_mood"] = _th["mood_alias"]

    good_vids, good_imgs = [], []
    beats_all = list(_iter_media_dicts(props_dict))
    for b in beats_all:
        vu = str(b.get("video_url") or "").strip()
        iu = str(b.get("image_url") or "").strip()
        if vu:
            good_vids.append(vu)
        if iu:
            good_imgs.append(iu)

    for idx_b, b in enumerate(beats_all):
        _bid = int(b.get("beat_id") or b.get("id") or (idx_b + 1))
        b["theme_bg"] = _th["bg"]
        b["theme_accent"] = _th["accent"]
        b["theme_secondary"] = _th["secondary"]
        _vu = str(b.get("video_url") or "").strip()
        _iu = str(b.get("image_url") or "").strip()
        _vn = str(b.get("visual_need") or b.get("visual_type") or "").lower()
        _glb_f = ROOT_DIR / "engines" / "remotion_studio" / "public" / "v9_models" / f"beat_{_bid:02d}_model.glb"
        if not _vu and not _iu and _glb_f.is_file():
            b["glb_url"] = f"v9_models/beat_{_bid:02d}_model.glb"
        if _vn == "hero_3d" and not _vu:
            if not b.get("r3f_scene"):
                b["r3f_scene"] = _seq3d[_idx3d % len(_seq3d)]
            _idx3d += 1
        _gu = str(b.get("glb_url") or "").strip()
        if not _vu and not _iu and not _gu and _vn not in ("editorial_quote", "hero_3d"):
            if good_vids:
                b["video_url"] = good_vids[idx_b % len(good_vids)]
            elif good_imgs:
                b["image_url"] = good_imgs[idx_b % len(good_imgs)]
        print(
            f"  [V9.3-AUDIT] beat {_bid:02d} ({_vn or 'auto'} | theme={_th['name']}): "
            f"vid={bool(b.get('video_url'))} glb={b.get('glb_url') or 'none'} r3f={b.get('r3f_scene') or 'none'}",
            flush=True,
        )

def render_v3_storyboard_and_video(
    job_dir: Path,
    script_plan: Dict,
    resolved_map: Dict[int, Dict],
    voice_tl: Dict,
    audio_path: Path,
    render_mp4: bool = True,
) -> Dict:
    spec, stage_dir = _stage_media_to_remotion(job_dir, script_plan, resolved_map, voice_tl)
    props_path = job_dir / "v3_props.json"
    props_path.write_text(json.dumps({"spec": spec}, ensure_ascii=False, indent=2), encoding="utf-8")

    result = {"storyboard_path": "", "final_mp4": "", "total_frames": spec["total_frames"]}
    try:
        # 1. Pre-Render Storyboard Contact Sheet (Every Beat Mid-Frame!)
        beats = spec["beats"]
        sb_dir = job_dir / "_sb_frames"
        sb_dir.mkdir(parents=True, exist_ok=True)
        panel_imgs: List[Tuple[str, Image.Image]] = []
        print(f"[V3-Storyboard] Rendering {len(beats)} beat preview frames...")
        for b in beats:
            mid_f = min(spec["total_frames"] - 2, int(b["start_frame"] + b["duration_frames"] * 0.58))
            out_png = sb_dir / f"b_{b['beat_id']:02d}.png"
            cmd = [
                "npx", "remotion", "still",
                "src/index.ts", "V3ShortStudio", str(out_png),
                f"--props={props_path}",
                f"--frame={mid_f}",
                "--scale=0.45",
                "--log=error",
            ]
            r = subprocess.run(cmd, cwd=str(REM_DIR), shell=(os.name == "nt"), capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and out_png.is_file():
                with Image.open(out_png).convert("RGB") as im:
                    panel_imgs.append((f"B{b['beat_id']}: {b['visual_need']}", im.copy()))
        if panel_imgs:
            cols = 4 if len(panel_imgs) >= 7 else 3
            rows = (len(panel_imgs) + cols - 1) // cols
            pw, ph, pad = 420, 746, 20
            sw = pad * (cols + 1) + pw * cols
            sh = 56 + pad * (rows + 1) + ph * rows
            sheet = Image.new("RGB", (sw, sh), (4, 7, 14))
            dr = ImageDraw.Draw(sheet)
            dr.text((pad, 16), f"V3 STORYBOARD ({len(panel_imgs)} BEATS) | {spec['title'][:64]}", fill=(56, 189, 248))
            for idx, (lbl, im) in enumerate(panel_imgs):
                c_i, r_i = idx % cols, idx // cols
                x = pad + c_i * (pw + pad)
                y = 56 + pad + r_i * (ph + pad)
                sheet.paste(im.resize((pw, ph), Image.LANCZOS), (x, y))
                dr.rectangle([x, y, x + pw - 1, y + ph - 1], outline=(56, 189, 248), width=2)
            sb_path = job_dir / "storyboard.jpg"
            sheet.save(sb_path, "JPEG", quality=92)
            result["storyboard_path"] = str(sb_path)
            print(f"[V3-Storyboard READY] {sb_path} ({sb_path.stat().st_size // 1024} KB)")
        shutil.rmtree(sb_dir, ignore_errors=True)

        # 2. Full 1080x1920 30fps Remotion Render + FFmpeg Studio Audio Mux
        if render_mp4:
            silent_mp4 = job_dir / "v3_video_silent.mp4"
            t0 = time.time()
            print(f"[V3-Render] Rendering {spec['total_frames']} frames (1080x1920 @ 30fps) via V3ShortStudio...")
            r_cmd = [
                "npx", "remotion", "render", "--gl=swangle",
                "src/index.ts", "V3ShortStudio", str(silent_mp4),
                f"--props={props_path}",
                "--codec=h264",
                "--crf=18",
                "--concurrency=2",
            ]
            rr = subprocess.run(r_cmd, cwd=str(REM_DIR), shell=(os.name == "nt"), timeout=600)
            if rr.returncode != 0 or not silent_mp4.is_file():
                raise RuntimeError(f"Remotion V3ShortStudio render failed (rc={rr.returncode})")

            slug = re.sub(r"[^a-z0-9]+", "-", spec["title"].lower()).strip("-")[:32] or "short"
            final_mp4 = V3_OUTPUT_DIR / f"v3_final_{job_dir.name.replace('v3_', '')[:15]}_{slug}.mp4"
            ff = _find_ffmpeg()
            if audio_path and audio_path.is_file():
                mux_cmd = [
                    ff, "-y",
                    "-i", str(silent_mp4),
                    "-i", str(audio_path),
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                    "-shortest", "-movflags", "+faststart",
                    str(final_mp4),
                ]
                rm = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=120)
                if rm.returncode != 0 or not final_mp4.is_file():
                    raise RuntimeError(f"FFmpeg audio mux failed: {rm.stderr[-300:]}")
            else:
                shutil.copy2(silent_mp4, final_mp4)

            result["final_mp4"] = str(final_mp4)
            print(f"\n=== [V3 STUDIO DONE] {final_mp4} ({final_mp4.stat().st_size / 1_048_576:.2f} MB) in {time.time() - t0:.1f}s ===")
        return result
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)
