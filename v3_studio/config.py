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
_V724_LIVE_NVIDIA_MODELS = []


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
        tier = 3 if ("flash" in low and "lite" not in low) else (2 if "lite" in low else (1 if "pro" in low else 0))
        is_stable = 1 if ("preview" not in low and "exp" not in low) else 0
        return (tier, ver, is_stable, nm)

    ranked = sorted(set(found), key=_rank, reverse=True)
    _V721_LIVE_GEMINI_MODELS = ranked[:10] if ranked else ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-2.5-flash-lite"]
    return _V721_LIVE_GEMINI_MODELS


def _v724_discover_nvidia_models(nv_key: str):
    global _V724_LIVE_NVIDIA_MODELS
    if _V724_LIVE_NVIDIA_MODELS:
        return _V724_LIVE_NVIDIA_MODELS
    import httpx as _hx
    skip = ("embed", "rerank", "guard", "shield", "reward", "parse", "ocr", "vision", "-vl", "vl-", "cosmos", "flux", "whisper", "tts", "riva", "canary", "bge", "e5", "clip", "retriever", "deplot", "paligemma", "vila", "kosmos", "fuyu", "safety", "steerlm", "nemoguard", "audio")
    found = []
    try:
        r = _hx.get("https://integrate.api.nvidia.com/v1/models", headers={"Authorization": f"Bearer {nv_key}"}, timeout=15)
        if r.status_code == 200:
            for item in (r.json().get("data") or []):
                mid = str(item.get("id") or "").strip()
                low = mid.lower()
                if mid and not any(w in low for w in skip) and any(f in low for f in ("llama", "qwen", "deepseek", "mistral", "nemotron", "gemma", "gpt-oss")):
                    found.append(mid)
    except Exception:
        pass

    def _nv_rank(mid):
        low = mid.lower()
        inst = 2 if ("instruct" in low or "chat" in low) else 0
        fam = 4 if "llama-4" in low else (3 if ("qwen3" in low or "deepseek-v3" in low or "nemotron" in low) else (2 if "llama-3" in low else 1))
        not_huge = 1 if ("405b" not in low and "671b" not in low) else 0
        return (inst, fam, not_huge, mid)

    _V724_LIVE_NVIDIA_MODELS = sorted(set(found), key=_nv_rank, reverse=True)[:8]
    return _V724_LIVE_NVIDIA_MODELS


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
    """V9.1 Resilient 3-Tier JSON LLM Caller (All Gemini Buckets -> Live NVIDIA NIM Discovery -> Cloudflare AI)."""
    import httpx as _hx
    import os as _os

    load_env_file()
    _sys_txt = str(system_prompt or "")
    _usr_txt = str(user_prompt or "")
    _temp = float(locals().get("temperature", 0.25))
    _max_tok = max(int(locals().get("max_tokens", locals().get("max_output_tokens", 4096))), 4096)
    _req_timeout = max(45, int(locals().get("timeout", 50) or 50))
    errs = []

    keys = get_gemini_keys()
    models = _v721_discover_gemini_text_models(keys)
    for model in models[:8]:
        gen_cfg = {"temperature": _temp, "maxOutputTokens": max(_max_tok, 8192), "responseMimeType": "application/json"}
        if "2.5" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        elif any(v in model for v in ("gemini-3", "gemini-4")):
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}
        payload = {"contents": [{"parts": [{"text": _usr_txt}]}], "generationConfig": gen_cfg}
        if _sys_txt.strip():
            payload["systemInstruction"] = {"parts": [{"text": _sys_txt}]}
        model_dead = False
        for k_idx, key in enumerate(keys[:3], 1):
            try:
                r = _hx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}", json=payload, timeout=_req_timeout)
                if r.status_code == 200:
                    parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                    txt = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                    obj = _v721_extract_json_obj(txt)
                    if isinstance(obj, (dict, list)):
                        return obj, f"{model}#k{k_idx}"
                    errs.append(f"{model}#k{k_idx}:non_json")
                elif r.status_code in (400, 404):
                    errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
                    model_dead = True
                    break
                else:
                    errs.append(f"{model}#k{k_idx}:HTTP{r.status_code}")
                    print(f"  [V9.1-LLM] {model}#k{k_idx} HTTP{r.status_code} -> next...", flush=True)
            except Exception as exc:
                errs.append(f"{model}#k{k_idx}:{str(exc)[:50]}")
            if model_dead:
                break

    nv_key = (_os.getenv("NVIDIA_API_KEY") or "").strip()
    if nv_key:
        nv_models = _v724_discover_nvidia_models(nv_key)
        print(f"  [V9.1-LLM] Gemini busy -> Live NVIDIA NIM ({len(nv_models)} live models)...", flush=True)
        for nv_model in nv_models[:6]:
            try:
                r = _hx.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                    json={"model": nv_model, "messages": [{"role": "system", "content": _sys_txt + "\nReturn ONLY valid JSON."}, {"role": "user", "content": _usr_txt}], "temperature": _temp, "max_tokens": min(_max_tok, 4096)},
                    timeout=50,
                )
                if r.status_code == 200:
                    obj = _v721_extract_json_obj(r.json()["choices"][0]["message"]["content"])
                    return obj, f"nvidia:{nv_model}"
                errs.append(f"nvidia:{nv_model}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"nvidia:{nv_model}:{str(exc)[:45]}")

    cf_acc = (_os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    cf_tok = (_os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if cf_acc and cf_tok:
        for cf_model in ("@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct-fast"):
            try:
                r = _hx.post(
                    f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/{cf_model}",
                    headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"},
                    json={"messages": [{"role": "system", "content": _sys_txt + "\nReturn ONLY valid JSON."}, {"role": "user", "content": _usr_txt}], "max_tokens": min(_max_tok, 4096)},
                    timeout=45,
                )
                if r.status_code == 200:
                    res = (r.json().get("result") or {}).get("response")
                    obj = res if isinstance(res, (dict, list)) else _v721_extract_json_obj(str(res or ""))
                    return obj, f"cf:{cf_model}"
                errs.append(f"cf:{cf_model}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"cf:{cf_model}:{str(exc)[:45]}")

    raise RuntimeError("All 3 LLM tiers failed: " + " | ".join(errs[-6:]))


