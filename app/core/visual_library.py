"""156+ Curated Visual Library & High-Precision Query Resolver."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

VISUAL_LIB_PATH = Path(__file__).resolve().parent.parent / "assets" / "visual_library.json"


@lru_cache(maxsize=1)
def load_visual_library() -> Dict[str, Any]:
    if not VISUAL_LIB_PATH.exists():
        return {"total_visuals": 0, "visuals": []}
    return json.loads(VISUAL_LIB_PATH.read_text(encoding="utf-8"))


def list_visual_library(niche: Optional[str] = None) -> List[Dict[str, Any]]:
    items = load_visual_library().get("visuals", [])
    if niche:
        items = [x for x in items if x.get("niche") == niche]
    return items


def resolve_visual_query(beat_text: str, topic: str = "", used_ids: Sequence[str] = ()) -> Dict[str, Any]:
    """Matches a beat to the best curated editorial query (prevents cartoon/junk queries)."""
    items = list_visual_library()
    hay = f"{beat_text or ''} {topic or ''}".lower()
    tokens = set(re.findall(r"[a-z0-9]+", hay))
    used = set(used_ids[-6:])
    best_score = -1.0
    best_item = items[0] if items else {"id": "vl_ev_breaking_desk", "search_query": f"{topic} editorial photo"}
    for it in items:
        sc = 0.0
        for kw in it.get("triggers", []):
            if " " in kw:
                if kw in hay:
                    sc += 3.5
            elif kw in tokens or (len(kw) >= 4 and kw in hay):
                sc += 2.0
        if it["id"] in used:
            sc -= 8.0
        if sc > best_score:
            best_score = sc
            best_item = it
    return best_item
