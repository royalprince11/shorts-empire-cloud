"""Hindi voice takes, measured phrase timing, acoustic cues and mood-specific music."""
import asyncio
import base64
import inspect
import logging
import math
import os
import re
import shutil
import subprocess
import uuid
import wave
from array import array
from bisect import bisect_left
from itertools import accumulate, groupby
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Any, Optional

import httpx
import numpy as np
from app.config import BASE_DIR
from app.core.kaggle_bridge import KaggleBridge
from app.core.research_engine import load_studio_env

load_studio_env()


_PHONETIC_ACRONYMS = {
    "RBI": "??????", "GDP": "??????", "UPI": "??????", "ISRO": "????", "NASA": "????",
    "NSE": "?????", "BSE": "?????", "FII": "??????", "DII": "??????", "FIIs": "??????",
    "DIIs": "??????", "AI": "???", "VPN": "??????", "USA": "?????", "US": "????",
    "USD": "????", "GIFT": "?????", "EMI": "?????", "SIP": "??????", "IPO": "?????",
    "MPC": "??????", "NSA": "?????", "CEO": "????", "GPU": "??????", "CPU": "??????",
    "LLM": "??????", "API": "?????", "IT": "????", "EV": "???", "IMF": "??????",
    "BRENT": "??????", "SUPPORT": "??????", "NIFTY": "??????", "SENSEX": "????????",
    "CRUDE": "?????", "BANK": "????", "STOCK": "?????", "MARKET": "???????",
}


def _de_spell_latin_for_hindi_tts(text: str) -> str:
    """Guarantee zero ALL-CAPS Latin words survive to NVIDIA Magpie hi-IN (prevents G-I-F-T / S-U-P-P-O-R-T spelling)."""
    def _rep(m: re.Match) -> str:
        tok = m.group(0)
        up = tok.upper()
        if up in _PHONETIC_ACRONYMS:
            return _PHONETIC_ACRONYMS[up]
        if tok.isupper() and len(tok) >= 2:
            return tok.capitalize()
        return tok
    return re.sub(r"\b[A-Za-z]{2,}\b", _rep, text)


def _hinglish_to_hindi_tts(text: str) -> str:
    """Convert Roman Hinglish into natural Devanagari phonetic Hindi (including English words & acronyms) for hi-IN TTS."""
    raw = str(text or "").strip()
    if not raw:
        return raw
    if any("\u0900" <= ch <= "\u097f" for ch in raw):
        return _de_spell_latin_for_hindi_tts(raw)
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not api_key:
        return _de_spell_latin_for_hindi_tts(raw)
    import httpx as _httpx
    sys_prompt = (
        "Convert the given Romanized Hinglish narration into natural Devanagari Hindi script for an Indian voiceover. "
        "CRITICAL: Also transliterate ALL English words, acronyms, and brand names into how an Indian speaker naturally pronounces them in Devanagari "
        "(e.g., GIFT Nifty -> ????? ??????, Support -> ??????, Brent Crude -> ?????? ?????, RBI -> ??????, Sensex -> ????????, AI -> ???, VPN -> ??????, Banking -> ???????). "
        "Keep digits/numbers as digits (e.g., 25,500 or 95). "
        "NEVER leave any ALL-CAPS English words in the output. Preserve every sentence completely. Return ONLY the Devanagari text."
    )
    for model_name in ("sarvam-m", "sarvam-105b-conversations"):
        try:
            resp = _httpx.post(
                "https://api.sarvam.ai/v1/chat/completions",
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json={
                    "model": model_name,
                    "temperature": 0.1,
                    "max_tokens": 650,
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": raw},
                    ],
                },
                timeout=15.0,
            )
            if resp.status_code == 200:
                out = ((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                out = out.strip().strip('"').strip("'")
                if out and any("\u0900" <= ch <= "\u097f" for ch in out) and len(out) >= len(raw) * 0.40:
                    return _de_spell_latin_for_hindi_tts(out)
        except Exception:
            continue
    return _de_spell_latin_for_hindi_tts(raw)
    if any("\u0900" <= ch <= "\u097f" for ch in raw):
        return raw
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not api_key:
        return raw
    import httpx as _httpx
    sys_prompt = (
        "Convert the given Romanized Hinglish narration into natural Devanagari Hindi script for an Indian voiceover. "
        "Keep English technical terms, acronyms, brand names, and numbers in English (e.g., AI, VPN, NASA, ISRO, RBI, UPI, WireGuard, 2026). "
        "Preserve every single sentence and meaning completely. Do NOT shorten, do NOT add commentary, return ONLY the converted text."
    )
    for model_name in ("sarvam-m", "sarvam-105b-conversations"):
        try:
            resp = _httpx.post(
                "https://api.sarvam.ai/v1/chat/completions",
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json={
                    "model": model_name,
                    "temperature": 0.1,
                    "max_tokens": 600,
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": raw},
                    ],
                },
                timeout=15.0,
            )
            if resp.status_code == 200:
                out = ((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                out = out.strip().strip('"').strip("'")
                if out and any("\u0900" <= ch <= "\u097f" for ch in out) and len(out) >= len(raw) * 0.45:
                    return out
        except Exception:
            continue
    return raw
    # Already Devanagari? Return as-is
    if any("\u0900" <= ch <= "\u097f" for ch in raw):
        return raw
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not api_key:
        return raw
    try:
        import httpx as _httpx
        resp = _httpx.post(
            "https://api.sarvam.ai/v1/chat/completions",
            headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
            json={
                "model": "sarvam-m",
                "temperature": 0.1,
                "max_tokens": 220,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Convert the given Romanized Hinglish sentence into natural Devanagari Hindi script for Indian TTS narration. "
                            "Keep English technical nouns, acronyms, brands, and numbers in English (e.g., AI, VPN, NASA, ISRO, WireGuard, ML-DSA, 2026). "
                            "Do NOT translate meaning, do NOT add commentary, return ONLY the converted sentence."
                        ),
                    },
                    {"role": "user", "content": raw},
                ],
            },
            timeout=8.0,
        )
        if resp.status_code == 200:
            out = ((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            out = out.strip().strip('"').strip("'")
            if out and any("\u0900" <= ch <= "\u097f" for ch in out) and len(out) <= len(raw) * 3:
                return out
    except Exception:
        pass
    return raw

log = logging.getLogger(__name__)
_WHISPER_LOCK = Lock()
_LOCAL_WHISPER_MODEL: Any = None
ffmpeg_bin, ffprobe_bin = shutil.which("ffmpeg"), shutil.which("ffprobe")
if not ffmpeg_bin or not ffprobe_bin:
    import static_ffmpeg
    ffmpeg_bin, ffprobe_bin = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
ASSETS_DIR = BASE_DIR / "assets"
SFX_DIR, BGM_DIR = ASSETS_DIR / "sfx", ASSETS_DIR / "bgm"
PROSODY = {
    "hook": ("+10%", "+3Hz", "urgent, gripping, punchy viral creator opening hook with crisp emphasis"),
    "setup": ("+10%", "+1Hz", "warm, fast-flowing, conversational storyteller cadence"),
    "twist": ("+10%", "-1Hz", "tense, intriguing dramatic twist with punchy contrast"),
    "proof": ("+10%", "+2Hz", "confident, energetic, fast documentary evidence delivery"),
    "cta": ("+10%", "+2Hz", "engaging, upbeat, rising question inviting comments"),
}
TTS_MODELS = ("gemini-2.5-flash-preview-tts",)
TTS_MODEL = TTS_MODELS[0]
_GEMINI_TTS_EXHAUSTED = False
_GEMINI_TTS_COOLDOWN_UNTIL = 0.0


def ffmpeg(args, **kwargs):
    p = subprocess.run([ffmpeg_bin,"-nostdin","-hide_banner","-loglevel","error","-y",*map(str,args)],
                       capture_output=True, **kwargs)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[-1500:])
    return p.stdout


def _sync(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run,coro).result()


def _shift_pitch_hz(base_pitch: str, delta_hz: int) -> str:
    m = re.match(r"^\s*([+-]?\d+)\s*hz\s*$", str(base_pitch or "+0Hz"), re.I)
    val = (int(m.group(1)) if m else 0) + int(delta_hz)
    val = max(-18, min(18, val))
    return f"{val:+d}Hz"


_ROLE_ACTING_PROMPTS = {
    "hook": (
        "Speak with high energy, genuine excitement, and a warm smile like a top "
        "Indian YouTube creator hooking a friend into a crazy true story. "
        "Crisp natural Hindi-Hinglish delivery, zero newsreader stiffness: "
    ),
    "setup": (
        "Speak like a lively, friendly, witty Indian storyteller explaining an "
        "interesting story to a close friend — warm natural expression, varied "
        "pitch, human pauses, never robotic or flat: "
    ),
    "twist": (
        "Speak with sudden dramatic intrigue and serious focus, lowering your "
        "voice slightly for suspense like a Bollywood narrator revealing a big twist: "
    ),
    "proof": (
        "Speak with sharp confidence, impressed amazement at the big numbers, "
        "crisp energetic rhythm and natural emphasis: "
    ),
    "cta": (
        "Speak warmly, playfully, and conversationally directly to the viewer "
        "like a favorite creator asking their honest opinion at the end of a reel: "
    ),
}


async def _take(text, path, voice, role, rate, pitch, provider):
    global _GEMINI_TTS_EXHAUSTED, _GEMINI_TTS_COOLDOWN_UNTIL
    import asyncio as _asyncio
    import time as _time
    boundaries = []
    if provider == "gemini" or provider in TTS_MODELS:
        now = _time.time()
        if _GEMINI_TTS_COOLDOWN_UNTIL > now:
            raise RuntimeError(f"Gemini TTS cooling down ({int(_GEMINI_TTS_COOLDOWN_UNTIL - now)}s left)")
        model = TTS_MODEL if provider == "gemini" else provider
        key = os.environ["GEMINI_API_KEY"]
        style_dir = _ROLE_ACTING_PROMPTS.get(str(role or "setup").lower(), _ROLE_ACTING_PROMPTS["setup"])
        directed_text = (
            f"Act out ONLY the Hindi dialogue below in this exact style (never speak the instruction).\n"
            f"Style: {style_dir.strip()}\nDialogue:\n{text}"
        )
        async with httpx.AsyncClient(timeout=httpx.Timeout(45, connect=8)) as client:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload = {
                "contents": [{"parts": [{"text": directed_text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": "Kore" if "Swara" in voice else "Puck"}
                        }
                    },
                },
            }
            r = await client.post(endpoint, headers={"x-goog-api-key": key}, json=payload)
            for _wait_s in (4.0, 8.0):
                if r.status_code not in (429, 500, 503):
                    break
                await _asyncio.sleep(_wait_s)
                r = await client.post(endpoint, headers={"x-goog-api-key": key}, json=payload)
            if r.is_error:
                if r.status_code == 429:
                    _GEMINI_TTS_COOLDOWN_UNTIL = _time.time() + 25.0
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:320].replace(key,'[redacted]')}")
            parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
            blocks = [p["inlineData"] for p in parts if p.get("inlineData", {}).get("data")]
            if not blocks:
                raise ValueError("Gemini returned no audio")
            audio = b"".join(base64.b64decode(b["data"], validate=True) for b in blocks)
            if audio.startswith(b"RIFF"):
                path.write_bytes(audio)
            else:
                mime = blocks[0].get("mimeType", "audio/L16;rate=24000")
                if not mime.lower().startswith(("audio/l16", "audio/pcm")):
                    raise ValueError(f"Unsupported Gemini audio encoding: {mime}")
                rate_match = re.search(r"rate=(\d+)", mime, re.I)
                with wave.open(str(path), "wb") as output:
                    output.setparams((1, 2, int(rate_match[1]) if rate_match else 24000, 0, "NONE", ""))
                    output.writeframes(audio)
    else:
        import edge_tts
        kwargs_base = inspect.signature(edge_tts.Communicate).parameters
        has_boundary = "boundary" in kwargs_base
        # Split sentences while keeping punctuation marks so questions (?) naturally rise +3Hz in intonation
        raw_parts = [p.strip() for p in re.split(r"(?<=[?\u0964!])\s+", text.strip()) if p.strip()]
        if len(raw_parts) <= 1:
            p_eff = _shift_pitch_hz(pitch, 3) if text.strip().endswith("?") else pitch
            kw = {"rate": rate, "pitch": p_eff}
            if has_boundary:
                kw["boundary"] = "WordBoundary"
            _tts_spoken = _hinglish_to_hindi_tts(text) if str(voice).lower().startswith("hi-") else text
            comm = edge_tts.Communicate(_tts_spoken, voice, **kw)
            with path.open("wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                        boundaries.append(dict(type=chunk["type"], text=chunk.get("text", ""),
                            offset_sec=chunk["offset"]/1e7, duration_sec=chunk["duration"]/1e7))
        else:
            combined_pcm = bytearray()
            cursor_sec = 0.0
            gap_samples = int(44100 * 0.045)
            gap_bytes = b"\x00" * (gap_samples * 2)
            for s_idx, sent in enumerate(raw_parts):
                p_eff = _shift_pitch_hz(pitch, 3) if sent.endswith("?") else (pitch if s_idx == 0 else _shift_pitch_hz(pitch, -1 if s_idx % 2 else 1))
                kw = {"rate": rate, "pitch": p_eff}
                if has_boundary:
                    kw["boundary"] = "WordBoundary"
                seg_mp3 = path.with_suffix(f".seg{s_idx}.mp3")
                seg_bounds = []
                _tts_sent = _hinglish_to_hindi_tts(sent) if str(voice).lower().startswith("hi-") else sent
                comm = edge_tts.Communicate(_tts_sent, voice, **kw)
                with seg_mp3.open("wb") as f:
                    async for chunk in comm.stream():
                        if chunk["type"] == "audio":
                            f.write(chunk["data"])
                        elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                            seg_bounds.append(dict(type=chunk["type"], text=chunk.get("text", ""),
                                offset_sec=chunk["offset"]/1e7, duration_sec=chunk["duration"]/1e7))
                seg_pcm = ffmpeg(["-i", seg_mp3, "-vn", "-ar", "44100", "-ac", "1", "-f", "s16le", "pipe:1"])
                seg_mp3.unlink(missing_ok=True)
                seg_dur = len(seg_pcm) / 88200.0
                for b in seg_bounds:
                    boundaries.append({**b, "offset_sec": b["offset_sec"] + cursor_sec})
                combined_pcm.extend(seg_pcm)
                cursor_sec += seg_dur
                if s_idx < len(raw_parts) - 1:
                    combined_pcm.extend(gap_bytes)
                    cursor_sec += gap_samples / 44100.0
            _wav(path, bytes(combined_pcm))
    return boundaries


def _trimmed_pcm(path):
    # Measure decoded samples instead of container duration (MP3 priming differs per take).
    pcm = ffmpeg(["-i",path,"-vn","-ar","44100","-ac","1","-f","s16le","pipe:1"])
    samples = array("h")
    samples.frombytes(pcm)
    chunk = 441  # 10ms at 44100Hz
    active = [i for i in range(0,len(samples),chunk) if max(map(abs,samples[i:i+chunk]),default=0)>140]
    if not active:
        raise ValueError("TTS take contains no audible speech")
    # Tight 20ms lead-in + crisp 100ms trailing safety tail (no long silence, never clips final word)
    a,b = max(0,active[0]-2*chunk), min(len(samples),active[-1]+10*chunk)
    return pcm[a*2:b*2], a/44100


def _compact_internal_silences(pcm: bytes, ticks: list):
    """Tighten long (>=150ms) internal pauses down to <=60ms while preserving exact word timestamps."""
    samples = array("h")
    samples.frombytes(pcm)
    chunk = 441  # 10ms at 44100Hz
    keep_chunks = 6  # 60ms crisp inter-phrase flow
    min_gap_chunks = 15  # compress mechanical pauses >= 150ms
    n_chunks = len(samples) // chunk
    if n_chunks == 0:
        return pcm, ticks

    silent = [max(map(abs, samples[c * chunk:(c + 1) * chunk]), default=0) <= 100 for c in range(n_chunks)]
    out_chunks = bytearray()
    cuts = []
    c = 0
    while c < n_chunks:
        if silent[c]:
            run_end = c
            while run_end < n_chunks and silent[run_end]:
                run_end += 1
            run_len = run_end - c
            if run_len >= min_gap_chunks:
                keep_end = c + keep_chunks
                out_chunks.extend(pcm[c * chunk * 2:keep_end * chunk * 2])
                cuts.append((keep_end * chunk / 44100.0, (run_len - keep_chunks) * chunk / 44100.0))
            else:
                out_chunks.extend(pcm[c * chunk * 2:run_end * chunk * 2])
            c = run_end
        else:
            out_chunks.extend(pcm[c * chunk * 2:(c + 1) * chunk * 2])
            c += 1

    tail_start = n_chunks * chunk * 2
    if tail_start < len(pcm):
        out_chunks.extend(pcm[tail_start:])

    if not cuts:
        return pcm, ticks

    def _remap(t_sec: float) -> float:
        shift = 0.0
        for cut_t, rem in cuts:
            if t_sec >= cut_t + rem:
                shift += rem
            elif t_sec > cut_t:
                shift += (t_sec - cut_t)
                break
        return max(0.0, t_sec - shift)

    remapped = []
    for tk in ticks:
        orig_a = tk["offset_sec"]
        orig_b = orig_a + tk["duration_sec"]
        new_a = _remap(orig_a)
        new_b = max(new_a + 0.01, _remap(orig_b))
        remapped.append(dict(tk, offset_sec=new_a, duration_sec=new_b - new_a))
    return bytes(out_chunks), remapped


def _wav(path,pcm):
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,44100,0,"NONE","not compressed"))
        f.writeframes(pcm)


def _allocate(raw, lows, highs, target):
    """Project measured lengths onto bounded integer frame lengths with an exact sum."""
    if not sum(lows)<=target<=sum(highs):
        raise ValueError("Infeasible phrase timing")
    frames = [min(hi,max(lo,round(d))) for d,lo,hi in zip(raw,lows,highs)]
    while sum(frames)!=target:
        step = 1 if sum(frames)<target else -1
        choices = [i for i in range(len(raw)) if lows[i]<=frames[i]+step<=highs[i]]
        i = min(choices,key=lambda j:step*(frames[j]-raw[j])/max(raw[j],1))
        frames[i] += step
    return frames


def frame_budget(takes):
    """Allocate frames per phrase: tight to actual speech + 0.066s breath flow, targeting 50-58s runtime."""
    n = len(takes)
    raw = [t["duration_sec"]*30 for t in takes]
    # Tight 0.066s (2 frames at 30fps) max inter-shot mic flow
    BREATH_FRAMES = 2
    tight = [max(22, round(r) + BREATH_FRAMES) for r in raw]
    lows = [max(22, round(r * 0.85)) for r in raw]
    highs = [max(28, round(r) + BREATH_FRAMES) for r in raw]
    desired = round(sum(raw)) + n * BREATH_FRAMES
    max_target_frames = int(58.0 * 30)
    if desired > max_target_frames and sum(lows) <= max_target_frames:
        desired = max_target_frames
    target = max(sum(lows), min(sum(highs), desired))
    return _allocate(tight, lows, highs, target)


class AudioEngine:
    @classmethod
    def align_words_with_whisper(cls, audio_path: Path, model_size: str = "tiny") -> list:
        """
        Optional CPU int8 `faster-whisper` word-level alignment fallback when TTS word-boundaries
        are missing or drifted, keeping kinetic subtitles & SFX cuts tightly synced.
        """
        path = Path(audio_path) if audio_path else None
        if not path or not path.is_file():
            return []
        try:
            from faster_whisper import WhisperModel
            global _LOCAL_WHISPER_MODEL
            with _WHISPER_LOCK:
                if _LOCAL_WHISPER_MODEL is None:
                    _LOCAL_WHISPER_MODEL = WhisperModel(model_size, device="cpu", compute_type="int8")
                model = _LOCAL_WHISPER_MODEL
            segments, _ = model.transcribe(str(path), word_timestamps=True, vad_filter=False)
            out_bounds = []
            for seg in segments:
                for w in (getattr(seg, "words", None) or []):
                    txt = str(getattr(w, "word", "") or "").strip()
                    if txt:
                        out_bounds.append({
                            "type": "WordBoundary",
                            "text": txt,
                            "offset_sec": round(float(w.start), 4),
                            "duration_sec": round(max(0.03, float(w.end) - float(w.start)), 4),
                        })
            return out_bounds
        except Exception as exc:
            log.debug("[faster-whisper] Word alignment fallback skipped (%s)", exc)
            return []

    @classmethod
    def number_to_hindi(cls, n: int) -> str:
        """Exact 0-100+ integer-to-Hindi word conversion (60 -> साठ, 66 -> छियासठ, 166 -> एक सौ छियासठ)."""
        from app.core.research_engine import number_to_hindi as _n2hi
        return _n2hi(int(n))

    @classmethod
    def clean_spoken_text(cls, spoken_text: str, caption_text: str = "", headline_text: str = "") -> str:
        """Strips banned textbook Hindi phrases, stutters, preserves decimals, and reconciles exact numerals before TTS."""
        # CREATOR_PHONETIC_FIX_V2: Fix mangled English/Hinglish words (no more 'tavisat'/'raake')
        _ph_map = {
            r"\btwist\b": "ट्विस्ट", r"\brace\b": "रेस", r"\bwho\b": "हू",
            r"\bipl\b": "आईपीएल", r"\bai\b": "एआई", r"\bgpu\b": "जीपीयू",
            r"\bcpu\b": "सीपीयू", r"\bceo\b": "सीईओ", r"\bdrdo\b": "डीआरडीओ",
            r"\bisro\b": "इसरो", r"\bbcci\b": "बीसीसीआई", r"\brcb\b": "आरसीबी",
            r"\bcsk\b": "सीएसके", r"\brbi\b": "आरबीआई", r"\bipo\b": "आईपीओ",
            r"\bdna\b": "डीएनए", r"\bsanctions\b": "सैंक्शंस", r"\bsemiconductor\b": "सेमीकंडक्टर",
            r"\bcorridor\b": "कॉरिडोर", r"\bborder\b": "बॉर्डर", r"\bchina\b": "चाइना", r"\bhighway\b": "हाईवे", r"\bstartup\b": "स्टार्टअप",
            r"\btariff\b": "टैरिफ", r"\btomahawk\b": "टॉमहॉक", r"\bmicrolight\b": "माइक्रोलाइट",
            r"\bcrore\b": "करोड़", r"\bbillion\b": "बिलियन", r"\bmillion\b": "मिलियन",
            r"\bstock market\b": "स्टॉक मार्केट", r"\btraders\b": "ट्रेडर्स",
            r"टविसट": "ट्विस्ट", r"तविसत": "ट्विस्ट", r"राके": "रेस", r"वाहो": "हू", r"ज़ूर": "ज़रूर", r"जूर": "ज़रूर", r"\bRs\.?\s*": "रुपये ", r"\bCOVID(?:-?19)?\b": "कोविड", r"\bMach\b": "मैक", r"\bBDL\b": "बीडीएल", r"\bUN\b": "यूएन", r"\bUS\b": "अमेरिका", r"\bUK\b": "यूके", r"\bCr\b": "करोड़",  r"रामयाना": "रामायण", r"\bramayana\b": "रामायण", r"\bmahabharata\b": "महाभारत", r"दो\s+हज[़]?ार\s+दो\s+हज[़]?ार": "दो हज़ार", r"\b2000\s+(20\d\d)\b": r"\1",
        }
        if isinstance(spoken_text, str):
            for _pat, _rep in _ph_map.items():
                spoken_text = re.sub(_pat, _rep, spoken_text, flags=re.I)
        from app.core.research_engine import (
            ROBOTIC_HINDI_REPLACEMENTS,
            _reconcile_spoken_and_caption_numbers,
            _spoken,
            _strip_spoken_stutters,
        )
        raw_sp = _strip_spoken_stutters(str(spoken_text or ""))
        raw_cap = _strip_spoken_stutters(str(caption_text or ""))
        raw_sp = re.sub(r"\bunderwater\s+drones?\b", lambda m: "अंडरवॉटर ड्रोन्स" if m.group(0).lower().endswith("s") else "अंडरवॉटर ड्रोन", raw_sp, flags=re.I)
        raw_sp = re.sub(r"\breceipts?\b", lambda m: "रिसीट्स" if m.group(0).lower().endswith("s") else "रिसीट", raw_sp, flags=re.I)
        raw_sp = re.sub(r"\brisks?\b", lambda m: "रिस्क्स" if m.group(0).lower().endswith("s") else "रिस्क", raw_sp, flags=re.I)
        raw_sp = re.sub(r"\breciprocal\b", "रेसिप्रोकल", raw_sp, flags=re.I)
        for pat, repl in ROBOTIC_HINDI_REPLACEMENTS:
            raw_sp = re.sub(pat, repl, raw_sp, flags=re.I)
            if raw_cap and not re.search("[\u0900-\u097F]", repl):
                raw_cap = re.sub(pat, repl, raw_cap, flags=re.I)
        # Protect remaining natural English words from broken letter-by-letter Hindi mangling
        _eng_slots = []
        def _mask_eng(m):
            _tok = m.group(0)
            _key = chr(0xE000 + len(_eng_slots))
            _eng_slots.append((_key, _tok))
            return _key
        _masked_sp = re.sub(r"\b[A-Za-z][A-Za-z'-]{1,}\b", _mask_eng, raw_sp)
        out = _spoken(_masked_sp)
        for _key, _tok in _eng_slots:
            out = out.replace(_key, _tok)
        if raw_cap or headline_text:
            out = _reconcile_spoken_and_caption_numbers(out, raw_cap or out, headline_text=headline_text)
        return _strip_spoken_stutters(" ".join(out.split()))

    @classmethod
    def expand_abbreviations(cls,text):
        import re
        expansions = {
            "NPU": "एन पी यू", "SRAM": "एस रैम", "AI": "ए आई", "GPU": "जी पी यू",
            "CPU": "सी पी यू", "API": "ए पी आई", "GDP": "जी डी पी", "MeitY": "मेटी",
            "ICC": "आई सी सी", "BCCI": "बी सी सी आई", "IPL": "आई पी एल", "ODI": "ओ डी आई",
            "T20": "टी ट्वेंटी", "T20I": "टी ट्वेंटी आई", "RCB": "आर सी बी", "CSK": "सी एस के",
            "KKR": "के के आर", "SRH": "एस आर एच", "DC": "डी सी", "GT": "जी टी", "LSG": "एल एस जी",
            "DRDO": "डी आर डी ओ", "ISRO": "इसरो", "NASA": "नासा", "SEBI": "सेबी", "RBI": "आर बी आई",
            "BBC": "बी बी सी", "NDTV": "एन डी टी वी", "TSMC": "टी एस एम सी", "SBI": "एस बी आई",
        }
        pattern = r"\b(?:" + "|".join(re.escape(k) for k in expansions) + r")\b"
        return re.sub(pattern, lambda match: expansions[match.group()], str(text or ""))

    @classmethod
    def transliterate_to_spoken_devanagari(cls,roman_text):
        import re
        if not re.search("[A-Za-z]",roman_text):
            return roman_text
        from app.core.research_engine import request_json, required
        def validate(data):
            spoken = required(data,"spoken_devanagari")
            if re.search("[A-Za-z]",spoken) or not re.search("[अ-ह]",spoken):
                raise ValueError("Transcribe all words into Devanagari")
            return spoken
        prompt = ("Transcribe this exact Roman Hinglish phrase into natural phonetic Devanagari, including "
                  "all acronyms. Preserve the wording. Return JSON with spoken_devanagari. Phrase: "+roman_text)
        try:
            return request_json(prompt,validate)[0]
        except RuntimeError:
            return cls.expand_abbreviations(roman_text)

    @classmethod
    async def synthesize_beat_speech(cls,text_roman,output_mp3,voice="hi-IN-MadhurNeural",rate="+16%",
                                     pitch="+3Hz",is_final_beat=False,tts_text_override=None,*,role=None,provider=None):
        path = Path(output_mp3)
        path.parent.mkdir(parents=True,exist_ok=True)
        raw_text = (tts_text_override or cls.transliterate_to_spoken_devanagari(text_roman)).strip()
        text = cls.clean_spoken_text(raw_text, caption_text=text_roman or "") or raw_text
        if not voice or "Neural" not in str(voice):
            voice = (os.getenv("EDGE_TTS_VOICE") or "it-IT-GiuseppeMultilingualNeural").strip()
        role = role or ("cta" if is_final_beat else "setup")
        providers = [provider] if provider else ([*TTS_MODELS,"edge"] if os.getenv("GEMINI_API_KEY") else ["edge"])
        raw = path.with_suffix(".take")
        backend = "edge"
        ticks = None
        pcm = None

        # Route expressive documentary voiceover (Parler/Chatterbox/faster-whisper on 2x T4 GPU) when Kaggle is online
        try:
            if KaggleBridge.is_worker_online():
                role_pauses = {"hook": 55, "setup": 65, "twist": 90, "proof": 65, "cta": 75}
                style_prompt = PROSODY.get(role, ("+8%", "+1Hz", "warm documentary storyteller"))[2]
                kg_wav = path.with_suffix(".kg.wav")
                kg_res = KaggleBridge.gpu_voice(
                    text_roman,
                    spoken_devanagari=text,
                    role=role,
                    voice=voice,
                    rate=rate,
                    pitch=pitch,
                    pause_ms=role_pauses.get(role, 100),
                    voice_style_prompt=style_prompt,
                    engine="auto",
                    preferred_engines=("chatterbox", "f5-tts", "parler-tts"),
                    timeout=60.0,
                    out_path=kg_wav,
                )
                if kg_res and kg_wav.is_file():
                    pcm, trim = _trimmed_pcm(kg_wav)
                    ticks = kg_res.get("boundaries") or []
                    backend = f"kaggle-gpu:{kg_res.get('engine_used', 'voice')}"
                    kg_wav.unlink(missing_ok=True)
        except Exception as kg_exc:
            log.debug("Kaggle GPU voice route unavailable, using local expressive Edge-TTS (%s)", kg_exc)

        if pcm is None:
            for backend in providers:
                try:
                    ticks = await _take(text,raw,voice,role,rate,pitch,backend)
                    pcm, trim = _trimmed_pcm(raw)
                    break
                except Exception as exc:
                    log.warning("%s take failed: %s",backend,exc)
                    if backend==providers[-1]:
                        raise
                finally:
                    raw.unlink(missing_ok=True)
        raw_len = len(pcm)/88200
        adj_ticks = []
        for t in (ticks or []):
            a = max(0,t["offset_sec"]-trim)
            b = min(raw_len,t["offset_sec"]+t["duration_sec"]-trim)
            if b>a:
                adj_ticks.append(dict(t,offset_sec=a,duration_sec=b-a))
        pcm, bounds = _compact_internal_silences(pcm, adj_ticks)
        length = len(pcm)/88200
        wav = path.with_suffix(".source.wav")
        _wav(wav,pcm)
        expected_w = max(2, len(text.split()))
        wb_count = sum(1 for b in bounds if b.get("type") == "WordBoundary")
        if wb_count < max(2, expected_w // 2):
            w_ticks = cls.align_words_with_whisper(wav, model_size="tiny")
            if w_ticks:
                bounds = w_ticks
        if not bounds:
            bounds = [dict(type="SentenceBoundary",text=text,offset_sec=0,duration_sec=length)]
        ffmpeg(["-i",wav,"-ar","44100","-b:a","160k",path])
        return dict(audio_path=str(path),pcm_path=str(wav),duration_sec=length,tts_text=text,caption_text=text_roman,
                    boundaries=bounds,role=role,provider=("edge-tts:"+voice) if backend=="edge" else (TTS_MODEL if backend=="gemini" else backend))

    @classmethod
    def synthesize_beat_speech_sync(cls,text_roman,output_mp3,voice="hi-IN-MadhurNeural",rate="+16%",
                                    pitch="+3Hz",is_final_beat=False,tts_text_override=None,**options):
        return _sync(cls.synthesize_beat_speech(text_roman,output_mp3,voice,rate,pitch,
                    is_final_beat,tts_text_override,**options))

    @classmethod
    def _synthesize_single_take_nvidia_nim(cls, shots, norm_spoken_list, voice, workspace):
        """
        Primary ₹0 Cloud GPU Hindi Voice via NVIDIA NIM Magpie Multilingual TTS.
        Instant serverless GPU synthesis (24/7 cloud-ready, no card, no local heavy model).
        """
        _tts_mode = (os.getenv("TTS_PROVIDER") or "nvidia_nim").strip().lower()
        _api_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
        if _tts_mode not in ("nvidia_nim", "nvidia", "auto") or not _api_key:
            return None
        try:
            import re as _re
            import shutil as _shutil
            import subprocess as _sp
            import wave as _wave
            from itertools import groupby as _groupby
            import httpx as _httpx

            nim_voice = (os.getenv("NVIDIA_TTS_VOICE") or "Magpie-Multilingual.HI-IN.Pascal").strip()
            base_url = "https://877104f7-e885-42b9-8de8-f6e4c6303969.invocation.api.nvcf.nvidia.com/v1/audio"
            headers = {"Authorization": f"Bearer {_api_key}"}

            # Pack shots into <=360-char natural chunks
            chunks, buf = [], []
            for sp in norm_spoken_list:
                s = str(sp or "").strip()
                if not s:
                    continue
                if not s.endswith(("।", "?", "!", ".")):
                    s += "।"
                if buf and len(" ".join(buf)) + len(s) + 1 > 360:
                    chunks.append(" ".join(buf))
                    buf = [s]
                else:
                    buf.append(s)
            if buf:
                chunks.append(" ".join(buf))
            if not chunks:
                return None

            raw_pcm_parts = []
            with _httpx.Client(timeout=45.0) as client:
                for c_idx, ch_text in enumerate(chunks):
                    _spoken_ch = _hinglish_to_hindi_tts(ch_text)
                    if c_idx == 0:
                        print(f"[NVIDIA-NIM-TTS] Spoken chunk 0: {_spoken_ch[:110]}")
                    form_files = {
                        "text": (None, _spoken_ch),
                        "language": (None, "hi-IN"),
                        "voice": (None, nim_voice),
                        "encoding": (None, "LINEAR_PCM"),
                    }
                    resp = client.post(f"{base_url}/synthesize", headers=headers, files=form_files)
                    if resp.status_code != 200 or not resp.content:
                        log.warning("[NVIDIA-NIM-TTS] HTTP %s on chunk %s -> falling back", resp.status_code, c_idx)
                        return None
                    seg_wav = Path(workspace) / f"nvidia_nim_seg_{c_idx}.wav"
                    raw = resp.content
                    if raw[:4] == b"RIFF":
                        seg_wav.write_bytes(raw)
                    else:
                        with _wave.open(str(seg_wav), "wb") as wf:
                            wf.setnchannels(1)
                            wf.setsampwidth(2)
                            wf.setframerate(22050)
                            wf.writeframes(raw)
                    pcm, _ = _trimmed_pcm(seg_wav)
                    raw_pcm_parts.append(pcm)

            raw_wav = Path(workspace) / "raw_nvidia_nim_master.wav"
            _wav(raw_wav, b"".join(raw_pcm_parts))

            # Clean transparent broadcast loudness polish (preserves natural NVIDIA voice tone)
            ff = None
            for cand in (
                Path(os.environ.get("FFMPEG_BIN", "")) if os.environ.get("FFMPEG_BIN") else None,
                Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
                Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
            ):
                if cand and cand.is_file():
                    ff = str(cand)
                    break
            ff = ff or _shutil.which("ffmpeg") or "ffmpeg"

            master_path = Path(workspace) / "master_voice.wav"
            _af_chain = "loudnorm=I=-16:TP=-1.5:LRA=11"
            try:
                with _wave.open(str(raw_wav), "rb") as _rwf:
                    _raw_dur = _rwf.getnframes() / float(_rwf.getframerate())
                if _raw_dur > 55.0:
                    _sp_fac = min(1.25, _raw_dur / 53.0)
                    _af_chain = f"atempo={_sp_fac:.4f}," + _af_chain
                    print(f"[NVIDIA-NIM-TTS] Pacing clamp: {_raw_dur:.1f}s -> atempo={_sp_fac:.3f} (target <=55s)")
                elif _raw_dur > 48.0:
                    _af_chain = "atempo=1.05," + _af_chain
            except Exception:
                pass
            r_ff = _sp.run(
                [ff, "-y", "-i", str(raw_wav), "-af", _af_chain, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(master_path)],
                capture_output=True, text=True,
            )
            if r_ff.returncode != 0 or not master_path.is_file():
                cls.apply_broadcast_vocal_chain(raw_wav, master_path)

            with _wave.open(str(master_path), "rb") as wf:
                duration = wf.getnframes() / float(wf.getframerate())

            all_ticks = cls.align_words_with_whisper(master_path, model_size="tiny") or []
            def _cw(s: str) -> int:
                return max(6, len(_re.sub(r"[^\u0900-\u097FA-Za-z0-9]", "", str(s or ""))))
            weights = [_cw(sp) for sp in norm_spoken_list]
            total_w = float(sum(weights)) or 1.0
            cum_fracs, acc = [0.0], 0.0
            for w in weights:
                acc += w
                cum_fracs.append(acc / total_w)

            edges = [0.0]
            for frac in cum_fracs[1:-1]:
                est_t = frac * duration
                if all_ticks:
                    nearest = min(all_ticks, key=lambda tk: abs(tk["offset_sec"] - est_t))
                    if abs(nearest["offset_sec"] - est_t) <= 0.85 and nearest["offset_sec"] > edges[-1] + 0.65:
                        est_t = nearest["offset_sec"]
                edges.append(min(duration - 0.5, max(edges[-1] + 0.65, est_t)))
            edges.append(duration)

            total_frames = max(len(shots) * 20, int(round(duration * 30.0)))
            shot_timings, cursor_f, role_order = [], 0, []
            for i, (s, sp) in enumerate(zip(shots, norm_spoken_list)):
                a, b = edges[i], edges[i + 1]
                end_f = total_frames if i == len(shots) - 1 else max(cursor_f + 12, int(round(b * 30.0)))
                if i < len(shots) - 1:
                    end_f = min(end_f, total_frames - (len(shots) - 1 - i) * 12)
                local = [
                    dict(tk, offset_sec=max(a, tk["offset_sec"]) - a,
                         duration_sec=min(b, tk["offset_sec"] + tk["duration_sec"]) - max(a, tk["offset_sec"]))
                    for tk in all_ticks
                    if min(b, tk["offset_sec"] + tk["duration_sec"]) > max(a, tk["offset_sec"])
                ]
                role = s.get("role", "setup")
                if not role_order or role_order[-1] != role:
                    role_order.append(role)
                cap_clean = " ".join(str(s.get("caption_hinglish") or "").split())
                shot_timings.append(dict(
                    role=role, beat_num=len(role_order), start_sec=a, duration_sec=max(0.4, b - a),
                    frames=max(12, end_f - cursor_f), caption_text=cap_clean, tts_text=sp,
                    narration=cap_clean, boundaries=local, audio_path=str(master_path),
                ))
                cursor_f = end_f

            beats = []
            for b_idx, (role, grp) in enumerate(_groupby(shot_timings, key=lambda x: x["role"]), 1):
                g_list = list(grp)
                b_start = g_list[0]["start_sec"]
                b_dur = sum(x["duration_sec"] for x in g_list)
                b_bounds = [dict(tk, offset_sec=tk["offset_sec"] + (x["start_sec"] - b_start)) for x in g_list for tk in x["boundaries"]]
                b_cap = " ".join(x["caption_text"] for x in g_list)
                beats.append(dict(
                    role=role, beat_num=b_idx, start_sec=b_start, duration_sec=b_dur, raw_duration_sec=b_dur,
                    frames=sum(x["frames"] for x in g_list), caption_text=b_cap, narration=b_cap,
                    boundaries=b_bounds, audio_path=str(master_path), pcm_path=str(master_path),
                    provider=f"nvidia-nim:{nim_voice}",
                ))
            log.info("[NVIDIA-NIM-TTS] Cloud GPU voice '%s' ready (%.2fs, %d chunks)", nim_voice, duration, len(chunks))
            return dict(
                voice=nim_voice, provider=f"nvidia-nim:{nim_voice}",
                total_duration_sec=duration, master_audio_path=str(master_path),
                beats=beats, shot_timings=shot_timings,
            )
        except Exception as exc:
            log.warning("[NVIDIA-NIM-TTS] Fallback cleanly (%s)", exc)
            return None

    @classmethod
    def _synthesize_single_take_hf_indicf5(cls, shots, norm_spoken_list, voice, workspace):
        """
        Primary ₹0 Human Cloned Voice via Hugging Face ZeroGPU (ai4bharat/IndicF5)
        using assets/voices/master_ref.wav + locked Option-B Deep Warm Studio EQ.
        """
        _tts_mode = (os.getenv("TTS_PROVIDER") or "edge").strip().lower()
        _hf_tok = (os.getenv("HF_TOKEN") or "").strip()
        if _tts_mode != "hf_indicf5" or not _hf_tok:
            return None
        try:
            import re as _re
            import shutil as _shutil
            import subprocess as _sp
            import wave as _wave
            from itertools import groupby as _groupby
            from gradio_client import Client, handle_file

            ref_wav = Path(__file__).resolve().parents[2] / "assets" / "voices" / "master_ref.wav"
            ref_txt = Path(__file__).resolve().parents[2] / "assets" / "voices" / "master_ref.txt"
            if not ref_wav.is_file():
                log.warning("[HF-IndicF5] master_ref.wav missing -> falling back")
                return None
            ref_transcript = ref_txt.read_text(encoding="utf-8").strip() if ref_txt.is_file() else ""

            # Pack shots into <=380-char chunks (faster, natural flow, fewer ZeroGPU calls)
            chunks, buf = [], []
            for sp in norm_spoken_list:
                s = str(sp or "").strip()
                if not s:
                    continue
                if not s.endswith(("।", "?", "!", ".")):
                    s += "।"
                if buf and len(" ".join(buf)) + len(s) + 1 > 380:
                    chunks.append(" ".join(buf))
                    buf = [s]
                else:
                    buf.append(s)
            if buf:
                chunks.append(" ".join(buf))
            if not chunks:
                return None

            client = Client("ai4bharat/IndicF5", hf_token=_hf_tok)
            raw_pcm_parts = []
            for c_idx, ch_text in enumerate(chunks):
                res = client.predict(
                    text=ch_text,
                    ref_audio=handle_file(str(ref_wav)),
                    ref_text=ref_transcript,
                    api_name="/synthesize_speech",
                )
                src = res[0] if isinstance(res, (list, tuple)) else res
                if isinstance(src, dict):
                    src = src.get("path") or src.get("url")
                if not src or not Path(str(src)).is_file():
                    log.warning("[HF-IndicF5] Empty output on chunk %s -> falling back", c_idx)
                    return None
                seg_wav = Path(workspace) / f"hf_indicf5_seg_{c_idx}.wav"
                _shutil.copy2(str(src), seg_wav)
                pcm, _ = _trimmed_pcm(seg_wav)
                raw_pcm_parts.append(pcm)

            raw_wav = Path(workspace) / "raw_hf_indicf5_master.wav"
            _wav(raw_wav, b"".join(raw_pcm_parts))

            # Apply locked Option-B (B_deep_warm) Studio EQ + loudness chain
            ff = None
            for cand in (
                Path(os.environ.get("FFMPEG_BIN", "")) if os.environ.get("FFMPEG_BIN") else None,
                Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
                Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
            ):
                if cand and cand.is_file():
                    ff = str(cand)
                    break
            ff = ff or _shutil.which("ffmpeg") or "ffmpeg"

            master_path = Path(workspace) / "master_voice.wav"
            b_chain = (
                "bass=g=4:f=150:w=0.7,"
                "treble=g=-2:f=4500:w=0.8,"
                "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=140,"
                "loudnorm=I=-16:TP=-1.5:LRA=11"
            )
            r_ff = _sp.run(
                [ff, "-y", "-i", str(raw_wav), "-af", b_chain, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(master_path)],
                capture_output=True, text=True,
            )
            if r_ff.returncode != 0 or not master_path.is_file():
                cls.apply_broadcast_vocal_chain(raw_wav, master_path)

            with _wave.open(str(master_path), "rb") as wf:
                duration = wf.getnframes() / float(wf.getframerate())

            all_ticks = cls.align_words_with_whisper(master_path, model_size="tiny") or []
            def _cw(s: str) -> int:
                return max(6, len(_re.sub(r"[^\u0900-\u097FA-Za-z0-9]", "", str(s or ""))))
            weights = [_cw(sp) for sp in norm_spoken_list]
            total_w = float(sum(weights)) or 1.0
            cum_fracs, acc = [0.0], 0.0
            for w in weights:
                acc += w
                cum_fracs.append(acc / total_w)

            edges = [0.0]
            for frac in cum_fracs[1:-1]:
                est_t = frac * duration
                if all_ticks:
                    nearest = min(all_ticks, key=lambda tk: abs(tk["offset_sec"] - est_t))
                    if abs(nearest["offset_sec"] - est_t) <= 0.85 and nearest["offset_sec"] > edges[-1] + 0.65:
                        est_t = nearest["offset_sec"]
                edges.append(min(duration - 0.5, max(edges[-1] + 0.65, est_t)))
            edges.append(duration)

            total_frames = max(len(shots) * 20, int(round(duration * 30.0)))
            shot_timings, cursor_f, role_order = [], 0, []
            for i, (s, sp) in enumerate(zip(shots, norm_spoken_list)):
                a, b = edges[i], edges[i + 1]
                end_f = total_frames if i == len(shots) - 1 else max(cursor_f + 12, int(round(b * 30.0)))
                if i < len(shots) - 1:
                    end_f = min(end_f, total_frames - (len(shots) - 1 - i) * 12)
                local = [
                    dict(tk, offset_sec=max(a, tk["offset_sec"]) - a,
                         duration_sec=min(b, tk["offset_sec"] + tk["duration_sec"]) - max(a, tk["offset_sec"]))
                    for tk in all_ticks
                    if min(b, tk["offset_sec"] + tk["duration_sec"]) > max(a, tk["offset_sec"])
                ]
                role = s.get("role", "setup")
                if not role_order or role_order[-1] != role:
                    role_order.append(role)
                cap_clean = " ".join(str(s.get("caption_hinglish") or "").split())
                shot_timings.append(dict(
                    role=role, beat_num=len(role_order), start_sec=a, duration_sec=max(0.4, b - a),
                    frames=max(12, end_f - cursor_f), caption_text=cap_clean, tts_text=sp,
                    narration=cap_clean, boundaries=local, audio_path=str(master_path),
                ))
                cursor_f = end_f

            beats = []
            for b_idx, (role, grp) in enumerate(_groupby(shot_timings, key=lambda x: x["role"]), 1):
                g_list = list(grp)
                b_start = g_list[0]["start_sec"]
                b_dur = sum(x["duration_sec"] for x in g_list)
                b_bounds = [dict(tk, offset_sec=tk["offset_sec"] + (x["start_sec"] - b_start)) for x in g_list for tk in x["boundaries"]]
                b_cap = " ".join(x["caption_text"] for x in g_list)
                beats.append(dict(
                    role=role, beat_num=b_idx, start_sec=b_start, duration_sec=b_dur, raw_duration_sec=b_dur,
                    frames=sum(x["frames"] for x in g_list), caption_text=b_cap, narration=b_cap,
                    boundaries=b_bounds, audio_path=str(master_path), pcm_path=str(master_path),
                    provider="hf-indicf5:B_deep_warm",
                ))
            log.info("[HF-IndicF5] Cloned B_deep_warm voice ready (%.2fs, %d chunks)", duration, len(chunks))
            return dict(
                voice=voice, provider="hf-indicf5:B_deep_warm",
                total_duration_sec=duration, master_audio_path=str(master_path),
                beats=beats, shot_timings=shot_timings,
            )
        except Exception as exc:
            log.warning("[HF-IndicF5] Fallback cleanly (%s)", exc)
            return None

    @classmethod
    def _synthesize_single_take_modal(cls, shots, norm_spoken_list, voice, workspace):
        """
        Path-A Cloud GPU Voice Clone Hook (Modal.com Serverless IndicF5 / RVC).
        Active automatically when MODAL_VOICE_URL is configured in .env; otherwise returns None (0ms).
        """
        modal_url = (os.getenv("MODAL_VOICE_URL") or "").strip()
        if not modal_url:
            return None
        try:
            import base64
            import httpx
            ref_wav = Path(__file__).resolve().parents[2] / "assets" / "voices" / "master_ref.wav"
            ref_txt = Path(__file__).resolve().parents[2] / "assets" / "voices" / "master_ref.txt"
            if not ref_wav.is_file():
                return None
            ref_b64 = base64.b64encode(ref_wav.read_bytes()).decode("ascii")
            ref_transcript = ref_txt.read_text(encoding="utf-8").strip() if ref_txt.is_file() else ""
            headers = {"Content-Type": "application/json"}
            modal_token = (os.getenv("MODAL_VOICE_TOKEN") or "").strip()
            if modal_token:
                headers["Authorization"] = f"Bearer {modal_token}"

            seg_paths = []
            with httpx.Client(timeout=httpx.Timeout(300.0, connect=20.0)) as client:
                for idx, spoken in enumerate(norm_spoken_list):
                    r = client.post(
                        modal_url,
                        headers=headers,
                        json={"text": spoken, "ref_audio_b64": ref_b64, "ref_text": ref_transcript, "pace": 1.04},
                    )
                    if r.status_code != 200:
                        log.warning("[ModalVoice] HTTP %s -> falling back cleanly", r.status_code)
                        return None
                    data = r.json()
                    raw_wav = base64.b64decode(data["audio_b64"])
                    sp = Path(workspace) / f"modal_seg_{idx}.wav"
                    sp.write_bytes(raw_wav)
                    seg_paths.append(sp)

            if not seg_paths:
                return None
            takes, cursor, raw_pcm_parts = [], 0.0, []
            for idx, (sh, sp) in enumerate(zip(shots, seg_paths)):
                pcm, dur = _trimmed_pcm(sp)
                raw_pcm_parts.append(pcm)
                takes.append(dict(
                    beat_num=idx + 1,
                    role=sh.get("role") or "setup",
                    narration=norm_spoken_list[idx],
                    caption_text=sh.get("caption_hinglish") or norm_spoken_list[idx],
                    start_sec=cursor,
                    duration_sec=dur,
                    boundaries=[],
                    provider="modal-gpu-clone",
                ))
                cursor += dur
            raw_master = Path(workspace) / "raw_modal_master.wav"
            _wav(raw_master, b"".join(raw_pcm_parts))
            master_path = Path(workspace) / "master_voice.wav"
            cls.apply_broadcast_vocal_chain(raw_master, master_path)
            all_ticks = cls.align_words_with_whisper(master_path, model_size="tiny") or []
            for t in takes:
                a, b = t["start_sec"], t["start_sec"] + t["duration_sec"]
                t["audio_path"] = str(master_path)
                t["pcm_path"] = str(master_path)
                t["raw_duration_sec"] = t["duration_sec"]
                t["boundaries"] = [
                    dict(tk, offset_sec=max(a, tk["offset_sec"]) - a,
                         duration_sec=min(b, tk["offset_sec"] + tk["duration_sec"]) - max(a, tk["offset_sec"]))
                    for tk in all_ticks
                    if min(b, tk["offset_sec"] + tk["duration_sec"]) > max(a, tk["offset_sec"])
                ]
            shot_timings = frame_budget(takes)
            for t in takes:
                t["frames"] = sum(s["frames"] for s in shot_timings if s["beat_num"] == t["beat_num"])
            log.info("[ModalVoice] Cloned studio voice ready (%.2fs)", cursor)
            return dict(
                voice=voice,
                provider="modal-gpu-clone",
                total_duration_sec=cursor,
                master_audio_path=str(master_path),
                beats=takes,
                shot_timings=shot_timings,
            )
        except Exception as exc:
            log.warning("[ModalVoice] Fallback cleanly (%s)", exc)
            return None

    @classmethod
    def _synthesize_single_take_sarvam(cls, shots, norm_spoken_list, voice, workspace):
        """
        Priority #1 Human Indian Creator Voice via Sarvam AI (bulbul:v2) when SARVAM_API_KEY is set in .env.
        Produces 100% consistent, natural Hindi-Hinglish voice across the entire video.
        """
        # V_STEP1_FREE_VOICE_ROUTER
        _tts_mode = (os.getenv("TTS_PROVIDER") or "free").strip().lower()
        if _tts_mode not in ("sarvam", "auto"):
            log.info("[SarvamTTS] Skipped (TTS_PROVIDER=%s — Sarvam credits protected)", _tts_mode)
            return None
        api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
        if not api_key:
            return None

        pieces = []
        for sp in norm_spoken_list:
            s = str(sp or "").strip()
            if not s:
                continue
            if not s.endswith(("।", "?", "!", ".")):
                s += "।"
            pieces.append(s)
        if not pieces:
            return None

        # Pack sentences into <=440-char chunks (Sarvam bulbul:v2 limit is 500 chars/input)
        chunks, cur = [], ""
        for p in pieces:
            cand = f"{cur} {p}".strip() if cur else p
            if len(cand) <= 440:
                cur = cand
            else:
                if cur:
                    chunks.append(cur)
                cur = p[:440]
        if cur:
            chunks.append(cur)

        speaker = 'priya' if "Swara" in str(voice or "") else 'shubh'
        endpoint = "https://api.sarvam.ai/text-to-speech"
        combined_pcm = bytearray()
        try:
            with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
                for c_idx, chunk_txt in enumerate(chunks):
                    _sarv_txt = _hinglish_to_hindi_tts(chunk_txt)
                    payload = {
                        "inputs": [_sarv_txt],
                        "target_language_code": "hi-IN",
                        "speaker": speaker,
                        "model": "bulbul:v3",
                        "pace": 1.08,
                    }
                    r = client.post(
                        endpoint,
                        headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                        json=payload,
                    )
                    if r.is_error:
                        log.warning("[SarvamTTS] HTTP %s: %s", r.status_code, r.text[:220])
                        return None
                    data_j = r.json()
                    audios = data_j.get("audios") or ([data_j["audio"]] if data_j.get("audio") else [])
                    if not audios:
                        return None
                    seg_wav = workspace / f"sarvam_seg_{c_idx}.wav"
                    seg_wav.write_bytes(base64.b64decode(audios[0]))
                    seg_pcm, _ = _trimmed_pcm(seg_wav)
                    seg_pcm, _ = _compact_internal_silences(seg_pcm, [])
                    seg_wav.unlink(missing_ok=True)
                    combined_pcm.extend(seg_pcm)

            if len(combined_pcm) < 88200 * 8:
                return None

            raw_wav = workspace / "master_voice_raw.wav"
            _wav(raw_wav, bytes(combined_pcm))
            raw_dur = len(combined_pcm) / 88200.0
            if raw_dur > 56.0:
                sp_factor = min(1.16, raw_dur / 54.0)
                sped_pcm = ffmpeg(["-i", raw_wav, "-af", f"atempo={sp_factor:.6f}", "-ar", "44100", "-ac", "1", "-f", "s16le", "pipe:1"])
                if sped_pcm:
                    _wav(raw_wav, sped_pcm)

            master_path = workspace / "master_voice.wav"
            cls.apply_broadcast_vocal_chain(raw_wav, master_path)
            probe_res = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(master_path)],
                capture_output=True, text=True
            )
            if probe_res.returncode == 0 and probe_res.stdout.strip() not in ("", "N/A"):
                duration = float(probe_res.stdout.strip())
            else:
                with wave.open(str(master_path)) as wf:
                    duration = wf.getnframes() / wf.getframerate()

            all_ticks = cls.align_words_with_whisper(master_path, model_size="tiny") or []
            def _cw(s: str) -> int:
                return max(6, len(re.sub("[^\u0900-\u097FA-Za-z0-9]", "", str(s or ""))))
            weights = [_cw(sp) for sp in norm_spoken_list]
            total_w = float(sum(weights)) or 1.0
            cum_fracs = [0.0]
            acc = 0.0
            for w in weights:
                acc += w
                cum_fracs.append(acc / total_w)

            edges = [0.0]
            for frac in cum_fracs[1:-1]:
                est_t = frac * duration
                if all_ticks:
                    nearest = min(all_ticks, key=lambda tk: abs(tk["offset_sec"] - est_t))
                    if abs(nearest["offset_sec"] - est_t) <= 0.85 and nearest["offset_sec"] > edges[-1] + 0.65:
                        est_t = nearest["offset_sec"]
                edges.append(min(duration - 0.5, max(edges[-1] + 0.65, est_t)))
            edges.append(duration)

            total_frames = max(len(shots) * 20, int(round(duration * 30.0)))
            shot_timings, cursor_f, role_order = [], 0, []
            for i, (s, sp) in enumerate(zip(shots, norm_spoken_list)):
                a, b = edges[i], edges[i + 1]
                end_f = total_frames if i == len(shots) - 1 else max(cursor_f + 12, int(round(b * 30.0)))
                if i < len(shots) - 1:
                    end_f = min(end_f, total_frames - (len(shots) - 1 - i) * 12)
                local = [
                    dict(tk, offset_sec=max(a, tk["offset_sec"]) - a,
                         duration_sec=min(b, tk["offset_sec"] + tk["duration_sec"]) - max(a, tk["offset_sec"]))
                    for tk in all_ticks
                    if min(b, tk["offset_sec"] + tk["duration_sec"]) > max(a, tk["offset_sec"])
                ]
                role = s.get("role", "setup")
                if not role_order or role_order[-1] != role:
                    role_order.append(role)
                cap_clean = " ".join(str(s.get("caption_hinglish") or "").split())
                shot_timings.append(dict(
                    role=role, beat_num=len(role_order), start_sec=a, duration_sec=max(0.4, b - a),
                    frames=max(12, end_f - cursor_f), caption_text=cap_clean, tts_text=sp,
                    narration=cap_clean, boundaries=local, audio_path=str(master_path),
                ))
                cursor_f = end_f

            beats = []
            for b_idx, (role, grp) in enumerate(groupby(shot_timings, key=lambda x: x["role"]), 1):
                g_list = list(grp)
                b_start = g_list[0]["start_sec"]
                b_dur = sum(x["duration_sec"] for x in g_list)
                b_bounds = [dict(tk, offset_sec=tk["offset_sec"] + (x["start_sec"] - b_start)) for x in g_list for tk in x["boundaries"]]
                b_cap = " ".join(x["caption_text"] for x in g_list)
                beats.append(dict(
                    role=role, beat_num=b_idx, start_sec=b_start, duration_sec=b_dur, raw_duration_sec=b_dur,
                    frames=sum(x["frames"] for x in g_list), caption_text=b_cap, narration=b_cap,
                    boundaries=b_bounds, audio_path=str(master_path), pcm_path=str(master_path),
                    provider=f"sarvam-bulbul-v3:{speaker}",
                ))
            log.info("[SarvamTTS] Synthesized 100%% human Indian creator voice (%.2fs, speaker=%s)", duration, speaker)
            return dict(
                voice=voice, provider=f"sarvam-bulbul-v3:{speaker}",
                total_duration_sec=duration, master_audio_path=str(master_path),
                beats=beats, shot_timings=shot_timings,
            )
        except Exception as exc:
            log.warning("[SarvamTTS] Fallback cleanly (%s)", exc)
            return None

    @classmethod
    def _synthesize_single_take_gemini(cls, shots, norm_spoken_list, voice, workspace):
        """
        Generates the ENTIRE script in ONE single Gemini TTS call so:
        - 100% single consistent voice (NEVER mixes Gemini + Edge mid-video)
        - 5x fewer API calls (virtually eliminates 429 rate limits)
        - Natural, topic-matched charismatic creator tone (zero sudden horror whispers)
        """
        # V_STEP1_FREE_VOICE_ROUTER
        _tts_mode = (os.getenv("TTS_PROVIDER") or "free").strip().lower()
        if _tts_mode not in ("free", "gemini", "modal"):
            return None
        import time as _time
        global _GEMINI_TTS_COOLDOWN_UNTIL
        if not os.getenv("GEMINI_API_KEY"):
            return None
        if _GEMINI_TTS_COOLDOWN_UNTIL > _time.time():
            return None

        # Join each shot cleanly with sentence endings so pacing flows like one real creator take
        pieces = []
        for sp in norm_spoken_list:
            s = str(sp or "").strip()
            if not s:
                continue
            if not s.endswith(("।", "?", "!", ".")):
                s += "।"
            pieces.append(s)
        full_spoken = " ".join(pieces).strip()
        if not full_spoken:
            return None

        key = os.environ["GEMINI_API_KEY"]
        model = TTS_MODEL
        voice_name = "Kore" if "Swara" in str(voice or "") else "Puck"
        prompt = (
            "Read ONLY the Hindi-Hinglish YouTube Short script below in ONE consistent, warm, "
            "charismatic Indian creator voice — energetic, conversational, clear, and engaging like "
            "a sharp friend telling an interesting real story. Let emphasis and emotion follow the "
            "natural meaning of each sentence smoothly. NEVER whisper dramatically, NEVER switch voices, "
            "NEVER sound like a stiff newsreader, and NEVER speak these instructions.\n\n"
            f"Script:\n{full_spoken}"
        )
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                },
            },
        }

        raw_take = workspace / "master_gemini_single.wav"
        try:
            with httpx.Client(timeout=httpx.Timeout(75.0, connect=10.0)) as client:
                r = client.post(endpoint, headers={"x-goog-api-key": key}, json=payload)
                for _wait_s in (4.0, 9.0):
                    if r.status_code not in (429, 500, 503):
                        break
                    _time.sleep(_wait_s)
                    r = client.post(endpoint, headers={"x-goog-api-key": key}, json=payload)
                if r.is_error:
                    if r.status_code == 429:
                        _GEMINI_TTS_COOLDOWN_UNTIL = _time.time() + 30.0
                    log.warning("[SingleTakeGemini] HTTP %s: %s", r.status_code, r.text[:220])
                    return None
                parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                blocks = [p["inlineData"] for p in parts if p.get("inlineData", {}).get("data")]
                if not blocks:
                    return None
                audio = b"".join(base64.b64decode(b["data"], validate=True) for b in blocks)
                if audio.startswith(b"RIFF"):
                    raw_take.write_bytes(audio)
                else:
                    mime = blocks[0].get("mimeType", "audio/L16;rate=24000")
                    rate_match = re.search(r"rate=(\d+)", mime, re.I)
                    with wave.open(str(raw_take), "wb") as out_w:
                        out_w.setparams((1, 2, int(rate_match[1]) if rate_match else 24000, 0, "NONE", ""))
                        out_w.writeframes(audio)

            pcm, _ = _trimmed_pcm(raw_take)
            pcm, _ = _compact_internal_silences(pcm, [])
            raw_dur = len(pcm) / 88200.0
            if raw_dur < 10.0:
                return None

            raw_wav = workspace / "master_voice_raw.wav"
            _wav(raw_wav, pcm)
            # Keep natural pace; only lightly tighten if > 56s so Short stays crisp under 58s
            if raw_dur > 56.0:
                sp_factor = min(1.16, raw_dur / 54.0)
                sped_pcm = ffmpeg(["-i", raw_wav, "-af", f"atempo={sp_factor:.6f}", "-ar", "44100", "-ac", "1", "-f", "s16le", "pipe:1"])
                if sped_pcm:
                    _wav(raw_wav, sped_pcm)

            master_path = workspace / "master_voice.wav"
            cls.apply_broadcast_vocal_chain(raw_wav, master_path)
            probe_res = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(master_path)],
                capture_output=True, text=True
            )
            if probe_res.returncode == 0 and probe_res.stdout.strip() not in ("", "N/A"):
                duration = float(probe_res.stdout.strip())
            else:
                with wave.open(str(master_path)) as wf:
                    duration = wf.getnframes() / wf.getframerate()

            # Align real word boundaries across the entire continuous take using faster-whisper
            all_ticks = cls.align_words_with_whisper(master_path, model_size="tiny") or []

            # Distribute shot boundaries smoothly across the single take
            def _char_weight(s: str) -> int:
                cleaned = re.sub("[^\u0900-\u097FA-Za-z0-9]", "", str(s or ""))
                return max(6, len(cleaned))

            weights = [_char_weight(sp) for sp in norm_spoken_list]
            total_w = float(sum(weights)) or 1.0
            cum_fracs = [0.0]
            acc = 0.0
            for w in weights:
                acc += w
                cum_fracs.append(acc / total_w)

            # Snap internal cut boundaries to nearest whisper word start when available
            edges = [0.0]
            for frac in cum_fracs[1:-1]:
                est_t = frac * duration
                if all_ticks:
                    nearest = min(all_ticks, key=lambda tk: abs(tk["offset_sec"] - est_t))
                    if abs(nearest["offset_sec"] - est_t) <= 0.85 and nearest["offset_sec"] > edges[-1] + 0.65:
                        est_t = nearest["offset_sec"]
                edges.append(min(duration - 0.5, max(edges[-1] + 0.65, est_t)))
            edges.append(duration)

            total_frames = max(len(shots) * 20, int(round(duration * 30.0)))
            shot_timings = []
            cursor_f = 0
            role_order = []
            for i, (s, sp) in enumerate(zip(shots, norm_spoken_list)):
                a, b = edges[i], edges[i + 1]
                end_f = total_frames if i == len(shots) - 1 else max(cursor_f + 12, int(round(b * 30.0)))
                if i < len(shots) - 1:
                    end_f = min(end_f, total_frames - (len(shots) - 1 - i) * 12)
                local = []
                for tk in all_ticks:
                    left = max(a, tk["offset_sec"])
                    right = min(b, tk["offset_sec"] + tk["duration_sec"])
                    if right > left:
                        local.append(dict(tk, offset_sec=left - a, duration_sec=right - left))
                role = s.get("role", "setup")
                if not role_order or role_order[-1] != role:
                    role_order.append(role)
                b_num = len(role_order)
                cap_clean = re.sub(r"(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|org|net|gov|edu|io|co)\b(?:/[^\s]*)?", " official website ", str(s.get("caption_hinglish") or ""), flags=re.I)
                cap_clean = " ".join(cap_clean.split())
                shot_timings.append(dict(
                    role=role, beat_num=b_num, start_sec=a, duration_sec=max(0.4, b - a),
                    frames=max(12, end_f - cursor_f), caption_text=cap_clean, tts_text=sp,
                    narration=cap_clean, boundaries=local, audio_path=str(master_path),
                ))
                cursor_f = end_f

            # Build grouped beats summary matching legacy contract
            beats = []
            for b_idx, (role, grp) in enumerate(groupby(shot_timings, key=lambda x: x["role"]), 1):
                g_list = list(grp)
                b_start = g_list[0]["start_sec"]
                b_dur = sum(x["duration_sec"] for x in g_list)
                b_bounds = []
                for x in g_list:
                    rel_off = x["start_sec"] - b_start
                    for tk in x["boundaries"]:
                        b_bounds.append(dict(tk, offset_sec=tk["offset_sec"] + rel_off))
                b_cap = " ".join(x["caption_text"] for x in g_list)
                beats.append(dict(
                    role=role, beat_num=b_idx, start_sec=b_start, duration_sec=b_dur,
                    raw_duration_sec=b_dur, frames=sum(x["frames"] for x in g_list),
                    caption_text=b_cap, narration=b_cap, boundaries=b_bounds,
                    audio_path=str(master_path), pcm_path=str(master_path),
                    provider=f"{model}:{voice_name}:single_take",
                ))
            raw_take.unlink(missing_ok=True)
            log.info("[SingleTakeGemini] Synthesized 100%% consistent single voice (%.2fs, %d whisper words)", duration, len(all_ticks))
            return dict(
                voice=voice, provider=f"{model}:{voice_name}:single_take",
                total_duration_sec=duration, master_audio_path=str(master_path),
                beats=beats, shot_timings=shot_timings,
            )
        except Exception as exc:
            log.warning("[SingleTakeGemini] Falling back cleanly to single consistent Edge voice: %s", exc)
            raw_take.unlink(missing_ok=True)
            return None

    @classmethod
    def narrate_plan(cls, shots, voice, workspace):
        # V_STEP1_EDGE_VOICE_OVERRIDE
        _pref_edge = (os.getenv("EDGE_TTS_VOICE") or "").strip()
        if _pref_edge:
            voice = _pref_edge
        groups = [(role,list(rows)) for role,rows in groupby(shots,key=lambda s:s["role"])]
        if [role for role,_ in groups] != list(PROSODY):
            raise ValueError("Expected five ordered story beats: hook, setup, twist, proof and cta")
        if not voice or "Neural" not in str(voice):
            voice = (os.getenv("EDGE_TTS_VOICE") or "it-IT-GiuseppeMultilingualNeural").strip()

        # Clean spoken text for all shots once
        all_norm_spoken = [
            cls.clean_spoken_text(
                s["spoken_devanagari"].strip(),
                caption_text=s.get("caption_hinglish", ""),
                headline_text=s.get("headline", ""),
            )
            for s in shots
        ]

        # Priority #1: Sarvam AI Human Indian Voice (if SARVAM_API_KEY set) -> #2: Gemini Single-Take
        _tts_pref = (os.getenv('TTS_PROVIDER') or 'edge').strip().lower()
        unified = None
        if _tts_pref not in ('edge', 'edge_tts'):
            unified = cls._synthesize_single_take_nvidia_nim(shots, all_norm_spoken, voice, workspace) or cls._synthesize_single_take_hf_indicf5(shots, all_norm_spoken, voice, workspace) or cls._synthesize_single_take_modal(shots, all_norm_spoken, voice, workspace) or cls._synthesize_single_take_sarvam(shots, all_norm_spoken, voice, workspace)
            if unified is None:
                unified = cls._synthesize_single_take_gemini(shots, all_norm_spoken, voice, workspace)
        if unified is not None:
            return unified

        # Fallback: 100% consistent single Edge voice across ALL 5 beats (NEVER mix 2 voices!)
        providers = ["edge"]
        takes, phrases, edges = [], [], []
        shot_cursor = 0
        for idx,(role, rows) in enumerate(groups):
            norm_rows_spoken = all_norm_spoken[shot_cursor:shot_cursor + len(rows)]
            shot_cursor += len(rows)
            spoken = " ".join(x for x in norm_rows_spoken if x)
            caption = " ".join(s["caption_hinglish"].strip() for s in rows)
            caption = re.sub(r"(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|org|net|gov|edu|io|co)\b(?:/[^\s]*)?", " official website ", caption, flags=re.I)
            caption = " ".join(caption.split())
            rate,pitch,_ = PROSODY[role]
            take = cls.synthesize_beat_speech_sync(caption, workspace/f"beat_{idx+1}.mp3",
                voice, rate, pitch, idx==4, spoken, role=role, provider="edge")
            duration = take["duration_sec"]
            counts = [max(1, len(sp.split())) for sp in norm_rows_spoken]
            ticks = [t for t in take["boundaries"] if t["type"]=="WordBoundary"]
            def letters(text):
                return re.sub("[^\u0900-\u0963\u0966-\u097fA-Za-z0-9]", "", text)
            tick_ends = list(accumulate(len(letters(t.get("text",""))) for t in ticks))
            phrase_ends = list(accumulate(len(letters(sp)) for sp in norm_rows_spoken))
            aligned = bool(ticks) and "".join(letters(t.get("text","")) for t in ticks)==letters(spoken)
            bounds = [0.0]
            for words in accumulate(counts[:-1]):
                fraction = words/sum(counts)
                t = ticks[min(len(ticks)-1,round(len(ticks)*fraction))]["offset_sec"] if ticks else fraction*duration
                if aligned:
                    idx_boundary = bisect_left(tick_ends, phrase_ends[len(bounds)-1])+1
                    if idx_boundary < len(ticks):
                        t=ticks[idx_boundary]["offset_sec"]
                bounds.append(t)
            bounds.append(duration)
            if any(b-a < 1/20 for a,b in zip(bounds,bounds[1:])):
                bounds = [0.0]+[duration*v/sum(counts) for v in accumulate(counts)]
            phrases.extend(dict(role=role,duration_sec=b-a) for a,b in zip(bounds,bounds[1:]))
            takes.append(take)
            edges.append(bounds)

        budget = frame_budget(phrases)
        master = bytearray()
        offset = 0
        for idx,((role,rows),take) in enumerate(zip(groups,takes)):
            frames = sum(budget[offset:offset+len(rows)])
            offset += len(rows)
            target = frames/30
            speed = take["duration_sec"]/target
            speed = max(0.92, min(1.20, speed))
            sped_sec = take["duration_sec"] / speed
            min_samples = int(math.ceil((sped_sec + 0.055) * 44100))
            target_samples = max(frames * 1470, min_samples)
            aligned_samples = ((target_samples + 1469) // 1470) * 1470
            pad_dur = max(0.055, (aligned_samples / 44100.0) - sped_sec + 0.015)
            filters = [f"atempo={speed:.8f}", f"apad=pad_dur={pad_dur:.3f}", f"atrim=end_sample={aligned_samples}"]
            pcm = ffmpeg(["-i",take["pcm_path"],"-af",",".join(filters),"-ar","44100","-ac","1","-f","s16le","pipe:1"])
            if not pcm:
                raise ValueError(f"Empty processed {role} take")
            length=len(pcm)/88200
            take.update(start_sec=len(master)/88200, raw_duration_sec=take["duration_sec"], duration_sec=length,
                        beat_num=idx+1, narration=take["caption_text"])
            paced=workspace/f"beat_{idx+1}_paced.wav"
            _wav(paced,pcm)
            take.update(audio_path=str(paced),pcm_path=str(paced))
            master.extend(pcm)
        master_path, raw = workspace/"master_voice.wav", workspace/"master_voice_raw.wav"
        _wav(raw,master)
        cls.apply_broadcast_vocal_chain(raw,master_path)
        probe_res = subprocess.run([
            ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(master_path)
        ], capture_output=True, text=True)
        if probe_res.returncode == 0 and probe_res.stdout.strip() and probe_res.stdout.strip() != "N/A":
            try:
                duration = float(probe_res.stdout.strip())
            except ValueError:
                with wave.open(str(master_path)) as wav:
                    duration = wav.getnframes() / wav.getframerate()
        else:
            with wave.open(str(master_path)) as wav:
                duration = wav.getnframes() / wav.getframerate()
        master_scale=duration/(len(master)/88200)
        shot_timings=[]
        cursor=0
        for (role,rows),take,bounds in zip(groups,takes,edges):
            take["start_sec"] *= master_scale
            take["duration_sec"] *= master_scale
            scale=take["duration_sec"]/take["raw_duration_sec"]
            for tick in take["boundaries"]:
                tick["offset_sec"] *= scale
                tick["duration_sec"] *= scale
            for s,a,b in zip(rows,bounds,bounds[1:]):
                a,b=a*scale,b*scale
                end=round((take["start_sec"]+b)*30)
                if end<=cursor:
                    raise ValueError("TTS phrase shorter than one frame")
                local=[]
                for tick in take["boundaries"]:
                    left=max(a,tick["offset_sec"])
                    right=min(b,tick["offset_sec"]+tick["duration_sec"])
                    if right>left:
                        local.append(dict(tick,offset_sec=left-a,duration_sec=right-left))
                shot_timings.append(dict(role=role,beat_num=take["beat_num"],start_sec=take["start_sec"]+a,
                    duration_sec=b-a,frames=end-cursor,caption_text=s["caption_hinglish"],tts_text=s["spoken_devanagari"],
                    narration=s["caption_hinglish"],boundaries=local,audio_path=take["audio_path"]))
                cursor=end
            take["frames"]=sum(s["frames"] for s in shot_timings if s["beat_num"]==take["beat_num"])
        return dict(voice=voice,provider=", ".join(dict.fromkeys(t["provider"] for t in takes)),
                    total_duration_sec=duration,master_audio_path=str(master_path),beats=takes,shot_timings=shot_timings)




    @classmethod
    def generate_precision_ass_subtitles(cls,beats,output_ass_path,highlight_color="&H003CB9F5",caption_style=None):
        from app.core.subtitle_engine import SubtitleEngine, devanagari_to_roman
        eff_hi = "&H003CB9F5" if highlight_color in ("&H00FFFF00", "&H00FFAAFA", "", None) else highlight_color
        return SubtitleEngine.generate_ass_file([dict(start_sec=b["start_sec"],end_sec=b["start_sec"]+b["duration_sec"],
            text=devanagari_to_roman(b.get("caption_text",b.get("narration",""))),boundaries=b.get("boundaries",[])) for b in beats],
            output_ass_path,highlight_color=eff_hi,margin_v=390,caption_style=caption_style)

    @staticmethod
    def synth_thump(duration: float = 0.28, sample_rate: int = 44100, gain: float = 0.85) -> np.ndarray:
        """Studio cinema sub-impact drop for opening hook, key reveals & twist cuts."""
        n = max(128, int(round(duration * sample_rate)))
        t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)
        freq = 42.0 + 96.0 * np.exp(-24.0 * t)
        phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
        sub = np.sin(phase) * np.exp(-11.5 * t)
        punch = np.sin(2.0 * np.pi * 195.0 * t) * np.exp(-42.0 * t) * 0.35
        attack = np.minimum(1.0, t / 0.003)
        mono = np.tanh((sub + punch) * attack * 1.55)
        peak = max(1e-6, float(np.max(np.abs(mono))))
        mono = (mono / peak) * gain
        return np.column_stack((mono, mono)).astype(np.float32)

    @staticmethod
    def synth_whoosh(duration: float = 0.34, sample_rate: int = 44100, gain: float = 0.72) -> np.ndarray:
        """Silky stereo-panned cinema air-whoosh with frequency sweep for scene cuts & map fly-ins."""
        n = max(256, int(round(duration * sample_rate)))
        rng = np.random.default_rng(1337)
        noise = rng.standard_normal(n)
        freqs = np.fft.rfftfreq(n, 1.0 / sample_rate)
        spec = np.fft.rfft(noise)
        # Warm body + crisp airy upper band
        body = np.exp(-0.5 * ((np.log2(np.maximum(freqs, 20.0) / 520.0)) / 0.85) ** 2)
        air = np.exp(-0.5 * ((np.log2(np.maximum(freqs, 20.0) / 2100.0)) / 0.70) ** 2)
        body[freqs < 90.0] = 0.0
        air[freqs < 400.0] = 0.0
        w_body = np.fft.irfft(spec * body, n=n)
        w_air = np.fft.irfft(spec * air, n=n)
        u = np.linspace(0.0, 1.0, n, endpoint=False)
        env_body = (np.sin(np.pi * u) ** 1.3) * np.exp(-1.5 * (u - 0.42) ** 2)
        env_air = (np.sin(np.pi * u) ** 2.0) * np.exp(-4.5 * (u - 0.52) ** 2)
        mono = w_body * env_body * 0.65 + w_air * env_air * 0.55
        peak = max(1e-6, float(np.max(np.abs(mono))))
        mono = (mono / peak) * gain
        pan_l = np.sqrt(1.0 - 0.42 * u)
        pan_r = np.sqrt(0.58 + 0.42 * u)
        return np.column_stack((mono * pan_l, mono * pan_r)).astype(np.float32)

    @staticmethod
    def synth_pop(duration: float = 0.085, sample_rate: int = 44100, gain: float = 0.68) -> np.ndarray:
        """Crisp glassy Apple/Vox UI bubble pop for stat cards, highlights & overlays."""
        n = max(64, int(round(duration * sample_rate)))
        t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)
        freq = 540.0 + 780.0 * (1.0 - np.exp(-52.0 * t))
        phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
        env = np.minimum(1.0, t / 0.002) * np.exp(-46.0 * t)
        mono = (np.sin(phase) * 0.76 + np.sin(2.0 * phase) * 0.24) * env
        peak = max(1e-6, float(np.max(np.abs(mono))))
        mono = (mono / peak) * gain
        return np.column_stack((mono, mono)).astype(np.float32)

    @staticmethod
    def synth_riser(duration: float = 0.85, sample_rate: int = 44100, gain: float = 0.52) -> np.ndarray:
        """Smooth ascending cinematic tension riser leading right into the story twist."""
        n = max(256, int(round(duration * sample_rate)))
        t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)
        u = t / max(1e-6, duration)
        rng = np.random.default_rng(2026)
        nz = rng.standard_normal(n)
        freqs = np.fft.rfftfreq(n, 1.0 / sample_rate)
        spec = np.fft.rfft(nz)
        bp = np.exp(-0.5 * ((np.log2(np.maximum(freqs, 20.0) / 1600.0)) / 1.0) ** 2)
        bp[freqs < 300.0] = 0.0
        air = np.fft.irfft(spec * bp, n=n)
        air /= max(1e-6, float(np.max(np.abs(air))))
        sweep_f = 110.0 * (2.6 ** u)
        sweep_tone = np.sin(2.0 * np.pi * np.cumsum(sweep_f) / sample_rate)
        env = (u ** 2.2) * np.minimum(1.0, (1.0 - u) / 0.04)
        mono = (air * 0.55 + sweep_tone * 0.45) * env
        peak = max(1e-6, float(np.max(np.abs(mono))))
        mono = (mono / peak) * gain
        return np.column_stack((mono, mono)).astype(np.float32)

    @classmethod
    def ensure_sfx_library(cls):
        SFX_DIR.mkdir(parents=True, exist_ok=True)
        for name, buf in (
            ("sub_impact", cls.synth_thump()),
            ("air_whoosh", cls.synth_whoosh()),
            ("ui_pop", cls.synth_pop()),
            ("cinematic_riser", cls.synth_riser()),
        ):
            p = SFX_DIR / f"{name}.wav"
            pcm16 = (np.clip(buf, -0.98, 0.98) * 32767.0).astype("<i2")
            with wave.open(str(p), "wb") as wf:
                wf.setparams((2, 2, 44100, 0, "NONE", "not compressed"))
                wf.writeframes(pcm16.tobytes())

    @classmethod
    def generate_timed_sfx_bed(
        cls,
        total_duration,
        scene_cut_times,
        output_path,
        *,
        stat_times=(),
        twist_time=None,
        thump_times=(),
        whoosh_times=(),
        pop_times=(),
    ):
        """Sample-accurate studio micro-SFX bed (hook drop, cut whooshes, UI pops, twist riser+impact)."""
        sr = 44100
        dur = max(1.0, float(total_duration or 1.0))
        total_samples = int(math.ceil((dur + 1.2) * sr))
        bed = np.zeros((total_samples, 2), dtype=np.float32)

        thump_wav = cls.synth_thump(gain=0.86)
        whoosh_wav = cls.synth_whoosh(gain=0.72)
        pop_wav = cls.synth_pop(gain=0.68)
        riser_wav = cls.synth_riser(gain=0.52)

        def _overlay(src_buf: np.ndarray, t_sec: float, vol: float):
            start_idx = max(0, int(round(max(0.0, float(t_sec)) * sr)))
            if start_idx >= total_samples:
                return
            end_idx = min(total_samples, start_idx + len(src_buf))
            bed[start_idx:end_idx] += src_buf[: end_idx - start_idx] * float(vol)

        # Opening hook impact + alternating crisp cut transitions
        _overlay(thump_wav, 0.0, 0.72)
        for i, t in enumerate(scene_cut_times or ()):
            if i % 2 == 0:
                _overlay(whoosh_wav, max(0.0, float(t) - 0.14), 0.62)
            else:
                _overlay(pop_wav, max(0.0, float(t)), 0.68)
        for t in (stat_times or ()):
            _overlay(pop_wav, float(t), 0.78)
            _overlay(thump_wav, float(t), 0.55)
        for t in (thump_times or ()):
            _overlay(thump_wav, float(t), 0.62)
        for t in (whoosh_times or ()):
            _overlay(whoosh_wav, max(0.0, float(t) - 0.10), 0.72)
        for t in (pop_times or ()):
            _overlay(pop_wav, float(t), 0.72)
        if twist_time is not None:
            tw = float(twist_time)
            if tw >= 0.85:
                _overlay(riser_wav, tw - 0.85, 0.68)
            _overlay(thump_wav, tw, 0.88)

        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        limited = np.tanh(bed * 0.95)
        pcm16 = (np.clip(limited, -0.98, 0.98) * 32767.0).astype("<i2")
        with wave.open(str(out_p), "wb") as wf:
            wf.setparams((2, 2, sr, 0, "NONE", "not compressed"))
            wf.writeframes(pcm16.tobytes())
        return out_p

    @classmethod
    def mix_voice_with_sfx(
        cls,
        voice_path: Path,
        sfx_path: Path,
        bgm_path: Optional[Path],
        output_audio_path: Path,
        target_duration: Optional[float] = None,
    ) -> Path:
        """
        Studio broadcast mix (-14 LUFS):
        - Crystal-clear foreground voice (0 dB reference)
        - Audible, warm documentary BGM (-17 dB under voice via smooth sidechain ducking, blooming in pauses)
        - Crisp un-crushed transition SFX (cut whooshes, UI pops, hook/twist sub-drops)
        """
        norm = "aresample=44100,aformat=channel_layouts=stereo"
        out_p = Path(output_audio_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        has_bgm = bool(bgm_path and Path(bgm_path).is_file())
        if has_bgm:
            primary = (
                f"[0:a]{norm},apad=pad_dur=0.9,asplit=2[voice_mix][voice_sc_bgm];"
                f"[1:a]{norm},volume=0.52[sfx_clean];"
                f"[2:a]{norm},highpass=f=45,lowpass=f=9000,afade=t=in:st=0:d=0.35,volume=0.28[bgm_raw];"
                "[bgm_raw][voice_sc_bgm]sidechaincompress=threshold=0.06:ratio=2.2:attack=25:release=360:knee=4[bgm_ducked];"
                "[voice_mix][sfx_clean][bgm_ducked]amix=inputs=3:duration=first:dropout_transition=0.3:normalize=0,"
                "alimiter=limit=0.95:level=disabled,loudnorm=I=-14:TP=-1.2:LRA=8,aresample=44100[aout]"
            )
            fallback = (
                f"[0:a]{norm},apad=pad_dur=0.9,volume=1.0[voice_mix];"
                f"[1:a]{norm},volume=0.45[sfx_clean];"
                f"[2:a]{norm},highpass=f=45,lowpass=f=9000,volume=0.20[bgm_raw];"
                "[voice_mix][sfx_clean][bgm_raw]amix=inputs=3:duration=first:dropout_transition=0.3:normalize=0,"
                "alimiter=limit=0.95:level=disabled,loudnorm=I=-14:TP=-1.2:LRA=8,aresample=44100[aout]"
            )
            inputs = ["-i", str(voice_path), "-i", str(sfx_path), "-stream_loop", "-1", "-i", str(bgm_path)]
        else:
            primary = (
                f"[0:a]{norm},apad=pad_dur=0.9,volume=1.0[voice_mix];"
                f"[1:a]{norm},volume=0.52[sfx_clean];"
                "[voice_mix][sfx_clean]amix=inputs=2:duration=first:dropout_transition=0.3:normalize=0,"
                "alimiter=limit=0.95:level=disabled,loudnorm=I=-14:TP=-1.2:LRA=8,aresample=44100[aout]"
            )
            fallback = primary
            inputs = ["-i", str(voice_path), "-i", str(sfx_path)]

        dur_args = ["-t", f"{float(target_duration):.3f}"] if target_duration and target_duration > 1.0 else []
        try:
            ffmpeg([*inputs, "-filter_complex", primary, "-map", "[aout]", *dur_args, "-ar", "44100", "-ac", "2", str(out_p)])
        except Exception:
            ffmpeg([*inputs, "-filter_complex", fallback, "-map", "[aout]", *dur_args, "-ar", "44100", "-ac", "2", str(out_p)])
        return out_p


    @classmethod
    def apply_broadcast_vocal_chain(cls, raw_voice_path, output_path):
        # Warm broadcast documentary vocal chain:
        # 1. Warm chest presence (highpass at 75Hz, warm low-mid bloom at 145Hz)
        # 2. De-harshing & clarity (soft presence at 3.4kHz, de-harsh 4.5kHz, de-ess at 7.2kHz)
        # 3. Transparent vocal compressor (ratio 2.8:1, attack 15ms, release 120ms)
        # 4. ITU-R BS.1770 broadcast loudness normalization to -14 LUFS (true peak -1.5dB)
        vocal_filters = (
            "highpass=f=75,"
            "equalizer=f=145:t=q:w=1.1:g=2.6,"
            "equalizer=f=3400:t=q:w=1.5:g=1.5,"
            "equalizer=f=4500:t=q:w=1.8:g=-1.6,"
            "equalizer=f=7200:t=q:w=2.0:g=-2.2,"
            "acompressor=threshold=-16dB:ratio=2.8:attack=15:release=120:makeup=2,"
            "loudnorm=I=-14:TP=-1.5:LRA=9,"
            "apad=pad_dur=0.450"
        )
        ffmpeg(["-i", raw_voice_path, "-af", vocal_filters, "-ar", "44100", output_path])
        return Path(output_path)

    @classmethod
    def ensure_bgm_track(cls,mood="epic_editorial"):
        beds = {"tech_futuristic":(164.81,207.65,246.94,2.25), "sports_hype":(73.42,110,146.83,3.8),
                "investigative_tension":(61.74,92.50,130.81,1.25),"epic_editorial":(110,164.81,220,1.65)}
        mood = mood if mood in beds else "epic_editorial"
        preferred = BGM_DIR/(mood+".mp3")
        # The old engine generated ambient_pad.mp3 on every installation. Keep it out of rotation
        # when its container matches that 60-second legacy bed.
        for path in [preferred,*sorted(BGM_DIR.glob("*.mp3"))]:
            if not path.is_file() or not path.stat().st_size:
                continue
            if path.name=="ambient_pad.mp3":
                result = subprocess.run([ffprobe_bin,"-v","error","-show_entries","format=duration",
                    "-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True)
                if result.returncode or result.stdout.strip()=="N/A":
                    continue
                if abs(float(result.stdout)-60)<.25:
                    continue
            return path
        a,b,c,p = beds[mood]
        expr = (f"aevalsrc=0.17*sin(2*PI*{a}*t)*exp(-5*mod(t*{p}\\,1))"
                f"+0.055*sin(2*PI*{b}*t+0.6*sin(t))*pow(sin(PI*t/8)\\,2)"
                f"+0.045*sin(2*PI*{c}*t)*(0.7+0.3*cos(t*1.5)):s=44100:d=16,"
                "lowpass=f=1450,aecho=0.8:0.22:130:0.23,afade=in:d=0.12,afade=out:st=15.7:d=0.3")
        if mood=="sports_hype":
            expr += (f"[chord];anoisesrc=c=white:d=16:r=44100,highpass=f=4800,tremolo=f={p*2}:d=1,"
                     "volume=0.065[hats];[chord][hats]amix=inputs=2:normalize=0")
        elif mood=="investigative_tension":
            expr += "[pad];anoisesrc=c=brown:d=16:r=44100,bandpass=f=155:w=70,volume=0.10[air];[pad][air]amix=inputs=2:normalize=0"
        elif mood=="tech_futuristic":
            expr += ",chorus=0.7:0.7:35:0.35:0.25:1.2"
        expr += ",loudnorm=I=-16:TP=-2:LRA=9"
        return _cached_audio(BGM_DIR/"generated_v3"/(mood+".mp3"),expr)


def _cached_audio(path,expr):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and path.stat().st_size:
        return path
    temp = path.with_name(f".{uuid.uuid4().hex}{path.suffix}")
    try:
        ffmpeg(["-f","lavfi","-i",expr,"-ar","44100","-ac","2",temp])
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
    return path
