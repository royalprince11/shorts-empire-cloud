"""
Multi-Key Gemini API Pool & Per-Bucket 429 Auto-Rotation:
Supports comma/newline separated keys in GEMINI_API_KEYS (or GEMINI_API_KEY),
plus numbered keys GEMINI_API_KEY_2 .. GEMINI_API_KEY_5.
Tracks exhausted (key, bucket) pairs in-memory so 429 keys are skipped instantly.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Set

_EXHAUSTED: Dict[str, Set[str]] = {}


def get_gemini_keys(bucket: str = "default") -> List[str]:
    raw_chunks: List[str] = []
    for env_name in (
        "GEMINI_API_KEY",
        "GEMINI_API_KEYS",
        "GEMINI_API_KEY_2",
        "GEMINI_API_KEY_3",
        "GEMINI_API_KEY_4",
        "GEMINI_API_KEY_5",
    ):
        val = (os.getenv(env_name) or "").strip()
        if val:
            raw_chunks.append(val)

    keys: List[str] = []
    seen: Set[str] = set()
    for chunk in raw_chunks:
        for tok in re.split(r"[\s,;]+", chunk):
            k = tok.strip().strip('"').strip("'")
            if len(k) >= 16 and k not in seen:
                seen.add(k)
                keys.append(k)

    bad = _EXHAUSTED.get(bucket, set())
    active = [k for k in keys if k not in bad]
    return active if active else keys


def mark_key_exhausted(key: str, bucket: str = "default") -> None:
    if key:
        _EXHAUSTED.setdefault(bucket, set()).add(key)


def reset_exhausted_keys() -> None:
    _EXHAUSTED.clear()
