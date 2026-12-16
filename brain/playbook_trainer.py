"""
Self-Learning Viral Playbook Trainer:
- Reads latest YouTube Outlier Winners + Live Breaking News for each niche.
- Reverse-engineers WHY top creators' videos outperformed their own channel median (2x-10x).
- Synthesizes an updated Playbook (Winning Hinglish Hooks, Viral Angles, Style, Top 5 Fresh Topics)
  and saves it to BrainMemory so v2_studio/script_director.py automatically improves every day.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

import httpx

from brain.memory import BrainMemory, ist_now
from brain.watchlist import NICHE_DEFAULT_STYLE
from v2_studio.script_director import SARVAM_URL, _call_sarvam_json, _extract_json

TRAINER_PROMPT = """You are an elite Viral Growth Strategist & YouTube Algorithm Analyst for Indian Hinglish Shorts & Reels.
Analyze today's TOP OUTLIER VIDEOS (videos that got 2x-10x more views than the creator's normal average) AND today's LIVE BREAKING NEWS for this niche.

Your job is to train our autonomous video engine by extracting what is working RIGHT NOW and proposing 5 fresh, original, high-virality Short topics (NEVER copy-paste another creator's exact video — synthesize fresh angles or combine proven viral hook formats with today's breaking news!).

RETURN ONLY VALID JSON:
{
  "winning_hooks": [
    "3-4 exact Roman Hinglish hook templates modeled on today's winning outliers (e.g., 'Ek chhoti si mistake ne $X Billion ka loss karwa diya...')"
  ],
  "viral_angles": [
    "3-4 core psychological triggers working in this niche right now (e.g., 'David vs Goliath India angle', 'Hidden fee/scam exposed')"
  ],
  "recommended_style": "finance_pro | tech_glass | aevy_doc | mystery_dark | viral_fast",
  "avoid_patterns": [
    "2-3 flat/boring patterns to avoid"
  ],
  "top_ideas": [
    {
      "topic": "Crisp 8-12 word English documentary topic title",
      "viral_score": 92,
      "style": "finance_pro",
      "hook_preview": "1-line punchy Roman Hinglish opening hook",
      "why_viral": "Short 1-line reason why this will blow up right now"
    }
  ]
}
"""


def train_niche_playbook(mem: BrainMemory, niche: str, scan_result: Dict[str, Any]) -> Dict[str, Any]:
    if not any((os.getenv(k) or "").strip() for k in ("SARVAM_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEYS", "CLOUDFLARE_API_TOKEN")):
        raise RuntimeError("No LLM API key (SARVAM/GEMINI/CLOUDFLARE) available for Brain Playbook Trainer")

    outliers = scan_result.get("top_outliers") or mem.get_top_outliers(niche=niche, limit=12)
    news = scan_result.get("live_news") or []
    already_made = mem.get_recent_produced_topics(limit=25)

    outlier_lines = []
    for o in outliers[:10]:
        outlier_lines.append(
            f"- [{o['outlier_score']}x outlier | {o['views']:,} views vs {o['median_views']:,} median | {o['channel_handle']}] {o['title']}"
        )
    news_lines = [f"- {h}" for h in news[:12]]
    done_lines = [f"- {t}" for t in already_made[:10]]

    user_msg = (
        f"TODAY'S EXACT DATE: {ist_now().strftime('%d %B %Y')}\nSTRICT FRESHNESS RULE: ALL 5 proposed top_ideas MUST be anchored in THIS WEEK'S LIVE BREAKING NEWS (NOT old 2024/2025 recycled stories!).\nNICHE: {niche}\n"
        f"DEFAULT STYLE: {NICHE_DEFAULT_STYLE.get(niche, 'aevy_doc')}\n\n"
        f"TODAY'S TOP YOUTUBE OUTLIER VIDEOS:\n" + ("\n".join(outlier_lines) or "- None") + "\n\n"
        f"TODAY'S LIVE BREAKING NEWS HEADLINES:\n" + ("\n".join(news_lines) or "- None") + "\n\n"
        f"ALREADY PRODUCED TOPICS (DO NOT REPEAT):\n" + ("\n".join(done_lines) or "- None") + "\n\n"
        "Return ONLY the JSON playbook now."
    )

    valid_styles = ("finance_pro", "tech_glass", "aevy_doc", "mystery_dark", "viral_fast")
    for _once in (1,):
        try:
            pb, model = _call_sarvam_json(TRAINER_PROMPT, user_msg, temperature=0.45, max_tokens=2200)
            style = str(pb.get("recommended_style") or NICHE_DEFAULT_STYLE.get(niche, "aevy_doc")).strip().lower()
            if style not in valid_styles:
                style = NICHE_DEFAULT_STYLE.get(niche, "aevy_doc")
            pb["recommended_style"] = style

            ideas = pb.get("top_ideas") or []
            clean_ideas = []
            for idm in ideas[:5]:
                if isinstance(idm, dict) and str(idm.get("topic") or "").strip():
                    st = str(idm.get("style") or style).strip().lower()
                    clean_ideas.append({
                        "topic": str(idm["topic"]).strip()[:110],
                        "viral_score": int(idm.get("viral_score") or 85),
                        "style": st if st in valid_styles else style,
                        "hook_preview": str(idm.get("hook_preview") or "").strip()[:140],
                        "why_viral": str(idm.get("why_viral") or "").strip()[:140],
                    })
            pb["top_ideas"] = sorted(clean_ideas, key=lambda x: x["viral_score"], reverse=True)
            mem.save_playbook(niche, pb)
            print(
                f"[Brain-Trainer] Self-trained playbook for '{niche}' via {model} | "
                f"{len(pb.get('winning_hooks', []))} hooks | {len(pb['top_ideas'])} fresh viral ideas"
            )
            return pb
        except Exception as exc:
            print(f"[Brain-Trainer WARN] {model}: {exc}")

    raise RuntimeError(f"Playbook training failed for niche={niche}")
