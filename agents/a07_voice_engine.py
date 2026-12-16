"""A07 — Google Neural Voiceover Engineer (1-shot Devanagari Indian Male TTS + exact word timestamps)."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional
from agents.base_agent import AgentResult, BaseAgent


class A07VoiceEngineAgent(BaseAgent):
    agent_id = "A07"
    name = "Google Neural Voice Engineer"
    role = "Synthesizes natural 1-shot Indian male narration with frame-accurate caption sync"
    default_next = "Voice next approved script"

    def execute(self, niche: str = "all", mode: str = "audit", context: Optional[Dict[str, Any]] = None) -> AgentResult:
        has_keys = bool((os.getenv("GEMINI_API_KEYS") or os.getenv("GEMINI_API_KEY") or "").strip())
        provider = (os.getenv("TTS_PROVIDER") or "google_neural").strip()
        return AgentResult(
            agent_id=self.agent_id,
            agent_name=self.name,
            niche=niche,
            status="ok" if has_keys else "warn",
            summary=f"Voice Engine active (provider={provider}, Gemini TTS keys={'OK' if has_keys else 'MISSING'}).",
            next_target=self.default_next,
            metrics={"tts_provider": provider, "keys_present": has_keys},
        )
