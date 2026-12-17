"""
V3.1 Studio Top-0.01% Universal Script Writer & Story-Driven Visual Director
- Strict 1:1 Spoken Hinglish parity between `caption_text` (Roman + crisp digits) and `tts_devanagari` (natural Hindi phonetics).
- Zero forced 3D/map/chart quotas; supports `stat_focus` for single standout verified metrics.
- Zero blank `must_show` fields, zero spelled-out caption numbers, zero filler beats.
"""
import json
import re
import unicodedata
from typing import Dict, List, Tuple

from .config import call_gemini_json

DEVANAGARI_PRONUNCIATION_FIXES = [
    (r"\bCUDA\b", "क्यूडा"),
    (r"\bNvidia\b", "एनवीडिया"),
    (r"\bNVIDIA\b", "एनवीडिया"),
    (r"\bAMD\b", "एएमडी"),
    (r"\bIntel\b", "इंटेल"),
    (r"\bTSMC\b", "टीएसएमसी"),
    (r"\bOpenAI\b", "ओपन एआई"),
    (r"\bGPU\b", "जीपीयू"),
    (r"\bCPU\b", "सीपीयू"),
    (r"\bAI\b", "एआई"),
    (r"\bLLM\b", "एलएलएम"),
    (r"\bIPO\b", "आईपीओ"),
    (r"\bGDP\b", "जीडीपी"),
    (r"\bRBI\b", "आरबीआई"),
    (r"\bSEBI\b", "सेबी"),
    (r"\bNASA\b", "नासा"),
    (r"\bISRO\b", "इसरो"),
    (r"\bNATO\b", "नेटो"),
    (r"\bCEO\b", "सीईओ"),
    (r"\bUSA\b", "अमेरिका"),
    (r"\bUS\b", "अमेरिका"),
    (r"\bUK\b", "यूके"),
    (r"\bAPI\b", "एपीआई"),
    (r"\bSaaS\b", "सैस"),
    (r"\bEV\b", "ईवी"),
    (r"\b5G\b", "फाइव जी"),
    (r"\bLTN\b", "एलटीएन"),
    (r"\bCompute\b", "कंप्यूट"),
    (r"\bLarsen\b", "लार्सन"),
    (r"\bToubro\b", "टुब्रो"),
    (r"\bL&T\b", "एलएंडटी"),
    (r"\bReuters\b", "रॉयटर्स"),
    (r"\bBloomberg\b", "ब्लूमबर्ग"),
    (r"\bBlackwell\b", "ब्लैकवेल"),
]

VALID_VISUAL_NEEDS = (
    "real_media",
    "data_graphic",
    "mechanism_diagram",
    "geo_map",
    "hero_3d",
    "editorial_quote",
)

BANNED_PLACEHOLDERS = ("KEY METRIC", "VERIFIED DATA", "VERIFIED IMPACT", "TIMELESS PAST", "FOLLOWERS", "PLACEHOLDER")

_HINGLISH_MARKERS = {
    "ne", "mein", "me", "ke", "ka", "ki", "ko", "se", "par", "pe", "hai", "hain",
    "tha", "thi", "the", "aur", "par", "lekin", "kyunki", "isliye", "yeh", "ye",
    "woh", "wo", "ab", "sirf", "bhi", "kya", "nahi", "nahin", "kar", "kiya", "kiye",
    "raha", "rahi", "rahe", "hoga", "hogi", "diya", "diye", "liya", "liye", "apna",
    "apne", "apni", "inka", "inke", "unke", "puri", "poori", "tarah", "seedha",
    "sidha", "bada", "badi", "sabse", "baat", "aaj", "kal", "saal", "crore", "lakh",
    "yani", "yaani", "matlab", "asli", "khel", "lagbhag", "kareeb", "duniya", "bharat",
}

_SPELLED_NUM_PAT = re.compile(
    r"\b(twenty[-\s]?four|fourteen\s+point|twenty[-\s]?five|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred\s+and)\b",
    re.I,
)


def _clean_caption_text(txt: str) -> str:
    s = re.sub(r"\s+", " ", (txt or "").strip())
    s = re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", s, flags=re.I)
    return s


def _apply_pronunciation_lock(dev_text: str) -> str:
    s = unicodedata.normalize("NFC", (dev_text or "").strip())
    # Fix CUDA mis-transliteration & common Hindi typos
    s = s.replace("\u0915\u0942\u0921\u093c\u093e", "\u0915\u094d\u092f\u0942\u0921\u093e")
    s = s.replace("\u0915\u0942\u095c\u093e", "\u0915\u094d\u092f\u0942\u0921\u093e")
    s = s.replace("\u091d\u0947\u0902\u0915", "\u091d\u094b\u0902\u0915")
    for pat, repl in DEVANAGARI_PRONUNCIATION_FIXES:
        s = re.sub(pat, repl, s, flags=re.I)
    return s


def _is_hinglish_sentence(caption: str) -> bool:
    toks = re.findall(r"[a-z]+", (caption or "").lower())
    if not toks:
        return False
    hits = sum(1 for t in toks if t in _HINGLISH_MARKERS)
    return hits >= 2


def _audit_script_deterministic(plan: Dict, factsheet: Dict, mode: str = 'balanced') -> Tuple[List[str], Dict]:
    if isinstance(plan, list):
        plan = {"beats": plan}
    elif not isinstance(plan, dict):
        plan = {"beats": []}
    issues: List[str] = []
    beats = plan.get("beats") or []
    is_geo = bool(factsheet.get("is_geographic"))

    if not (7 <= len(beats) <= 10):
        issues.append(f"Beat count {len(beats)} outside ideal 7-10 range")

    total_words = 0
    prev_visual = ""
    eq_count = 0
    h3d_count = 0
    non_hinglish_beats = []

    for idx, b in enumerate(beats):
        b["beat_id"] = idx + 1
        b["caption_text"] = _clean_caption_text(b.get("caption_text") or "")
        b["tts_devanagari"] = _apply_pronunciation_lock(b.get("tts_devanagari") or "")
        words = b["caption_text"].split()
        total_words += len(words)

        if len(words) < 6 or len(words) > 22:
            issues.append(f"Beat {idx+1} word count={len(words)} (target 9-17 words)")

        if re.search(r"[\u0900-\u097F]", b["caption_text"]):
            issues.append(f"Beat {idx+1} caption_text mixes Devanagari chars inside Roman caption_text — rewrite 100% Roman ASCII!")

        if not _is_hinglish_sentence(b["caption_text"]):
            non_hinglish_beats.append(idx + 1)

        if _SPELLED_NUM_PAT.search(b["caption_text"]):
            issues.append(f"Beat {idx+1} spells out numbers in caption_text instead of using crisp digits ($24M, 14.04%)")

        stray_en = re.findall(r"\b[A-Za-z]{3,}\b", b["tts_devanagari"])
        if stray_en:
            issues.append(f"Beat {idx+1} tts_devanagari has Roman words: {stray_en[:3]}")

        vneed = str(b.get("visual_need") or "real_media").strip().lower()
        if vneed not in VALID_VISUAL_NEEDS:
            vneed = "real_media"

        if idx == 0 and mode != "explainer3d" and vneed != "real_media":
            vneed = "real_media"

        if vneed == "geo_map" and not is_geo:
            vneed = "real_media"

        if vneed == "editorial_quote":
            eq_count += 1
            if eq_count > 1:
                vneed = "real_media"

        if vneed == "hero_3d":
            h3d_count += 1
            max_3d = 5 if mode == 'explainer3d' else 2
            if h3d_count > max_3d:
                vneed = "real_media"

        if vneed == "data_graphic":
            dg = b.get("data_graphic") or {}
            ctype = str(dg.get("chart_type") or "").strip().lower()
            pts = dg.get("points") or []
            if ctype == "stat_focus":
                if not str(dg.get("primary_value") or "").strip():
                    if pts:
                        dg["primary_value"] = str(pts[0].get("display") or pts[0].get("value") or "")
                        dg["primary_label"] = str(pts[0].get("label") or dg.get("title") or "")
                    else:
                        issues.append(f"Beat {idx+1} stat_focus missing primary_value -> downgraded to real_media")
                        vneed = "real_media"
                b["data_graphic"] = dg
            elif len(pts) < 2:
                # Auto-upgrade clean 1-point numeric highlight to stat_focus instead of dropping to blank real_media!
                if len(pts) == 1 and str(pts[0].get("display") or pts[0].get("value") or "").strip():
                    dg["chart_type"] = "stat_focus"
                    dg["primary_value"] = str(pts[0].get("display") or pts[0].get("value"))
                    dg["primary_label"] = str(pts[0].get("label") or dg.get("title") or "")
                    b["data_graphic"] = dg
                else:
                    issues.append(f"Beat {idx+1} data_graphic empty -> downgraded to real_media")
                    vneed = "real_media"
            else:
                labels = [str(p.get("label") or "").strip().lower() for p in pts]
                if "total" in labels and len(pts) >= 3:
                    ti = labels.index("total")
                    try:
                        others_sum = sum(float(pts[k]["value"]) for k in range(len(pts)) if k != ti)
                        tot_v = float(pts[ti]["value"])
                        if abs(others_sum - tot_v) > max(1.0, tot_v * 0.08):
                            pts.pop(ti)
                    except Exception:
                        pass
                dg["points"] = pts
                b["data_graphic"] = dg

        if vneed == "mechanism_diagram":
            md = b.get("mechanism_diagram") or {}
            steps = md.get("steps") or []
            texts = [str(st.get("text") or "").strip().upper() for st in steps if isinstance(st, dict)]
            if len(texts) != 3 or len(set(texts)) != 3 or any(t in BANNED_PLACEHOLDERS or len(t) < 4 for t in texts):
                issues.append(f"Beat {idx+1} mechanism_diagram invalid/duplicate -> downgraded to real_media")
                vneed = "real_media"

        for fld in ("lower_third_tag", "headline", "eyebrow"):
            if str(b.get(fld) or "").strip().upper() in BANNED_PLACEHOLDERS:
                b[fld] = ""

        if vneed in ("data_graphic", "mechanism_diagram", "geo_map") and vneed == prev_visual:
            vneed = "real_media"
        elif vneed == "hero_3d" and prev_visual == "hero_3d" and mode != "explainer3d":
            vneed = "real_media"

        # Guarantee EVERY real_media beat has a concrete non-empty media_query & must_show
        if vneed == "real_media":
            if not str(b.get("must_show") or "").strip():
                b["must_show"] = str(b.get("media_query") or b.get("visual_rationale") or factsheet.get("topic", ""))[:70]
            if not str(b.get("media_query") or "").strip():
                b["media_query"] = b["must_show"][:60]

        b["visual_need"] = vneed
        prev_visual = vneed

    if non_hinglish_beats:
        issues.append(
            f"CRITICAL LANGUAGE MISMATCH: Beats {non_hinglish_beats} wrote pure English in caption_text instead of spoken Roman Hinglish matching tts_devanagari!"
        )

    if beats:
        last_low = beats[-1]["caption_text"].lower()
        if any(bad in last_low for bad in ("comment mein", "comments mein", "like share", "subscribe", "aapki kya raay")):
            issues.append("Final beat uses generic engagement bait instead of a mic-drop takeaway")

    if total_words < 95 or total_words > 180:
        issues.append(f"Total word count={total_words} (ideal 115-150 words for 38-46s Short)")

    plan["total_words"] = total_words
    plan["beats"] = beats
    return issues, plan


def write_v3_script(factsheet: Dict, mode: str = 'balanced') -> Dict:
    topic = factsheet["topic"]
    domain = factsheet.get("domain", "general")
    is_geo = bool(factsheet.get("is_geographic"))

    sys_writer = (
        "You are the Head Writer & Visual Director of a TOP 0.01% Indian Documentary Shorts channel "
        "(Johnny Harris's storytelling depth + Vox's clean design restraint + FactTechz's razor-sharp Hinglish delivery).\n\n"
        "NON-NEGOTIABLE LANGUAGE & PARITY LOCK (READ CAREFULLY):\n"
        "- The audience is Indian Hinglish (spoken Hindi mixed naturally with everyday English tech/business words — like FactTechz / Dhruv Rathee / Think School).\n"
        "- `caption_text` MUST be EXACTLY the spoken Hinglish sentence in Roman script with CRISP DIGITS (e.g., 'Nvidia ne India ke L&T AI unit mein seedha $24 Million laga diye!' — NEVER pure English, NEVER spelled-out words like 'twenty-four million'!).\n"
        "- `tts_devanagari` MUST be the EXACT SAME word-for-word Hinglish sentence in PURE Devanagari script (ZERO Roman A-Z letters, ZERO heavy Shuddh-Hindi textbook words like 'वित्तीय निवेश' or 'उन्नत बुनियादी ढांचा' — speak naturally like a sharp Indian creator: 'एनवीडिया ने इंडिया के एलएंडटी एआई यूनिट में सीधा चौबीस मिलियन डॉलर लगा दिए!').\n"
        "- Accurate phonetics: CUDA='क्यूडा', Nvidia='एनवीडिया', AI='एआई', GPU='जीपीयू', L&T='एलएंडटी'.\n\n"
        "STORYTELLING RULES (TOP 0.01% RETENTION):\n"
        "1. Write 8 tight beats (~115 to 145 spoken Hinglish words total -> crisp 40-46s Short).\n"
        "2. BEAT 1 (HOOK): Shocking stake, irony, or big move in 10-14 words — instant curiosity!\n"
        "3. BODY (Beats 2-7): Every single beat adds NEW value (Setup -> Scale/Stake -> How It Works -> Strategic Twist -> Real Impact). NEVER waste an entire beat just saying 'Reuters reported this on date X' — weave the source naturally into a real insight!\n"
        "4. FINAL BEAT (MIC-DROP ENDING): Complete, memorable strategic takeaway. ZERO 'comment mein batao' or 'subscribe'.\n\n"
        "STORY-DRIVEN VISUAL DIRECTOR (ZERO FORCED QUOTAS — EVERY VISUAL MUST EARN ITS PLACE):\n"
        "- `real_media`: Verified real photo/footage (ALWAYS Beat 1 Hook, plus real factories, people, hardware, cities). MUST fill `media_query`, `must_show`, `must_not_show`, and 2-3 word English `lower_third_tag`.\n"
        "- `data_graphic`: ONLY when the beat focuses on verified FactSheet numbers! Choose `chart_type`:\n"
        "    * `stat_focus` (for 1 standout metric or currency conversion, e.g. 14.04% stake or $24M = ₹218.6 Cr): {\"chart_type\":\"stat_focus\",\"title\":\"MAX 24 CHARS\",\"primary_value\":\"14.04%\",\"primary_label\":\"NVIDIA STAKE IN LTN\",\"sub_badge\":\"$24M = ₹218.6 CR\"}\n"
        "    * `leaderboard` / `bar_compare` / `trend_line` (ONLY when 2+ comparable verified numbers exist): {\"chart_type\":\"bar_compare\",\"title\":\"...\",\"unit\":\"%\",\"points\":[{\"label\":\"SHORT\",\"value\":88.0,\"display\":\"88%\",\"highlight\":true}]}\n"
        "- `mechanism_diagram`: ONLY when explaining HOW/WHY something works (max 1-2 beats): {\"title\":\"MAX 24 CHARS\",\"steps\":[{\"tag\":\"01 INPUT\",\"text\":\"MAX 22 CHARS\"},{\"tag\":\"02 ENGINE\",\"text\":\"DIFFERENT\"},{\"tag\":\"03 OUTPUT\",\"text\":\"DIFFERENT\"}]}\n"
        "- `geo_map`: WHEN `is_geographic` is true (bilateral trade deals, diplomacy, energy corridors, wars), DEDICATE 1 beat to `geo_map` with exact `map_from`, `map_to`, and crisp `map_label` (e.g., 'INDIA <-> USA TRADE CORRIDOR'). Never use on non-geographic stories.\n"
        "- `hero_3d` (TRUE 3D EXPLANATION — Professor Of How style): Use on 1-2 beats WHENEVER a beat explains physical hardware, an infrastructure build, a 3-stage system/ecosystem mechanism, or a global corridor (use 0 ONLY on pure opinion/celebrity stories where 3D adds no clarity). Choose exact `hero_3d_template` from: `3d_silicon_chip` (chips/GPUs/hardware), `3d_ecosystem_flow` (ANY 3-step business/tech/finance pipeline!), `3d_datacenter_cluster` (data centers/servers/cloud scale), `3d_nasa_globe` (global/geo routes), `3d_glass_monolith` (finance/scale). ALWAYS include `explainer_3d`: {\"eyebrow\":\"3D BREAKDOWN\",\"title\":\"MAX 24 CHARS\",\"callouts\":[{\"tag\":\"01 STEP\",\"label\":\"MAX 22 CHARS\"},{\"tag\":\"02 STEP\",\"label\":\"...\"},{\"tag\":\"03 STEP\",\"label\":\"...\"}]}.\n"
        "- `editorial_quote`: OPTIONAL (max 1 beat) displaying a verified Tier-1 headline from the FactSheet while narrating a real insight.\n\n"
        "RETURN STRICTLY VALID JSON:\n"
        "{\n"
        '  "title": "Punchy title",\n'
        '  "hook_top": "MAX 16 CHARS ENGLISH",\n'
        '  "hook_accent": "MAX 18 CHARS ENGLISH",\n'
        '  "accent_mood": "cyan_tech|gold_geo|emerald_finance|amber_story",\n'
        '  "beats": [\n'
        "    {\n"
        '      "beat_id": 1, "role": "hook|setup|twist|mechanism|proof|impact|ending",\n'
        '      "caption_text": "Conversational Roman Hinglish with digits ($24M, 14.04%)",\n'
        '      "tts_devanagari": "Exact same Hinglish sentence in pure Devanagari",\n'
        '      "visual_need": "real_media",\n'
        '      "visual_rationale": "Why this visual fits this exact line",\n'
        '      "media_query": "concrete English query", "must_show": "exact physical subject", "must_not_show": ["banned item"],\n'
        '      "lower_third_tag": "2-3 WORD ENGLISH TAG", "source_credit": "Publisher",\n'
        '      "hero_3d_template": "", "map_from": "", "map_to": "",\n'
        '      "data_graphic": {}, "mechanism_diagram": {}, "editorial_quote": {}, "explainer_3d": {}\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    story_craft = (
        "\n\nV11 PROFESSOR OF HOW + FACTTECHZ MASTER STORYTELLING & 3D BLUEPRINT:\n"
        "- COMPLETE CONCEPTUAL KNOWLEDGE (ZERO CLIFFHANGERS): Viewer must walk away fully understanding WHAT happened, WHY the trap/problem occurred physically, HOW the engineering/rescue solution worked step-by-step, the biggest hidden challenge, and the clear conclusion.\n"
        "- NATURAL CONVERSATIONAL HINGLISH: Sharp, energetic Indian storyteller voice — short sentences, crisp numbers, zero robotic translations.\n"
        "- BESPOKE 3D SCENE DIRECTION MANDATE: On EVERY `hero_3d` beat, write a vivid, concrete `scene_3d_prompt` describing the EXACT 3D cross-section diorama to build in Blender (e.g., '3D geological cross-section of Earth rock strata and dark coal seam with flooded tunnel cavity, timber beams, trapped glowing miner helmets, and vertical steel borehole drill descending from surface rig') AND `explainer_3d: {\"eyebrow\": \"...\", \"title\": \"...\", \"callouts\": [\"PART 1\", \"PART 2\", \"PART 3\"]}` with 3 crisp 2-3 word labels.\n"
        "- ANTI-METAPHOR REAL-MEDIA RULE: On `real_media` beats, `must_show` and `search_query` must ONLY name the literal real-world place, people, or event — NEVER metaphors!\n"
        "- 8-BEAT COMPLETE 3D DOCUMENTARY ARC (155-185 Hinglish words, ~48-54s):\n"
        "    * Beat 1 (HERO_3D — 3D SHOCK HOOK): Instant 3D cutaway showing the crisis/phenomenon in full dramatic scale.\n"
        "    * Beat 2 (REAL_MEDIA — REAL-WORLD CONTEXT): Authentic documentary photo establishing the real location/event.\n"
        "    * Beat 3 (HERO_3D — 3D TRAP/PROBLEM PHYSICS): Detailed 3D cross-section explaining WHY the crisis/mechanism happened.\n"
        "    * Beat 4 (MECHANISM_DIAGRAM — STEP-BY-STEP ENGINEERING): Clean 3-stage broadcast schematic of the core solution.\n"
        "    * Beat 5 (HERO_3D — 3D RESCUE/SOLUTION IN ACTION): Animated 3D cutaway showing the machine/drill/capsule/system executing the breakthrough.\n"
        "    * Beat 6 (DATA_GRAPHIC — 1 UNDENIABLE STAT): One sharp verified scale/time/depth comparison.\n"
        "    * Beat 7 (HERO_3D — 3D FINAL EXTRACTION / PAYOFF): 3D cutaway showing the triumphant final stage or deeper consequence.\n"
        "    * Beat 8 (REAL_MEDIA — UNFORGETTABLE COMPLETE TAKEAWAY): Satisfying closing line tying the entire story & lesson together!\n"
        "- STRICT PHONETIC TTS & ROMAN CAPTION LOCK:\n"
        "    * `caption_text`: 100% Roman Hinglish ASCII (ZERO Devanagari).\n"
        "    * `tts_devanagari`: 100% pure Devanagari with natural pauses (`,` / `—` / `?`)."
    )
    mode_directive = story_craft
    if mode == "explainer3d":
        mode_directive += (
            "\n\nV11 3D-FIRST VISUAL RHYTHM LOCK:\n"
            "- EXACTLY 4 `hero_3d` beats (Beats 1, 3, 5, 7 — each rendered as a bespoke AI-coded Blender Cycles 3D diorama!).\n"
            "- MAX 1 `mechanism_diagram` (Beat 4) and MAX 1 `data_graphic` (Beat 6), NEVER back-to-back!\n"
            "- 2 `real_media` beats (Beats 2 & 8 — Vision-QA verified real editorial photos, auto-upgraded to 3D if rejected!)."
        )
    user_writer = (
        f"TOPIC: {topic}\nDOMAIN: {domain}\nIS_GEOGRAPHIC: {is_geo}{mode_directive}\n\n"
        f"VERIFIED FACTSHEET JSON:\n{json.dumps(factsheet, ensure_ascii=False, indent=2)}"
    )

    print(f"[V3-Script] Pass 1: Drafting top-0.01% Hinglish story-driven script ({domain})...")
    draft, m1 = call_gemini_json(sys_writer, user_writer, temperature=0.35, max_tokens=4200)
    from .brain_v9 import validate_and_normalize_plan
    draft = validate_and_normalize_plan(draft, factsheet)
    issues, draft = _audit_script_deterministic(draft, factsheet, mode=mode)

    sys_critic = (
        "You are a ruthless Top-0.01% Indian Documentary Editor (FactTechz / Vox / Johnny Harris caliber).\n"
        "Audit EVERY beat and FIX ALL issues:\n"
        "1. STRICT HINGLISH PARITY: `caption_text` MUST be spoken Roman Hinglish matching `tts_devanagari` word-for-word (NEVER pure English captions while audio speaks Hindi!). Replace any spelled-out numbers in `caption_text` with crisp digits ('$24M', '14.04%', '₹218.6 Cr').\n"
        "2. NATURAL CONVERSATIONAL HINDI: Replace robotic textbook Hindi ('वित्तीय निवेश', 'उन्नत बुनियादी ढांचा', 'ऐतिहासिक उद्योग कदम') with sharp spoken Indian Hinglish in Devanagari ('टोटल इन्वेस्टमेंट', 'एडवांस्ड एआई यूनिट', 'गेम-चेंजिंग डील'). Fix any Hindi typos.\n"
        "3. ZERO FILLER BEATS: Every beat must carry insight/tension — never spend a whole beat just saying 'Reuters reported this on date X'.\n"
        "4. VISUAL COMPLETENESS: Ensure every `real_media` beat has concrete `must_show` + `media_query`, and every `data_graphic` / `mechanism_diagram` is accurate and clean.\n"
        "Return ONLY valid JSON: {\"editor_score\": 94, \"improvements_made\": [\"...\"], \"polished_plan\": { <full updated script JSON> }}"
    )
    user_critic = (
        f"DETERMINISTIC ISSUES FLAGGED: {issues}\n\n"
        f"FACTSHEET:\n{json.dumps(factsheet, ensure_ascii=False)}\n\n"
        f"DRAFT SCRIPT:\n{json.dumps(draft, ensure_ascii=False)}"
    )

    print("[V3-Script] Pass 2: Running Ruthless Hinglish-Parity, Fact & Craft Critic...")
    try:
        crit, m2 = call_gemini_json(sys_critic, user_critic, temperature=0.2, max_tokens=4400)
        polished = crit.get("polished_plan") if isinstance(crit, dict) and isinstance(crit.get("polished_plan"), dict) else draft
        issues2, final_plan = _audit_script_deterministic(polished, factsheet, mode=mode)
        editor_score = int(crit.get("editor_score") or 90)
        improvements = crit.get("improvements_made") or []
    except Exception as exc:
        print(f"  [V3-Script WARN] Pass-2 critic skipped ({str(exc)[:90]}), keeping Pass-1 audited draft.")
        final_plan = draft
        issues2 = issues
        editor_score = 84
        improvements = []
        m2 = "pass1_only"

    final_plan["topic"] = topic
    final_plan["domain"] = domain
    final_plan["is_geographic"] = is_geo
    final_plan["_script_meta"] = {
        "writer_model": m1,
        "critic_model": m2,
        "editor_score": editor_score,
        "improvements": improvements,
        "remaining_flags": issues2,
        "visual_mix": _count_mix(final_plan.get("beats") or []),
    }
    from .brain_v9 import validate_and_normalize_plan as _v91_fin
    return _v91_fin(final_plan if 'final_plan' in locals() else draft, factsheet)
def _count_mix(beats: List[Dict]) -> Dict[str, int]:
    mix: Dict[str, int] = {}
    for b in beats:
        k = str(b.get("visual_need") or "real_media")
        mix[k] = mix.get(k, 0) + 1
    return mix
