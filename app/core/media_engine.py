"""
Media Engine module re-exporting RealMediaSourcer and media utilities.
Provides high-fidelity photo sourcing and generative fallback for vertical documentary production.
"""
from app.core.media_sourcer import (
    RealMediaSourcer,
    BLOCK,
    STOCK,
    STOP,
    STRICT_NEGATIVE_TERMS,
    relevant,
    is_disambiguated,
    fingerprint,
    NICHE_THEMATIC_QUERIES,
    get_thematic_queries_for_niche,
)

# Alias for compatibility across pipeline components
MediaEngine = RealMediaSourcer

__all__ = [
    "MediaEngine",
    "RealMediaSourcer",
    "BLOCK",
    "STOCK",
    "STOP",
    "STRICT_NEGATIVE_TERMS",
    "relevant",
    "is_disambiguated",
    "fingerprint",
    "NICHE_THEMATIC_QUERIES",
    "get_thematic_queries_for_niche",
]
