"""
V3 Studio Configuration, .env Loader, Rotating Gemini JSON Client, & Strict Source Policy.
"""
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
V3_OUTPUT_DIR = ROOT_DIR / "v3_output"

# Low-quality / spam / profile-scrape domains permanently excluded from primary research
BLOCKED_DOMAINS = (
    "millionminer.com", "linkedin.com", "pinterest.com", "quora.com",
    "instagram.com", "facebook.com", "tiktok.com", "reddit.com",
    "x.com", "twitter.com", "medium.com", "blogspot.com", "wordpress.com",
    "247wallst.com", "fool.com", "seekingalpha.com", "bharat.earth",
    "youtube.com", "youtu.be", "dailymotion.com", "shutterstock.com",
)

# Credible Tier-1 global & Indian journalism / institutional domains (score boosted)
TIER1_DOMAINS = (
    "reuters.com", "bloomberg.com", "apnews.com", "bbc.com", "bbc.co.uk",
    "ft.com", "wsj.com", "cnbc.com", "economist.com", "nytimes.com",
    "theguardian.com", "techcrunch.com", "theverge.com", "wired.com",
    "arstechnica.com", "nature.com", "science.org", "nasa.gov", "isro.gov.in",
    "livemint.com", "economictimes.indiatimes.com", "moneycontrol.com",
    "thehindu.com", "indianexpress.com", "ndtv.com", "business-standard.com",
    "pib.gov.in", "rbi.org.in", "imf.org", "worldbank.org", "lowyinstitute.org",
    "sipri.org", "wikipedia.org", "forbes.com", "hbr.org", "mit.edu",
)

GEMINI_TEXT_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
)


def load_env_file() -> Dict[str, str]:
    env_p = ROOT_DIR / ".env"
    loaded: Dict[str, str] = {}
    if env_p.is_file():
        for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
            s = ln.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if v:
                    loaded[k] = v
                    os.environ.setdefault(k, v)
    return loaded


def get_gemini_keys() -> List[str]:
    load_env_file()
    pool: List[str] = []
    raw_multi = (os.getenv("GEMINI_API_KEYS") or "").strip()
    if raw_multi:
        for tok in re.split(r"[,;\s]+", raw_multi):
            t = tok.strip()
            if t and t not in pool:
                pool.append(t)
    for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4"):
        t = (os.getenv(k) or "").strip()
        if t and t not in pool:
            pool.append(t)
    return pool


def extract_domain(url: str) -> str:
    try:
        host = urlparse(url or "").netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def score_source_url(url: str) -> int:
    dom = extract_domain(url)
    if not dom:
        return 0
    if any(dom == b or dom.endswith("." + b) for b in BLOCKED_DOMAINS):
        return -100
    if any(dom == t or dom.endswith("." + t) for t in TIER1_DOMAINS):
        return 10
    if dom.endswith((".gov", ".gov.in", ".edu", ".org")):
        return 7
    return 3


def extract_json_payload(text: str) -> Any:
    raw = (text or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if m:
        raw = m.group(1).strip()
    try:
        return json.loads(raw)
    except Exception:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        s = raw.find(opener)
        e = raw.rfind(closer)
        if s >= 0 and e > s:
            try:
                return json.loads(raw[s : e + 1])
            except Exception:
                continue
    raise ValueError(f"Could not parse JSON from LLM output: {raw[:220]}")


_NIM_LIVE_CACHE: List[str] = []


def _discover_nim_models(nv_key: str) -> List[str]:
    global _NIM_LIVE_CACHE
    if _NIM_LIVE_CACHE:
        return _NIM_LIVE_CACHE
    import httpx
    preferred = [
        "meta/llama-3.3-70b-instruct",
        "meta/llama-3.1-70b-instruct",
        "nvidia/llama-3.1-nemotron-70b-instruct",
        "mistralai/mistral-large-2-instruct",
        "qwen/qwen2.5-coder-32b-instruct",
    ]
    try:
        r = httpx.get(
            "https://integrate.api.nvidia.com/v1/models",
            headers={"Authorization": f"Bearer {nv_key}"},
            timeout=10,
        )
        if r.status_code == 200:
            live_ids = [str(m.get("id") or "") for m in (r.json().get("data") or []) if m.get("id")]
            live_set = set(live_ids)
            picked = [m for m in preferred if m in live_set]
            for m in live_ids:
                ml = m.lower()
                if m not in picked and any(k in ml for k in ("llama-3.3", "llama-3.1-70b", "qwen3", "qwen2.5", "mistral-large", "deepseek-v3")) and "embed" not in ml and "guard" not in ml:
                    picked.append(m)
                if len(picked) >= 6:
                    break
            if picked:
                _NIM_LIVE_CACHE = picked
                return _NIM_LIVE_CACHE
    except Exception:
        pass
    return preferred


def _call_nvidia_nim_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 3800,
    timeout: int = 55,
) -> Tuple[Any, str]:
    import httpx
    load_env_file()
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not nv_key:
        raise RuntimeError("No NVIDIA_API_KEY in .env")
    models = _discover_nim_models(nv_key)
    last_err = ""
    for m in models[:4]:
        try:
            r = httpx.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                json={
                    "model": m,
                    "messages": [
                        {"role": "system", "content": system_prompt + "\n\nCRITICAL: Return ONLY raw valid JSON, no markdown prose."},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=timeout,
            )
            if r.status_code == 200:
                txt = r.json()["choices"][0]["message"]["content"]
                return extract_json_payload(txt), f"nvidia_nim:{m}"
            last_err = f"{m}:HTTP{r.status_code}"
        except Exception as exc:
            last_err = f"{m}:{str(exc)[:100]}"
    raise RuntimeError(f"NVIDIA NIM failed ({last_err})")


def _call_cloudflare_ai_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 3800,
    timeout: int = 55,
) -> Tuple[Any, str]:
    import httpx
    load_env_file()
    acc = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    tok = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if not acc or not tok:
        raise RuntimeError("No Cloudflare Workers AI credentials in .env")
    cf_models = (
        "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
        "@cf/meta/llama-3.1-70b-instruct",
        "@cf/qwen/qwen2.5-coder-32b-instruct",
    )
    last_err = ""
    for m in cf_models:
        try:
            r = httpx.post(
                f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{m}",
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                json={
                    "messages": [
                        {"role": "system", "content": system_prompt + "\n\nCRITICAL: Return ONLY raw valid JSON."},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=timeout,
            )
            if r.status_code == 200:
                res = (r.json().get("result") or {}).get("response")
                if isinstance(res, (dict, list)):
                    return res, f"cloudflare:{m}"
                if isinstance(res, str) and res.strip():
                    return extract_json_payload(res), f"cloudflare:{m}"
            last_err = f"{m}:HTTP{r.status_code}"
        except Exception as exc:
            last_err = f"{m}:{str(exc)[:100]}"
    raise RuntimeError(f"Cloudflare AI failed ({last_err})")


_V721_LIVE_GEMINI_MODELS = []


def _v721_discover_gemini_text_models(keys):
    global _V721_LIVE_GEMINI_MODELS
    if _V721_LIVE_GEMINI_MODELS:
        return _V721_LIVE_GEMINI_MODELS
    import httpx as _hx
    import re as _re
    skip = ("tts", "image", "imagen", "veo", "embed", "aqa", "audio", "robotics", "computer-use", "deep-research", "vision", "live", "gemma", "cyber")
    found = []
    for k in (keys or [])[:2]:
        try:
            r = _hx.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={k}", timeout=12)
            if r.status_code != 200:
                continue
            for m in (r.json().get("models") or []):
                if "generateContent" not in (m.get("supportedGenerationMethods") or []):
                    continue
                nm = str(m.get("name") or "").replace("models/", "")
                low = nm.lower()
                if not low.startswith("gemini-") or any(w in low for w in skip):
                    continue
                found.append(nm)
            if found:
                break
        except Exception:
            continue

    def _rank(nm):
        low = nm.lower()
        nums = [float(x) for x in _re.findall(r"\d+(?:\.\d+)?", low)]
        ver = nums[0] if nums else 0.0
        is_flash = 2 if ("flash" in low and "lite" not in low) else (1 if "flash" in low else 0)
        is_stable = 1 if ("preview" not in low and "exp" not in low) else 0
        return (is_flash, ver, is_stable, nm)

    ranked = sorted(set(found), key=_rank, reverse=True)
    _V721_LIVE_GEMINI_MODELS = ranked[:6] if ranked else ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
    return _V721_LIVE_GEMINI_MODELS


def _v721_extract_json_obj(raw_text: str):
    import json as _js
    import re as _re
    txt = (raw_text or "").strip()
    txt = _re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=_re.S).strip()
    try:
        return _js.loads(txt)
    except Exception:
        pass
    m = _re.search(r"(\{.*\}|\[.*\])", txt, flags=_re.S)
    if m:
        return _js.loads(m.group(1))
    raise ValueError("No valid JSON object found")


def call_gemini_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 3600,
    timeout: int = 45,
) -> Tuple[Any, str]:
    """V7.2.1 Resilient 3-Tier JSON LLM Caller (Live Gemini 3.x thinkingLevel=LOW -> Live NVIDIA NIM -> Cloudflare AI)."""
    import httpx as _hx
    import os as _os
    import time as _tm

    load_env_file()
    _sys_txt = str(system_prompt or "")
    _usr_txt = str(user_prompt or "")
    _temp = float(locals().get("temperature", 0.25))
    _max_tok = int(locals().get("max_tokens", locals().get("max_output_tokens", 4096)))
    _max_tok = max(_max_tok, 4096)

    errs = []

    # TIER 1: Live Auto-Discovered Gemini 3.x Flash Models with thinkingLevel="LOW" (3-5s latency, zero 404!)
    keys = get_gemini_keys()
    models = _v721_discover_gemini_text_models(keys)
    for model in models[:4]:
        gen_cfg = {
            "temperature": _temp,
            "maxOutputTokens": max(_max_tok, 8192),
            "responseMimeType": "application/json",
        }
        if "2.5" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        elif any(v in model for v in ("gemini-3", "gemini-4")):
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}

        payload = {
            "contents": [{"parts": [{"text": _usr_txt}]}],
            "generationConfig": gen_cfg,
        }
        if _sys_txt.strip():
            payload["systemInstruction"] = {"parts": [{"text": _sys_txt}]}

        model_dead = False
        for k_idx, key in enumerate(keys[:3], 1):
            for attempt in range(1):
                try:
                    r = _hx.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                        json=payload,
                        timeout=65,
                    )
                    if r.status_code == 200:
                        parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                        txt = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                        obj = _v721_extract_json_obj(txt)
                        if isinstance(obj, dict):
                            return obj,
                        if isinstance(obj, list):
                            return {"beats": obj}, f"{model}#k{k_idx}"
                        errs.append(f"{model}#k{k_idx}:non_json")
                        break
                    elif r.status_code in (400, 404):
                        errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
                        model_dead = True
                        break
                    elif r.status_code in (429, 503):
                        errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
                        if attempt == 0:
                            print(f"  [V3-LLM] {model} transient HTTP{r.status_code} -> backing off 2.5s...", flush=True)
                            _tm.sleep(2.5)
                            continue
                        break
                    else:
                        errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
                        break
                except Exception as exc:
                    errs.append(f"{model}#k{k_idx}:{str(exc)[:55]}")
                    if attempt == 0:
                        _tm.sleep(1.5)
                        continue
                    break
            if model_dead:
                break

    # TIER 2: Live NVIDIA NIM Fallback (Replaces retired 410 mistral-large-2-instruct!)
    nv_key = (_os.getenv("NVIDIA_API_KEY") or "").strip()
    if nv_key:
        print(f"  [V3-LLM] Gemini busy ({errs[-1] if errs else 'none'}) -> failing over to Live NVIDIA NIM...", flush=True)
        for nv_model in ("meta/llama-3.3-70b-instruct", "qwen/qwen2.5-72b-instruct", "meta/llama-3.1-70b-instruct"):
            try:
                r = _hx.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                    json={
                        "model": nv_model,
                        "messages": [
                            {"role": "system", "content": _sys_txt + "\nReturn ONLY valid JSON."},
                            {"role": "user", "content": _usr_txt},
                        ],
                        "temperature": _temp,
                        "max_tokens": min(_max_tok, 4096),
                    },
                    timeout=55,
                )
                if r.status_code == 200:
                    txt = r.json()["choices"][0]["message"]["content"]
                    obj = _v721_extract_json_obj(txt)
                    return obj, f"nvidia:{nv_model}"
                errs.append(f"nvidia:{nv_model}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"nvidia:{nv_model}:{str(exc)[:50]}")

    # TIER 3: Cloudflare Workers AI Fallback
    cf_acc = (_os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    cf_tok = (_os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if cf_acc and cf_tok:
        print("  [V3-LLM] Failing over to Cloudflare Workers AI (Llama-3.3-70B)...", flush=True)
        for cf_model in ("@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct-fast"):
            try:
                r = _hx.post(
                    f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/{cf_model}",
                    headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"},
                    json={
                        "messages": [
                            {"role": "system", "content": _sys_txt + "\nReturn ONLY valid JSON."},
                            {"role": "user", "content": _usr_txt},
                        ],
                        "max_tokens": min(_max_tok, 4096),
                    },
                    timeout=55,
                )
                if r.status_code == 200:
                    res = (r.json().get("result") or {}).get("response")
                    obj = res if isinstance(res, (dict, list)) else _v721_extract_json_obj(str(res or ""))
                    return obj, f"cf:{cf_model}"
                errs.append(f"cf:{cf_model}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"cf:{cf_model}:{str(exc)[:50]}")

    raise RuntimeError("All 3 LLM tiers failed: " + " | ".join(errs[-6:]))

