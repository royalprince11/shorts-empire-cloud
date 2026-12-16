"""
Multi-Niche Creator Watchlist (7 High-Virality Niches for India & Global).
Add/remove any channel anytime via Telegram /addchannel @handle <niche>.
"""
from __future__ import annotations

from typing import Dict, List

DEFAULT_WATCHLIST: Dict[str, List[Dict[str, str]]] = {
    "cricket_sports": [
        {"handle": "@AakashChopra", "name": "Aakash Chopra"},
        {"handle": "@cricbuzz", "name": "Cricbuzz"},
        {"handle": "@SportsTak", "name": "Sports Tak"},
        {"handle": "@cricketcomau", "name": "cricket.com.au"},
        {"handle": "@RJRaunacNoPo", "name": "RJ Raunac"},
        {"handle": "@CricAnkit", "name": "Cric Ankit"},
    ],
    "finance_business": [
        {"handle": "@ThinkSchool", "name": "Think School"},
        {"handle": "@FinologyLegal", "name": "Finology Legal"},
        {"handle": "@LabourLawAdvisor", "name": "Labour Law Advisor"},
        {"handle": "@pranjalkamra", "name": "Pranjal Kamra"},
        {"handle": "@warikoo", "name": "Ankur Warikoo"},
        {"handle": "@AevyTV", "name": "Aevy TV"},
    ],
    "tech_ai": [
        {"handle": "@Fireship", "name": "Fireship"},
        {"handle": "@varunmayya", "name": "Varun Mayya"},
        {"handle": "@TechBurner", "name": "Tech Burner"},
        {"handle": "@mkbhd", "name": "MKBHD"},
        {"handle": "@TwoMinutePapers", "name": "Two Minute Papers"},
        {"handle": "@ColdFusion", "name": "ColdFusion"},
    ],
    "india_geopolitics": [
        {"handle": "@dhruvrathee", "name": "Dhruv Rathee"},
        {"handle": "@NitishRajput", "name": "Nitish Rajput"},
        {"handle": "@mohak_mangal", "name": "Mohak Mangal"},
        {"handle": "@StudyIQEducationLtd", "name": "StudyIQ"},
        {"handle": "@JohnnyHarris", "name": "Johnny Harris"},
    ],
    "science_mystery": [
        {"handle": "@FactTechz", "name": "FactTechz"},
        {"handle": "@Veritasium", "name": "Veritasium"},
        {"handle": "@kurzgesagt", "name": "Kurzgesagt"},
        {"handle": "@Vox", "name": "Vox"},
        {"handle": "@GetsetflySCIENCE", "name": "GetsetflySCIENCE"},
    ],
    "history_untold": [
        {"handle": "@GetsetflyFACT", "name": "GetsetflyFACT"},
        {"handle": "@RAAAZofficial", "name": "RAAAZ"},
        {"handle": "@RealLifeLore", "name": "RealLifeLore"},
        {"handle": "@AbhiandNiyu", "name": "Abhi and Niyu"},
        {"handle": "@GauravThakur-GSF", "name": "Gaurav Thakur"},
    ],
    "breaking_news": [
        {"handle": "@Firstpost", "name": "Firstpost"},
        {"handle": "@WION", "name": "WION"},
        {"handle": "@TheLallantop", "name": "The Lallantop"},
        {"handle": "@BBCNews", "name": "BBC News"},
    ],
}

NICHE_NEWS_FEEDS: Dict[str, List[str]] = {
    "cricket_sports": [
        "https://news.google.com/rss/search?q=Indian+cricket+IPL+BCCI+ICC+record&hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/SPORTS?hl=en-IN&gl=IN&ceid=IN:en",
    ],
    "finance_business": [
        "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en",
    ],
    "tech_ai": [
        "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en",
    ],
    "india_geopolitics": [
        "https://news.google.com/rss/headlines/section/topic/NATION?hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en",
    ],
    "science_mystery": [
        "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en",
    ],
    "history_untold": [
        "https://news.google.com/rss/search?q=archaeology+history+discovery+India+mystery&hl=en-IN&gl=IN&ceid=IN:en",
    ],
    "breaking_news": [
        "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/NATION?hl=en-IN&gl=IN&ceid=IN:en",
    ],
}

NICHE_DEFAULT_STYLE: Dict[str, str] = {
    "cricket_sports": "viral_fast",
    "finance_business": "finance_pro",
    "tech_ai": "tech_glass",
    "india_geopolitics": "aevy_doc",
    "science_mystery": "mystery_dark",
    "history_untold": "mystery_dark",
    "breaking_news": "aevy_doc",
}

# Default daily posting schedule slots in IST (system renders & notifies at least 2-12h early!)
DEFAULT_POST_SLOTS_IST = ["09:00", "18:30"]
