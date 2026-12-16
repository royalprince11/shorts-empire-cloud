"""
V3.1 Studio Voice Engine — Clean wrapper over proven `synthesize_v2_audio` (1-Shot Gemini Neural TTS)
Saves exact frame-synced `voice_timeline.json` and `voice_meta.json` for Phase 2/3/4 reuse.
"""
import inspect
import json
import re
from pathlib import Path
from typing import Dict

from .config import load_env_file


def _sanitize_v3_captions(captions: list) -> list:
    for c in captions or []:
        t = str(c.get("text") or "")
        t = re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", t, flags=re.I)
        c["text"] = t.strip()
    return captions


def synthesize_v3_voice(script_plan: Dict, out_dir: Path, speaker: str = "aditya", pace: float = 1.04) -> Dict:
    load_env_file()
    out_dir.mkdir(parents=True, exist_ok=True)

    from v2_studio.voice_engine import synthesize_v2_audio

    adapted = {
        "title": script_plan.get("title", ""),
        "topic": script_plan.get("topic", ""),
        "niche": script_plan.get("domain", "general"),
        "style": "aevy_doc",
        "beats": [
            {
                "beat_id": b["beat_id"],
                "caption_text": b["caption_text"],
                "tts_devanagari": b["tts_devanagari"],
                "role": b.get("role", "body"),
                "archetype": b.get("visual_need", "real_media"),
            }
            for b in (script_plan.get("beats") or [])
        ],
    }

    sig = inspect.signature(synthesize_v2_audio)
    kwargs = {}
    if "fps" in sig.parameters:
        kwargs["fps"] = 30
    if "speaker" in sig.parameters:
        kwargs["speaker"] = speaker
    if "pace" in sig.parameters:
        kwargs["pace"] = pace

    info = synthesize_v2_audio(adapted, out_dir, **kwargs)
    if isinstance(info, dict) and "captions" in info:
        info["captions"] = _sanitize_v3_captions(info["captions"])

    # Persist full frame-synced timeline cleanly for Phase 2/3/4
    serializable = {}
    if isinstance(info, dict):
        for k, v in info.items():
            if isinstance(v, Path):
                serializable[k] = str(v)
            elif isinstance(v, (str, int, float, bool, list, dict)) or v is None:
                serializable[k] = v
    (out_dir / "voice_timeline.json").write_text(json.dumps(serializable, ensure_ascii=False, indent=2), encoding="utf-8")

    # Locate generated audio file cleanly
    audio_file = ""
    for k in ("mixed_audio", "audio_path", "master_audio", "voice_path"):
        val = serializable.get(k)
        if val and Path(str(val)).is_file():
            audio_file = str(val)
            break
    if not audio_file:
        for cand in sorted(list(out_dir.glob("*.mp3")) + list(out_dir.glob("*.wav")), key=lambda p: p.stat().st_size, reverse=True):
            audio_file = str(cand)
            break

    summary = {
        "provider": str(serializable.get("provider") or serializable.get("tts_provider") or "gemini_1shot"),
        "duration_sec": round(float(serializable.get("duration_sec") or serializable.get("total_sec") or 0.0), 2),
        "total_frames": int(serializable.get("total_frames") or 0),
        "caption_count": len(serializable.get("captions") or []),
        "audio_path": audio_file,
    }
    (out_dir / "voice_meta.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
