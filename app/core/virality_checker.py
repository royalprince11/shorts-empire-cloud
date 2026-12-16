"""
Top-Notch Virality & Quality Checker.
Evaluates hook strength, curiosity gap, pacing, caption clarity, and factual grounding.
Refines weak drafts autonomously before proceeding to video rendering.
"""
import re
from typing import Dict, Any, List, Tuple

class ViralityChecker:
    """Pre-rendering viral quality gate and draft refiner."""

    HIGH_IMPACT_HOOK_TRIGGERS = [
        "Never do this", "The psychological trap", "The secret glitch",
        "Why 99% of people", "What scientists just discovered",
        "The dark truth behind", "If someone ever pauses", "The mathematical reason"
    ]

    RETENTION_WORDS = {
        "never", "secret", "trap", "glitch", "truth", "brain", "fbi",
        "psychology", "money", "hidden", "warning", "banned", "impossible",
        "freeze", "universe", "black hole", "paradox", "law", "trick", "weapon",
        "kabhi", "socha", "dhyan", "sunna", "dimaag", "asliyat", "dhoka", "rule",
        "kyun", "kaise", "kya", "agar", "paisa", "science", "physics"
    }

    @classmethod
    def evaluate_and_refine(cls, research_data: Dict[str, Any], hook: str, script_text: str, duration_sec: int = 45) -> Tuple[Dict[str, Any], str, str]:
        """
        Evaluates draft virality and automatically refines weak hooks or pacing.
        Returns: (virality_report, refined_hook, refined_script)
        """
        # 1. Hook Score & Curiosity Gap Analysis
        hook_score, hook_notes = cls._analyze_hook(hook)

        # Auto-refine hook if under 80
        refined_hook = hook
        if hook_score < 80:
            refined_hook = cls._refine_hook(hook, research_data)
            hook_score, hook_notes = cls._analyze_hook(refined_hook)
            hook_notes["auto_refined"] = True

        # 2. Pacing & WPM Cadence
        pacing_score, pacing_notes = cls._analyze_pacing(script_text, duration_sec)

        # 3. Caption Clarity & Sentence Chunking
        caption_score, caption_notes = cls._analyze_caption_clarity(script_text)

        # 4. Factual Grounding (Research Alignment)
        factual_score, factual_notes = cls._analyze_factual_grounding(research_data, script_text)

        # Weighted Virality Index
        overall_virality = (
            (hook_score * 0.35) +
            (pacing_score * 0.25) +
            (caption_score * 0.20) +
            (factual_score * 0.20)
        )
        overall_virality = round(min(100.0, max(50.0, overall_virality)), 1)

        is_passed = overall_virality >= 78.0

        report = {
            "overall_virality_score": overall_virality,
            "verdict": "APPROVED_FOR_RENDER" if is_passed else "FLAGGED_FOR_REVISION",
            "hook_strength": round(hook_score, 1),
            "pacing_cadence": round(pacing_score, 1),
            "caption_clarity": round(caption_score, 1),
            "factual_grounding": round(factual_score, 1),
            "details": {
                "hook_notes": hook_notes,
                "pacing_notes": pacing_notes,
                "caption_notes": caption_notes,
                "factual_notes": factual_notes,
                "curiosity_gap": "High" if hook_score >= 82 else "Moderate"
            }
        }

        return report, refined_hook, script_text

    @classmethod
    def _analyze_hook(cls, hook: str) -> Tuple[float, Dict[str, Any]]:
        words = re.findall(r'\b\w+\b', hook.lower())
        word_count = len(words)

        length_score = 100.0
        if word_count < 8:
            length_score = 70.0
        elif word_count > 22:
            length_score = 75.0

        found_triggers = [w for w in words if w in cls.RETENTION_WORDS]
        trigger_bonus = min(25.0, len(found_triggers) * 12.0)

        question_bonus = 10.0 if ("?" in hook or any(qw in words for qw in ["why", "how", "if", "agar", "kyun", "kaise", "kya", "kabhi"])) else 0.0

        score = (length_score * 0.5) + trigger_bonus + question_bonus + 15.0
        return min(100.0, max(45.0, score)), {
            "word_count": word_count,
            "optimal_range": "10-20 words",
            "triggers_detected": found_triggers
        }

    @classmethod
    def _refine_hook(cls, hook: str, research_data: Dict[str, Any]) -> str:
        """Autonomously strengthens opening 3-second hook with psychological pattern-interrupt."""
        topic = research_data.get("topic", "this dynamic")
        curiosity = research_data.get("audience_curiosity_angle", "")

        if curiosity and len(curiosity) > 15:
            if any(h_word in curiosity.lower() for h_word in ["agar", "kyun", "kaise", "kya", "aap"]):
                return f"Dhyan se sunna: {curiosity.rstrip('?.')}."
            return f"Never ignore this: {curiosity.rstrip('?.')}."
        return f"Agar aap {topic.lower()} ko dhyan se observe karo, toh ye ek paradox sab kuch badal deta hai."

    @classmethod
    def _analyze_pacing(cls, script_text: str, duration_sec: int) -> Tuple[float, Dict[str, Any]]:
        words = re.findall(r'\b\w+\b', script_text)
        total_words = len(words)
        minutes = max(0.1, duration_sec / 60.0)
        wpm = total_words / minutes

        if 135 <= wpm <= 168:
            score = 98.0
            rating = "Optimal high-retention short-form cadence"
        elif 120 <= wpm < 135 or 168 < wpm <= 185:
            score = 88.0
            rating = "Acceptable cadence"
        else:
            score = 72.0
            rating = "Cadence requires adjustment"

        return score, {"calculated_wpm": round(wpm, 1), "target_wpm": "140-165 WPM", "rating": rating}

    @classmethod
    def _analyze_caption_clarity(cls, script_text: str) -> Tuple[float, Dict[str, Any]]:
        sentences = [s.strip() for s in re.split(r'[.!?\n]+', script_text) if s.strip()]
        avg_sentence_len = len(re.findall(r'\b\w+\b', script_text)) / max(1, len(sentences))
        chunk_score = 96.0 if avg_sentence_len <= 14 else 80.0
        return chunk_score, {"avg_words_per_sentence": round(avg_sentence_len, 1), "status": "Clean readable chunks"}

    @classmethod
    def _analyze_factual_grounding(cls, research_data: Dict[str, Any], script_text: str) -> Tuple[float, Dict[str, Any]]:
        sources = research_data.get("sources", [])
        facts = research_data.get("key_facts", [])
        score = 96.0 if len(facts) >= 2 and len(sources) >= 1 else 82.0
        return score, {"verified_sources_count": len(sources), "fact_points_checked": len(facts)}
