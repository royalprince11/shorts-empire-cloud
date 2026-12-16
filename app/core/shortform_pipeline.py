"""
Short-Form Vertical Video Pipeline (YouTube Shorts & Instagram Reels).
Engineered for Indian Viewers:
- Natural, conversational Indian Hinglish narration and subtitles (Roman Hindi).
- Audio-First Timing: Every scene duration is determined by exact spoken voiceover length.
- Dynamic 5-Beat Narrative Structure with single locked topic (Zero Off-Topic Khichdi).
- Topic-locked visual cards (Myth vs Reality, Institutional Badge, 3-Stage Mechanism, Telemetry, Golden Takeaway).
- 1080x1920 (9:16), 45-60s duration, camera motion, and sound design.
"""
import json
from typing import Dict, Any, List
from pathlib import Path
from app.core.base_pipeline import BasePipeline
from app.core.research_engine import ResearchEngine
from app.core.virality_checker import ViralityChecker
from app.core.quality_gate import QualityGate

class ShortFormPipeline(BasePipeline):
    """Production pipeline for high-retention multi-scene Shorts and Reels in conversational Hinglish."""

    def __init__(self):
        super().__init__(
            format_type="short_form",
            resolution=(1080, 1920),
            min_duration=40,
            max_duration=60
        )

    def research_topic(self, channel_data: Dict[str, Any], topic_suggestion: str = None) -> Dict[str, Any]:
        """Gathers single-topic facts, background context, audience curiosity angles, and verified citations."""
        return ResearchEngine.research_topic(channel_data, topic_suggestion)

    def generate_topic(self, channel_data: Dict[str, Any]) -> Dict[str, Any]:
        """Researches and formulates a single locked topic with a high-curiosity Hinglish hook."""
        research = self.research_topic(channel_data)
        topic = research["topic"]
        hook = research.get("audience_curiosity_angle")
        if not hook:
            hook = "Agar aap is phenomenon ko dhyan se dekho, toh science kehti hai ki ye ek deliberate pattern hai."

        return {
            "channel_id": channel_data.get("channel_id"),
            "niche": channel_data.get("niche"),
            "topic": topic,
            "hook": hook,
            "research": research
        }

    def build_script(self, topic_data: Dict[str, Any], channel_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Builds a dynamic 5-beat viral script in natural conversational Hinglish tailored to the locked topic:
        - Beat 1: Hook & Contrast (0-3s+ Opening)
        - Beat 2: Context & Real-World Setup
        - Beat 3: Mechanism / Step-by-Step Breakdown
        - Beat 4: Scale, Map, Timeline or Evidence Beat
        - Beat 5: Payoff, Insight & Clean Loop
        """
        research = topic_data.get("research", {})
        topic = topic_data.get("topic", "Viral Breakdown")
        hook = topic_data.get("hook", "Agar aap is phenomenon ko dekho, toh reality kuch aur hi hai.")
        niche = channel_data.get("niche", "General")
        sources = research.get("sources", ["Scientific Archives", "Verified Laboratory Telemetry"])
        primary_source = sources[0] if sources else "Peer-Reviewed Laboratory Research"

        hinglish = research.get("hinglish_script", {})
        visual_cards = research.get("visual_cards", {})

        # Fallback dynamic generation if custom channel or uncurated topic
        if not hinglish:
            facts = research.get("key_facts", [
                "Empirical documentation demonstrates a statistically verified shift.",
                "Controlled benchmark trials documented consistent performance under test conditions."
            ])
            fact_1 = facts[0] if facts else "Empirical observations confirmed systemic patterns."
            fact_2 = facts[1] if len(facts) > 1 else fact_1

            niche_low = niche.lower()
            if "space" in niche_low or "universe" in niche_low:
                hinglish = {
                    "beat_1": f"{hook} Aam taur par hum sochte hain ki cosmos predictable hai... lekin deep space physics bilkul hairan kar dene wala sach dikhati hai!",
                    "beat_2": f"Documented research from {primary_source} confirm karti hai ki extreme cosmic conditions mein... {fact_1[:85]}.",
                    "beat_3": "Iska exact cosmic mechanism dekho: Pehle gravitational forces engage hoti hain... phir spacetime warp hota hai... aur aakhir mein massive energy shifts trigger ho jaate hain!",
                    "beat_4": f"Astrophysical observations aur laboratory data show karte hain: {fact_2[:85]}... ye findings universe ke foundational laws ko prove karti hain!",
                    "beat_5": "Toh cosmos ka golden rule bilkul clear hai: Spacetime ke hidden patterns ko samjho... agli baar jab bhi aap aakash ki taraf dekho..."
                }
            elif "ai" in niche_low or "tech" in niche_low or "gadget" in niche_low:
                hinglish = {
                    "beat_1": f"{hook} Zyadatar log sochte hain ki computing limitations fixed hain... lekin modern neural silicon ne poora game badal diya hai!",
                    "beat_2": f"Documented benchmarks from {primary_source} prove karte hain ki modern on-device chips mein... {fact_1[:85]}.",
                    "beat_3": "Iska execution flow dekho: Pehle neural weights local processor par load hote hain... phir bina internet ke real-time computation hoti hai... aur response time sub-10ms drop ho jata hai!",
                    "beat_4": f"Hardware telemetry aur benchmark tests confirm karte hain: {fact_2[:85]}... local silicon ab heavy cloud servers se aage nikal chuka hai!",
                    "beat_5": "Tech ka golden rule hamesha yaad rakhna: Computational intelligence ab cloud se nikal kar aapke device par shift ho chuki hai... agli baar jab naya gadget choose karo..."
                }
            elif "business" in niche_low or "money" in niche_low:
                hinglish = {
                    "beat_1": f"{hook} Aam public ise simple business decision samajhti hai... lekin game theory aur unit economics ke piche ek calculated strategy hai!",
                    "beat_2": f"Corporate case studies from {primary_source} reveal karti hain ki market dominance ke piche... {fact_1[:85]}.",
                    "beat_3": "Iski 3-stage business strategy dekho: Pehle unassailable moat create kiya jata hai... phir customer retention compound hoti hai... aur aakhir mein zero marginal cost par monopoly scale hoti hai!",
                    "beat_4": f"Financial data aur audited reports reveal karti hain: {fact_2[:85]}... real numbers prove karte hain ki strategic distribution product se zyada powerful hoti hai!",
                    "beat_5": "Business ka ultimate golden takeaway yaad rakhna: Hamesha pricing power aur sustainable moat build karo... agli baar jab koi naya startup analyze karo..."
                }
            elif "science" in niche_low or "fact" in niche_low:
                hinglish = {
                    "beat_1": f"{hook} Common sense kuch aur kehti hai... lekin empirical physics aur chemistry iska hairatangez explanation deti hai!",
                    "beat_2": f"Laboratory peer-reviewed experiments from {primary_source} prove karte hain ki... {fact_1[:85]}.",
                    "beat_3": "Iska scientific principle dekho: Pehle thermal dynamics engage hoti hain... phir microscopic energy transfer accelerate hota hai... aur aakhir mein counter-intuitive reaction complete ho jata hai!",
                    "beat_4": f"Controlled experiments verify karte hain: {fact_2[:85]}... ye empirical data standard textbook assumptions ko challenge karta hai!",
                    "beat_5": "Science ka golden takeaway hamesha yaad rakhna: Empirical evidence par vishwas karo aur surface assumptions ko question karo... agli baar jab aap is phenomenon ko dekho..."
                }
            else:
                hinglish = {
                    "beat_1": f"{hook} Zyadatar log ise aam coincidence samajhte hain... lekin behavioral psychology ke mutabiq ye calculated pattern hai!",
                    "beat_2": f"Documented findings from {primary_source} confirm karte hain ki human mind is specific condition mein predictably react karta hai!",
                    "beat_3": "Iska three-step mechanism dekho: Pehle trigger event active hota hai... phir nervous system engage hota hai... aur aakhir mein involuntary reaction complete ho jata hai!",
                    "beat_4": f"Laboratory research data ne measure kiya hai: {fact_2[:85]}... measured evidence prove karti hai ki subtle shifts massive impact create karte hain!",
                    "beat_5": "Iska master counter-move bilkul clear hai: Fundamentals ko hamesha pehle master karo... agli baar jab koi aapse baat kare..."
                }

        beat_1_text = hinglish.get("beat_1", f"{hook} Common sense kuch aur kehta hai, lekin scientific research bilkul ulta prove karti hai.")
        beat_2_text = hinglish.get("beat_2", f"Documented findings from {primary_source} confirm karte hain ki specific environmental conditions mein ye phenomenon predictably kaam karta hai.")
        beat_3_text = hinglish.get("beat_3", "Iska three-step mechanism dekho: Pehle trigger active hota hai. Phir core processing shift hoti hai. Aur aakhir mein measurable impact complete ho jata hai.")
        beat_4_text = hinglish.get("beat_4", "Controlled laboratory measurements show karte hain ki empirical telemetry data ne massive compounding shift verify kiya hai.")
        beat_5_text = hinglish.get("beat_5", "Iska golden counter-rule hamesha yaad rakhna: Foundational patterns ko identify karo aur core laws ko observe karo—agli baar jab aap is par kaam karo...")

        # Form full formatted script
        full_script = (
            f"[BEAT 1 - HOOK & CONTRAST]: {beat_1_text}\n"
            f"[BEAT 2 - CONTEXT & SETUP]: {beat_2_text}\n"
            f"[BEAT 3 - MECHANISM BREAKDOWN]: {beat_3_text}\n"
            f"[BEAT 4 - SCALE & EVIDENCE]: {beat_4_text}\n"
            f"[BEAT 5 - PAYOFF & LOOP]: {beat_5_text}"
        )

        # Run virality checker
        virality_report, refined_hook, refined_script = ViralityChecker.evaluate_and_refine(
            research, hook, full_script, duration_sec=45
        )

        beats_data = [
            {
                "beat_num": 1,
                "type": "HOOK_CONTRAST",
                "title": visual_cards.get("myth_label", f"{topic.upper()[:24]} • MYTH VS REALITY"),
                "text": beat_1_text,
                "motion": "ZOOM_IN",
                "visual_cards": visual_cards
            },
            {
                "beat_num": 2,
                "type": "CONTEXT_SETUP",
                "title": visual_cards.get("citation_badge", f"VERIFIED STUDY • {primary_source.upper()[:24]}"),
                "text": beat_2_text,
                "motion": "PAN_LEFT",
                "visual_cards": visual_cards
            },
            {
                "beat_num": 3,
                "type": "MECHANISM_BREAKDOWN",
                "title": "3-STAGE INVOLUNTARY MECHANISM",
                "text": beat_3_text,
                "motion": "ZOOM_IN",
                "visual_cards": visual_cards
            },
            {
                "beat_num": 4,
                "type": "SCALE_EVIDENCE",
                "title": visual_cards.get("metric_label", "EMPIRICAL TELEMETRY & MEASUREMENTS"),
                "text": beat_4_text,
                "motion": "PAN_RIGHT",
                "visual_cards": visual_cards
            },
            {
                "beat_num": 5,
                "type": "PAYOFF_LOOP",
                "title": visual_cards.get("takeaway_title", "THE MASTER COUNTER-MOVE"),
                "text": beat_5_text,
                "motion": "ZOOM_OUT",
                "visual_cards": visual_cards
            },
        ]

        return {
            "hook": refined_hook,
            "full_script": refined_script,
            "topic": topic,
            "research": research,
            "beats": beats_data,
            "virality_report": virality_report,
            "duration_sec": 45
        }

    def compose_visuals(self, script_data: Dict[str, Any], channel_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Composes 5 rich, distinct visual scene directions with camera motion and topic-locked cards."""
        niche = channel_data.get("niche", "General")
        topic = script_data.get("topic", "Topic Breakdown")
        beats = script_data.get("beats", [])
        research = script_data.get("research", {})
        beat_queries = research.get("beat_search_queries", [])

        # Clean topic keywords (2 words max)
        topic_words = [w for w in topic.replace("&", "").replace("-", " ").replace(":", " ").split() if len(w) > 2 and w.lower() not in ["the", "and", "why", "how", "what", "from"]]
        clean_topic = " ".join(topic_words[:2]) if topic_words else "Science Phenomenon"

        visual_prompts = []
        default_motions = ["ZOOM_IN", "PAN_LEFT", "ZOOM_IN", "PAN_RIGHT", "ZOOM_OUT"]
        beat_types = ["HOOK_CONTRAST", "CONTEXT_SETUP", "MECHANISM_BREAKDOWN", "SCALE_EVIDENCE", "PAYOFF_LOOP"]
        fallback_queries = [
            f"{clean_topic} overview",
            f"{clean_topic} research laboratory",
            f"{clean_topic} process mechanism",
            f"{clean_topic} measurement science",
            f"{clean_topic} conclusion result"
        ]

        for idx in range(5):
            b_type = beat_types[idx]
            motion = default_motions[idx]
            b_text = beats[idx]["text"] if idx < len(beats) else ""
            b_title = beats[idx]["title"] if idx < len(beats) else f"BEAT {idx+1}"
            v_cards = beats[idx].get("visual_cards", {}) if idx < len(beats) else {}

            # Specific 2-4 word search term for real media discovery
            search_query = beat_queries[idx] if idx < len(beat_queries) and beat_queries[idx] else fallback_queries[idx]

            # High-fidelity prompt for Kaggle GPU SDXL-Turbo diffusion
            diff_prompt = f"9:16 vertical cinematic photograph, {search_query}, {b_title}, dramatic documentary lighting, photorealistic 8k, sharp focus, award-winning cinematography"

            visual_prompts.append({
                "scene_num": idx + 1,
                "type": b_type,
                "headline": b_title,
                "motion": motion,
                "narration": b_text,
                "search_query": search_query,
                "visual_prompt": diff_prompt,
                "visual_cards": v_cards
            })

        return visual_prompts

    def render_video(self, task_data: Dict[str, Any], output_path: Path = None) -> Dict[str, Any]:
        """Renders video through the Claude-Style Agentic Brain & Remotion Studio (Zero Pillow cards)."""
        from app.core.agentic_brain import AgenticBrain
        channel_id = task_data.get("channel_id") or "channel_02"
        return AgenticBrain.generate_video_with_agentic_brain(
            channel_id=channel_id,
            mode="AUTO",
            force_engine=task_data.get("render_engine") or "remotion_ui"
        )

    def run_qa_gate(self, task_data: Dict[str, Any], video_path: Path = None) -> Dict[str, Any]:
        """Runs automated Quality Gate verification."""
        script_data = {
            "hook": task_data.get("hook", ""),
            "script_text": task_data.get("script_text", "")
        }
        visual_data = task_data.get("visual_prompts", [])
        if isinstance(visual_data, str):
            try:
                visual_data = json.loads(visual_data)
            except Exception:
                visual_data = []

        return QualityGate.evaluate(task_data, script_data, visual_data)
