"""
V2 Voice & Sound Engine (V7.3 — Single-Shot 10x Quota Saver + Multi-Key Rotation):
- Primary (when credits available): Sarvam Bulbul v3 beat-by-beat.
- Free Studio Engine (Zero Edge-TTS): Single-Shot Gemini Neural TTS (1 API call per Short instead of 10!)
  with Acoustic Silence-Valley Beat Alignment & automatic 2-chunk safety fallback + Multi-Key rotation.
- Exact word-level captions locked to clean Roman Hinglish script (ZERO Whisper spelling corruption!).
- 110 BPM Documentary BGM + Dynamic Voice-Ducking + Archetype-Synced Micro-SFX + -16 LUFS master.
"""
from __future__ import annotations

import base64
import math
import os
import re
import shutil
import subprocess
import time as _tts_time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np

from v2_studio.gemini_keys import get_gemini_keys, mark_key_exhausted

SAMPLE_RATE = 44100

_SARVAM_TTS_OUT_OF_CREDITS = False
_GEMINI_TTS_MODELS = (
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
)
_EXHAUSTED_TTS_PAIRS: set[Tuple[str, str]] = set()
_SPEAKER_TO_GEMINI_VOICE = {
    "shubh": "Charon",
    "aditya": "Fenrir",
    "rahul": "Puck",
    "ritu": "Kore",
    "priya": "Aoede",
}


def find_ffmpeg() -> str:
    for cand in (
        os.getenv("FFMPEG_BIN"),
        shutil.which("ffmpeg"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    ):
        if cand and Path(cand).is_file():
            return str(cand)
    return "ffmpeg"


def _wav_bytes_to_pcm44k(raw_wav: bytes, tmp_dir: Path, idx: int) -> np.ndarray:
    ff = find_ffmpeg()
    in_p = tmp_dir / f"raw_beat_{idx}.wav"
    in_p.write_bytes(raw_wav)
    res = subprocess.run(
        [ff, "-y", "-i", str(in_p), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
        capture_output=True,
    )
    in_p.unlink(missing_ok=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg decode failed on beat {idx}: {res.stderr.decode(errors='ignore')[:180]}")
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _audio_bytes_to_pcm44k(raw_bytes: bytes, mime: str, tmp_dir: Path, idx: int, atempo: float = 1.0) -> np.ndarray:
    ff = find_ffmpeg()
    m_low = str(mime or "").lower()
    is_raw_pcm = ("l16" in m_low) or ("pcm" in m_low and "wav" not in m_low)
    ext = ".pcm" if is_raw_pcm else (".mp3" if "mpeg" in m_low or "mp3" in m_low else ".wav")
    in_p = tmp_dir / f"raw_beat_{idx}{ext}"
    in_p.write_bytes(raw_bytes)

    cmd = [ff, "-y"]
    if is_raw_pcm:
        rm = re.search(r"rate=(\d+)", m_low)
        in_rate = rm.group(1) if rm else "24000"
        cmd += ["-f", "s16le", "-ar", in_rate, "-ac", "1"]
    cmd += ["-i", str(in_p)]
    if 1.01 <= atempo <= 1.5:
        cmd += ["-af", f"atempo={atempo:.2f}"]
    cmd += ["-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"]

    res = subprocess.run(cmd, capture_output=True)
    in_p.unlink(missing_ok=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg decode failed on chunk {idx}: {res.stderr.decode(errors='ignore')[:180]}")
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _trim_silence(samples: np.ndarray, pad_ms: int = 55) -> np.ndarray:
    if samples.size < 400:
        return samples
    win = int(SAMPLE_RATE * 0.01)
    n_win = samples.size // win
    if n_win < 3:
        return samples
    blocks = samples[: n_win * win].reshape(n_win, win)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    thresh = max(0.012, float(np.max(rms)) * 0.045)
    active = np.where(rms > thresh)[0]
    if active.size == 0:
        return samples
    pad = int(SAMPLE_RATE * (pad_ms / 1000.0))
    start = max(0, int(active[0] * win) - pad)
    end = min(samples.size, int((active[-1] + 1) * win) + pad)
    return samples[start:end]


def _write_wav(path: Path, samples: np.ndarray) -> None:
    clipped = np.clip(samples, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _beat_speech_weight(beat: Dict[str, Any]) -> float:
    txt = str(beat.get("caption_text") or beat.get("tts_devanagari") or "").strip()
    clean = re.sub(r"[-\u2013\u2014/]+", " ", txt)
    toks = [t.strip(".,!?;:\"'()[]{}") for t in clean.split() if t.strip(".,!?;:\"'()[]{}")]
    if not toks:
        return 8.0
    return sum(max(2.2, len(t) * 0.85 + 1.2) for t in toks) + 3.0


def _align_single_shot_beats(
    pcm: np.ndarray,
    beats: List[Dict[str, Any]],
    offset_sec: float = 0.0,
) -> List[Tuple[float, float]]:
    """
    Map N beats onto a continuous single-shot voiceover waveform by snapping
    proportional speech-weight boundaries to the deepest nearby acoustic silence valley.
    """
    n = len(beats)
    total_dur = pcm.size / float(SAMPLE_RATE)
    if n == 0:
        return []
    if n == 1 or total_dur < 1.2:
        return [(offset_sec, offset_sec + total_dur)]

    weights = [_beat_speech_weight(b) for b in beats]
    tot_w = sum(weights) or 1.0

    # Compute 20ms smoothed RMS energy envelope
    win = int(SAMPLE_RATE * 0.02)
    n_win = max(1, pcm.size // win)
    blocks = pcm[: n_win * win].reshape(n_win, win)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    peak = max(0.02, float(np.percentile(rms, 95)))
    norm_rms = np.clip(rms / peak, 0.0, 1.5)
    # 3-frame local minimum smoothness (~60ms pause detection)
    sm_rms = np.convolve(norm_rms, np.ones(3, dtype=np.float32) / 3.0, mode="same")

    cuts: List[float] = [0.0]
    cum_w = 0.0
    min_beat_dur = min(1.15, (total_dur / float(n)) * 0.55)

    for i in range(n - 1):
        cum_w += weights[i]
        t_exp = total_dur * (cum_w / tot_w)
        win_rad = min(1.35, max(0.55, (total_dur / float(n)) * 0.42))

        lo_t = max(cuts[-1] + min_beat_dur, t_exp - win_rad)
        hi_t = min(total_dur - min_beat_dur * (n - 1 - i), t_exp + win_rad)
        if hi_t <= lo_t + 0.04:
            cuts.append(max(cuts[-1] + 0.3, min(total_dur - 0.3, t_exp)))
            continue

        lo_idx = max(0, int(lo_t / 0.02))
        hi_idx = min(n_win - 1, int(hi_t / 0.02))
        best_t = t_exp
        best_cost = 1e9
        for fi in range(lo_idx, hi_idx + 1):
            ft = (fi + 0.5) * 0.02
            dist_pen = 0.28 * (((ft - t_exp) / max(0.35, win_rad)) ** 2)
            # Strong reward for true quiet valleys (<0.08 energy)
            e_val = float(sm_rms[fi])
            cost = e_val + dist_pen
            if cost < best_cost:
                best_cost = cost
                best_t = ft
        cuts.append(best_t)

    cuts.append(total_dur)
    return [(offset_sec + cuts[i], offset_sec + cuts[i + 1]) for i in range(n)]


def _build_beat_captions(caption_text: str, start_sec: float, end_sec: float, fps: int = 30) -> List[Dict[str, Any]]:
    """Split clean Roman Hinglish beat text into crisp 3-word chunks timed smoothly across the exact beat duration."""
    clean = re.sub(r"[-\u2013\u2014/]+", " ", str(caption_text or "")).strip()
    tokens = [t.strip(".,!?;:\"'()[]{}") for t in clean.split() if t.strip(".,!?;:\"'()[]{}")]
    if not tokens:
        return []

    dur = max(0.35, end_sec - start_sec)
    weights = [max(2.2, len(t) * 0.85 + 1.2) for t in tokens]
    total_w = sum(weights)

    word_spans = []
    cur_t = start_sec
    for tok, w in zip(tokens, weights):
        w_dur = dur * (w / total_w)
        word_spans.append({
            "text": tok,
            "startFrame": int(round(cur_t * fps)),
            "endFrame": max(int(round(cur_t * fps)) + 2, int(round((cur_t + w_dur) * fps))),
        })
        cur_t += w_dur

    segments: List[Dict[str, Any]] = []
    i = 0
    n = len(word_spans)
    while i < n:
        rem = n - i
        take = 4 if rem == 4 else (2 if rem == 2 else min(3, rem))
        if rem - take == 1:
            take = max(2, take - 1)
        grp = word_spans[i : i + take]
        segments.append({
            "startFrame": grp[0]["startFrame"],
            "endFrame": grp[-1]["endFrame"],
            "words": grp,
        })
        i += take

    for k in range(len(segments) - 1):
        segments[k]["endFrame"] = segments[k + 1]["startFrame"]
    if segments:
        segments[-1]["endFrame"] = max(segments[-1]["endFrame"], int(round(end_sec * fps)))
    return segments


_STUDIO_ROOT = Path(__file__).resolve().parents[1]
_AUDIO_ASSET_CACHE: Dict[str, Optional[np.ndarray]] = {}


def _load_audio_asset_pcm44k(rel_path: str) -> Optional[np.ndarray]:
    """Decode a real studio BGM (.mp3) or HD SFX (.wav) asset to mono float32 44.1kHz with in-memory cache."""
    if rel_path in _AUDIO_ASSET_CACHE:
        return _AUDIO_ASSET_CACHE[rel_path]
    fp = _STUDIO_ROOT / rel_path
    if not fp.is_file():
        _AUDIO_ASSET_CACHE[rel_path] = None
        return None
    try:
        ff = find_ffmpeg()
        res = subprocess.run(
            [ff, "-y", "-i", str(fp), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
            capture_output=True,
            timeout=20,
        )
        if res.returncode == 0 and res.stdout:
            arr = np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            _AUDIO_ASSET_CACHE[rel_path] = arr
            return arr
    except Exception:
        pass
    _AUDIO_ASSET_CACHE[rel_path] = None
    return None


def _generate_sfx_and_bed(
    total_samples: int,
    beats_timing: List[Dict[str, Any]],
    voice_samples: Optional[np.ndarray] = None,
    edit_profile: Optional[Dict[str, Any]] = None,
) -> np.ndarray:
    """V10.0 Topic-Matched Real Studio BGM + Smooth Auto Voice-Ducking + Real Beat-Synced HD SFX."""
    bgm = np.zeros(total_samples, dtype=np.float32)
    sfx = np.zeros(total_samples, dtype=np.float32)
    rng = np.random.default_rng(77)
    sr = float(SAMPLE_RATE)
    t_all = np.arange(total_samples, dtype=np.float32) / sr
    dur_total = total_samples / sr

    def _add(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float):
        idx = int(round(start_s * SAMPLE_RATE))
        if idx >= total_samples or idx < 0 or sig is None or sig.size == 0:
            return
        end = min(total_samples, idx + sig.size)
        buf[idx:end] += sig[: end - idx] * gain

    ep = edit_profile or {}
    bgm_name = str(ep.get("bgm_track") or "epic_editorial").strip()
    sfx_mult = float(ep.get("sfx_intensity") or 0.90)

    # 1. Try loading REAL Studio BGM track matching topic mood (seamless loop + RMS balance)
    real_bgm = _load_audio_asset_pcm44k(f"assets/bgm/generated_v2/{bgm_name}.mp3")
    if real_bgm is None and bgm_name != "epic_editorial":
        real_bgm = _load_audio_asset_pcm44k("assets/bgm/generated_v2/epic_editorial.mp3")

    if real_bgm is not None and real_bgm.size > int(SAMPLE_RATE * 2.0):
        reps = int(math.ceil(total_samples / float(real_bgm.size)))
        looped = np.tile(real_bgm, reps)[:total_samples].astype(np.float32)
        rms = float(np.sqrt(np.mean(looped ** 2)) + 1e-6)
        target_rms = 0.095 if bgm_name == "epic_editorial" else 0.105
        bgm = np.clip(looped * min(1.8, target_rms / rms), -0.45, 0.45)
        print(f"[V10-Audio] Loaded REAL topic-matched BGM -> assets/bgm/generated_v2/{bgm_name}.mp3 (sfx_mult={sfx_mult:.2f})")
    else:
        # Procedural fallback bed if asset missing
        bpm = 110.0
        beat_s = 60.0 / bpm
        step_s = beat_s / 2.0
        chords = [
            (65.41, 130.81, 155.56, 196.00),
            (51.91, 103.83, 130.81, 155.56),
            (77.78, 155.56, 196.00, 233.08),
            (49.00, 98.00, 123.47, 146.83),
        ]
        bar_s = beat_s * 4.0
        n_bars = int(math.ceil(dur_total / bar_s))
        for bi in range(n_bars):
            b_start = bi * bar_s
            b_len = min(bar_s + 0.08, dur_total - b_start)
            if b_len <= 0.05:
                break
            n_s = int(b_len * SAMPLE_RATE)
            tb = np.arange(n_s, dtype=np.float32) / sr
            f0, f1, f2, f3 = chords[bi % len(chords)]
            pad = (
                0.46 * np.sin(2 * np.pi * f0 * tb)
                + 0.24 * np.sin(2 * np.pi * f1 * tb)
                + 0.16 * np.sin(2 * np.pi * f2 * tb)
                + 0.14 * np.sin(2 * np.pi * f3 * tb)
            )
            env = np.minimum(1.0, tb / 0.14) * np.minimum(1.0, np.maximum(0.0, (b_len - tb) / 0.14))
            _add(bgm, b_start, (pad * env).astype(np.float32), 0.11)

        t_kick = np.linspace(0, 0.22, int(SAMPLE_RATE * 0.22), endpoint=False, dtype=np.float32)
        k_freq = 108.0 * np.exp(-t_kick * 16.0) + 42.0
        kick_sig = np.sin(2 * np.pi * np.cumsum(k_freq) / sr) * np.exp(-t_kick * 11.5)
        n_steps = int(dur_total / step_s)
        for st in range(n_steps):
            if (st % 8) in (0, 4):
                _add(bgm, st * step_s, kick_sig, 0.15)

    # Smooth fade-in/out + Dynamic Voice-Ducking so Hinglish narration is ALWAYS razor-sharp!
    fade_in = np.minimum(1.0, t_all / 0.45)
    fade_out = np.minimum(1.0, np.maximum(0.0, (t_all[-1] - t_all) / 0.90))
    bgm *= (fade_in * fade_out).astype(np.float32)

    if voice_samples is not None and voice_samples.size == total_samples:
        win = int(SAMPLE_RATE * 0.04)
        n_w = total_samples // win
        if n_w > 2:
            v_rms = np.sqrt(np.mean(voice_samples[: n_w * win].reshape(n_w, win) ** 2, axis=1))
            sm = np.convolve(v_rms, np.ones(6, dtype=np.float32) / 6.0, mode="same")
            speaking = np.clip(sm / 0.042, 0.0, 1.0)
            duck_w = 0.95 - 0.56 * speaking
            duck_full = np.repeat(duck_w, win)
            if duck_full.size < total_samples:
                duck_full = np.pad(duck_full, (0, total_samples - duck_full.size), constant_values=0.45)
            bgm *= duck_full[:total_samples].astype(np.float32)

    # 2. Load REAL HD SFX assets with clean normalization & procedural fallbacks
    def _norm_sfx(arr: Optional[np.ndarray], fallback: np.ndarray) -> np.ndarray:
        if arr is not None and arr.size > 400:
            pk = float(np.max(np.abs(arr)) + 1e-6)
            return (arr / pk).astype(np.float32)
        return fallback

    t_thump = np.linspace(0, 0.42, int(SAMPLE_RATE * 0.42), endpoint=False, dtype=np.float32)
    f_sw = 135.0 * np.exp(-t_thump * 9.0) + 38.0
    proc_thump = np.sin(2 * np.pi * np.cumsum(f_sw) / sr) * np.exp(-t_thump * 6.8)

    t_wh = np.linspace(0, 0.24, int(SAMPLE_RATE * 0.24), endpoint=False, dtype=np.float32)
    wh_noise = rng.normal(0, 1, t_wh.size).astype(np.float32)
    proc_whoosh = np.convolve(wh_noise, np.ones(16, dtype=np.float32) / 16.0, mode="same") * (np.sin(np.pi * t_wh / 0.24) ** 2)

    t_pop = np.linspace(0, 0.12, int(SAMPLE_RATE * 0.12), endpoint=False, dtype=np.float32)
    proc_pop = np.sin(2 * np.pi * (540.0 + 420.0 * np.exp(-t_pop * 26.0)) * t_pop) * np.exp(-t_pop * 24.0)

    t_ris = np.linspace(0, 0.70, int(SAMPLE_RATE * 0.70), endpoint=False, dtype=np.float32)
    ris_noise = rng.normal(0, 1, t_ris.size).astype(np.float32)
    ris_tone = np.sin(2 * np.pi * np.cumsum(180.0 + 520.0 * (t_ris / 0.70) ** 2) / sr)
    proc_riser = (0.35 * np.convolve(ris_noise, np.ones(12, dtype=np.float32) / 12.0, mode="same") + 0.65 * ris_tone) * ((t_ris / 0.70) ** 2.2)

    t_mk = np.linspace(0, 0.30, int(SAMPLE_RATE * 0.30), endpoint=False, dtype=np.float32)
    mk_noise = rng.normal(0, 1, t_mk.size).astype(np.float32)
    marker_sig = np.convolve(np.diff(mk_noise, prepend=0.0), np.ones(8, dtype=np.float32) / 8.0, mode="same") * (np.sin(np.pi * t_mk / 0.30) ** 1.5)

    t_rad = np.linspace(0, 0.42, int(SAMPLE_RATE * 0.42), endpoint=False, dtype=np.float32)
    radar_sig = (0.7 * np.sin(2 * np.pi * 1046.5 * t_rad) + 0.3 * np.sin(2 * np.pi * 1567.98 * t_rad)) * np.exp(-t_rad * 7.5)

    hd_impact = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/sub_impact.wav"), proc_thump)
    hd_whoosh = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/air_whoosh.wav"), proc_whoosh)
    hd_pop = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/ui_pop.wav"), proc_pop)
    hd_riser = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/cinematic_riser.wav"), proc_riser)

    # Opening Hook Slam
    _add(sfx, 0.0, hd_impact, 0.34 * sfx_mult)

    # Archetype-Synced HD Micro-SFX on every beat cut!
    for idx, bt in enumerate(beats_timing):
        if idx == 0:
            continue
        t0 = float(bt["start_sec"])
        arch = str(bt.get("archetype") or "")
        if arch in ("proof_card", "web_evidence", "headline_cutout"):
            _add(sfx, max(0.0, t0 - 0.06), hd_whoosh, 0.19 * sfx_mult)
            _add(sfx, t0 + 0.22, marker_sig, 0.18 * sfx_mult)
        elif arch == "map_zoom":
            _add(sfx, max(0.0, t0 - 0.05), hd_whoosh, 0.16 * sfx_mult)
            _add(sfx, t0 + 0.04, radar_sig, 0.20 * sfx_mult)
        elif arch in ("stat_card", "spec_grid"):
            _add(sfx, t0, hd_pop, 0.25 * sfx_mult)
        elif arch in ("split_compare", "brand_collage", "timeline_reveal"):
            _add(sfx, max(0.0, t0 - 0.05), hd_whoosh, 0.20 * sfx_mult)
            _add(sfx, t0, hd_impact, 0.26 * sfx_mult)
        elif idx == len(beats_timing) - 1:
            ris_dur = min(1.1, hd_riser.size / sr)
            _add(sfx, max(0.0, t0 - ris_dur + 0.08), hd_riser[: int(ris_dur * sr)], 0.18 * sfx_mult)
            _add(sfx, t0, hd_impact, 0.28 * sfx_mult)
        elif idx % 2 == 0:
            _add(sfx, max(0.0, t0 - 0.06), hd_whoosh, 0.16 * sfx_mult)
        else:
            _add(sfx, t0, hd_pop, 0.14 * sfx_mult)

    return np.clip(bgm + sfx, -0.95, 0.95).astype(np.float32)



def _synthesize_chunk_gemini_tts(client: httpx.Client, tts_text: str, speaker: str) -> Tuple[bytes, str, str]:
    """Synthesize a full script (or chunk) with Multi-Key + Multi-Model rotation & zero wasted 429 retries."""
    voice_name = _SPEAKER_TO_GEMINI_VOICE.get(str(speaker or "").lower(), "Charon")
    keys = get_gemini_keys("tts")
    if not keys:
        raise RuntimeError("No GEMINI_API_KEY / GEMINI_API_KEYS configured for TTS")

    errors: List[str] = []
    for k_idx, g_key in enumerate(keys, 1):
        key_all_429 = True
        for model in _GEMINI_TTS_MODELS:
            if (g_key, model) in _EXHAUSTED_TTS_PAIRS:
                continue
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
            payload = {
                "contents": [{"parts": [{"text": tts_text[:3200]}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": voice_name}
                        }
                    },
                },
            }
            for attempt in range(2):
                try:
                    r = client.post(url, json=payload)
                    if r.status_code == 200:
                        parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                        inl = next((p.get("inlineData") for p in parts if p.get("inlineData")), None)
                        if inl and inl.get("data"):
                            raw = base64.b64decode(inl["data"])
                            if len(raw) > 2000:
                                tag = f"{model}" if len(keys) == 1 else f"{model}#k{k_idx}"
                                return raw, str(inl.get("mimeType") or "audio/wav"), tag
                        errors.append(f"k{k_idx}/{model}:empty")
                        key_all_429 = False
                        break
                    elif r.status_code == 429:
                        _EXHAUSTED_TTS_PAIRS.add((g_key, model))
                        errors.append(f"k{k_idx}/{model}:HTTP_429")
                        break  # Immediately move to next model/key — zero wasted duplicate 429 hit!
                    elif r.status_code in (500, 502, 503, 504):
                        key_all_429 = False
                        errors.append(f"k{k_idx}/{model}:HTTP_{r.status_code}")
                        _tts_time.sleep(2.0 * (attempt + 1))
                    else:
                        key_all_429 = False
                        errors.append(f"k{k_idx}/{model}:HTTP_{r.status_code}")
                        break
                except Exception as exc:
                    key_all_429 = False
                    errors.append(f"k{k_idx}/{model}:{str(exc)[:36]}")
                    _tts_time.sleep(1.2)
        if key_all_429 and len(keys) > 1:
            mark_key_exhausted(g_key, "tts")

    # Clear pair cache on complete failure so outer queue breather retry gets a fresh pass
    _EXHAUSTED_TTS_PAIRS.clear()
    raise RuntimeError("Gemini TTS failed: " + " | ".join(errors[:8]))


def _synthesize_all_gemini_single_shot(
    client: httpx.Client,
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
    pace: float,
) -> Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]:
    """
    10X QUOTA SAVER: Synthesizes the ENTIRE 10-beat Short in 1 SINGLE Gemini TTS call
    (falls back to 2 chunks ONLY if duration check flags truncation).
    """
    beat_texts: List[str] = []
    total_words = 0
    for b in beats:
        t = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
        if not t.endswith(("।", "?", "!", ".")):
            t += "।"
        beat_texts.append(t)
        total_words += len(str(b.get("caption_text") or t).split())

    gem_tempo = min(1.12, max(1.0, float(pace) * 0.96))
    full_text = "\n\n".join(beat_texts)
    min_expected_dur = max(12.0, total_words * 0.19)

    # Attempt 1: 1 SINGLE API call for the entire video!
    raw_g, mime_g, g_mod = _synthesize_chunk_gemini_tts(client, full_text, speaker)
    pcm_all = _audio_bytes_to_pcm44k(raw_g, mime_g, work_dir, 99, atempo=gem_tempo)
    pcm_all = _trim_silence(pcm_all, pad_ms=60)
    full_dur = pcm_all.size / float(SAMPLE_RATE)

    if full_dur >= min_expected_dur:
        spans = _align_single_shot_beats(pcm_all, beats, offset_sec=0.0)
        tail = np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32)
        voice_raw = np.concatenate([pcm_all, tail])
        beat_timings: List[Dict[str, Any]] = []
        all_captions: List[Dict[str, Any]] = []
        for b, (s_sec, e_sec) in zip(beats, spans):
            sf = int(round(s_sec * fps))
            ef = max(sf + 12, int(round(e_sec * fps)))
            beat_timings.append({
                "beat_id": b["beat_id"],
                "archetype": b.get("archetype", "real_photo"),
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "start_frame": sf,
                "end_frame": ef,
                "duration_frames": max(12, ef - sf),
            })
            all_captions.extend(_build_beat_captions(b["caption_text"], s_sec, e_sec, fps=fps))
        print(f"[V2-Voice] 1-SHOT Gemini TTS SUCCESS ({g_mod}): {len(beats)} beats in 1 API call ({full_dur:.2f}s)!")
        return voice_raw, beat_timings, all_captions, f"Gemini 1-Shot TTS ({g_mod})"

    # Safety Fallback: 2-Chunk synthesis (only 2 API calls total if single-shot truncated!)
    print(f"[V2-Voice WARN] 1-Shot audio too short ({full_dur:.1f}s < {min_expected_dur:.1f}s) -> running 2-chunk fallback...")
    mid = max(1, len(beats) // 2)
    chunks = [(beats[:mid], beat_texts[:mid]), (beats[mid:], beat_texts[mid:])]
    parts: List[np.ndarray] = []
    beat_timings = []
    all_captions = []
    cursor_sec = 0.0
    gap_samples = int(SAMPLE_RATE * 0.10)
    last_mod = g_mod

    for c_idx, (c_beats, c_texts) in enumerate(chunks):
        r_c, m_c, last_mod = _synthesize_chunk_gemini_tts(client, "\n\n".join(c_texts), speaker)
        c_pcm = _trim_silence(_audio_bytes_to_pcm44k(r_c, m_c, work_dir, 90 + c_idx, atempo=gem_tempo), pad_ms=55)
        c_spans = _align_single_shot_beats(c_pcm, c_beats, offset_sec=cursor_sec)
        for b, (s_sec, e_sec) in zip(c_beats, c_spans):
            sf = int(round(s_sec * fps))
            ef = max(sf + 12, int(round(e_sec * fps)))
            beat_timings.append({
                "beat_id": b["beat_id"],
                "archetype": b.get("archetype", "real_photo"),
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "start_frame": sf,
                "end_frame": ef,
                "duration_frames": max(12, ef - sf),
            })
            all_captions.extend(_build_beat_captions(b["caption_text"], s_sec, e_sec, fps=fps))
        parts.append(c_pcm)
        cursor_sec += c_pcm.size / float(SAMPLE_RATE)
        if c_idx == 0:
            parts.append(np.zeros(gap_samples, dtype=np.float32))
            cursor_sec += gap_samples / float(SAMPLE_RATE)
        else:
            parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))

    return np.concatenate(parts), beat_timings, all_captions, f"Gemini 2-Chunk TTS ({last_mod})"


_SPEAKER_TO_EDGE_VOICE = {
    "shubh": "hi-IN-MadhurNeural",
    "aditya": "hi-IN-MadhurNeural",
    "rahul": "hi-IN-MadhurNeural",
    "ritu": "en-US-AvaMultilingualNeural",
    "priya": "en-US-AvaMultilingualNeural",
}


def _synthesize_all_elevenlabs(
    client: httpx.Client,
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
) -> Optional[Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]]:
    """Tier 2 Non-SynthID Studio Voice via ElevenLabs Multilingual v2 (active automatically if ELEVENLABS_API_KEY is set)."""
    el_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip()
    if not el_key:
        return None
    voice_id = (os.getenv("ELEVENLABS_VOICE_ID") or "pNInz6obpgDQGcFmaJgB").strip()
    parts: List[np.ndarray] = []
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []
    cursor_sec = 0.0
    try:
        for idx, b in enumerate(beats):
            tts_txt = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
            if not tts_txt:
                continue
            r = client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={"xi-api-key": el_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                json={
                    "text": tts_txt[:500],
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.42, "similarity_boost": 0.78, "style": 0.35, "use_speaker_boost": True},
                },
                timeout=30.0,
            )
            if r.status_code != 200 or len(r.content) < 2000:
                return None
            pcm = _trim_silence(_audio_bytes_to_pcm44k(r.content, "audio/mpeg", work_dir, 400 + idx, atempo=1.06), pad_ms=48)
            bdur = pcm.size / float(SAMPLE_RATE)
            s_sec, e_sec = cursor_sec, cursor_sec + bdur
            sf, ef = int(round(s_sec * fps)), max(int(round(s_sec * fps)) + 12, int(round(e_sec * fps)))
            parts.append(pcm)
            pause_s = 0.09 if idx == 0 else (0.14 if idx % 3 == 0 else 0.10)
            if idx < len(beats) - 1:
                parts.append(np.zeros(int(SAMPLE_RATE * pause_s), dtype=np.float32))
                cursor_sec = e_sec + pause_s
            else:
                parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))
                cursor_sec = e_sec + 0.10
            beat_timings.append({
                "beat_id": b["beat_id"], "archetype": b.get("archetype", "real_photo"),
                "start_sec": round(s_sec, 3), "end_sec": round(e_sec, 3),
                "start_frame": sf, "end_frame": ef, "duration_frames": max(12, ef - sf),
            })
            all_captions.extend(_build_beat_captions(b["caption_text"], s_sec, e_sec, fps=fps))
        if parts:
            print(f"[V12-Voice] Non-SynthID ElevenLabs Studio Voice SUCCESS ({len(beats)} beats)!")
            return np.concatenate(parts), beat_timings, all_captions, "ElevenLabs Studio Neural (Non-SynthID)"
    except Exception as exc:
        print(f"[V12-Voice WARN] ElevenLabs skipped: {exc}")
    return None


def _synthesize_all_edge_neural(
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
    pace: float = 1.12,
) -> Optional[Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]]:
    """
    V13.0 Non-SynthID Male Documentary Voice (hi-IN-MadhurNeural -> hi-IN-MadhurNeural).
    Speaks Roman-Hinglish & English brand/tech names (OpenAI, DevDay, CXMT, Nvidia) natively with
    zero Google SynthID watermark, 3x per-beat retry, and crisp documentary pacing!
    """
    try:
        import asyncio
        import edge_tts
    except Exception as exc:
        print(f"[V13-Voice WARN] edge-tts unavailable: {exc}")
        return None

    spk_low = str(speaker or "shubh").lower()
    is_female = spk_low in ("ritu", "priya")
    env_v = (os.getenv("EDGE_TTS_VOICE") or "").strip()
    if "andrew" in env_v.lower() or env_v.lower().startswith("en-us-"):
        env_v = ""
    # Ignore legacy non-Indian/Italian voices like Giuseppe or female Swara when male speaker requested
    if env_v and "Neural" in env_v and "Giuseppe" not in env_v and (is_female or "Swara" not in env_v):
        pref_v = env_v
    else:
        pref_v = _SPEAKER_TO_EDGE_VOICE.get(spk_low, "hi-IN-MadhurNeural")

    if is_female:
        voice_candidates = list(dict.fromkeys([pref_v, "en-US-AvaMultilingualNeural", "en-IN-NeerjaNeural"]))
    else:
        # STRICT MALE LOCK: NEVER fall back to female SwaraNeural!
        voice_candidates = list(dict.fromkeys([pref_v, "hi-IN-MadhurNeural", "hi-IN-MadhurNeural", "en-US-BrianMultilingualNeural"]))

    base_pace = max(1.04, min(1.22, float(pace or 1.14)))

    async def _try_voice(v_id: str) -> Optional[List[Tuple[int, Dict[str, Any], Path, float]]]:
        generated: List[Tuple[int, Dict[str, Any], Path, float]] = []
        for idx, b in enumerate(beats):
            # Use crisp Roman-Hinglish caption_text so English brands (OpenAI, DevDay, GPU, CXMT) pronounce cleanly!
            raw_txt = str(b.get("caption_text") or b.get("tts_devanagari") or "").strip()
            if not raw_txt:
                continue
            clean_txt = re.sub(r"[।|]+", ".", raw_txt)
            clean_txt = re.sub(r"([.,!?])([A-Za-z])", r"\1 \2", clean_txt)
            clean_txt = re.sub(r"\s+", " ", clean_txt).strip()
            if not clean_txt.endswith((".", "?", "!")):
                clean_txt += "."

            arch = str(b.get("archetype") or "")
            if idx == 0:
                beat_tempo = min(1.24, base_pace + 0.05)
            elif arch in ("stat_card", "brand_collage", "split_compare"):
                beat_tempo = min(1.20, base_pace + 0.02)
            elif idx == len(beats) - 1:
                beat_tempo = max(1.04, base_pace - 0.01)
            else:
                beat_tempo = base_pace + (0.02 if idx % 2 == 0 else -0.01)

            out_mp3 = work_dir / f"edge_{v_id}_{idx + 1:02d}.mp3"
            ok = False
            last_err = ""
            for attempt in range(3):
                try:
                    comm = edge_tts.Communicate(clean_txt[:480], voice=v_id)
                    await comm.save(str(out_mp3))
                    if out_mp3.is_file() and out_mp3.stat().st_size > 1000:
                        ok = True
                        break
                    last_err = "empty_mp3"
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                    await asyncio.sleep(0.4 * (attempt + 1))
            if not ok:
                print(f"[V13-Voice WARN] edge-tts voice={v_id} beat {idx + 1} failed after 3 tries: {last_err}")
                for _, _, fp_old, _ in generated:
                    fp_old.unlink(missing_ok=True)
                return None
            generated.append((idx, b, out_mp3, beat_tempo))
        return generated if generated else None

    try:
        chosen_voice = ""
        chosen_files: Optional[List[Tuple[int, Dict[str, Any], Path, float]]] = None
        for v_cand in voice_candidates:
            res_files = asyncio.run(_try_voice(v_cand))
            if res_files:
                chosen_voice = v_cand
                chosen_files = res_files
                break
        if not chosen_files:
            return None

        parts: List[np.ndarray] = []
        beat_timings: List[Dict[str, Any]] = []
        all_captions: List[Dict[str, Any]] = []
        cursor_sec = 0.0

        for idx, b, tmp_mp3, beat_tempo in chosen_files:
            raw_mp3 = tmp_mp3.read_bytes()
            tmp_mp3.unlink(missing_ok=True)
            pcm = _trim_silence(_audio_bytes_to_pcm44k(raw_mp3, "audio/mpeg", work_dir, 300 + idx, atempo=beat_tempo), pad_ms=36)
            bdur = pcm.size / float(SAMPLE_RATE)
            s_sec, e_sec = cursor_sec, cursor_sec + bdur
            sf = int(round(s_sec * fps))
            ef = max(sf + 10, int(round(e_sec * fps)))
            arch = str(b.get("archetype") or "")
            # Crisp documentary cut rhythm (70ms-105ms breath pauses)
            pause_s = 0.075 if idx == 0 else (0.105 if arch in ("stat_card", "headline_cutout", "timeline_reveal") else 0.080)
            parts.append(pcm)
            if idx < len(chosen_files) - 1:
                parts.append(np.zeros(int(SAMPLE_RATE * pause_s), dtype=np.float32))
                cursor_sec = e_sec + pause_s
            else:
                parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))
                cursor_sec = e_sec + 0.10
            beat_timings.append({
                "beat_id": b["beat_id"],
                "archetype": arch,
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "start_frame": sf,
                "end_frame": ef,
                "duration_frames": max(10, ef - sf),
            })
            all_captions.extend(_build_beat_captions(b["caption_text"], s_sec, e_sec, fps=fps))

        if parts:
            print(f"[V13-Voice] Male Non-SynthID ({chosen_voice}) SUCCESS: {len(chosen_files)} beats!")
            return np.concatenate(parts), beat_timings, all_captions, f"Edge Neural ({chosen_voice}, Non-SynthID)"
    except Exception as exc:
        print(f"[V13-Voice WARN] Edge Neural error: {type(exc).__name__}: {exc}")
    return None



def _synthesize_all_google_cloud_tts(
    client: httpx.Client,
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
    pace: float = 1.04,
) -> Optional[Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]]:
    """
    Official Google Cloud Text-to-Speech (hi-IN-Neural2-B / hi-IN-Chirp3-HD):
    - 1M characters/month free tier, crisp official Google Indian male voice, zero Gemini preview SynthID.
    - Activates automatically when GOOGLE_CLOUD_TTS_KEY is configured in env/secrets.
    """
    api_key = (os.getenv("GOOGLE_CLOUD_TTS_KEY") or "").strip()
    if not api_key:
        return None
    voice_name = (os.getenv("GOOGLE_CLOUD_TTS_VOICE") or "hi-IN-Neural2-B").strip()
    sp_rate = max(0.88, min(1.22, float(pace or 1.04)))
    parts: List[np.ndarray] = []
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []
    cursor_sec = 0.0
    ff = find_ffmpeg()

    for idx, b in enumerate(beats):
        tts_txt = str(b.get("tts_text") or b.get("caption_text") or "").strip()
        cap_txt = str(b.get("caption_text") or tts_txt).strip()
        if not tts_txt:
            continue
        try:
            r = client.post(
                f"https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}",
                json={
                    "input": {"text": tts_txt},
                    "voice": {"languageCode": "hi-IN", "name": voice_name},
                    "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SAMPLE_RATE, "speakingRate": sp_rate},
                },
                timeout=20.0,
            )
            if r.status_code != 200:
                print(f"[GoogleCloud-TTS WARN] HTTP {r.status_code}: {r.text[:120]}")
                return None
            wav_bytes = base64.b64decode(r.json().get("audioContent") or "")
            raw_p = work_dir / f"gcloud_b{idx}.wav"
            raw_p.write_bytes(wav_bytes)
            pcm = subprocess.run(
                [ff, "-y", "-i", str(raw_p), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
                capture_output=True, timeout=15,
            )
            raw_p.unlink(missing_ok=True)
            if pcm.returncode != 0 or not pcm.stdout:
                return None
            arr = _trim_silence(np.frombuffer(pcm.stdout, dtype=np.int16).astype(np.float32) / 32768.0)
        except Exception as exc:
            print(f"[GoogleCloud-TTS WARN] {exc}")
            return None

        dur = arr.size / float(SAMPLE_RATE)
        s_sec, e_sec = cursor_sec, cursor_sec + dur
        beat_timings.append({
            "beat_id": b.get("beat_id", idx + 1),
            "start_sec": round(s_sec, 3),
            "end_sec": round(e_sec, 3),
            "start_frame": int(round(s_sec * fps)),
            "end_frame": max(int(round(s_sec * fps)) + 10, int(round(e_sec * fps))),
            "duration_frames": max(10, int(round(dur * fps))),
        })
        words = [w for w in cap_txt.split() if w]
        if words:
            step = dur / float(len(words))
            for wi in range(0, len(words), 3):
                chunk = words[wi : wi + 3]
                cs = s_sec + wi * step
                ce = s_sec + min(len(words), wi + len(chunk)) * step
                all_captions.append({
                    "text": " ".join(chunk),
                    "startFrame": int(round(cs * fps)),
                    "endFrame": max(int(round(cs * fps)) + 3, int(round(ce * fps))),
                    "words": [
                        {
                            "word": w,
                            "startFrame": int(round((s_sec + (wi + k) * step) * fps)),
                            "endFrame": max(int(round((s_sec + (wi + k) * step) * fps)) + 2, int(round((s_sec + (wi + k + 1) * step) * fps))),
                        }
                        for k, w in enumerate(chunk)
                    ],
                })
        parts.append(arr)
        gap = 0.08 if idx < len(beats) - 1 else 0.10
        parts.append(np.zeros(int(SAMPLE_RATE * gap), dtype=np.float32))
        cursor_sec = e_sec + gap

    if not parts:
        return None
    print(f"[GoogleCloud-TTS] Synthesized {len(beat_timings)} beats via {voice_name} ({cursor_sec:.2f}s)!")
    return np.concatenate(parts), beat_timings, all_captions, f"Google Cloud TTS ({voice_name})"


def synthesize_v2_audio(
    script_plan: Dict[str, Any],
    work_dir: Path,
    fps: int = 30,
    speaker: str = "shubh",
    pace: float = 1.12,
    edit_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    global _SARVAM_TTS_OUT_OF_CREDITS
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    g_keys = get_gemini_keys("tts")
    el_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip()
    if not api_key and not el_key and not g_keys:
        print("[V12-Voice] Running in 0-key Non-SynthID Edge Neural mode.")

    work_dir.mkdir(parents=True, exist_ok=True)
    beats = script_plan["beats"]
    endpoint = "https://api.sarvam.ai/text-to-speech"
    tts_provider_label = "Sarvam Bulbul v3"

    voice_raw: Optional[np.ndarray] = None
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []

    with httpx.Client(timeout=httpx.Timeout(75.0, connect=12.0)) as client:
        # 1. Try Sarvam Bulbul v3 first if user has Sarvam credits
        if api_key and not _SARVAM_TTS_OUT_OF_CREDITS:
            beat_audio_parts: List[np.ndarray] = []
            gap_samples = int(SAMPLE_RATE * 0.07)
            cursor_sec = 0.0
            sarvam_ok = True
            for idx, b in enumerate(beats):
                tts_text = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
                if not tts_text.endswith(("।", "?", "!", ".")):
                    tts_text += "।"
                payload = {
                    "inputs": [tts_text[:480]],
                    "target_language_code": "hi-IN",
                    "speaker": speaker,
                    "model": "bulbul:v3",
                    "pace": pace,
                }
                resp = client.post(
                    endpoint,
                    headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                    json=payload,
                )
                if resp.status_code == 200:
                    dj = resp.json()
                    audios = dj.get("audios") or ([dj["audio"]] if dj.get("audio") else [])
                    if audios:
                        pcm = _trim_silence(_wav_bytes_to_pcm44k(base64.b64decode(audios[0]), work_dir, idx + 1), pad_ms=50)
                        beat_dur = pcm.size / float(SAMPLE_RATE)
                        start_sec = cursor_sec
                        end_sec = start_sec + beat_dur
                        sf = int(round(start_sec * fps))
                        ef = max(sf + 12, int(round(end_sec * fps)))
                        beat_audio_parts.append(pcm)
                        if idx < len(beats) - 1:
                            beat_audio_parts.append(np.zeros(gap_samples, dtype=np.float32))
                            cursor_sec = end_sec + (gap_samples / float(SAMPLE_RATE))
                        else:
                            beat_audio_parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))
                            cursor_sec = end_sec + 0.10
                        beat_timings.append({
                            "beat_id": b["beat_id"],
                            "archetype": b.get("archetype", "real_photo"),
                            "start_sec": round(start_sec, 3),
                            "end_sec": round(end_sec, 3),
                            "start_frame": sf,
                            "end_frame": ef,
                            "duration_frames": max(12, ef - sf),
                        })
                        all_captions.extend(_build_beat_captions(b["caption_text"], start_sec, end_sec, fps=fps))
                        continue
                elif resp.status_code == 402:
                    _SARVAM_TTS_OUT_OF_CREDITS = True
                    print("[V2-Voice] Sarvam HTTP 402 (no credits) -> switching to 1-Shot Gemini Neural TTS (10x quota saver)!")
                    sarvam_ok = False
                    break
                elif not g_keys:
                    raise RuntimeError(f"Sarvam Bulbul v3 HTTP {resp.status_code} on beat {idx + 1}: {resp.text[:220]}")
                else:
                    sarvam_ok = False
                    break
            if sarvam_ok and beat_audio_parts:
                voice_raw = np.concatenate(beat_audio_parts)
            else:
                beat_timings = []
                all_captions = []

        # 2. Tier 1B: Official Google Cloud TTS (hi-IN-Neural2-B, if GOOGLE_CLOUD_TTS_KEY configured)
        if voice_raw is None:
            gc_res = _synthesize_all_google_cloud_tts(client, beats, work_dir, fps, speaker, pace)
            if gc_res is not None:
                voice_raw, beat_timings, all_captions, tts_provider_label = gc_res

        # 3. Tier 2 (PRIMARY GOOGLE VOICE): 1-Shot Google Gemini Neural TTS (Crisp Devanagari Indian Male Voice!)
        if voice_raw is None and g_keys:
            try:
                voice_raw, beat_timings, all_captions, tts_provider_label = _synthesize_all_gemini_single_shot(
                    client, beats, work_dir, fps, speaker, pace
                )
            except Exception as _gem_tts_exc:
                print(f"[V2-Voice WARN] Gemini Neural TTS failed ({_gem_tts_exc}) -> trying backup providers...")
                voice_raw = None

        # 4. Tier 3: ElevenLabs (if key configured)
        if voice_raw is None:
            el_res = _synthesize_all_elevenlabs(client, beats, work_dir, fps, speaker)
            if el_res is not None:
                voice_raw, beat_timings, all_captions, tts_provider_label = el_res

        # 5. Tier 4 Emergency Fallback ONLY: Microsoft Edge hi-IN-MadhurNeural (Devanagari Hindi, never English gibberish!)
        if voice_raw is None:
            ed_res = _synthesize_all_edge_neural(beats, work_dir, fps, speaker, pace)
            if ed_res is not None:
                voice_raw, beat_timings, all_captions, tts_provider_label = ed_res
            else:
                raise RuntimeError("All TTS providers (Sarvam, Google Cloud, Gemini TTS, Edge Madhur) failed!")

    total_dur = voice_raw.size / float(SAMPLE_RATE)
    HARD_MAX_SHORT_SEC = 48.0
    if total_dur > HARD_MAX_SHORT_SEC:
        speed_scale = min(1.32, total_dur / 45.5)
        tmp_slow = work_dir / "v2_pre_clamp.wav"
        _write_wav(tmp_slow, voice_raw)
        ff_c = find_ffmpeg()
        r_sp = subprocess.run(
            [ff_c, "-y", "-i", str(tmp_slow), "-af", f"atempo={speed_scale:.5f}", "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
            capture_output=True,
        )
        tmp_slow.unlink(missing_ok=True)
        if r_sp.returncode == 0 and r_sp.stdout:
            voice_raw = np.frombuffer(r_sp.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            total_dur = voice_raw.size / float(SAMPLE_RATE)
            inv = 1.0 / speed_scale
            for bt in beat_timings:
                bt["start_sec"] = round(bt["start_sec"] * inv, 3)
                bt["end_sec"] = round(bt["end_sec"] * inv, 3)
                bt["start_frame"] = int(round(bt["start_sec"] * fps))
                bt["end_frame"] = max(bt["start_frame"] + 10, int(round(bt["end_sec"] * fps)))
            for seg in all_captions:
                seg["startFrame"] = int(round(seg["startFrame"] * inv))
                seg["endFrame"] = max(seg["startFrame"] + 4, int(round(seg["endFrame"] * inv)))
                for wd in seg["words"]:
                    wd["startFrame"] = int(round(wd["startFrame"] * inv))
                    wd["endFrame"] = max(wd["startFrame"] + 2, int(round(wd["endFrame"] * inv)))
            print(f"[V2-Voice] Applied crisp Shorts pacing clamp ({speed_scale:.3f}x -> {total_dur:.2f}s)")
    # V14.8 Clean Ending Breath: 0.35s tail guarantees final spoken syllable is NEVER clipped!
    voice_raw = np.concatenate([voice_raw, np.zeros(int(SAMPLE_RATE * 0.35), dtype=np.float32)])
    total_dur = voice_raw.size / float(SAMPLE_RATE)
    total_frames = int(math.ceil(total_dur * fps))

    for i in range(len(beat_timings) - 1):
        beat_timings[i]["end_frame"] = beat_timings[i + 1]["start_frame"]
        beat_timings[i]["duration_frames"] = max(12, beat_timings[i]["end_frame"] - beat_timings[i]["start_frame"])
    if beat_timings:
        beat_timings[-1]["end_frame"] = total_frames
        beat_timings[-1]["duration_frames"] = max(12, total_frames - beat_timings[-1]["start_frame"])

    voice_raw_path = work_dir / "v2_voice_raw.wav"
    voice_norm_path = work_dir / "v2_voice_norm.wav"
    sfx_path = work_dir / "v2_sfx_bed.wav"
    master_mix_path = work_dir / "v2_master_mix.wav"

    # Ultra-subtle (-54dB) warm studio room-tone eliminates sterile digital zero-silence fingerprint
    _rt_rng = np.random.default_rng(108)
    _rt_raw = _rt_rng.normal(0.0, 0.0016, voice_raw.size).astype(np.float32)
    _rt_warm = np.convolve(_rt_raw, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    voice_raw = np.clip(voice_raw + _rt_warm, -0.98, 0.98).astype(np.float32)
    _write_wav(voice_raw_path, voice_raw)
    sfx_bed = _generate_sfx_and_bed(voice_raw.size, beat_timings, voice_samples=voice_raw, edit_profile=edit_profile)
    _write_wav(sfx_path, sfx_bed)

    ff = find_ffmpeg()
    subprocess.run(
        [
            ff, "-y", "-i", str(voice_raw_path),
            "-af", "highpass=f=72,equalizer=f=210:t=q:w=1.2:g=2.4,equalizer=f=3400:t=q:w=1.4:g=2.2,lowpass=f=13800,acompressor=threshold=-18dB:ratio=2.4:attack=8:release=120,loudnorm=I=-16:TP=-1.5:LRA=9",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(voice_norm_path),
        ],
        capture_output=True,
        check=True,
    )
    subprocess.run(
        [
            ff, "-y",
            "-i", str(voice_norm_path),
            "-i", str(sfx_path),
            "-filter_complex", "[0:a]asplit=2[v_main][v_sc];[1:a][v_sc]sidechaincompress=threshold=0.04:ratio=4.5:attack=15:release=240:makeup=1.0[s_duck];[v_main]volume=1.0[vm];[s_duck]volume=0.92[sd];[vm][sd]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]",
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(master_mix_path),
        ],
        capture_output=True,
        check=True,
    )

    print(f"[V2-Voice] Synthesized {len(beats)} beats via {tts_provider_label} ({total_dur:.2f}s, {total_frames} frames, {len(all_captions)} caption pills)")
    return {
        "master_audio_path": str(master_mix_path),
        "voice_only_path": str(voice_norm_path),
        "duration_sec": round(total_dur, 3),
        "total_frames": total_frames,
        "beat_timings": beat_timings,
        "captions": all_captions,
        "tts_provider": tts_provider_label,
        "sarvam_fallback_triggered": bool(_SARVAM_TTS_OUT_OF_CREDITS),
    }
