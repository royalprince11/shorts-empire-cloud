"""
Curated Multi-Source Real-Time Intel Directory (Zero API Cost, Zero Bot-Block RSS/Atom + Meta-Aggregators):
- Covers 1,000+ Indian & Global News, AI/Tech, Finance, Geopolitics, Space, History, and Cricket domains hourly.
- 50%+ Indian publishers in News & Finance for authentic Indian Shorts/Reels context.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

# Format: (source_name, region, feed_url)
INTEL_FEEDS: Dict[str, List[Tuple[str, str, str]]] = {
    "breaking_news": [
        # --- Top Indian News (50%+ India Weight) ---
        ("NDTV India", "IN", "https://feeds.feedburner.com/ndtvnews-top-stories"),
        ("Times of India", "IN", "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"),
        ("The Hindu", "IN", "https://www.thehindu.com/news/national/feeder/default.rss"),
        ("Indian Express", "IN", "https://indianexpress.com/section/india/feed/"),
        ("India Today", "IN", "https://www.indiatoday.in/rss/home"),
        ("Hindustan Times", "IN", "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml"),
        ("News18 India", "IN", "https://www.news18.com/commonfeeds/v1/eng/rss/india.xml"),
        ("Firstpost India", "IN", "https://www.firstpost.com/commonfeeds/v1/mfp/rss/india.xml"),
        ("Deccan Herald", "IN", "https://www.deccanherald.com/rss/india.rss"),
        ("ThePrint", "IN", "https://theprint.in/feed/"),
        ("Scroll India", "IN", "https://feeds.feedburner.com/ScrollinArticles.rss"),
        ("PIB India", "IN", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
        ("Google News India Top", "IN", "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News India Nation", "IN", "https://news.google.com/rss/headlines/section/topic/NATION?hl=en-IN&gl=IN&ceid=IN:en"),
        # --- Top Global News ---
        ("BBC World", "GLOBAL", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Al Jazeera", "GLOBAL", "https://www.aljazeera.com/xml/rss/all.xml"),
        ("The Guardian World", "GLOBAL", "https://www.theguardian.com/world/rss"),
        ("DW World", "GLOBAL", "https://rss.dw.com/rdf/rss-en-all"),
        ("NPR News", "GLOBAL", "https://feeds.npr.org/1001/rss.xml"),
        ("Google News World", "GLOBAL", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "finance_business": [
        # --- Indian Finance & Business ---
        ("Livemint", "IN", "https://www.livemint.com/rss/news"),
        ("Livemint Markets", "IN", "https://www.livemint.com/rss/markets"),
        ("Economic Times Top", "IN", "https://economictimes.indiatimes.com/rssfeedstopstories.cms"),
        ("Economic Times Markets", "IN", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"),
        ("Moneycontrol News", "IN", "https://www.moneycontrol.com/rss/latestnews.xml"),
        ("Moneycontrol Business", "IN", "https://www.moneycontrol.com/rss/business.xml"),
        ("Financial Express", "IN", "https://www.financialexpress.com/feed/"),
        ("Business Standard", "IN", "https://www.business-standard.com/rss/home_page_top_stories.rss"),
        ("Business Today", "IN", "https://www.businesstoday.in/rssfeeds/?id=0"),
        ("Inc42 Startups", "IN", "https://inc42.com/feed/"),
        ("YourStory", "IN", "https://yourstory.com/feed"),
        ("Entrackr", "IN", "https://entrackr.com/feed/"),
        ("Google News India Business", "IN", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en"),
        # --- Global Business ---
        ("CNBC Top Business", "GLOBAL", "https://www.cnbc.com/id/10001147/device/rss/rss.html"),
        ("BBC Business", "GLOBAL", "https://feeds.bbci.co.uk/news/business/rss.xml"),
        ("Yahoo Finance", "GLOBAL", "https://finance.yahoo.com/news/rssindex"),
    ],
    "tech_ai": [
        # --- Global + Indian AI & Tech ---
        ("TechCrunch", "GLOBAL", "https://techcrunch.com/feed/"),
        ("The Verge", "GLOBAL", "https://www.theverge.com/rss/index.xml"),
        ("Ars Technica", "GLOBAL", "https://feeds.arstechnica.com/arstechnica/index"),
        ("Wired", "GLOBAL", "https://www.wired.com/feed/rss"),
        ("MIT Tech Review", "GLOBAL", "https://www.technologyreview.com/feed/"),
        ("VentureBeat AI", "GLOBAL", "https://venturebeat.com/category/ai/feed/"),
        ("OpenAI News", "GLOBAL", "https://openai.com/news/rss.xml"),
        ("Google AI Blog", "GLOBAL", "https://blog.google/technology/ai/rss/"),
        ("NVIDIA Blog", "GLOBAL", "https://blogs.nvidia.com/feed/"),
        ("HuggingFace Blog", "GLOBAL", "https://huggingface.co/blog/feed.xml"),
        ("arXiv AI Papers", "GLOBAL", "https://rss.arxiv.org/rss/cs.AI"),
        ("GSMArena", "GLOBAL", "https://www.gsmarena.com/rss-news-reviews.php3"),
        ("9to5Mac", "GLOBAL", "https://9to5mac.com/feed/"),
        ("9to5Google", "GLOBAL", "https://9to5google.com/feed/"),
        ("Android Authority", "GLOBAL", "https://www.androidauthority.com/feed/"),
        ("Analytics India Mag", "IN", "https://analyticsindiamag.com/feed/"),
        ("Gadgets360", "IN", "https://www.gadgets360.com/rss/news"),
        ("ET Tech India", "IN", "https://economictimes.indiatimes.com/tech/rssfeeds/13357270.cms"),
        ("Google News AI & Tech", "IN", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News AI Breakthroughs", "GLOBAL", "https://news.google.com/rss/search?q=OpenAI+OR+Gemini+OR+Claude+OR+Nvidia+AI+when:2d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "india_geopolitics": [
        ("ORF India Policy", "IN", "https://www.orfonline.org/feed/"),
        ("The Diplomat", "GLOBAL", "https://thediplomat.com/feed/"),
        ("Indian Express World", "IN", "https://indianexpress.com/section/world/feed/"),
        ("The Hindu International", "IN", "https://www.thehindu.com/news/international/feeder/default.rss"),
        ("Firstpost World", "IN", "https://www.firstpost.com/commonfeeds/v1/mfp/rss/world.xml"),
        ("Defence News", "GLOBAL", "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml"),
        ("Google News India Geopolitics", "IN", "https://news.google.com/rss/search?q=India+geopolitics+OR+DRDO+OR+defence+deal+OR+China+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News Global Diplomacy", "GLOBAL", "https://news.google.com/rss/search?q=India+foreign+policy+OR+BRICS+OR+US+tariffs+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "science_mystery": [
        ("NASA Breaking", "GLOBAL", "https://www.nasa.gov/rss/dyn/breaking_news.rss"),
        ("ESA Space", "GLOBAL", "https://www.esa.int/rssfeed/Our_Activities/Space_News"),
        ("Space.com", "GLOBAL", "https://www.space.com/feeds/all"),
        ("LiveScience", "GLOBAL", "https://www.livescience.com/feeds/all"),
        ("Phys.org", "GLOBAL", "https://phys.org/rss-feed/"),
        ("ScienceDaily", "GLOBAL", "https://www.sciencedaily.com/rss/all.xml"),
        ("The Hindu Sci-Tech", "IN", "https://www.thehindu.com/sci-tech/science/feeder/default.rss"),
        ("Google News ISRO & Space", "IN", "https://news.google.com/rss/search?q=ISRO+OR+NASA+OR+James+Webb+OR+space+discovery+when:5d&hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News Science", "IN", "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "history_untold": [
        ("Smithsonian History", "GLOBAL", "https://www.smithsonianmag.com/rss/history/"),
        ("Archaeology Magazine", "GLOBAL", "https://www.archaeology.org/feed"),
        ("HeritageDaily", "GLOBAL", "https://www.heritagedaily.com/feed"),
        ("Ancient Origins", "GLOBAL", "https://www.ancient-origins.net/rss.xml"),
        ("Google News India Archaeology", "IN", "https://news.google.com/rss/search?q=India+archaeology+OR+ASI+excavation+OR+ancient+discovery+India+when:14d&hl=en-IN&gl=IN&ceid=IN:en"),
        ("Google News Ancient Discovery", "GLOBAL", "https://news.google.com/rss/search?q=archaeologists+discover+OR+ancient+mystery+unearthed+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
    "cricket_sports": [
        ("ESPNcricinfo", "IN", "https://www.espncricinfo.com/rss/content/story/feeds/0.xml"),
        ("NDTV Sports Cricket", "IN", "https://feeds.feedburner.com/ndtvsports-cricket"),
        ("Times of India Cricket", "IN", "https://timesofindia.indiatimes.com/rssfeeds/54829575.cms"),
        ("Indian Express Sports", "IN", "https://indianexpress.com/section/sports/cricket/feed/"),
        ("BBC Cricket", "GLOBAL", "https://feeds.bbci.co.uk/sport/cricket/rss.xml"),
        ("Google News Indian Cricket", "IN", "https://news.google.com/rss/search?q=BCCI+OR+IPL+OR+Indian+cricket+team+when:2d&hl=en-IN&gl=IN&ceid=IN:en"),
    ],
}


def total_feed_count() -> int:
    return sum(len(v) for v in INTEL_FEEDS.values())
