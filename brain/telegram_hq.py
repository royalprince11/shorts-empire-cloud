"""
Telegram AI Producer, Advance Approval Queue & 24/7 Breaking Trend Radar:
- Advance Scheduled Videos: Pre-renders videos hours before posting slot (e.g. night before 09:00 AM IST, or 2-3h early)
  and sends them with Inline Approve / New Idea / Cancel buttons.
- Urgent Breaking Mode: Scans breaking news every 20 mins; if a 92+ fresh story hits, renders immediately and sends an
  URGENT 30-MIN APPROVAL alert!
- Conversational Revisions: Reply to ANY video (or type natural Hinglish/English like "hook aur tez karo", "map hatao",
  "ye achha nahi hai naya topic laao", "approve kar do") and the AI Producer understands, revises, re-renders, and sends v2!
- Safety Lock: NEVER auto-posts an unapproved video. Sends a 30-min reminder if still pending.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from brain.memory import BrainMemory, IST, ist_now
from brain.watchlist import DEFAULT_POST_SLOTS_IST, DEFAULT_WATCHLIST, NICHE_DEFAULT_STYLE
from v2_studio.script_director import SARVAM_URL, _call_sarvam_json, _extract_json


def compute_next_schedule_slot(custom_hhmm: str = "", urgent_minutes: int = 0) -> datetime:
    """
    Calculate the target IST posting timestamp:
    - If urgent_minutes > 0 (e.g. 30 for Breaking Trend): now + 30 minutes.
    - If custom_hhmm given (e.g. '09:00'): next occurrence of HH:MM IST (at least 60 min from now, else tomorrow).
    - Default: picks next standard slot (09:00 or 18:30 IST) that is at least 2 hours away so owner has ample review time!
    """
    now = ist_now()
    if urgent_minutes > 0:
        return (now + timedelta(minutes=urgent_minutes)).replace(second=0, microsecond=0)

    if custom_hhmm and re.fullmatch(r"\d{1,2}:\d{2}", custom_hhmm.strip()):
        hh, mm = map(int, custom_hhmm.strip().split(":"))
        cand = now.replace(hour=hh % 24, minute=mm % 60, second=0, microsecond=0)
        if (cand - now).total_seconds() < 3600:
            cand += timedelta(days=1)
        return cand

    # Pick next standard slot at least 2 hours ahead
    candidates: List[datetime] = []
    for day_off in (0, 1):
        base = now + timedelta(days=day_off)
        for slot in DEFAULT_POST_SLOTS_IST:
            hh, mm = map(int, slot.split(":"))
            dt = base.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if (dt - now).total_seconds() >= 7200:
                candidates.append(dt)
    return sorted(candidates)[0]


def fmt_ist(iso_or_dt: Any) -> str:
    if isinstance(iso_or_dt, str):
        dt = datetime.fromisoformat(iso_or_dt)
    else:
        dt = iso_or_dt
    return dt.astimezone(IST).strftime("%d %b, %I:%M %p IST")


class TelegramHQ:
    def __init__(self):
        self.token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
        self.chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
        self._render_lock = threading.Lock()
        self._stop_evt = threading.Event()

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    @property
    def base_url(self) -> str:
        return f"https://api.telegram.org/bot{self.token}"

    def send_text(self, text: str, chat_id: Optional[str] = None, reply_markup: Optional[Dict[str, Any]] = None) -> int:
        cid = chat_id or self.chat_id
        if not self.token or not cid:
            return 0
        payload: Dict[str, Any] = {
            "chat_id": cid,
            "text": text[:4000],
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(f"{self.base_url}/sendMessage", json=payload)
            if r.status_code == 200:
                return int((r.json().get("result") or {}).get("message_id") or 0)
        except Exception as exc:
            print(f"[Telegram WARN] sendMessage failed: {exc}")
        return 0

    def answer_callback(self, callback_query_id: str, text: str = "") -> None:
        if not self.token or not callback_query_id:
            return
        try:
            with httpx.Client(timeout=10.0) as client:
                client.post(
                    f"{self.base_url}/answerCallbackQuery",
                    json={"callback_query_id": callback_query_id, "text": text[:180]},
                )
        except Exception:
            pass

    def send_video(
        self,
        video_path: Any,
        caption: str = "",
        chat_id: Optional[str] = None,
        reply_markup: Optional[Dict[str, Any]] = None,
    ) -> int:
        cid = chat_id or self.chat_id
        if not self.token or not cid or not video_path:
            return 0

        raw_str = str(video_path).strip()
        # Case A: Remote HTTPS URL (e.g. Supabase Vault URL)
        if raw_str.startswith(("http://", "https://")):
            payload: Dict[str, Any] = {
                "chat_id": cid,
                "video": raw_str,
                "caption": caption[:980],
                "supports_streaming": True,
            }
            if reply_markup:
                payload["reply_markup"] = reply_markup
            try:
                with httpx.Client(timeout=45.0) as client:
                    r = client.post(f"{self.base_url}/sendVideo", json=payload)
                if r.status_code == 200:
                    return int((r.json().get("result") or {}).get("message_id") or 0)
            except Exception as exc:
                print(f"[Telegram WARN] sendVideo(URL) failed: {exc}")
            return self.send_text(f"{caption[:900]}\n\nMP4: {raw_str}", cid, reply_markup=reply_markup)

        # Case B: Local MP4 file
        vp = Path(raw_str)
        if not vp.is_file():
            return 0
        size_mb = vp.stat().st_size / (1024 * 1024)
        if size_mb > 49.0:
            self.send_text(f"Video rendered ({size_mb:.1f} MB > 50MB Telegram limit): {vp.name}", cid, reply_markup=reply_markup)
            return 0
        data: Dict[str, Any] = {"chat_id": cid, "caption": caption[:980], "supports_streaming": "true"}
        if reply_markup:
            data["reply_markup"] = json.dumps(reply_markup)
        try:
            with vp.open("rb") as f, httpx.Client(timeout=180.0) as client:
                r = client.post(
                    f"{self.base_url}/sendVideo",
                    data=data,
                    files={"video": (vp.name, f, "video/mp4")},
                )
            if r.status_code == 200:
                return int((r.json().get("result") or {}).get("message_id") or 0)
            print(f"[Telegram WARN] sendVideo HTTP {r.status_code}: {r.text[:160]}")
        except Exception as exc:
            print(f"[Telegram WARN] sendVideo failed: {exc}")
        return 0


    def _approval_keyboard(self, draft_id: int) -> Dict[str, Any]:
        return {
            "inline_keyboard": [
                [
                    {"text": f"✅ Approve & Lock (#{draft_id})", "callback_data": f"approve:{draft_id}"},
                    {"text": f"🚀 Publish Now", "callback_data": f"pubnow:{draft_id}"},
                ],
                [
                    {"text": f"🎨 Fix Specific Beat", "callback_data": f"beatmenu:{draft_id}"},
                    {"text": f"📊 Upgrade Motion FX", "callback_data": f"upmotion:{draft_id}"},
                ],
                [
                    {"text": f"✍️ Rewrite Hook", "callback_data": f"rehook:{draft_id}"},
                    {"text": f"⚡ Faster Pace", "callback_data": f"fastpace:{draft_id}"},
                ],
                [
                    {"text": f"💡 Fresh Idea", "callback_data": f"newidea:{draft_id}"},
                    {"text": f"🗑️ Cancel", "callback_data": f"cancel:{draft_id}"},
                ],
            ]
        }

    def send_approval_video(
        self,
        mem: BrainMemory,
        draft_id: int,
        cid: Optional[str] = None,
        local_mp4: Optional[Path] = None,
    ) -> None:
        draft = mem.get_scheduled_post(draft_id)
        if not draft:
            return
        sp = draft.get("script_plan") or {}
        qa = sp.get("qa_report") or {}
        qa_line = ""
        beats_list = sp.get("beats") if isinstance(sp, dict) else []
        beat_map_str = ""
        if isinstance(beats_list, list) and beats_list:
            bm_lines = [f"B{b.get('beat_id', i+1)} [{b.get('archetype', 'photo')}]: {str(b.get('caption_text') or '')[:42]}" for i, b in enumerate(beats_list[:8])]
            beat_map_str = "\n📋 Beat Map (tap 'Fix Specific Beat' or reply 'Beat 3 fix...'):\n" + "\n".join(bm_lines) + "\n"
        if isinstance(qa, dict) and qa.get("qa_score"):
            qa_line = (
                f"Super-Agent QA: {qa.get('qa_score')}/100 ({qa.get('verdict', 'APPROVED')}) | "
                f"Blanks: {qa.get('blank_frames', 0)} | Auto-Healed: {qa.get('healed_count', 0)}\n"
            )

        media_target: Any = local_mp4 if (local_mp4 and Path(local_mp4).is_file()) else draft.get("video_path")
        badge = "URGENT BREAKING TREND (30-MIN POST)" if draft["mode"] == "breaking" else "SUPER-AGENT QA PASSED • READY FOR REVIEW"
        cap = (
            f"[{badge}] Draft #{draft_id} (v{draft['version']})\n"
            f"Niche: {draft['niche'].upper()} | Style: {draft['style']}\n"
            f"Topic: {draft['topic']}\n"
            f"{qa_line}{beat_map_str}"
            f"Post Slot: {fmt_ist(draft['scheduled_for_ist'])}\n\n"
            "Koi bhi change chahiye? Bas is video par REPLY karo ya Hinglish mein likho "
            "(jaise: 'beat 4 ki photo badlo', 'hook aur tez karo') — turant v"
            f"{draft['version'] + 1} ban kar aa jayega!"
        )
        mid = self.send_video(media_target, caption=cap, chat_id=cid, reply_markup=self._approval_keyboard(draft_id))
        if mid:
            mem.update_scheduled_post(draft_id, tg_message_id=mid)


    def format_brief(self, mem: BrainMemory) -> str:
        pbs = mem.get_all_playbooks()
        if not pbs:
            return "Abhi koi playbook train nahi hua. /scan bhejo."
        lines = ["DAILY VIRAL BRAIN REPORT (7 NICHES)", "==================================="]
        for pb in pbs:
            lines.append(f"\n[{pb['niche'].upper()}] (Style: {pb['recommended_style']})")
            for idx, idea in enumerate((pb.get("top_ideas") or [])[:2], 1):
                lines.append(f"  {idx}. [{idea.get('viral_score', 85)}/100] {idea['topic']}")
        lines.append(
            "\nReply naturally in Hinglish:\n"
            "- 'In sab pe video bnao' ya 'Top 3 banao' -> Alag-alag sequential videos\n"
            "- Kisi ek topic ka naam bhejo -> Instant HD Short\n"
            "- 'Status batao' -> Live rendering + batch queue check"
        )
        return "\n".join(lines)

    # --- Natural Language Intent Classifier (Turns Telegram into Conversational AI Producer!) ---
    def _classify_owner_message(self, text: str, active_draft: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        low = text.strip().lower()
        # Fast deterministic shortcuts for obvious single-intent replies
        if active_draft and re.fullmatch(r"(ok|okay|approve|approved|approve kar do|haan|yes|done|lock|post kar do|schedule kar do|sahi hai|badhiya hai)[.! ]*", low):
            return {"action": "APPROVE", "detail": ""}
        if active_draft and re.fullmatch(r"(cancel|cancel kar do|mat daalo|delete|drop|rehnedo|skip)[.! ]*", low):
            return {"action": "CANCEL", "detail": ""}

        if not any((os.getenv(k) or "").strip() for k in ("SARVAM_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEYS", "CLOUDFLARE_API_TOKEN")):
            return {"action": "REVISE" if active_draft else "MAKE_CUSTOM", "detail": text}

        draft_ctx = (
            f"ACTIVE PENDING DRAFT #{active_draft['id']}: niche={active_draft['niche']}, topic='{active_draft['topic']}', scheduled={fmt_ist(active_draft['scheduled_for_ist'])}"
            if active_draft
            else "ACTIVE PENDING DRAFT: None"
        )
        prompt = (
            "You are the Intent Router for an Indian YouTube Shorts / Reels AI Producer Bot.\n"
            f"{draft_ctx}\n"
            f"AVAILABLE NICHES: {', '.join(DEFAULT_WATCHLIST.keys())}\n"
            f"OWNER MESSAGE: {text}\n\n"
            "Classify what the owner wants into ONE action:\n"
            "- APPROVE: Owner approves the active draft for posting.\n"
            "- CANCEL: Owner wants to cancel/discard the active draft.\n"
            "- NEW_IDEA: Owner dislikes the active draft's topic/video and wants AI to think of a completely NEW fresh topic.\n"
            "- REVISE: Owner wants specific edits/fixes to the active draft (e.g., fix hook, remove map, fix voice/facts, better visuals, better ending).\n"
            "- MAKE_CUSTOM: Owner is asking to create a brand new video on a specific topic or niche (extract 'topic' and best 'niche').\n"
            "- RESCHEDULE: Owner wants to change posting time (extract 'hhmm' like '09:00' or '20:30').\n"
            "- CHAT: Owner is asking a general question or status check.\n\n"
            'Return ONLY JSON: {"action": "...", "detail": "concise instruction or topic", "niche": "cricket_sports|tech_ai|finance_business|india_geopolitics|science_mystery|history_untold|breaking_news", "hhmm": ""}'
        )
        try:
            j, _ = _call_sarvam_json("Return ONLY valid JSON.", prompt, temperature=0.1, max_tokens=250)
            if isinstance(j, dict):
                return {
                    "action": str(j.get("action") or "CHAT").upper(),
                    "detail": str(j.get("detail") or text).strip(),
                    "niche": str(j.get("niche") or "breaking_news").strip().lower(),
                    "hhmm": str(j.get("hhmm") or "").strip(),
                }
        except Exception as exc:
            print(f"[TelegramHQ WARN] Intent router fallback: {exc}")
        return {"action": "REVISE" if active_draft else "MAKE_CUSTOM", "detail": text, "niche": "breaking_news", "hhmm": ""}

    # --- Render + Queue Producer Helper ---
    def _sync_telegram_draft_cloud(
        self,
        mp4: Path,
        script_plan: Dict[str, Any],
        niche: str,
        topic: str,
        mode: str,
    ) -> str:
        """Upload Telegram-produced MP4/thumbnail to Supabase Storage and attach honest _publish_meta."""
        video_url = ""
        thumb_url = ""
        try:
            from app.core.supabase_vault import sync_render_to_supabase

            thumb_p = mp4.with_suffix(".jpg")
            size_mb = round(mp4.stat().st_size / (1024 * 1024), 2) if mp4.exists() else 0.0
            dur_sec = float(((script_plan.get("_render_meta") or {}).get("duration_sec")) or 0.0)
            spoken_txt = " ".join(str(b.get("caption_text") or "") for b in (script_plan.get("beats") or []))
            sb_res = sync_render_to_supabase(
                mp4,
                thumb_p if thumb_p.is_file() else None,
                {
                    "channel_id": niche,
                    "content_mode": niche,
                    "topic": topic,
                    "title": str(script_plan.get("title") or topic),
                    "hook": str(script_plan.get("hook_top") or ""),
                    "script_text": spoken_txt,
                    "llm_source": str(script_plan.get("model") or ""),
                    "duration_sec": dur_sec,
                    "file_size_mb": size_mb,
                },
            )
            video_url = str(sb_res.get("video_url") or "")
            thumb_url = str(sb_res.get("thumbnail_url") or "")
        except Exception as exc:
            print(f"[TelegramHQ WARN] Supabase upload skipped/failed: {exc}")

        try:
            from brain.studio_config import (
                check_platform_credentials,
                load_studio_settings,
                resolve_effective_settings,
            )

            eff = resolve_effective_settings(load_studio_settings(), niche)
            creds_now = check_platform_credentials(niche)
            plats = eff["platforms"]
            pm = dict(script_plan.get("_publish_meta") or {})
            pm.update(
                {
                    "video_url": video_url or pm.get("video_url", ""),
                    "thumbnail_url": thumb_url or pm.get("thumbnail_url", ""),
                    "approval_mode": eff.get("approval_mode", "approval_required"),
                    "platforms": plats,
                    "yt_privacy": eff.get("yt_privacy", "unlisted"),
                    "yt_status": ("Pending Approval" if "youtube" in plats else "Disabled"),
                    "ig_status": ("Pending Approval" if "instagram" in plats else "Disabled"),
                    "yt_configured": creds_now["youtube"]["configured"],
                    "ig_configured": creds_now["instagram"]["configured"],
                    "trigger_source": f"telegram_{mode}",
                    "category_label": eff.get("category_label", niche),
                }
            )
            script_plan["_publish_meta"] = pm
        except Exception:
            pass
        return video_url or str(mp4)

    def produce_draft_for_approval(
        self,
        mem: BrainMemory,
        niche: str,
        topic: str = "",
        style: str = "",
        mode: str = "scheduled",
        custom_hhmm: str = "",
        cid: Optional[str] = None,
    ) -> Optional[int]:
        from brain.playbook_trainer import train_niche_playbook
        from brain.spy_radar import scan_niche_radar
        from brain.studio_config import load_studio_settings, slugify_category
        from v2_studio.render_v2 import render_v2_short

        norm_niche = slugify_category(niche) if niche else "breaking_news"
        known_cats = (load_studio_settings().get("categories") or {})
        niche = norm_niche if (norm_niche in DEFAULT_WATCHLIST or norm_niche in known_cats) else "breaking_news"
        if not topic:
            pb = mem.get_playbook(niche)
            if not pb or not pb.get("top_ideas"):
                res = scan_niche_radar(mem, niche)
                pb = train_niche_playbook(mem, niche, res)
            used_low = {t.lower() for t in mem.get_recent_produced_topics(limit=35)}
            chosen = None
            for cand in (pb.get("top_ideas") or []):
                if cand["topic"].lower() not in used_low:
                    chosen = cand
                    break
            if not chosen:
                res = scan_niche_radar(mem, niche)
                pb = train_niche_playbook(mem, niche, res)
                chosen = (pb.get("top_ideas") or [{"topic": f"Latest {niche} breakthrough in India", "style": NICHE_DEFAULT_STYLE.get(niche, "aevy_doc")}])[0]
            topic = chosen["topic"]
            style = style or chosen.get("style") or NICHE_DEFAULT_STYLE.get(niche, "aevy_doc")
        else:
            style = style or NICHE_DEFAULT_STYLE.get(niche, "aevy_doc")

        sched_dt = compute_next_schedule_slot(custom_hhmm=custom_hhmm, urgent_minutes=30 if mode == "breaking" else 0)
        self.send_text(
            f"Producing Draft ({niche.upper()} | {mode.upper()}):\n"
            f"Topic: {topic}\nTarget Slot: {fmt_ist(sched_dt)}\n(~2-3 mins lag rahe hain, video ready hote hi approval ke liye bhejunga...)",
            cid,
        )

        # [SAFETY-WRAP-26]
        try:
            with self._render_lock:
                mp4 = render_v2_short(topic, style=style, niche=niche)
        except Exception as exc:
            print(f"[TelegramHQ ERROR] Render failed for '{topic}': {exc}")
            self.send_text(f"Render error aaya ({topic}):\n{str(exc)[:300]}\nDobara try karne ke liye /schedule ya /make bhejo.", cid)
            return None

        script_plan = {}
        sidecar = mp4.with_suffix(".script.json")
        if sidecar.is_file():
            try:
                script_plan = json.loads(sidecar.read_text(encoding="utf-8"))
            except Exception:
                pass

        media_ref = self._sync_telegram_draft_cloud(mp4, script_plan, niche, topic, mode)
        draft_id = mem.create_scheduled_post(
            niche=niche,
            topic=topic,
            style=style,
            scheduled_for_ist=sched_dt.isoformat(),
            video_path=media_ref,
            script_plan=script_plan,
            mode=mode,
        )
        mem.log_produced_video(niche, topic, style, media_ref, status="synced" if media_ref.startswith("http") else "rendered")
        try:
            mem.sync_local_to_cloud()
        except Exception:
            pass
        self.send_approval_video(mem, draft_id, cid)
        return draft_id

    def revise_existing_draft(self, mem: BrainMemory, draft_id: int, feedback: str, cid: Optional[str] = None) -> None:
        from v2_studio.render_v2 import render_v2_short

        draft = mem.get_scheduled_post(draft_id)
        if not draft:
            self.send_text("Koi active draft nahi mila revise karne ke liye.", cid)
            return

        new_ver = int(draft["version"]) + 1
        hist = list(draft.get("feedback_log") or [])
        hist.append({"version": new_ver, "feedback": feedback, "at": ist_now().isoformat(timespec="seconds")})
        mem.update_scheduled_post(draft_id, status="revising", feedback_log=hist)
        self.send_text(
            f"Samajh gaya! Draft #{draft_id} (v{new_ver}) ko tumhare feedback ke hisaab se fix kar raha hun:\n"
            f"\"{feedback}\"\n(~2-3 mins mein updated video bhejunga...)",
            cid,
        )

        try:
            with self._render_lock:
                mp4 = render_v2_short(
                    draft["topic"],
                    style=draft["style"],
                    niche=draft["niche"],
                    user_feedback=feedback,
                    prev_script=draft.get("script_plan"),
                )
        except Exception as exc:
            print(f"[TelegramHQ ERROR] Revision failed for Draft #{draft_id}: {exc}")
            mem.update_scheduled_post(draft_id, status="pending_approval")
            self.send_text(f"Revision v{new_ver} fail hui:\n{str(exc)[:300]}\nDraft #{draft_id} wapas pending mein hai.", cid)
            return

        new_script = {}
        sidecar = mp4.with_suffix(".script.json")
        if sidecar.is_file():
            try:
                new_script = json.loads(sidecar.read_text(encoding="utf-8"))
            except Exception:
                pass

        media_ref = self._sync_telegram_draft_cloud(mp4, new_script, draft["niche"], draft["topic"], draft.get("mode") or "revised")
        mem.update_scheduled_post(
            draft_id,
            video_path=media_ref,
            script_plan=new_script,
            version=new_ver,
            status="pending_approval",
        )
        try:
            mem.sync_local_to_cloud()
        except Exception:
            pass
        self.send_approval_video(mem, draft_id, cid)

    def replace_draft_with_fresh_idea(self, mem: BrainMemory, draft_id: int, cid: Optional[str] = None) -> None:
        draft = mem.get_scheduled_post(draft_id)
        if not draft:
            return
        mem.update_scheduled_post(draft_id, status="cancelled")
        self.send_text(f"Draft #{draft_id} drop kar diya! '{draft['niche']}' ke liye naya fresh viral topic soch kar video bana raha hun...", cid)
        self.produce_draft_for_approval(mem, niche=draft["niche"], mode=draft["mode"], cid=cid)

    # --- Background 24/7 Scheduler + Instant Breaking Trend Radar Thread ---
    def _scheduler_and_breaking_loop(self) -> None:
        from brain.playbook_trainer import train_niche_playbook
        from brain.spy_radar import scan_niche_radar

        mem = BrainMemory()
        last_breaking_scan = time.monotonic() - (17 * 60)  # First auto breaking scan runs 3 mins after boot
        breaking_interval_sec = 20 * 60  # Check breaking radar every 20 minutes

        while not self._stop_evt.is_set():
            try:
                now = ist_now()

                # 1. Dispatch APPROVED posts when their scheduled IST time arrives (REAL publisher check — zero fake posts!)
                for post in mem.list_scheduled_posts(statuses=["approved"], limit=10):
                    sched_dt = datetime.fromisoformat(post["scheduled_for_ist"]).astimezone(IST)
                    if now >= sched_dt:
                        from brain.publisher import publish_to_instagram, publish_to_youtube
                        from brain.studio_config import load_studio_settings, resolve_effective_settings

                        sp = dict(post.get("script_plan") or {})
                        pm = dict(sp.get("_publish_meta") or {})
                        eff = resolve_effective_settings(load_studio_settings(), post["niche"])
                        plats = pm.get("platforms") or eff["platforms"]
                        vid_url = str(pm.get("video_url") or (post["video_path"] if str(post.get("video_path") or "").startswith("https://") else ""))
                        local_vp = Path(post["video_path"]) if post.get("video_path") and not str(post["video_path"]).startswith("http") else None
                        pub_lines = []
                        any_ok = False
                        any_setup = False
                        if "youtube" in plats:
                            yr = publish_to_youtube(
                                video_path=local_vp,
                                video_url=vid_url,
                                title=str(sp.get("title") or post["topic"]),
                                description=str(sp.get("hook_yellow") or post["topic"]),
                                tags=eff["yt_hashtags"],
                                niche=post["niche"],
                                privacy=str(pm.get("yt_privacy") or eff["yt_privacy"]),
                                category_id=eff["yt_category_id"],
                            )
                            pm["yt_status"] = yr.get("status", "")
                            pm["yt_url"] = yr.get("url", pm.get("yt_url", ""))
                            pm["yt_error"] = yr.get("error", "")
                            any_ok = any_ok or bool(yr.get("ok"))
                            any_setup = any_setup or (yr.get("status") == "Token/Setup Needed")
                            pub_lines.append(f"YouTube: {yr.get('status')} {yr.get('url') or yr.get('error') or ''}".strip())
                        if "instagram" in plats:
                            ir = publish_to_instagram(
                                video_url=vid_url,
                                caption=f"{sp.get('title') or post['topic']}",
                                niche=post["niche"],
                            )
                            pm["ig_status"] = ir.get("status", "")
                            pm["ig_url"] = ir.get("url", pm.get("ig_url", ""))
                            pm["ig_error"] = ir.get("error", "")
                            any_ok = any_ok or bool(ir.get("ok"))
                            any_setup = any_setup or (ir.get("status") == "Token/Setup Needed")
                            pub_lines.append(f"Instagram: {ir.get('status')} {ir.get('url') or ir.get('error') or ''}".strip())

                        sp["_publish_meta"] = pm
                        new_status = "published" if any_ok else ("setup_needed" if any_setup else "failed")
                        mem.update_scheduled_post(post["id"], status=new_status, script_plan=sp)
                        self.send_text(
                            f"POST TIME REACHED! Draft #{post['id']} ({post['niche'].upper()})\n"
                            f"Topic: {post['topic']}\n" + ("\n".join(pub_lines) or f"Status: {new_status}")
                        )

                # 2. Send 30-minute advance reminder for UNAPPROVED pending drafts (NEVER posts without approval!)
                for post in mem.list_scheduled_posts(statuses=["pending_approval"], limit=10):
                    if post.get("reminder_sent"):
                        continue
                    sched_dt = datetime.fromisoformat(post["scheduled_for_ist"]).astimezone(IST)
                    mins_left = (sched_dt - now).total_seconds() / 60.0
                    if 0 < mins_left <= 30:
                        mem.update_scheduled_post(post["id"], reminder_sent=True)
                        self.send_text(
                            f"REMINDER: Draft #{post['id']} ka post time ({fmt_ist(sched_dt)}) sirf {int(mins_left)} min door hai aur abhi APPROVE nahi hua hai!\n"
                            f"Topic: {post['topic']}\nApprove karne ke liye 'approve' likho ya button dabao.",
                            reply_markup=self._approval_keyboard(post["id"]),
                        )

                # 3. Auto Breaking Trend Radar (every 20 mins, only if no breaking draft is already pending)
                if time.monotonic() - last_breaking_scan >= breaking_interval_sec:
                    last_breaking_scan = time.monotonic()
                    pending_br = [p for p in mem.list_scheduled_posts(statuses=["pending_approval", "revising"]) if p["mode"] == "breaking"]
                    if not pending_br and not self._render_lock.locked():
                        res = scan_niche_radar(mem, "breaking_news")
                        pb = train_niche_playbook(mem, "breaking_news", res)
                        used_low = {t.lower() for t in mem.get_recent_produced_topics(limit=35)}
                        for idea in (pb.get("top_ideas") or [])[:2]:
                            if int(idea.get("viral_score", 0)) >= 93 and idea["topic"].lower() not in used_low:
                                self.send_text(
                                    f"BREAKING TREND DETECTED (Score {idea['viral_score']}/100)!\n"
                                    f"Topic: {idea['topic']}\n"
                                    "Abhi turant render karke 30-min post slot par approval ke liye bhej raha hun..."
                                )
                                self.produce_draft_for_approval(
                                    mem,
                                    niche="breaking_news",
                                    topic=idea["topic"],
                                    style=idea.get("style", "aevy_doc"),
                                    mode="breaking",
                                )
                                break
            except Exception as exc:
                print(f"[Scheduler WARN] {exc}")
            self._stop_evt.wait(30.0)

    def run_polling_bot(self) -> None:
        if not self.token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN is missing in .env")
        from brain.playbook_trainer import train_niche_playbook
        from brain.spy_radar import scan_niche_radar

        mem = BrainMemory()
        mem.seed_watchlist(DEFAULT_WATCHLIST)

        # Start 24/7 background Scheduler & Breaking Radar thread
        bg_thread = threading.Thread(target=self._scheduler_and_breaking_loop, daemon=True)
        bg_thread.start()

        offset = 0
        print("[TelegramHQ] AI Producer + Advance Scheduler + Breaking Radar LIVE!")
        if self.chat_id:
            self.send_text(
                "AI Producer v2.5 ONLINE (7 Niches + Advance Approval Queue + Breaking 30-Min Radar + Conversational Edits)!\n\n"
                "Try karo:\n"
                "- /schedule cricket_sports 09:00  (Advance review)\n"
                "- /breaking                       (Instant 30-min breaking video)\n"
                "- /niches  |  /queue  |  /trends  |  /status\n"
                "Ya kisi bhi video par seedha Hinglish mein reply karo changes ke liye!"
            )

        while True:
            try:
                with httpx.Client(timeout=40.0) as client:
                    r = client.get(
                        f"{self.base_url}/getUpdates",
                        params={"offset": offset, "timeout": 25, "allowed_updates": json.dumps(["message", "callback_query"])},
                    )
                if r.status_code != 200:
                    time.sleep(3)
                    continue

                for upd in (r.json().get("result") or []):
                    offset = max(offset, int(upd["update_id"]) + 1)

                    # --- A. Inline Keyboard Button Clicks ---
                    cb = upd.get("callback_query")
                    if cb:
                        cb_id = str(cb.get("id") or "")
                        data = str(cb.get("data") or "")
                        cid = str(((cb.get("message") or {}).get("chat") or {}).get("id") or "")
                        if self.chat_id and cid != self.chat_id:
                            continue
                        if ":" in data:
                            act, did_s = data.split(":", 1)
                            did = int(did_s) if did_s.isdigit() else 0
                            draft = mem.get_scheduled_post(did)
                            if act == "approve" and draft:
                                mem.update_scheduled_post(did, status="approved")
                                self.answer_callback(cb_id, f"Draft #{did} Approved!")
                                self.send_text(
                                    f"APPROVED & LOCKED! Draft #{did}\nTopic: {draft['topic']}\n"
                                    f"Post Time: {fmt_ist(draft['scheduled_for_ist'])}",
                                    cid,
                                )
                            elif act == "cancel" and draft:
                                mem.update_scheduled_post(did, status="cancelled")
                                self.answer_callback(cb_id, f"Draft #{did} Cancelled")
                                self.send_text(f"Draft #{did} cancel kar diya gaya.", cid)
                            elif act == "autofix" and draft:
                                self.answer_callback(cb_id, "Super-Agent visuals & pacing fix kar raha hai...")
                                threading.Thread(
                                    target=self.revise_existing_draft,
                                    args=(mem, did, "Replace any weak or mismatched visuals with cleaner real-world photos, sharpen hook, keep zero blank frames.", cid),
                                    daemon=True,
                                ).start()
                            elif act == "newidea" and draft:
                                self.answer_callback(cb_id, "Naya fresh topic bana raha hun...")
                                threading.Thread(
                                    target=self.replace_draft_with_fresh_idea,
                                    args=(mem, did, cid),
                                    daemon=True,
                                ).start()
                        continue

                    # --- B. Incoming Text Commands & Natural Conversational Replies ---
                    msg = upd.get("message") or {}
                    text = str(msg.get("text") or "").strip()
                    cid = str((msg.get("chat") or {}).get("id") or "")
                    if not text or not cid:
                        continue
                    if self.chat_id and cid != self.chat_id:
                        continue

                    low = text.lower()
                    if low.startswith("/status"):
                        st = mem.stats_summary()
                        self.send_text(
                            f"BRAIN & SCHEDULER STATUS\n"
                            f"Niches Active: {len(DEFAULT_WATCHLIST)}\n"
                            f"Channels Watched: {st['channels']}\n"
                            f"Tracked Videos: {st['tracked_videos']}\n"
                            f"Trained Playbooks: {st['playbooks']}\n"
                            f"Pending Approval: {st['pending_approval']}\n"
                            f"Approved & Scheduled: {st['approved_scheduled']}\n"
                            f"Supabase Cloud: {st['cloud_supabase']}",
                            cid,
                        )
                    elif low.startswith("/niches"):
                        n_lines = ["ACTIVE 7 NICHES:"] + [
                            f"- {k} (default style: {NICHE_DEFAULT_STYLE.get(k, 'aevy_doc')})"
                            for k in DEFAULT_WATCHLIST.keys()
                        ]
                        self.send_text("\n".join(n_lines), cid)
                    elif low.startswith("/trends"):
                        self.send_text(self.format_brief(mem), cid)
                    elif low.startswith("/queue"):
                        posts = mem.list_scheduled_posts(statuses=["pending_approval", "revising", "approved"], limit=10)
                        if not posts:
                            self.send_text("Queue abhi khaali hai. /schedule cricket_sports 09:00 ya /breaking bhejo!", cid)
                        else:
                            ql = ["SCHEDULED & APPROVAL QUEUE:"]
                            for p in posts:
                                ql.append(
                                    f"#{p['id']} [{p['status'].upper()}] ({p['mode']})\n"
                                    f"  {p['niche']} | {p['topic']}\n"
                                    f"  Post Time: {fmt_ist(p['scheduled_for_ist'])} (v{p['version']})"
                                )
                            self.send_text("\n".join(ql), cid)
                    elif low.startswith("/scan"):
                        parts = text.split()
                        targets = [parts[1].strip().lower()] if len(parts) >= 2 and parts[1].strip().lower() in DEFAULT_WATCHLIST else list(DEFAULT_WATCHLIST.keys())
                        self.send_text(f"Scanning {len(targets)} niche(s) & training playbooks...", cid)
                        def _do_scan(tn):
                            for n in tn:
                                res = scan_niche_radar(mem, n)
                                train_niche_playbook(mem, n, res)
                            self.send_text(self.format_brief(mem), cid)
                        threading.Thread(target=_do_scan, args=(targets,), daemon=True).start()
                    elif low.startswith("/addchannel"):
                        parts = text.split()
                        if len(parts) >= 3:
                            mem.add_channel(parts[1], parts[2])
                            self.send_text(f"Added {parts[1]} to niche '{parts[2]}'.", cid)
                        else:
                            self.send_text("Usage: /addchannel @handle cricket_sports", cid)
                    elif low.startswith("/breaking"):
                        threading.Thread(
                            target=self.produce_draft_for_approval,
                            args=(mem, "breaking_news", "", "", "breaking", "", cid),
                            daemon=True,
                        ).start()
                    elif low.startswith("/schedule") or low.startswith("/auto"):
                        parts = text.split()
                        niche = parts[1].strip().lower() if len(parts) >= 2 else "cricket_sports"
                        hhmm = parts[2].strip() if len(parts) >= 3 else ""
                        threading.Thread(
                            target=self.produce_draft_for_approval,
                            args=(mem, niche, "", "", "scheduled", hhmm, cid),
                            daemon=True,
                        ).start()
                    elif low.startswith("/make "):
                        topic = text[6:].strip()
                        threading.Thread(
                            target=self.produce_draft_for_approval,
                            args=(mem, "breaking_news", topic, "", "scheduled", "", cid),
                            daemon=True,
                        ).start()
                    else:
                        # --- CONVERSATIONAL AI PRODUCER MODE (Natural Hinglish/English feedback!) ---
                        reply_mid = int(((msg.get("reply_to_message") or {}).get("message_id")) or 0)
                        target_draft = mem.get_post_by_tg_message(reply_mid) if reply_mid else mem.get_latest_active_draft()
                        intent = self._classify_owner_message(text, target_draft)
                        act = intent["action"]

                        if act == "APPROVE" and target_draft:
                            mem.update_scheduled_post(target_draft["id"], status="approved")
                            self.send_text(
                                f"Done! Draft #{target_draft['id']} APPROVED & LOCKED for {fmt_ist(target_draft['scheduled_for_ist'])}.",
                                cid,
                            )
                        elif act == "CANCEL" and target_draft:
                            mem.update_scheduled_post(target_draft["id"], status="cancelled")
                            self.send_text(f"Draft #{target_draft['id']} cancel kar diya.", cid)
                        elif act == "RESCHEDULE" and target_draft and intent.get("hhmm"):
                            new_dt = compute_next_schedule_slot(custom_hhmm=intent["hhmm"])
                            mem.update_scheduled_post(target_draft["id"], scheduled_for_ist=new_dt.isoformat(), reminder_sent=False)
                            self.send_text(f"Draft #{target_draft['id']} ka post time update kar diya: {fmt_ist(new_dt)}", cid)
                        elif act == "NEW_IDEA" and target_draft:
                            threading.Thread(
                                target=self.replace_draft_with_fresh_idea,
                                args=(mem, target_draft["id"], cid),
                                daemon=True,
                            ).start()
                        elif act == "REVISE" and target_draft:
                            threading.Thread(
                                target=self.revise_existing_draft,
                                args=(mem, target_draft["id"], text, cid),
                                daemon=True,
                            ).start()
                        elif act == "MAKE_CUSTOM":
                            n_pick = intent.get("niche") if intent.get("niche") in DEFAULT_WATCHLIST else "breaking_news"
                            threading.Thread(
                                target=self.produce_draft_for_approval,
                                args=(mem, n_pick, intent.get("detail") or text, "", "scheduled", "", cid),
                                daemon=True,
                            ).start()
                        else:
                            self.send_text(
                                "Samajh gaya! Aap direct ye kar sakte ho:\n"
                                "- '/schedule cricket_sports 09:00' -> Advance draft + approval\n"
                                "- '/breaking' -> Instant 30-min breaking video\n"
                                "- Kisi bhi video par reply karke changes likh do!",
                                cid,
                            )
            except KeyboardInterrupt:
                self._stop_evt.set()
                break
            except Exception as exc:
                print(f"[TelegramHQ WARN] poll error: {exc}")
                time.sleep(4)
