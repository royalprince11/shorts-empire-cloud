"""
Autonomous AI Creative Director Brain (`DirectorBrain`).
100% Visual Coverage Rule — permanently disables dead text-only cards
(`core_principle`, `hidden_truth`, `editorial_quote`, `kinetic_callout`, `kinetic_impact_text`, empty `key_metric` rings):
Every beat routes strictly to full-bleed edge-to-edge 9:16 visual scenes:
  - `three_d_explainer` (bright studio / cinematic 3D Flux or LTX render or full-bleed procedural stage)
  - `four_d_depth_scene` (OpenCV portrait-guarded parallax cutout)
  - `full_bleed_broll` / `media_cutaway` / `paper_collage` (Vision-verified real photography or YouTube B-roll)
  - `tactical_map` (ONLY when `world_countries.geojson` + global city resolver finds real locations in that beat)
  - `news_highlight_cutout` (ONLY when the beat cites a real scraped news/article quote)
Enforces zero back-to-back template repeats and >=85-100% rich visual coverage.
"""
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.tactical_map_renderer import resolve_beat_locations

RICH_VISUAL_ARCHETYPES = frozenset({
    "three_d_explainer",
    "four_d_depth_scene",
    "tactical_map",
    "three_d_globe",
    "full_bleed_broll",
    "media_cutaway",
    "paper_collage",
    "photo",
})

# Only real cited article proof cards & numeric comparison charts allowed as non-B-roll accents
ACCENT_ARCHETYPES = frozenset({
    "news_highlight_cutout",
    "animated_stat_comparison",
    "stat_bar_chart",
    "comparison_split",
    "timeline_reveal",
})

BANNED_TEXT_ONLY_ARCHETYPES = frozenset({
    "kinetic_callout",
    "kinetic_impact_text",
    "phone_mockup",
    "terminal_browser",
    "rapid_stat_burst",
})

STYLE_ALIASES = {
    "": "auto_director",
    "auto": "auto_director",
    "auto_director": "auto_director",
    "smart_hybrid": "smart_hybrid",
    "hybrid": "smart_hybrid",
    "auto (ai director brain)": "auto_director",
    "ai_director": "auto_director",
    "pure_documentary": "pure_documentary",
    "documentary": "pure_documentary",
    "pure_3d_explainer": "three_d_explainer",
    "three_d_explainer": "three_d_explainer",
    "3d_explainer": "three_d_explainer",
    "paper_documentary": "paper_documentary",
    "geo_map_explainer": "geo_map_explainer",
    "3d_ai_broll": "three_d_explainer",
}

MECHANISM_CONCEPT_RE = re.compile(
    r"\b(?:missile|rockets?|torpedo|drone|undersea\s+cable|subsea\s+cable|fiber\s*optic|cable|"
    r"chip|microchip|semiconductor|silicon|transistor|processor|gpu|npu|cpu|circuit|"
    r"anatomy|heart|organ|lung|kidney|brain|neuron|cell|dna|gene|crispr|enzyme|immune|virus|vaccine|"
    r"turbine|engine|reactor|battery|anode|cathode|electrolyte|satellite|orbit|radar|sonar|lidar|"
    r"algorithm|quantum|molecule|valve|pump|piston|rotor|superconduct|mechanism|blueprint|schematic|"
    r"architecture|encryption|blockchain|how\s+.*\s+works?)\b",
    re.I,
)

UNIFIED_3D_STYLE_BIBLE = (
    "stylized 3D explainer animation still, Blender Cycles Octane render, "
    "smooth clay-matte 3D characters and detailed 3D objects, clean bright cinematic studio lighting, "
    "shallow depth of field, vibrant high-contrast colors, expressive camera angle, "
    "9:16 vertical composition, strictly no text, no letters, no numbers, no watermark"
)

_SPORTS_LIVE_RE = re.compile(
    r"\b(?:cricket|ipl|bcci|icc|rcb|csk|mi|kkr|rohit|virat|kohli|sharma|dhoni|bumrah|hardik|pandya|bowling|batsman|bowler|wicket|auction|squad|trophy|trophies|captain|sport|sports|tournament|championship|league|stadium|match|finals?|semifinal|"
    r"athlete|olympics|medal|trophy|scorecard|football|soccer|tennis|basketball|racing)\b",
    re.I,
)

_SCAM_GEO_HISTORY_RE = re.compile(
    r"\b(?:scam|fraud|heist|ponzi|laundering|crash|corruption|bribe|geopolit|border|corridor|"
    r"treaty|sanction|tariff|diplomacy|war|conflict|missile|navy|defense|bilateral|route|highway|"
    r"railway|canal|pipeline|history|historical|ancient|empire|secret|exposed|whistleblower|"
    r"scandal|court|parliament|attack|siege|tragedy|operation|case\s*study)\b",
    re.I,
)

_STORY_TRAGEDY_NO_CHARTS_RE = re.compile(
    r"\b(?:attack|attacks|terror|siege|war|tragedy|murder|crime|heist|scam|history|historical|"
    r"martyr|soldier|disaster|earthquake|flood|crash|story|biopic|mystery|geopolit|border|treaty|"
    r"diplomacy|sport|sports|cricket|match|psycholog|behaviour|behavior|human)\b",
    re.I,
)

_FINANCE_BIZ_TECH_RE = re.compile(
    r"\b(?:finance|financial|stock|stocks|market|economy|gdp|revenue|profit|valuation|billion|trillion|"
    r"startup|business|company|corporate|unicorn|bank|investment|ipo|tax|"
    r"tech|technology|ai|artificial\s*intelligence|semiconductor|chip|gpu|npu|quantum|benchmark|model|software)\b",
    re.I,
)

_SCIENCE_TECH_RE = re.compile(
    r"\b(?:science|scientific|tech|technology|ai|artificial\s*intelligence|brain|neuro|medical|health|body|"
    r"surgery|anatomy|organ|heart|lung|kidney|blood|virus|vaccine|immune|disease|"
    r"cell|dna|gene|crispr|quantum|physics|chemistry|biology|battery|how\s+.*\s+works?|"
    r"semiconductor|nanometer|silicon|gpu|npu|chip|microchip|robotics|humanoid|space|cosmos|"
    r"galaxy|black\s*hole|telescope|rocket|satellite|orbit|mechanism|algorithm|psychology|memory|dopamine)\b",
    re.I,
)


class DirectorBrain:
    """Topic-aware and beat-aware autonomous visual creative director (100% visual coverage)."""

    @classmethod
    def allows_corporate_charts(cls, topic: str = "", niche: str = "", has_real_comparison_data: bool = False) -> bool:
        """
        Hard-bans SaaS/corporate charts on History, Crime, War, Tragedy, Geopolitics, Sports, and Human-Story topics.
        Only permits chart cards on explicit Finance, Business, or Tech topics when real numeric comparison data exists.
        """
        if not has_real_comparison_data:
            return False
        t_blob = f"{topic or ''}".strip()
        full_blob = f"{topic or ''} {niche or ''}".strip()
        if _STORY_TRAGEDY_NO_CHARTS_RE.search(t_blob):
            return False
        if _FINANCE_BIZ_TECH_RE.search(full_blob) and not _STORY_TRAGEDY_NO_CHARTS_RE.search(full_blob):
            return True
        return bool(_FINANCE_BIZ_TECH_RE.search(t_blob))

    @classmethod
    def beat_has_geo(cls, shot: Dict[str, Any]) -> bool:
        """Returns True strictly when the beat's own text resolves real locations in `world_countries.geojson` / `WORLD_CITIES`."""
        beat_text = " ".join(
            str(shot.get(k) or "")
            for k in ("location", "geo_region", "entity", "context", "visual_query", "headline", "subheadline", "sub_headline", "caption_hinglish", "caption_text")
        ).strip()
        markers, _ = resolve_beat_locations(beat_text)
        return bool(markers)

    @classmethod
    def wants_tactical_map(cls, topic: str = "", niche: str = "") -> bool:
        """
        Strict Geographic-Intent Map Gate (Block 1):
        Permits maps ONLY when the topic is genuinely about geopolitics, borders, defence/war,
        trade corridors, infrastructure, archaeology/locations, or multi-country comparisons.
        Blocks maps on apps, startups, stock market/fintech, cricket/sports, weddings, court/law, psychology.
        """
        blob = f"{topic or ''} {niche or ''}".strip()
        non_geo_re = re.compile(
            r"\b(?:psycholog|fraud|scam|mindhack|behaviour|behavior|supreme\s+court|privacy|"
            r"women\s+behind|invisible\s+work|unpaid\s+care|gig\s+economy|homemaker|workforce|"
            r"stock\s+market|stock\s+is\s+a\s+better|chip\s+stock|nvidia|amd|gpu|earnings|ipo|"
            r"semiconductor\s+stock|startup|saas|fintech|trading\s+app|retail\s+trader|traders|"
            r"broker|nifty|sensex|mutual\s+fund|demat|kwala|zerodha|groww|subscription|plan|"
            r"legal\s+notice|contract|clause|franchise|wedding|shaadi|haldi|marriage|engagement|"
            r"bollywood|actor|actress|film|movie|cinema|box\s+office|celebrity|parliament\s+session|"
            r"rinku|priya\s+saroj|hardik|pandya|bcci|ipl|cricket)\b",
            re.I,
        )
        if _SPORTS_LIVE_RE.search(blob) or non_geo_re.search(blob):
            return False

        explicit_geo_re = re.compile(
            r"\b(?:geopolit|border|lac|loc|ladakh|galwan|arunachal|kashmir|doklam|strait|canal|"
            r"maritime|corridor|trade\s+route|supply\s+chain|missile|defence|defense|military|"
            r"war|conflict|airspace|naval|ocean|sea|island|territory|sanction|invasion|diplomacy|"
            r"archaeolog|unearthed|excavat|ancient\s+city|ruins|cathedral|buried|route|highway|"
            r"railway|expressway|port|pipeline|dam|river|glacier|volcano|earthquake)\b",
            re.I,
        )
        if explicit_geo_re.search(blob):
            return True

        # Only trigger from location names if 2+ distinct countries/cities appear (route / comparison)
        markers, _ = resolve_beat_locations(blob)
        return len(markers) >= 2
    @classmethod
    def resolve_production_mode(
        cls,
        production_mode: Optional[str] = None,
        visual_style: Optional[str] = None,
    ) -> str:
        """Normalizes Studio Mode / Visual Style into one of: `smart_hybrid`, `pure_documentary`, `pure_3d_explainer`."""
        for candidate in (production_mode, visual_style):
            raw = (candidate or "").strip().lower()
            if not raw:
                continue
            if raw in ("pure_documentary", "documentary", "paper_documentary", "geo_map_explainer"):
                return "pure_documentary"
            if raw in ("pure_3d_explainer", "three_d_explainer", "3d_explainer", "3d_ai_broll"):
                return "pure_3d_explainer"
            if raw in ("smart_hybrid", "hybrid", "auto_director", "auto", "ai_director", "auto (ai director brain)"):
                return "smart_hybrid"
        return "smart_hybrid"

    @classmethod
    def beat_is_mechanism(cls, shot: Dict[str, Any]) -> bool:
        """Returns True when a beat depicts a physical mechanism, engineering object, anatomy, or abstract system."""
        explicit_eng = str(shot.get("visual_engine") or shot.get("engine") or "").strip().lower()
        explicit_blk = str(shot.get("block_type") or shot.get("block") or "").strip().upper()
        if explicit_eng in ("block_c_t2v", "ltx_video_3d") or explicit_blk in ("C", "BLOCK_C"):
            return True
        if str(shot.get("layout_id") or "").strip().lower() == "three_d_explainer":
            return True
        beat_text = " ".join(
            str(shot.get(k) or "")
            for k in ("entity", "context", "action", "visual_query", "search_query", "visual_subject", "headline", "subheadline", "sub_headline", "caption_hinglish", "caption_text", "image_prompt")
        ).strip()
        return bool(MECHANISM_CONCEPT_RE.search(beat_text))

    @classmethod
    def classify_beat_block(cls, shot: Dict[str, Any], production_mode: str = "smart_hybrid") -> str:
        """
        Assigns exact execution block (`BLOCK_A`, `BLOCK_B`, `BLOCK_C`) for each beat:
        - `pure_3d_explainer`: strictly `BLOCK_C`
        - `pure_documentary`: `BLOCK_B` (geo beats) or `BLOCK_A` (never `BLOCK_C`)
        - `smart_hybrid`: Real event/quote -> `BLOCK_A`; Geographic country/route -> `BLOCK_B`; Mechanism/abstract -> `BLOCK_C`
        """
        mode = cls.resolve_production_mode(production_mode)
        if mode == "pure_3d_explainer":
            return "BLOCK_C"

        explicit_eng = str(shot.get("visual_engine") or shot.get("engine") or "").strip().lower()
        explicit_blk = str(shot.get("block_type") or shot.get("block") or "").strip().upper()
        explicit_layout = str(shot.get("layout_id") or "").strip().lower()

        if mode == "pure_documentary":
            if explicit_layout == "tactical_geo_map" or cls.beat_has_geo(shot):
                return "BLOCK_B"
            return "BLOCK_A"

        # smart_hybrid mode: deterministic beat-level routing
        if explicit_eng in ("block_c_t2v", "ltx_video_3d") or explicit_blk in ("C", "BLOCK_C") or explicit_layout == "three_d_explainer":
            return "BLOCK_C"
        if explicit_blk in ("B", "BLOCK_B") or explicit_layout == "tactical_geo_map":
            return "BLOCK_B"
        has_real_quote = len(str(shot.get("evidence_quote") or "").strip()) >= 12
        if has_real_quote or explicit_blk in ("A", "BLOCK_A"):
            return "BLOCK_A"
        if cls.beat_has_geo(shot):
            return "BLOCK_B"
        if cls.beat_is_mechanism(shot):
            return "BLOCK_C"
        return "BLOCK_A"

    @classmethod
    def resolve_effective_style(cls, requested_style: Optional[str], topic: str = "", niche: str = "") -> str:
        raw = (requested_style or "").strip()
        canon = STYLE_ALIASES.get(raw.lower(), raw)
        if not canon or canon not in (
            "auto_director", "smart_hybrid", "pure_documentary", "three_d_explainer", "paper_documentary", "geo_map_explainer", "3d_ai_broll"
        ):
            canon = "auto_director"
        if canon in ("pure_documentary",):
            return "paper_documentary"
        if canon in ("smart_hybrid", "auto_director"):
            return "smart_hybrid"
        return canon

    @classmethod
    def classify_domain(cls, topic: str = "", niche: str = "") -> str:
        t_blob = f"{topic or ''}".strip()
        full_blob = f"{topic or ''} {niche or ''}".strip()

        if _SCAM_GEO_HISTORY_RE.search(t_blob) and not _SPORTS_LIVE_RE.search(t_blob):
            return "investigative_scam_geo"
        if _SPORTS_LIVE_RE.search(t_blob):
            return "sports_live_viral"
        if _SCIENCE_TECH_RE.search(t_blob):
            return "science_tech"

        if _SCAM_GEO_HISTORY_RE.search(full_blob):
            return "investigative_scam_geo"
        if _SPORTS_LIVE_RE.search(full_blob):
            return "sports_live_viral"
        if _SCIENCE_TECH_RE.search(full_blob):
            return "science_tech"
        return "science_tech"

    @classmethod
    def visual_aesthetic_for(cls, domain: str, archetype: str, visual_style: str = "auto_director") -> str:
        """Returns the Unified 3D Art Direction Bible for 3D Explainers or high-contrast documentary photography."""
        if visual_style == "three_d_explainer" or archetype == "three_d_explainer" or domain == "science_tech":
            return UNIFIED_3D_STYLE_BIBLE
        if domain == "investigative_scam_geo":
            return (
                "high-contrast documentary still photography, crisp editorial lighting, "
                "authentic real-world environmental clarity"
            )
        return (
            "photorealistic high-energy editorial action photography, sharp subject isolation, "
            "crisp daylight or bright broadcast lighting"
        )

    @classmethod
    def assign_beat_route(
        cls,
        *,
        domain: str,
        visual_style: str,
        shot: Dict[str, Any],
        slot_idx: int,
        total_shots: int,
        prev_arch: Optional[str],
        has_media: bool,
        has_video: bool,
        has_cutout: bool,
        has_stat: bool,
        geo_loc: Optional[str],
        visual_count: int,
        target_visuals: int,
        counts: Dict[str, int],
        topic: str = "",
        niche: str = "",
        has_portrait: Optional[bool] = None,
    ) -> Tuple[str, str, bool]:
        """
        100% Visual Coverage Routing:
          - Never returns empty text-only cards (`core_principle`, `hidden_truth`, `editorial_quote`, `kinetic_callout`, etc.)
          - Never emits `tactical_map` unless the current beat itself resolves genuine geographic entities
          - Only emits `news_highlight_cutout` when backed by a real scraped `evidence_quote`
          - Never repeats back-to-back templates
        """
        role = str(shot.get("role") or shot.get("beat_type") or "setup").strip().lower()
        is_hook = (slot_idx == 0)
        is_cta = (slot_idx >= total_shots - 1) or (role == "cta")
        is_twist = (role == "twist")
        is_proof = (role == "proof")
        portrait_ok = True if has_portrait is None else bool(has_portrait)
        can_4d = False  # Clean full-bleed framing instead of cheap floating cutouts
        has_real_quote = bool(str(shot.get("evidence_quote") or "").strip())
        has_geo = cls.beat_has_geo(shot)
        has_real_comp = bool(shot.get("comparison")) or bool(has_stat and _FINANCE_BIZ_TECH_RE.search(f"{topic} {niche}"))
        allows_charts = cls.allows_corporate_charts(topic, niche, has_real_comparison_data=has_real_comp)

        if has_video and has_media:
            arch = "full_bleed_broll"
            return arch, cls.visual_aesthetic_for(domain, arch, visual_style), False

        # Strictly visual cycle — EVERY option renders a full-bleed photo/video or 3D canvas (never an empty text slide)
        if visual_style == "three_d_explainer":
            if has_geo and not is_hook and not is_cta and counts.get("tactical_map", 0) < 3 and prev_arch != "tactical_map":
                arch = "tactical_map"
            elif can_4d and (is_hook or slot_idx % 3 == 1) and prev_arch != "four_d_depth_scene":
                arch = "four_d_depth_scene"
            elif has_media and prev_arch != "three_d_explainer":
                arch = "three_d_explainer"
            elif has_media and prev_arch != "full_bleed_broll":
                arch = "full_bleed_broll"
            elif has_media and prev_arch != "media_cutaway":
                arch = "media_cutaway"
            else:
                arch = "three_d_explainer" if prev_arch != "three_d_explainer" else "full_bleed_broll"
            return arch, cls.visual_aesthetic_for(domain, arch, visual_style), arch == "four_d_depth_scene"

        if visual_style == "geo_map_explainer" and has_geo and not is_hook and not is_cta:
            if counts.get("tactical_map", 0) < 3 and prev_arch != "tactical_map":
                return "tactical_map", cls.visual_aesthetic_for(domain, "tactical_map", visual_style), False

        # Autonomous AI Director Brain — Rotate cleanly across moving YT B-roll, Edge-to-Edge Full-Bleed 9:16,
        # Field Dossier/Taped Polaroid (`paper_collage`), Archival HUD (`media_cutaway`), Paper Proof (`news_highlight_cutout`),
        # Newspaper Cutout (`headline_cutout`), Split Comparison (`comparison_split`), and Block B World Map (`tactical_map`).
        has_pub = bool(str(shot.get("publication") or shot.get("source_label") or "").strip())
        if is_hook:
            arch = "full_bleed_broll" if has_media else ("four_d_depth_scene" if can_4d else "three_d_explainer")
        elif has_geo and not is_cta and counts.get("tactical_map", 0) < 3 and prev_arch != "tactical_map":
            arch = "tactical_map"
        elif (is_proof or is_twist) and has_real_quote and counts.get("news_highlight_cutout", 0) < 2 and prev_arch != "news_highlight_cutout":
            arch = "news_highlight_cutout"
        elif has_pub and has_real_quote and counts.get("headline_cutout", 0) < 1 and prev_arch != "headline_cutout" and not is_hook and not is_cta:
            arch = "headline_cutout"
        elif allows_charts and has_stat and not is_cta and counts.get("comparison_split", 0) < 1 and prev_arch in RICH_VISUAL_ARCHETYPES and shot.get("comparison"):
            arch = "comparison_split"
        elif allows_charts and has_stat and not is_cta and counts.get("animated_stat_comparison", 0) < 1 and prev_arch in RICH_VISUAL_ARCHETYPES:
            arch = "animated_stat_comparison"
        elif can_4d and portrait_ok and slot_idx % 5 == 2 and prev_arch != "four_d_depth_scene":
            arch = "four_d_depth_scene"
        elif domain == "science_tech":
            cycle = ("full_bleed_broll", "media_cutaway", "paper_collage", "three_d_explainer")
            arch = next(
                (c for c in cycle if c != prev_arch and (c == "three_d_explainer" or has_media) and (c != "four_d_depth_scene" or portrait_ok)),
                "three_d_explainer" if prev_arch != "three_d_explainer" else "full_bleed_broll",
            )
        else:
            cycle = ("full_bleed_broll", "media_cutaway", "paper_collage", "three_d_explainer")
            arch = next(
                (c for c in cycle if c != prev_arch and (c == "three_d_explainer" or has_media) and (c != "four_d_depth_scene" or portrait_ok)),
                "three_d_explainer" if prev_arch != "three_d_explainer" else "full_bleed_broll",
            )

        wants_cutout = (arch in ("four_d_depth_scene", "paper_collage")) and portrait_ok
        aesthetic = cls.visual_aesthetic_for(domain, arch, visual_style)
        return arch, aesthetic, wants_cutout

    @classmethod
    def plan_storyboard_directions(
        cls,
        topic: str,
        niche: str,
        shots_plan: List[Dict[str, Any]],
        visual_style: Optional[str] = "auto_director",
    ) -> Dict[str, Any]:
        """Generates a deterministic beat-by-beat Director Brain blueprint with 100% visual coverage."""
        eff_style = cls.resolve_effective_style(visual_style, topic, niche)
        domain = cls.classify_domain(topic, niche)
        n = len(shots_plan or [])
        target_visuals = n
        prev_arch: Optional[str] = None
        counts: Dict[str, int] = {}
        visual_count = 0
        beat_directions: List[Dict[str, Any]] = []

        for idx, shot in enumerate(shots_plan or []):
            has_vid = bool(shot.get("video_path"))
            has_stat = bool(shot.get("stat_value") or re.search(r"\b\d+(?:\.\d+)?%?\b", f"{shot.get('headline', '')} {shot.get('subheadline', '')}"))
            geo_loc = shot.get("location")
            has_shot_media = bool(
                shot.get("mediaUrl") or shot.get("media_url") or shot.get("image_prompt")
                or shot.get("search_query") or shot.get("visual_subject")
            )
            has_portrait = shot.get("has_portrait")
            arch, aesthetic, wants_cutout = cls.assign_beat_route(
                domain=domain,
                visual_style=eff_style,
                shot=shot,
                slot_idx=idx,
                total_shots=n,
                prev_arch=prev_arch,
                has_media=has_shot_media,
                has_video=has_vid,
                has_cutout=bool(shot.get("cutoutUrl") or shot.get("cutout_path")),
                has_stat=has_stat,
                geo_loc=geo_loc,
                visual_count=visual_count,
                target_visuals=target_visuals,
                counts=counts,
                topic=topic,
                niche=niche,
                has_portrait=has_portrait if has_portrait is not None else True,
            )
            # In static pre-planning (`plan_storyboard_directions`), if a slot has no image yet
            # (neither mediaUrl nor prompt/query), never emit imageless `three_d_explainer` in abstract beats
            if arch == "three_d_explainer" and not has_shot_media:
                if shot.get("evidence_quote"):
                    arch = "news_highlight_cutout"
                elif cls.beat_has_geo(shot):
                    arch = "tactical_map"
            counts[arch] = counts.get(arch, 0) + 1
            if arch in RICH_VISUAL_ARCHETYPES:
                visual_count += 1
            prev_arch = arch
            beat_directions.append({
                "shot_index": idx,
                "role": shot.get("role", "setup"),
                "archetype": arch,
                "visual_aesthetic": aesthetic,
                "needs_cutout": wants_cutout,
                "requires_media": arch in ("three_d_explainer", "four_d_depth_scene", "full_bleed_broll", "media_cutaway", "paper_collage"),
                "is_rich_visual": arch in RICH_VISUAL_ARCHETYPES,
            })

        return {
            "effective_style": eff_style,
            "domain": domain,
            "total_shots": n,
            "rich_visual_count": visual_count,
            "rich_visual_ratio": round(visual_count / max(1, n), 3),
            "beats": beat_directions,
        }
