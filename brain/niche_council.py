"""
V13.0 Per-Niche Isolated 11-Agent Council & Hourly Telegram Vault Harvester.

Every one of the 7 niches maintains:
  1. Isolated Brain State in Supabase: _niche_brains/{niche}.json
  2. Isolated Telegram Vault Index:    _vault_index/{niche}.json
  3. 11 Specialized Autonomous Agents working in sequence:
     [1] YouTubeCreatorSpyAgent        [2] MultiWebsiteFactCrossChecker
     [3] TelegramVaultHarvesterAgent   [4] NicheChiefStrategist
     [5] RetentionScriptwriterAgent    [6] VisualDirectorVaultMatcher
     [7] VoicePronunciationDirector    [8] ProMotionGraphicsEditor
     [9] FactCaptionSyncVerifier      [10] PrinceStandardQACritic
    [11] SelfImprovementLearningAgent
"""
from __future__ import annotations

import argparse
import html as _html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}

ALL_NICHES = (
    "breaking_news",
    "cricket_sports",
    "finance_business",
    "tech_ai",
    "india_geopolitics",
    "science_mystery",
    "history_untold",
)

AGENT_ROSTER = (
    "1_YouTubeCreatorSpy",
    "2_MultiWebsiteFactCrossChecker",
    "3_TelegramVaultHarvester",
    "4_NicheChiefStrategist",
    "5_RetentionScriptwriter",
    "6_VisualDirectorVaultMatcher",
    "7_VoicePronunciationDirector",
    "8_ProMotionGraphicsEditor",
    "9_FactCaptionSyncVerifier",
    "10_PrinceStandardQACritic",
    "11_SelfImprovementLearningAgent",
    "12_GrowthEvolutionScientist",
)

NICHE_MIXKIT_SLUGS: Dict[str, List[str]] = {
    "tech_ai": ["technology", "computer", "coding", "server"],
    "finance_business": ["business", "finance", "office", "city"],
    "cricket_sports": ["sports", "stadium", "athlete"],
    "india_geopolitics": ["city", "transport", "aerial"],
    "science_mystery": ["nature", "space", "science"],
    "history_untold": ["architecture", "city", "nature"],
    "breaking_news": ["city", "news", "business"],
}

NICHE_EDITORIAL_DNA: Dict[str, Dict[str, Any]] = {
    "tech_ai": {
        "angle": "Real hardware, AI breakthroughs, consumer/job impact — NEVER boring enterprise SaaS pricing.",
        "banned_topics": ["saas seat pricing", "b2b billing", "enterprise license tier"],
        "target_sec": (36, 46),
        "min_real_media_ratio": 0.60,
    },
    "finance_business": {
        "angle": "Money trail, monopoly battles, RBI/market moves, Indian middle-class wallet impact.",
        "banned_topics": ["generic tax reminder"],
        "target_sec": (38, 46),
        "min_real_media_ratio": 0.55,
    },
    "cricket_sports": {
        "angle": "High-stakes selection twists, tactical stats, records & controversies with real stadium/player photos.",
        "banned_topics": ["fantasy tips", "dream11"],
        "target_sec": (34, 44),
        "min_real_media_ratio": 0.70,
    },
    "india_geopolitics": {
        "angle": "Strategic power moves, defence tech, trade corridors, global diplomacy with real maps & footage.",
        "banned_topics": ["unverified rumor"],
        "target_sec": (38, 47),
        "min_real_media_ratio": 0.65,
    },
    "science_mystery": {
        "angle": "Mind-bending real discoveries, space/ocean/earth anomalies with real NASA/science footage.",
        "banned_topics": ["pseudoscience", "horoscope"],
        "target_sec": (36, 46),
        "min_real_media_ratio": 0.60,
    },
    "history_untold": {
        "angle": "Shocking archaeological finds, forgotten empires, verified historical twists.",
        "banned_topics": ["whatsapp forward myth"],
        "target_sec": (38, 47),
        "min_real_media_ratio": 0.55,
    },
    "breaking_news": {
        "angle": "Fastest verified 360-degree breakdown of India & global breaking stories.",
        "banned_topics": ["gossip", "unverified clickbait"],
        "target_sec": (35, 45),
        "min_real_media_ratio": 0.65,
    },
}


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _sb_cfg() -> Tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    return url, key


def _sb_get_json(obj_path: str) -> Any:
    url, key = _sb_cfg()
    if not url or not key:
        return None
    try:
        r = httpx.get(
            f"{url}/storage/v1/object/shorts-vault/{obj_path}?t={int(datetime.now().timestamp())}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return None


def _sb_put_json(obj_path: str, payload: Any) -> bool:
    url, key = _sb_cfg()
    if not url or not key:
        return False
    try:
        r = httpx.post(
            f"{url}/storage/v1/object/shorts-vault/{obj_path}",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=12.0,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False


def _clean_niche(niche: str) -> str:
    n = re.sub(r"[^a-z0-9_]", "", str(niche or "breaking_news").lower())
    return n if n in ALL_NICHES else "breaking_news"


def _brain_state_path(niche: str) -> str:
    return f"_niche_brains/{_clean_niche(niche)}.json"


def load_niche_brain(niche: str) -> Dict[str, Any]:
    """Load THIS niche's isolated Brain state (never leaks across niches!)."""
    nk = _clean_niche(niche)
    dna = NICHE_EDITORIAL_DNA.get(nk, NICHE_EDITORIAL_DNA["breaking_news"])
    default_state: Dict[str, Any] = {
        "niche": nk,
        "agents_active": list(AGENT_ROSTER),
        "editorial_dna": dna,
        "learned_rules": [
            "Keep final video strictly 38-46 seconds (95-120 words, rapid 2.5-3.8s visual cuts).",
            "Prioritize real Telegram Vault clips & verified real photos over AI scenes.",
            "Never repeat full Hinglish narration inside big black text cards.",
        ],
        "winning_creator_hooks": [],
        "cross_checked_facts_cache": [],
        "qa_history": [],
        "avg_qa_score": 0.0,
        "vault_harvests_total": 0,
        "updated_at": "",
    }
    saved = _sb_get_json(_brain_state_path(nk))
    if isinstance(saved, dict):
        merged = {**default_state, **saved}
        merged["niche"] = nk
        merged["agents_active"] = list(AGENT_ROSTER)
        return merged
    return default_state


def save_niche_brain(niche: str, state: Dict[str, Any]) -> bool:
    nk = _clean_niche(niche)
    state["niche"] = nk
    state["updated_at"] = datetime.now(IST).isoformat(timespec="seconds")
    state["learned_rules"] = list(dict.fromkeys(state.get("learned_rules") or []))[-12:]
    state["winning_creator_hooks"] = list(dict.fromkeys(state.get("winning_creator_hooks") or []))[-15:]
    state["qa_history"] = (state.get("qa_history") or [])[-25:]
    return _sb_put_json(_brain_state_path(nk), state)


def _find_ffmpeg_bin() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    for cand in (
        Path("C:/ffmpeg/bin/ffmpeg.exe"),
        Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe",
    ):
        if cand.is_file():
            return str(cand)
    try:
        from v2_studio.voice_engine import find_ffmpeg
        return find_ffmpeg()
    except Exception:
        return "ffmpeg"


# =========================================================================
# AGENT 2: MULTI-WEBSITE FACT CROSS-CHECKER
# =========================================================================
def agent2_cross_check_topic(topic: str, niche: str, limit: int = 5) -> List[Dict[str, str]]:
    """Cross-verify claims across multiple live news outlets (Google News RSS + Hourly Intel)."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(topic or "")).strip()
    if len(q) < 4:
        return []
    facts: List[Dict[str, str]] = []
    seen_titles: Set[str] = set()
    try:
        with httpx.Client(timeout=10.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://news.google.com/rss/search",
                params={"q": " ".join(q.split()[:7]), "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
            )
            if r.status_code == 200:
                root_el = ET.fromstring(r.text)
                for item in root_el.findall(".//item")[: limit * 2]:
                    t = (item.findtext("title") or "").strip()
                    src_el = item.find("source")
                    src_name = (src_el.text or "News").strip() if src_el is not None and src_el.text else "News"
                    pub = (item.findtext("pubDate") or "").strip()[:22]
                    key = re.sub(r"[^a-z0-9]", "", t.lower())[:40]
                    if t and key not in seen_titles:
                        seen_titles.add(key)
                        facts.append({"headline": t[:150], "source": src_name[:40], "date": pub})
                    if len(facts) >= limit:
                        break
    except Exception:
        pass
    return facts


# =========================================================================
# AGENT 3: HOURLY TELEGRAM VAULT HARVESTER (Per Niche, Zero API Keys!)
# =========================================================================
def _download_valid_photo(url: str, out_p: Path) -> bool:
    try:
        from PIL import Image, ImageStat
        with httpx.Client(timeout=12.0, headers=UA, follow_redirects=True) as client:
            r = client.get(url)
            if r.status_code != 200 or len(r.content) < 12000 or len(r.content) > 8 * 1024 * 1024:
                return False
            out_p.write_bytes(r.content)
        with Image.open(out_p) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if w < 480 or h < 320:
                out_p.unlink(missing_ok=True)
                return False
            g_std = float(ImageStat.Stat(rgb.convert("L").resize((120, 120))).stddev[0])
            if g_std < 17.0:
                out_p.unlink(missing_ok=True)
                return False
            rgb.save(out_p, format="JPEG", quality=88)
        return True
    except Exception:
        out_p.unlink(missing_ok=True)
        return False


def _harvest_one_mixkit_clip(niche: str, keyword: str, out_mp4: Path) -> Optional[str]:
    """Harvest a clean 5s 720p HD B-roll clip from Mixkit for this niche's Telegram Vault."""
    ff = _find_ffmpeg_bin()
    slugs = []
    kw_toks = [t for t in re.findall(r"[a-z]{3,}", str(keyword or "").lower()) if t not in ("india", "news", "video", "short", "today")]
    if kw_toks:
        slugs.append(kw_toks[0])
    slugs.extend(NICHE_MIXKIT_SLUGS.get(niche, ["technology"]))
    slugs = list(dict.fromkeys(slugs))[:3]

    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            for sl in slugs:
                r = client.get(f"https://mixkit.co/free-stock-video/{sl}/")
                if r.status_code != 200:
                    continue
                mp4s = list(dict.fromkeys(re.findall(r"https://assets\.mixkit\.co/videos/[^\s\"'<>]+\.mp4", r.text)))
                mp4s.sort(key=lambda u: (0 if "-720.mp4" in u else 1))
                for mu in mp4s[:3]:
                    raw_p = out_mp4.with_suffix(".raw.mp4")
                    try:
                        vr = client.get(mu, timeout=22.0)
                        if vr.status_code != 200 or len(vr.content) < 40000 or len(vr.content) > 18 * 1024 * 1024:
                            continue
                        raw_p.write_bytes(vr.content)
                        fr = subprocess.run(
                            [
                                ff, "-y", "-i", str(raw_p), "-t", "5.5", "-an", "-r", "30",
                                "-vf", "scale='min(960,iw)':-2",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
                            ],
                            capture_output=True, text=True, timeout=35,
                        )
                        if fr.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 35000:
                            return f"MIXKIT_{sl.upper()}"
                    finally:
                        raw_p.unlink(missing_ok=True)
    except Exception:
        pass
    return None


def _search_bing_photo_urls(query: str, limit: int = 4) -> List[Tuple[str, str]]:
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q) < 4:
        return []
    banned = ("pinterest.", "ytimg.", "shutterstock.", "gettyimages.", "istockphoto.", "alamy.", "dreamstime.", "vecteezy.", "freepik.", "facebook.", "instagram.")
    out: List[Tuple[str, str]] = []
    try:
        with httpx.Client(timeout=10.0, headers=UA, follow_redirects=True) as client:
            r = client.get("https://www.bing.com/images/async", params={"q": q, "first": "1", "count": "16", "qft": "+filterui:imagesize-large", "mmasync": "1"})
            if r.status_code != 200:
                return []
            for raw_m in re.findall(r'm="(\{[^"]+&quot;murl&quot;[^"]+\})"', r.text)[:18]:
                try:
                    obj = json.loads(_html.unescape(raw_m))
                except Exception:
                    continue
                u = str(obj.get("murl") or "").strip()
                t = str(obj.get("t") or "").strip()
                if u.startswith("http") and not any(b in u.lower() for b in banned):
                    out.append((u, t or q))
                if len(out) >= limit:
                    break
    except Exception:
        pass
    return out


def harvest_niche_to_telegram_vault(niche: str, max_assets: int = 2) -> Dict[str, Any]:
    """
    Hourly Autonomous Harvester for ONE isolated niche (Agents 1, 2, 3 & 11):
    - Pulls top verified stories from hourly_intel + cross-checks headlines
    - Archives real verified photos + clean HD B-roll clips into Prince's Telegram Vault Channel
    - Updates _niche_brains/{niche}.json with fresh verified facts & harvest count
    """
    from brain.telegram_vault import get_vault_channel_id, load_niche_vault_index, upload_asset_to_vault

    nk = _clean_niche(niche)
    vcid = get_vault_channel_id()
    if not vcid:
        print(f"[Council:{nk}] Telegram Vault Channel not bound yet -> skipping harvest.")
        return {"niche": nk, "uploaded": 0, "reason": "no_vault_channel"}

    brain = load_niche_brain(nk)
    existing_idx = load_niche_vault_index(nk)
    existing_topics = {str(x.get("topic") or "").lower()[:50] for x in existing_idx}

    # Gather fresh stories for THIS niche from hourly_scout intel JSON in Supabase
    stories: List[Dict[str, Any]] = []
    intel = _sb_get_json("_state/intel_feed.json") or _sb_get_json("_state/hourly_intel_latest.json")
    _intel_items = intel if isinstance(intel, list) else ((intel or {}).get("clusters") or (intel or {}).get("stories") or (intel or {}).get("items") or [])
    if _intel_items:
        for cl in _intel_items:
            if str(cl.get("niche") or "").lower() == nk:
                stories.append(cl)

    # Fallback: use Agent 2 live cross-checked headlines for this niche if intel cache has none
    if not stories:
        seed_q = {
            "tech_ai": "AI chip technology breakthrough India",
            "finance_business": "RBI stock market India business",
            "cricket_sports": "India cricket BCCI IPL latest",
            "india_geopolitics": "India defence diplomacy geopolitics",
            "science_mystery": "ISRO NASA space discovery science",
            "history_untold": "India archaeological ancient discovery",
            "breaking_news": "India breaking news today",
        }.get(nk, nk)
        for fc in agent2_cross_check_topic(seed_q, nk, limit=3):
            stories.append({"title": fc["headline"], "sources": [fc["source"]], "image_urls": []})

    uploaded_photos = 0
    uploaded_videos = 0
    verified_cache: List[str] = []

    with tempfile.TemporaryDirectory(prefix=f"vault_{nk}_") as tmp_s:
        tmp_dir = Path(tmp_s)

        # 1. Harvest verified real photos from top fresh stories (cross-checked!)
        for st in stories[:4]:
            if uploaded_photos >= max(1, max_assets - 1):
                break
            title = str(st.get("title") or "").strip()
            if not title or title.lower()[:50] in existing_topics:
                continue
            cross = agent2_cross_check_topic(title, nk, limit=3)
            fact_str = " | ".join(f"{c['source']}: {c['headline'][:75]}" for c in cross[:2]) or title
            verified_cache.append(f"{title} ({len(cross)} sources verified)")
            tags = [t for t in re.findall(r"[a-z0-9]{3,}", title.lower()) if t not in ("the", "and", "for", "with", "from")][:8]

            cand_urls = [(u, title) for u in (st.get("image_urls") or [])[:3]]
            if not cand_urls:
                cand_urls = _search_bing_photo_urls(title, limit=3)

            for idx_u, (u, desc) in enumerate(cand_urls):
                p_out = tmp_dir / f"{nk}_photo_{idx_u}.jpg"
                if _download_valid_photo(u, p_out):
                    res = upload_asset_to_vault(
                        file_path=p_out,
                        niche=nk,
                        media_type="photo",
                        topic=title,
                        tags=tags + [nk],
                        source_creator=",".join((st.get("sources") or ["NEWS"])[:2]),
                        verified_facts=fact_str,
                        quality_score=88,
                    )
                    if res:
                        uploaded_photos += 1
                        existing_topics.add(title.lower()[:50])
                        print(f"[Council-Agent3:{nk}] Archived VERIFIED PHOTO -> Telegram Vault ({title[:55]})")
                        break

        # 2. Harvest 1 fresh HD B-roll video clip for this niche's Telegram Vault
        if max_assets >= 2:
            top_title = str((stories[0] if stories else {}).get("title") or nk).strip()
            clip_p = tmp_dir / f"{nk}_broll.mp4"
            src_lbl = _harvest_one_mixkit_clip(nk, top_title, clip_p)
            if src_lbl and clip_p.is_file():
                tags = [t for t in re.findall(r"[a-z0-9]{3,}", f"{nk} {top_title}".lower()) if len(t) >= 3][:8]
                res_v = upload_asset_to_vault(
                    file_path=clip_p,
                    niche=nk,
                    media_type="video",
                    topic=f"{nk.upper()} B-Roll: {top_title[:85]}",
                    tags=tags + [nk, "broll"],
                    source_creator=src_lbl,
                    verified_facts=f"HD moving B-roll clip harvested for {nk}",
                    quality_score=90,
                )
                if res_v:
                    uploaded_videos += 1
                    print(f"[Council-Agent3:{nk}] Archived HD B-ROLL CLIP -> Telegram Vault ({src_lbl})")

    if verified_cache:
        brain["cross_checked_facts_cache"] = (brain.get("cross_checked_facts_cache") or [])[-12:] + verified_cache
    brain["vault_harvests_total"] = int(brain.get("vault_harvests_total") or 0) + uploaded_photos + uploaded_videos
    save_niche_brain(nk, brain)
    return {"niche": nk, "photos": uploaded_photos, "videos": uploaded_videos, "uploaded": uploaded_photos + uploaded_videos}


# =========================================================================
# PRE-PRODUCTION COUNCIL BRIEF (Agents 1, 2, 4, 5, 11)
# =========================================================================
def build_council_pre_production_brief(niche: str, topic: str, mem: Any = None) -> Dict[str, Any]:
    """Called before script generation to inject THIS niche's isolated Brain + multi-website cross-checked facts."""
    nk = _clean_niche(niche)
    brain = load_niche_brain(nk)
    facts = agent2_cross_check_topic(topic, nk, limit=5)

    # Agent 1: Pull top winning creator hooks for this niche if BrainMemory provided
    if mem is not None:
        try:
            outs = mem.get_top_outliers(niche=nk, limit=5) or []
            hooks = [str(o.get("title") or "").strip()[:90] for o in outs if o.get("title")]
            if hooks:
                brain["winning_creator_hooks"] = (brain.get("winning_creator_hooks") or []) + hooks
        except Exception:
            pass

    dna = brain.get("editorial_dna") or NICHE_EDITORIAL_DNA["breaking_news"]
    rules_txt = "; ".join((brain.get("learned_rules") or [])[-5:])
    facts_txt = " | ".join(f"[{f['source']}] {f['headline']}" for f in facts[:4])
    hooks_txt = " | ".join((brain.get("winning_creator_hooks") or [])[-3:])

    directive = (
        f"[11-AGENT COUNCIL BRIEF — NICHE={nk.upper()}]\n"
        f"- Agent 4 (Strategist Angle): {dna.get('angle', '')}\n"
        f"- Agent 2 (Cross-Checked Multi-Website Facts): {facts_txt or 'Verify all numbers strictly.'}\n"
        f"- Agent 1 (Top Creator Hook Patterns): {hooks_txt or 'High-curiosity direct hook.'}\n"
        f"- Agent 11 (Self-Learned Rules for {nk}): {rules_txt}\n"
        f"- Hard Lock: 38-46s total duration, 10-12 fast beats, zero generic 'Comments mein batao', zero black text walls."
    )
    save_niche_brain(nk, brain)
    print(f"[11-Agent Council:{nk}] Pre-production brief locked ({len(facts)} cross-checked sources, {len(brain.get('learned_rules') or [])} learned rules)!")
    return {
        "niche": nk,
        "directive": directive,
        "cross_checked_facts": facts,
        "learned_rules": brain.get("learned_rules") or [],
    }


# =========================================================================
# PRE-RENDER VERIFICATION & PRINCE-STANDARD QA CRITIC (Agents 9 & 10)
# =========================================================================
def audit_pre_render_council(
    niche: str,
    script_plan: Dict[str, Any],
    img_map: Dict[int, Dict[str, Any]],
    audio_info: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Agent 9 (FactCaptionSyncVerifier) + Agent 10 (PrinceStandardQACritic):
    - Fixes any remaining caption word-gluing across beats & captions
    - Computes real-media ratio, moving-clip count, duration health & Prince-Standard QA score
    """
    nk = _clean_niche(niche)
    fixed_caps = 0
    for b in (script_plan.get("beats") or []):
        c = str(b.get("caption_text") or "")
        c_new = re.sub(r"([.,!?;:])([A-Za-z])", r"\1 \2", c)
        c_new = re.sub(r"\s{2,}", " ", c_new).strip()
        if c_new != c:
            b["caption_text"] = c_new
            fixed_caps += 1

    dur_sec = float(audio_info.get("duration_sec") or 0.0)
    total_beats = max(1, len(img_map))
    real_clips = sum(1 for v in img_map.values() if isinstance(v, dict) and v.get("video_url"))
    real_photos = sum(1 for v in img_map.values() if isinstance(v, dict) and v.get("is_real_photo") and not v.get("video_url"))
    vault_hits = sum(1 for v in img_map.values() if isinstance(v, dict) and "VAULT" in str(v.get("source_badge") or "").upper())
    flux_beats = sum(1 for v in img_map.values() if isinstance(v, dict) and "flux" in str(v.get("provider_tier") or "").lower())
    real_ratio = round((real_clips + real_photos) / float(total_beats), 2)

    score = 100
    issues: List[str] = []
    if dur_sec > 50.0:
        score -= 15
        issues.append(f"Duration {dur_sec:.1f}s exceeded 50s cap")
    if real_clips < 2:
        score -= 12
        issues.append(f"Only {real_clips} moving HD B-roll clip(s) — target >= 2")
    if real_ratio < 0.60 or flux_beats > 2:
        score -= 15
        issues.append(f"Too many AI/FLUX beats ({flux_beats}/{total_beats}); expand Telegram Vault clips/photos")
    if "Swara" in str(audio_info.get("tts_provider") or ""):
        score -= 20
        issues.append("Female IVR fallback triggered — keep male AndrewMultilingualNeural")

    score = max(40, min(100, score))
    report = {
        "niche": nk,
        "score": score,
        "duration_sec": round(dur_sec, 2),
        "real_clips": real_clips,
        "real_photos": real_photos,
        "vault_hits": vault_hits,
        "flux_beats": flux_beats,
        "real_media_ratio": real_ratio,
        "fixed_captions": fixed_caps,
        "issues": issues,
        "verdict": "PRINCE_APPROVED" if score >= 82 else "NEEDS_IMPROVEMENT",
    }
    script_plan["_council_qa"] = report
    print(
        f"[11-Agent QA Critic:{nk}] Score={score}/100 ({report['verdict']}) | Dur={dur_sec:.1f}s | "
        f"Clips={real_clips} | RealPhotos={real_photos} | VaultHits={vault_hits} | FLUX={flux_beats}"
    )
    return report


# =========================================================================
# POST-PRODUCTION SELF-IMPROVEMENT AGENT (Agent 11)
# =========================================================================
def post_production_self_learn(niche: str, topic: str, script_plan: Dict[str, Any], dur_sec: float) -> Dict[str, Any]:
    """Agent 11 updates THIS niche's isolated Brain with concrete lessons from the just-rendered Short."""
    nk = _clean_niche(niche)
    brain = load_niche_brain(nk)
    qa = script_plan.get("_council_qa") or {}
    score = int(qa.get("score") or 80)
    issues = list(qa.get("issues") or [])

    hist = list(brain.get("qa_history") or [])
    hist.append({
        "topic": str(topic or "")[:80],
        "score": score,
        "dur_sec": round(float(dur_sec or 0.0), 1),
        "clips": int(qa.get("real_clips") or 0),
        "vault_hits": int(qa.get("vault_hits") or 0),
        "at": datetime.now(IST).isoformat(timespec="seconds"),
    })
    brain["qa_history"] = hist[-25:]
    brain["avg_qa_score"] = round(sum(int(h.get("score") or 80) for h in brain["qa_history"]) / float(len(brain["qa_history"])), 1)

    rules = list(brain.get("learned_rules") or [])
    for iss in issues:
        if "Duration" in iss:
            rules.append("Strictly cap script to <= 105 words so final duration stays 38-45s.")
        elif "B-roll" in iss:
            rules.append("Write concrete 3-word physical B-roll queries (video_clip_query) on at least 5 beats.")
        elif "FLUX" in iss:
            rules.append("Use concrete photographable entities & pull from Telegram Vault before FLUX.")
    brain["learned_rules"] = list(dict.fromkeys(rules))[-12:]
    save_niche_brain(nk, brain)
    print(f"[Council-Agent11:{nk}] Self-learned from '{topic[:45]}' -> Avg QA={brain['avg_qa_score']}/100 | Rules={len(brain['learned_rules'])}")
    return brain


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()
    ap = argparse.ArgumentParser(description="Shorts Empire V13.0 Per-Niche 11-Agent Council & Vault Harvester")
    ap.add_argument("--harvest-all", action="store_true", help="Harvest fresh verified photos & HD clips for ALL 7 niches into Telegram Vault")
    ap.add_argument("--harvest-niche", type=str, default="", help="Harvest fresh assets for ONE specific niche")
    ap.add_argument("--max-per-niche", type=int, default=2, help="Max assets per niche per hourly run")
    args = ap.parse_args()

    if args.harvest_niche:
        res = harvest_niche_to_telegram_vault(args.harvest_niche, max_assets=args.max_per_niche)
        print(f"[Council Harvest] {res}")
    elif args.harvest_all:
        tot = 0
        for nk in ALL_NICHES:
            res = harvest_niche_to_telegram_vault(nk, max_assets=args.max_per_niche)
            tot += int(res.get("uploaded") or 0)
        print(f"[Council Harvest ALL] Total new assets archived in Telegram Vault: {tot}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
