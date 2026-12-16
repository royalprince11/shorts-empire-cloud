"""Shot-specific editorial photography and generative scene sourcing."""
from typing import Tuple, Set
import base64
import hashlib
import io
import itertools
import json
import logging
import os
import re
import shutil
import tempfile
import time
import uuid
import subprocess
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError, wait as cf_wait
from html.parser import HTMLParser
from pathlib import Path
from threading import Lock, Semaphore
from typing import Any, Dict, List, Optional
from urllib.parse import quote, unquote, urljoin, urlsplit, parse_qs
import xml.etree.ElementTree as ET

import httpx
from PIL import Image, ImageFilter, ImageOps, ImageStat
from app.config import BASE_DIR
from app.core.research_engine import load_studio_env
from app.core.trend_radar import _fetch_public

load_studio_env()

_HINGLISH_STOP = {
    "aaj", "aajkal", "aap", "aapki", "aapka", "aapko", "kya", "hai", "hain", "tha", "thi", "the",
    "ki", "ka", "ke", "ko", "se", "mein", "me", "par", "pe", "beech", "dekhte", "hue", "toh", "to",
    "phir", "purane", "tarah", "poori", "kar", "karne", "sakta", "sakti", "chuki", "chuka", "rahi",
    "raha", "rahe", "isi", "is", "yeh", "ye", "woh", "wo", "bhi", "ab", "bahut", "lekin", "magar",
    "kyunki", "jaise", "jisse", "taaki", "ya", "aur", "nahi", "karenge", "lenge", "liye", "apne",
    "hota", "hoti", "hote", "diya", "diye", "kiye", "kiya", "mil", "sake", "khaas", "taur",
}

_GENERIC_CTA_PHRASES = (
    "your prediction", "your choice", "your opinion", "your security", "your view",
    "what do you think", "comment below", "tell us", "which one", "submit prediction",
    "vote now", "who will win", "final verdict", "your take",
)

def _sanitize_cloud_visual_query(query: str, fallback_topic: str = "") -> str:
    q = re.sub(r"(?:\s*[-\u2013\u2014:]\s*)?\bshot\s*\d+\b", "", str(query or ""), flags=re.I).strip()
    q_low = q.lower()
    topic_words = [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", str(fallback_topic or "")) if len(w) > 2 and w.lower() not in _HINGLISH_STOP]
    # Generic CTA / audience-question beats pull random quiz/app screenshots -> force editorial topic photo
    if any(p in q_low for p in _GENERIC_CTA_PHRASES) or len(q_low) < 4:
        if topic_words:
            return " ".join(topic_words[:5]) + " editorial photo"
    words = [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", q) if w.lower() not in _HINGLISH_STOP]
    if len(words) < 2 or (q and len(words) < max(2, len(q.split()) * 0.45)):
        merged = list(dict.fromkeys(words + topic_words[:5]))
        if merged:
            return " ".join(merged[:6])
    return " ".join(words[:7]) if words else (fallback_topic or q)

log = logging.getLogger(__name__)
CACHE_DIR = Path(tempfile.gettempdir()) / "empire_studio_ephemeral_media"
_REMBG_LOCK = Lock()
_LOCAL_REMBG_SESSION: Any = None
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
WIKI_HEADERS = {"User-Agent": "EmpireStudioResearch/1.0 (documentary sourcing; python-httpx)"}
FLUX_URL = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell"
_FLUX_SLOTS = Semaphore(3)
STOCK = re.compile(
    r"shutterstock|getty[\s.-]*images|istock(?:photo)?|alamy|dreamstime|123rf|depositphotos|bigstockphoto|"
    r"vecteezy|stock\.adobe|adobestock|canva\.com|pngtree|freepik",
    re.I,
)
DOMAIN_BLOCK = re.compile(
    r"(?:billboard\.com|tmz\.com|people\.com|rollingstone\.com|variety\.com|imdb\.com|pinterest\.com"
    r"|rottentomatoes|watch\.plex|plex\.tv|themoviedb|tmdb|netflix|fandom\.com|tvguide|letterboxd"
    r"|metacritic|webtvdownload|alchetron|justwatch|hotstar|primevideo"
    r"|zigwheels\.com|cardekho\.com|bikewale\.com|autocarindia\.com"
    r"|canva\.com|pngtree\.com|vecteezy\.com|shutterstock\.com|gettyimages\.|alamy\.com|istockphoto\.com"
    r"|dreamstime\.com|depositphotos\.com|bigstockphoto\.com|123rf\.com|freepik\.com"
    r"|getdrawings\.com|guideoftheworld\.com|worldmap\d*\.com|vectorstock\.com|clipart-library|all-free-download"
    r"|amazon\.|flipkart\.|ebay\.|walmart\.com|alibaba\.com|aliexpress\.|etsy\.com|snapdeal\.com"
    r"|indiamart\.com|imimg\.com|justdial\.com|meesho\.com|myntra\.com|ajio\.com|nykaa\.com|croma\.com|tatacliq\.com|jiomart\.com"
    r"|media-amazon\.com|ssl-images-amazon\.com|rukminim\d*\.flixcart\.com"
    r"|aisportsreport\.|ogapatapata\.|wastefreeholidays\.|i\.ytimg\.com|ytimg\.com"
    r"|slideshare\.net|slidesharecdn\.com|betaseries\.com|speakerdeck\.com|scribd\.com"
    r"|pbs\.twimg\.com/media|twitter\.com/.+/status|x\.com/.+/status"
    r"|freepngimg|pngwing|pngegg|cleanpng|kindpng|clipart"
    r"|coat[_-]?of[_-]?arms|emblem|heraldry|seal[_-]?of|\.svg(?:\?|$))",
    re.I,
)
JUNK_MEDIA_RE = re.compile(
    r"\b(?:seasons?|episodes?|netflix|posters?|cast|trailers?|visa|sunflowers?|gears?)\b"
    r"|depositphotos(?:\.com)?|dreamstime(?:\.com)?|bigstockphoto(?:\.com)?|123rf(?:\.com)?|alamy(?:\.com)?|gettyimages|istockphoto|shutterstock"
    r"|slideshare(?:\.net)?|slidesharecdn|betaseries(?:\.com)?|speakerdeck|scribd"
    r"|tweet[\s_-]*screenshot|college[\s_-]*ppt|lecture[\s_-]*slides?|text[\s_-]*table"
    r"|road[\s_-]*map|flow[\s_-]*chart|cheat[\s_-]*sheet|table[\s_-]*of[\s_-]*contents|slide[\s_-]*deck|presentation[\s_-]*slide|powerpoint"
    r"|stockcake\.com[^\s]*(?:watermark|text|quote|banner|chart|infographic|template|meme|slide|_s\.|_xs\.|mini)"
    r"|stockcake[^\s]*text"
    r"|reallygreatsite|lorem[\s_-]*ipsum|your[\s_-]*text[\s_-]*here|sample[\s_-]*text|mock[\s_-]*up"
    r"|credit[\s_-]*cards?|wood[\s_-]*textures?|thumbs?[\s_-]*up|stock[\s_-]*photos?"
    r"|political[\s_-]*map|united[\s_-]*states[\s_-]*map|state[\s_-]*names[\s_-]*and[\s_-]*capitals"
    r"|souvenir|miniature[\s_-]*bat|toy[\s_-]*bat|plastic[\s_-]*bat|signed[\s_-]*mini|buy[\s_-]*online|price[\s_-]*in[\s_-]*india",
    re.I,
)


def is_junk_media(url: str, meta_blob: str = "") -> bool:
    """Centralized ban check covering Canva, Pngtree, Vecteezy, watermarked stock, and Lorem Ipsum templates."""
    # STRICT_JUNK_GUARD_V2: Hard-block school slides, cartoons, clipart, watermarks & sponsor charts
    # STEP2_BOOK_PDF_GUARD: Block book covers, PDF pages, ResearchGate/SlideShare charts & ebook listings
    _book_pdf_terms = (
        "media-amazon.com", "m.media-amazon", "images-amazon.com", "goodreads.com",
        "books.google", "slideshare", "scribd.com", "researchgate.net", "academia.edu",
        "issuu.com", "studocu.com", "coursehero.com", "pdfcoffee", "docplayer",
        "book cover", "book-cover", "bookcover", "ebook", "paperback", "hardcover",
        "isbn", "pdf page", "whitepaper", "datasheet", "bar chart", "pie chart",
        "line graph", "scatter plot", "histogram", "excel chart", "annual report pdf", "citizen watch", "citizen eco-drive", "wristwatch", "timepiece", "podcast studio", "reaction video", "talking head", "prana air", "aqi.in", "before and after", "shanghai 1987", "infographic", "promotional banner", "flyer", "advertisement",
    )
    _u_low = str(url or "").lower()
    _m_low = str(meta_blob or "").lower()
    if any(t in _u_low or t in _m_low for t in _book_pdf_terms):
        return True
    _j_hay = f"{url or ''} {meta_blob or ''}".lower()
    _hard_ban = (
        "vedantu", "byjus", "unacademy", "toppr", "brainly", "testbook", "physicswallah", "pw.live",
        "slideshare", "scribd", "chegg", "cartoon", "clipart", "coloring", "drawing", "meme",
        "shutterstock", "istockphoto", "dreamstime", "alamy", "123rf", "vecteezy", "freepik",
        "title sponsor", "sponsor list", "donkey cartoon", "clip-art", "stock-vector", "vectorstock", "asianetnews", "shocked face", "reaction face", "clickbait", "hqdefault", "mqdefault", "meme-template", "global ai market", "market size chart", "infographic-template", "statista", "grandviewresearch", "pleading", "euronews", "whatsthebigdata", "template.net", "signwell", "public-notice", "rental-agreement", "rental agreement", "lease-agreement", "virginia beach", "runpeak", "sports yaari", "sportsyaari", "royal challenge", "superchat", "presidential debate", "democratic debate", "band practice", "copyright notice", "legal-notice-template", "sample-notice", "word-template", "pdf-template", "form-template", "cnn.com", "demdebate",  "indexbox", "tradingview", "macrotrends", "visualcapitalist", "bls.gov", "chartr", "infogram", "datawrapper", "slidesgo", "prezi", "market-share-chart", "bar-chart", "pie-chart", "stock-chart",  "election-calendar", "election calendar", "primaries", "news24", "news 24", "u news", "breaking-news-banner", "tv-studio", "7 baje", "17 khabrein",  "paper-template", "spreadsheet", "excel", "worksheet", "lyrics", "karaoke", "landing-page", "work anywhere", "stay secure", "slideshare", "scribd", "clipart", "infographic", "ppt", "powerpoint", "canva.com", "freepik", "shutterstock", "istockphoto", "alamy", "dreamstime", "123rf", "gettyimages", "depositphotos", "vecteezy", "pinterest", 
    )
    if any(_b in _j_hay for _b in _hard_ban):
        return True
    u = unquote(str(url or ""))
    combined = f"{u} {meta_blob or ''}"
    return bool(
        not u.startswith(("http://", "https://"))
        or STOCK.search(combined)
        or DOMAIN_BLOCK.search(u)
        or DOMAIN_BLOCK.search(meta_blob or "")
        or JUNK_MEDIA_RE.search(combined)
    )
OBJECT_NOISE_RE = re.compile(
    r"\b(?:clock[\s_-]*face|clocks?|watch(?:es)?|braun|lamps?|ceilings?|fluorescents?|tubelights?|chandeliers?|bulbs?|furniture|chairs?|tables?)\b",
    re.I,
)
GENERIC_VISUAL_NOISE = set(
    "effect effects dark human power control story stories mind history fact facts abstract concept "
    "dramatic moody intense psychological psychology emotion feeling scene closeup close wide portrait "
    "face faces door doors room wall light lights shadow shadows man woman person people building object "
    "scrutiny restriction restrictions gain gains access official breaking latest update updates report reports "
    "amid despite over under into through while during after before between among against around about "
    "impact issue issues matter case part way form type list link page process result continued".split()
)
HEADLINE_STOP = set(
    "as to for of in on by at is are was were be been being have has had do does did will would could should "
    "may might must can how why what when where which who whom whose new big top high low major minor "
    "full real true false say says said claim claims claimed warn warns warned look looks looking".split()
)


def _has_conflicting_matchup(blob: str, expected_text: str) -> bool:
    """Rejects unrelated sports rivalries or off-topic foreign countries/leaders absent from the expected topic/shot."""
    b_low = (blob or "").casefold()
    exp_low = (expected_text or "").casefold()
    conflicts = (
        (r"\b(?:ind\s*vs\s*pak|pak\s*vs\s*ind|india\s*vs\.?\s*pakistan|pakistan\s*vs\.?\s*india)\b", ("india", "pakistan", "pak")),
        (r"\b(?:ind\s*vs\s*aus|aus\s*vs\s*ind|india\s*vs\.?\s*australia)\b", ("india", "australia", "aus")),
        (r"\b(?:ashes|eng\s*vs\s*aus|england\s*vs\.?\s*australia)\b", ("ashes", "england", "australia")),
        (r"\b(?:north\s*korea|north\s*korean|pyongyang|kim\s*jong|dprk)\b", ("north korea", "korean", "pyongyang", "kim jong", "dprk")),
        (r"\b(?:erdogan|erdo\u011fan|ankara|turkiye|turkey|turkish)\b", ("erdogan", "turkey", "turkiye", "turkish", "ankara")),
        (r"\b(?:zelensky|ukraine|ukrainian|kyiv|kiev|kharkiv)\b", ("ukraine", "ukrainian", "zelensky", "kyiv", "kiev")),
        (r"\b(?:netanyahu|gaza|hamas|hezbollah|idf|tel\s*aviv)\b", ("israel", "gaza", "hamas", "hezbollah", "netanyahu", "idf")),
        (r"\b(?:khamenei|tehran)\b", ("iran", "tehran", "khamenei")),
    )
    for rx, req_words in conflicts:
        if re.search(rx, b_low, re.I) and not any(w in exp_low for w in req_words):
            return True
    return False


def _has_unrequested_object(blob: str, requested_text: str) -> bool:
    """Reject inanimate object filler (clocks, lamps, ceiling lights, etc.) unless explicitly requested."""
    if not blob:
        return False
    req_low = (requested_text or "").casefold()
    for match in OBJECT_NOISE_RE.finditer(blob):
        tok = match.group(0).casefold().rstrip("s")
        # Allow if the base token appears in the shot's own query/subject
        if tok and tok not in req_low:
            return True
    if re.search(
        r"\b(?:state[\s_-]*bank|sbi[\s_-]*(?:bank|branch|building|hq|logo|headquarters)|hdfc[\s_-]*bank|icici[\s_-]*bank|"
        r"axis[\s_-]*bank|pnb[\s_-]*bank|canara[\s_-]*bank|bank[\s_-]*of[\s_-]*india|bank[\s_-]*building)\b",
        blob,
        re.I,
    ) and not re.search(r"\b(?:sbi|state\s+bank|hdfc|icici|axis|pnb|canara|rbi|bank|banking|atm|branch)\b", req_low, re.I):
        return True
    if re.search(
        r"(?:/logos?/|\b(?:company|brand|agency|corporate|official)[\s_-]*logo\b|\b(?:emblem|crest|insignia|wordmark|monogram|favicon)\b)",
        blob,
        re.I,
    ) and not re.search(r"\b(?:logo|emblem|brand\s*mark)\b", req_low, re.I):
        return True
    return False
STRICT_NEGATIVE_TERMS = (
    "chart", "pie", "graph", "diagram", "sublimation", "chemistry", "molecule",
    "screenshot", "screengrab", "screen shot", "lockscreen", "android", "mobile app", "phone screen",
    "live score app", "whatsapp", "twitter post", "icon", "logo", "blank", "worksheet",
    "fashion", "runway", "bikini", "selfie", "cartoon", "clipart",
    "season", "episode", "netflix", "poster", "trailer", "credit card", "visa",
    "wood texture", "thumbs up", "stock photo", "souvenir", "toy bat", "miniature",
    "movie poster", "film still", "theatrical poster", "bollywood", "bookmyshow",
    "impawards", "boxoffice", "filmibeat", "koimoi", "bollywoodhungama", "pinkvilla", "filmfare",
    "adivi sesh", "hotel mumbai", "major movie", "major film", "dev patel"
)
_STRICT_NEG_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in STRICT_NEGATIVE_TERMS) + r")\b",
    re.I,
)
BLOCK = re.compile(
    r"\b(?:logos?|emblems?|engravings?|cliparts?|caricatures?|watermarks?|storefronts?|illustrations?|wallpapers?|collages?|posters?|"
    r"screenshots?|screengrabs?|lockscreens?|android|phones?|smartphones?|mobile[\s_-]*apps?|ui|ux|icons?|diagrams?|blank|mockups?|interfaces?|wireframes?|"
    r"infographics?|blueprints?|drawings?|sketches?|souvenirs?|miniatures?|replicas?|movie|film[\s_-]*still|trailer|teaser|"
    r"sublimation|iodine|molecules?|chemistry|physics|biology|worksheets?|charts?|"
    r"pie|graphs?|graphics?|fashions?|runways?|bikinis?|selfies?|cartoons?)\b",
    re.I
)
STOP = set("the and from with photo news view close macro shot wide cinematic portrait image file jpg png jpeg images editorial red black night jersey match stadium cricket batting batsman player minister president aerial indian india closeup official city team".split())
_ERRORS = (httpx.HTTPError, ValueError, OSError, KeyError, IndexError, TypeError, AttributeError, Image.DecompressionBombError)
_FACE_CASCADES: Optional[List[Any]] = None
_FACE_LOCK = Lock()


def is_clear_human_portrait(image_path: Path) -> bool:
    """
    Smart Portrait Guard: runs fast OpenCV Haar cascade face detection and confirms a clear
    human face / upper-body portrait before allowing `rembg` foreground cutouts (`four_d_depth_scene`).
    Rejects buildings, landscapes, islands, objects, crowds, and standalone caps.
    """
    global _FACE_CASCADES
    src = Path(image_path) if image_path else None
    if not src or not src.is_file():
        return False
    try:
        import cv2
        import numpy as np

        with _FACE_LOCK:
            if _FACE_CASCADES is None:
                c_dir = Path(cv2.data.haarcascades)
                loaded = []
                for fname in (
                    "haarcascade_frontalface_default.xml",
                    "haarcascade_frontalface_alt2.xml",
                    "haarcascade_profileface.xml",
                ):
                    p = c_dir / fname
                    if p.is_file():
                        clf = cv2.CascadeClassifier(str(p))
                        if not clf.empty():
                            loaded.append(clf)
                _FACE_CASCADES = loaded
            cascades = _FACE_CASCADES or []

        if not cascades:
            return False

        raw_bytes = np.fromfile(str(src), dtype=np.uint8)
        bgr = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            return False
        h, w = bgr.shape[:2]
        if w < 120 or h < 120:
            return False
        scale = min(1.0, 640.0 / max(w, h))
        if scale < 1.0:
            bgr = cv2.resize(bgr, (int(round(w * scale)), int(round(h * scale))), interpolation=cv2.INTER_AREA)
            h, w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        min_side = max(36, int(min(w, h) * 0.09))

        for clf in cascades[:2]:
            faces = clf.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(min_side, min_side))
            if faces is not None and len(faces) > 0:
                for (fx, fy, fw, fh) in faces:
                    area_ratio = (fw * fh) / float(max(1, w * h))
                    if fw >= 0.09 * w and fh >= 0.09 * h and 0.008 <= area_ratio <= 0.65:
                        return True
        if len(cascades) >= 3:
            p_faces = cascades[2].detectMultiScale(gray, scaleFactor=1.14, minNeighbors=6, minSize=(min_side, min_side))
            if p_faces is not None and len(p_faces) > 0:
                for (fx, fy, fw, fh) in p_faces:
                    area_ratio = (fw * fh) / float(max(1, w * h))
                    if fw >= 0.10 * w and fh >= 0.10 * h and 0.01 <= area_ratio <= 0.60:
                        return True
        return False
    except Exception as exc:
        log.debug("[PortraitGuard] Face cascade check skipped (%s)", exc)
        return False

NICHE_THEMATIC_QUERIES = {
    "dark psychology": [
        "human shadow silhouette mystery dark moody portrait",
        "human brain mind consciousness dramatic lighting",
        "chess board pieces strategy dark moody cinematic",
        "person thinking shadow dramatic portrait cinematic",
        "vintage clock ticking passage of time dark moody",
        "mysterious crowd silhouette noir cinematic",
    ],
    "psychology": [
        "human mind thought consciousness psychology portrait",
        "silhouette brain neural network conceptual dark",
        "thoughtful person dramatic lighting moody cinematic",
        "human face emotion expressive portrait dramatic lighting",
    ],
    "ai": [
        "artificial intelligence neural network glowing blue cinematic",
        "quantum computing processor hardware chip macro",
        "robotic technology artificial intelligence cybernetic",
        "datacenter server rack blinking lights dark moody",
    ],
    "tech": [
        "modern high tech computer laboratory dark blue glowing",
        "futuristic circuit board microchip macro detail",
        "software developer terminal dark mode cinematic",
    ],
    "space": [
        "deep space galaxy nebula hubble telescope photograph",
        "night sky milky way stars observatory astrophotography",
        "planet surface space exploration cinematic orbit",
    ],
    "science": [
        "scientific laboratory glassware research microscope dark",
        "dna double helix molecular structure scientific macro",
        "astronomy telescope observatory dome night sky",
    ],
    "finance": [
        "bank vault heavy steel door security finance",
        "stock market trading chart screen terminal numbers",
        "currency banknotes money cash global banking finance",
        "modern corporate skyscraper glass tower architecture",
    ],
    "business": [
        "corporate boardroom meeting glass office skyscraper",
        "handshake business deal corporate executive silhouette",
        "financial graph documents desk dark moody office",
    ],
    "cricket": [
        "cricket stadium night match floodlights crowd panorama",
        "cricket pitch turf wicket stumps leather ball grass",
        "cricket batsman batting stance match action",
        "cricket leather ball seam closeup macro",
    ],
    "sports": [
        "athletic stadium floodlights night arena sports panorama",
        "athletes on field running action dramatic sports",
    ],
    "geopolitics": [
        "united nations general assembly hall flags diplomats",
        "parliament government building national capital architecture",
        "global world map diplomacy summit meeting",
    ],
}


def get_thematic_queries_for_niche(niche: str) -> list:
    niche_low = (niche or "").casefold()
    for key, q_list in NICHE_THEMATIC_QUERIES.items():
        if key in niche_low:
            return q_list
    return NICHE_THEMATIC_QUERIES.get("dark psychology", [])



def terms(text):
    return set(re.findall(r"[^\W_]{2,}", str(text).casefold())) - STOP


def is_disambiguated(query: str, subject: str, info: str, title: str, url: str) -> bool:
    """
    Enforces strict entity disambiguation.
    If query/subject references a stadium, venue, or cricket pitch,
    strictly rejects politician portraits, speeches, and rallies (e.g. PM Narendra Modi).
    """
    combined = f"{query} {subject}".casefold()
    target = f"{info} {title} {url}".casefold()
    stadium_keywords = ("stadium", "ground", "arena", "pitch", "cricket", "ipl", "match")

    if any(k in combined for k in stadium_keywords):
        politician_clues = (
            "prime minister", "pm modi", "narendra modi speech", "modi address",
            "modi rally", "portrait of narendra modi", "modi visits", "modi arrives",
            "modi waving", "modi biography", "narendra modi (politician)"
        )
        has_venue = any(k in target for k in ("stadium", "ground", "arena", "cricket", "pitch"))
        if any(p in target for p in politician_clues) and not has_venue:
            return False
        if "narendra modi" in target and not has_venue and any(w in target for w in ("portrait", "official photo", "profile", "politician", "leader")):
            return False
    return True


def relevant(title, query):
    q = terms(query)
    title_low = str(title).casefold()
    if _STRICT_NEG_RE.search(title_low):
        return False
    return bool(q and (q & terms(title)) and not BLOCK.search(title) and not STOCK.search(title))


def _check_sharpness_laplacian(im: Image.Image) -> float:
    """Computes global & tiled Laplacian variance (handles shallow bokeh while rejecting blurry mush)."""
    try:
        import cv2
        import numpy as np
        arr = np.asarray(im.convert("L"))
        h, w = arr.shape
        scale = min(1.0, 960.0 / max(1, max(w, h)))
        if scale < 1.0:
            arr = cv2.resize(arr, (max(64, int(w * scale)), max(64, int(h * scale))), interpolation=cv2.INTER_AREA)
        lap = cv2.Laplacian(arr, cv2.CV_64F)
        global_var = float(lap.var())
        th, tw = max(16, arr.shape[0] // 4), max(16, arr.shape[1] // 4)
        max_tile = max(
            float(lap[r * th:(r + 1) * th, c * tw:(c + 1) * tw].var())
            for r in range(4) for c in range(4)
        )
        return max(global_var, max_tile * 0.65)
    except Exception:
        gray = im.convert("L")
        gray.thumbnail((480, 480))
        edges = gray.filter(ImageFilter.FIND_EDGES)
        std = ImageStat.Stat(edges.crop((1, 1, edges.width - 1, edges.height - 1))).stddev[0]
        return float(std * std)


def compute_smart_focal_point(im: Image.Image) -> Dict[str, Any]:
    """
    Lightweight subject/face focal-point detector (OpenCV Haar face cascade + gradient saliency fallback).
    Returns normalized focal coordinates (0..1) biased to keep faces/heads intact and CSS `objectPosition`.
    """
    w_orig, h_orig = im.size
    fx, fy, has_face = 0.5, 0.36, False
    try:
        import cv2
        import numpy as np
        rgb = np.asarray(im.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        scale = min(1.0, 480.0 / max(1, max(w_orig, h_orig)))
        if scale < 1.0:
            gray_s = cv2.resize(gray, (max(32, int(w_orig * scale)), max(32, int(h_orig * scale))), interpolation=cv2.INTER_AREA)
        else:
            gray_s = gray
        sh, sw = gray_s.shape

        faces = []
        for cname in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
            cpath = os.path.join(cv2.data.haarcascades, cname)
            if os.path.isfile(cpath):
                clf = cv2.CascadeClassifier(cpath)
                det = clf.detectMultiScale(gray_s, scaleFactor=1.12, minNeighbors=4, minSize=(max(18, sw // 18), max(18, sh // 18)))
                if len(det) > 0:
                    faces.extend(det.tolist())
        if faces:
            has_face = True
            # Prefer prominent largest face(s) and keep eyes/head comfortably below top edge
            x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
            fx = (x + 0.5 * fw) / max(1.0, float(sw))
            fy = (y + 0.38 * fh) / max(1.0, float(sh))
        else:
            gx = cv2.Sobel(gray_s, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(gray_s, cv2.CV_32F, 0, 1, ksize=3)
            mag = cv2.magnitude(gx, gy)
            # Mild center/upper-third prior so flat borders don't hijack saliency
            yy, xx = np.mgrid[0:sh, 0:sw]
            prior = np.exp(-(((xx / max(1, sw) - 0.5) ** 2) / 0.18 + ((yy / max(1, sh) - 0.42) ** 2) / 0.18))
            weighted = mag * (0.35 + 0.65 * prior)
            total = float(weighted.sum())
            if total > 1e-3:
                fx = float((weighted * xx).sum() / total) / max(1.0, float(sw))
                fy = float((weighted * yy).sum() / total) / max(1.0, float(sh))
    except Exception:
        pass

    fx = max(0.18, min(0.82, fx))
    fy = max(0.15, min(0.72, fy))
    return {
        "focal_x": round(fx, 4),
        "focal_y": round(fy, 4),
        "has_face": has_face,
        "object_position": f"{round(fx * 100.0, 1)}% {round(fy * 100.0, 1)}%",
    }


def analyze_image_framing(path_or_im: Any) -> Dict[str, Any]:
    """Inspects an image path or PIL Image and returns exact dimensions, aspect ratio flag, and smart focal point."""
    def _from_im(im_obj: Image.Image) -> Dict[str, Any]:
        w, h = im_obj.size
        focal = compute_smart_focal_point(im_obj)
        return {
            "width": w,
            "height": h,
            "aspect_ratio": round(w / max(1, h), 4),
            "is_landscape": (w / max(1, h)) > 1.15,
            **focal,
        }

    if isinstance(path_or_im, Image.Image):
        return _from_im(path_or_im)
    with Image.open(path_or_im) as opened:
        rgb = ImageOps.exif_transpose(opened).convert("RGB")
        return _from_im(rgb)


def _quality(im, min_width: int = 640):
    if im.width < min_width or im.height < 360 or im.width * im.height > 45_000_000:
        raise ValueError(f"Image resolution too low or oversized: {im.size}")
    # Reject tall mobile phone UI screenshots (extreme tall narrow strips)
    if (im.height / max(1, im.width)) > 2.25 and im.width < 900:
        raise ValueError(f"Tall mobile screenshot aspect rejected: {im.size}")
    gray = im.convert("L")
    stats = ImageStat.Stat(gray)
    if stats.mean[0] < 20 or stats.stddev[0] < 8:
        raise ValueError("Dark or blank image")
    # STEP2_BOOK_PDF_GUARD: Reject bright white PDF/chart/document/blog screenshots (>66% near-white)
    try:
        _rgb_s = im.convert("RGB").resize((96, 96))
        _px = list(_rgb_s.getdata())
        _white_cnt = sum(1 for r, g, b in _px if r >= 236 and g >= 236 and b >= 236)
        if (_white_cnt / float(len(_px))) >= 0.66:
            raise ValueError(f"White PDF/chart/document page rejected (white={_white_cnt/len(_px):.2f})")
    except ValueError:
        raise
    except Exception:
        pass
    # Reject centered graphic/agency logos pasted onto flat uniform solid borders
    try:
        import numpy as np
        sm = np.asarray(gray.resize((96, 96), Image.Resampling.BILINEAR), dtype=np.int16)
        corners = [int(sm[2, 2]), int(sm[2, -3]), int(sm[-3, 2]), int(sm[-3, -3])]
        if max(corners) - min(corners) <= 8:
            c_val = sum(corners) / 4.0
            perimeter = np.concatenate([sm[:6, :].ravel(), sm[-6:, :].ravel(), sm[:, :6].ravel(), sm[:, -6:].ravel()])
            flat_ratio = float(np.mean(np.abs(perimeter - c_val) <= 6.0))
            if flat_ratio >= 0.86 and (c_val >= 235.0 or c_val <= 20.0):
                raise ValueError(f"Flat bordered logo/seal canvas rejected (flat={flat_ratio:.2f})")
    except ValueError:
        raise
    except Exception:
        pass
    sharpness = _check_sharpness_laplacian(im)
    if sharpness < 42.0:
        raise ValueError(f"Blurry/pixelated image rejected (sharpness={sharpness:.1f})")


def _save(content, dest_dir: Optional[Path] = None):
    """Validates resolution/sharpness and saves image preserving natural aspect ratio (never blind 9:16 crop)."""
    target_dir = Path(dest_dir) if dest_dir else CACHE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(content)) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGB")
        _quality(im, min_width=640)
        if max(im.size) > 1920:
            im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
        path = target_dir / f"{uuid.uuid4().hex[:12]}_{hashlib.sha256(im.tobytes()).hexdigest()[:12]}.jpg"
        tmp = path.with_name(uuid.uuid4().hex + ".tmp")
        try:
            im.save(tmp, "JPEG", quality=92)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return path


def compute_dhash64(path, validate_quality: bool = False) -> int:
    """Computes perceptual 64-bit dHash (9x8 grayscale gradient hash) for global duplicate detection."""
    with Image.open(path) as im:
        if validate_quality:
            _quality(im)
        pixels = list(im.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    return sum(1 << (y * 8 + x) for y in range(8) for x in range(8) if pixels[y * 9 + x] > pixels[y * 9 + x + 1])


def _normalize_media_url(url: Any) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    p = urlsplit(raw)
    host = (p.hostname or "").lower().removeprefix("www.")
    base = f"{host}{p.path}".rstrip("/")
    qs = parse_qs(p.query)
    keep_keys = [f"{k}={qs[k][0]}" for k in ("v", "id", "t", "p") if qs.get(k)]
    suffix = f"?{'&'.join(keep_keys)}" if keep_keys else ""
    frag = f"#{p.fragment}" if (p.fragment and p.fragment.startswith("t=")) else ""
    return f"{base}{suffix}{frag}"


def fingerprint(path, validate_quality: bool = False):
    with Image.open(path) as im:
        if validate_quality:
            _quality(im)
        pixels = list(im.convert("L").resize((17, 16)).getdata())
    return sum(1 << (y * 16 + x) for y in range(16) for x in range(16) if pixels[y * 17 + x] > pixels[y * 17 + x + 1])


class _BingResults(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []

    def handle_starttag(self, tag, attrs):
        raw = dict(attrs).get("m")
        if tag == "a" and raw:
            try:
                row = json.loads(raw)
                if isinstance(row, dict) and row.get("murl"):
                    self.rows.append(dict(url=row["murl"], title=row.get("t") or row.get("desc") or "",
                                          source_url=row.get("purl") or ""))
            except ValueError:
                pass


def _publisher_from_url(url: str, fallback: str = "") -> str:
    host = (urlsplit(url or "").hostname or "").lower().removeprefix("www.")
    if fallback and fallback.strip() and "google" not in fallback.lower():
        return fallback.strip()
    return host or "Editorial Desk"


def _discover_live_article_urls(query: str, max_items: int = 8) -> List[Dict[str, str]]:
    """Discovers live publisher article URLs across Bing News RSS, DuckDuckGo (`ddgs`), and Google News RSS."""
    raw_q = (query or "").strip()
    if not raw_q:
        return []
    if raw_q.startswith(("http://", "https://")):
        host = (urlsplit(raw_q).hostname or "").lower().removeprefix("www.")
        return [{"url": raw_q, "title": "", "snippet": "", "publisher": host, "credit_domain": host}]

    found: List[Dict[str, str]] = []
    seen_urls: set[str] = set()
    lock = Lock()

    def _add(url: str, title: str = "", snippet: str = "", pub: str = "") -> None:
        u = (url or "").strip()
        if not u.startswith(("http://", "https://")) or is_junk_media(u):
            return
        host = (urlsplit(u).hostname or "").lower().removeprefix("www.")
        if not host or any(b in host for b in ("google.com", "gstatic.com", "youtube.com", "youtu.be", "bing.com")):
            return
        with lock:
            if u in seen_urls:
                return
            seen_urls.add(u)
            found.append({
                "url": u,
                "title": " ".join(re.sub(r"<[^>]+>", " ", title).split()),
                "snippet": " ".join(re.sub(r"<[^>]+>", " ", snippet).split())[:350],
                "publisher": pub.strip() or host,
                "credit_domain": host,
            })

    def _from_bing() -> None:
        try:
            r = httpx.get(
                "https://www.bing.com/news/search",
                params={"q": raw_q, "format": "rss"},
                headers=HEADERS,
                timeout=4.0,
                follow_redirects=True,
            )
            if r.status_code != 200:
                return
            for item in ET.fromstring(r.content).findall(".//item")[:8]:
                lnk = (item.findtext("link") or "").strip()
                if "bing.com" in (urlsplit(lnk).hostname or ""):
                    lnk = parse_qs(urlsplit(lnk).query).get("url", [lnk])[0]
                src_el = item.find("source")
                pub = (src_el.text if src_el is not None and src_el.text else "") or ""
                _add(lnk, item.findtext("title") or "", item.findtext("description") or "", pub)
        except Exception:
            pass

    def _from_ddgs() -> None:
        try:
            from ddgs import DDGS
            with DDGS(timeout=4) as ddgs:
                for row in (ddgs.news(raw_q, max_results=6) or []):
                    _add(
                        row.get("url") or row.get("link") or "",
                        row.get("title") or "",
                        row.get("body") or row.get("excerpt") or "",
                        row.get("source") or "",
                    )
                if len(found) < 4:
                    for row in (ddgs.text(f"{raw_q} news", max_results=5) or []):
                        _add(
                            row.get("href") or row.get("url") or "",
                            row.get("title") or "",
                            row.get("body") or "",
                            "",
                        )
        except Exception:
            pass

    def _from_google_rss() -> None:
        try:
            r = httpx.get(
                "https://news.google.com/rss/search",
                params={"q": raw_q, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
                headers=HEADERS,
                timeout=4.0,
                follow_redirects=True,
            )
            if r.status_code != 200:
                return
            for item in ET.fromstring(r.content).findall(".//item")[:6]:
                lnk = (item.findtext("link") or "").strip()
                src_el = item.find("source")
                pub = (src_el.text if src_el is not None and src_el.text else "") or ""
                # Follow redirect quickly when Google News wraps external URL; otherwise keep snippet context
                if lnk.startswith("https://news.google.com/"):
                    try:
                        head_r = httpx.head(lnk, headers=HEADERS, timeout=2.5, follow_redirects=True)
                        fin_u = str(head_r.url)
                        if "google.com" not in (urlsplit(fin_u).hostname or ""):
                            lnk = fin_u
                    except Exception:
                        pass
                _add(lnk, item.findtext("title") or "", item.findtext("description") or "", pub)
        except Exception:
            pass

    pool = ThreadPoolExecutor(max_workers=3)
    futs = [pool.submit(_from_ddgs), pool.submit(_from_bing), pool.submit(_from_google_rss)]
    try:
        cf_wait(futs, timeout=4.5)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return found[:max_items]


def _scrape_single_article_trafilatura(entry: Dict[str, str], timeout: float = 4.0) -> Optional[Dict[str, Any]]:
    """Fetches one publisher URL (strict 4s timeout) and extracts body + hero photos via trafilatura + BS4."""
    url = entry["url"]
    try:
        res = httpx.get(url, headers=HEADERS, timeout=min(4.0, float(timeout)), follow_redirects=True)
        if res.status_code >= 400 or not res.text:
            return None
        final_url = str(res.url)
        host = (urlsplit(final_url).hostname or "").lower().removeprefix("www.")
        if not host or any(b in host for b in ("google.com", "consent.google.com")) or is_junk_media(final_url):
            return None

        html = res.text[:450_000]
        text = ""
        pub_name = entry.get("publisher") or host
        title = entry.get("title") or ""
        photos: List[Dict[str, Any]] = []
        seen_img: set[str] = set()

        def _push_img(raw_src: str, alt: str = "", source_tag: str = "trafilatura_hero") -> None:
            if not raw_src:
                return
            abs_u = urljoin(final_url, str(raw_src).strip())
            if abs_u in seen_img or is_junk_media(abs_u, alt):
                return
            low = abs_u.lower()
            if any(k in low for k in ("/avatar", "favicon", "sprite", "1x1", "spacer", "badge", "logo.", "_logo", "-logo")):
                return
            seen_img.add(abs_u)
            photos.append({
                "url": abs_u,
                "title": title or alt or pub_name,
                "alt": alt or title,
                "caption": alt or title,
                "source_url": final_url,
                "source": source_tag,
                "publisher_name": pub_name,
                "credit_domain": host,
                "width": 1200,
                "height": 800,
            })

        try:
            import trafilatura
            meta = trafilatura.extract_metadata(html, default_url=final_url)
            if meta:
                if getattr(meta, "sitename", None):
                    pub_name = str(meta.sitename).strip() or pub_name
                if getattr(meta, "title", None) and not title:
                    title = str(meta.title).strip()
                if getattr(meta, "image", None):
                    _push_img(meta.image, title, "trafilatura_meta")
            extracted = trafilatura.extract(html, include_comments=False, include_tables=False, favor_precision=True)
            if extracted:
                text = " ".join(extracted.split())
        except Exception:
            pass

        soup = BeautifulSoup(html, "lxml")
        if not title:
            og_t = soup.find("meta", property="og:title")
            if og_t and og_t.get("content"):
                title = str(og_t["content"]).strip()
            elif soup.title and soup.title.string:
                title = soup.title.string.strip()

        for attr_k, attr_v in (("property", "og:image"), ("property", "og:image:secure_url"), ("name", "twitter:image"), ("name", "twitter:image:src")):
            tag = soup.find("meta", attrs={attr_k: attr_v})
            if tag and tag.get("content"):
                _push_img(tag["content"], title, f"editorial:{attr_v}")

        article_root = soup.find("article") or soup.find("main") or soup
        for img in article_root.find_all("img", limit=18):
            src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or img.get("data-original")
            if not src:
                continue
            w = img.get("width")
            h = img.get("height")
            if w and str(w).isdigit() and int(w) < 320:
                continue
            if h and str(h).isdigit() and int(h) < 220:
                continue
            _push_img(src, str(img.get("alt") or title), "editorial_article_img")
            if len(photos) >= 5:
                break

        if not text:
            for bad in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
                bad.decompose()
            paras = [p.get_text(" ", strip=True) for p in soup.find_all("p") if len(p.get_text(strip=True)) > 40]
            text = " ".join(paras[:14])

        if not text and not photos:
            return None
        return {
            "url": final_url,
            "title": title or entry.get("title") or host,
            "publisher_name": pub_name or host,
            "credit_domain": host,
            "summary": (text[:320] if text else entry.get("snippet", ""))[:320],
            "article_body": text[:2800],
            "article_images": photos[:5],
        }
    except Exception:
        return None


def extract_live_articles_and_photos(
    query: str,
    max_urls: int = 6,
    per_url_timeout: float = 4.0,
    max_images: int = 12,
) -> Dict[str, Any]:
    """
    Internet-wide multi-source live news + hero-image extractor (`ddgs` + Bing News + Google News RSS + `trafilatura`).
    Strictly caps each article fetch at 4.0s and blocks Canva, Pngtree, Vecteezy, watermarked stock, and Lorem Ipsum junk.
    """
    candidates = _discover_live_article_urls(query, max_items=max_urls + 2)
    articles: List[Dict[str, Any]] = []
    images: List[Dict[str, Any]] = []
    seen_img_urls: set[str] = set()

    if candidates:
        pool = ThreadPoolExecutor(max_workers=min(6, len(candidates)))
        futs = [pool.submit(_scrape_single_article_trafilatura, cand, min(4.0, float(per_url_timeout))) for cand in candidates[:max_urls]]
        try:
            for fut in as_completed(futs, timeout=min(8.0, per_url_timeout + 3.0)):
                try:
                    art = fut.result(timeout=0.1)
                    if art:
                        articles.append(art)
                        for im in art.get("article_images") or []:
                            u = im.get("url")
                            if u and u not in seen_img_urls:
                                seen_img_urls.add(u)
                                images.append(im)
                except Exception:
                    pass
        except TimeoutError:
            pass
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    return {
        "articles": articles,
        "images": images[:max_images],
        "candidates": candidates,
    }


def _records(provider, query, subject):
    def get(url, custom_headers=None, **params):
        res = httpx.get(url, params=params, headers=custom_headers or HEADERS, timeout=3.5, follow_redirects=True)
        res.raise_for_status()
        return res

    # Suppress TV/movie/poster stills on web image engines for documentary & psychology queries
    is_cinema_query = bool(re.search(r"\b(?:movie|film|cinema|bollywood|hollywood|web series|tv show|trailer)\b", f"{query} {subject}", re.I))
    neg_terms = "" if (is_cinema_query or "-netflix" in query.lower()) else " -netflix -series -season -movie -poster -cast"
    web_query = f"{query}{neg_terms}".strip()

    if provider == "Bing":
        doc = _BingResults()
        # Use Bing /images/async (bypasses SSR honeypot fallback while preserving high-res real photography)
        doc.feed(get("https://www.bing.com/images/async", q=web_query, first=1, count=20, mmasync=1, qft="+filterui:imagesize-large").text)
        yield from doc.rows
    elif provider == "DuckDuckGo":
        yielded = False
        try:
            from ddgs import DDGS
            with DDGS(timeout=4) as ddgs:
                for x in (ddgs.images(web_query, max_results=14) or []):
                    img_u = x.get("image")
                    src_u = x.get("url") or img_u or ""
                    ttl = x.get("title") or ""
                    if img_u and not is_junk_media(img_u, f"{ttl} {src_u}"):
                        yielded = True
                        yield dict(url=img_u, title=ttl, source_url=src_u)
        except Exception:
            pass
        if not yielded:
            page = get("https://duckduckgo.com/", q=web_query, iax="images", ia="images").text
            token = re.search(r"""["']?vqd["']?\s*[:=]\s*["']([^"']+)""", page)
            if token:
                for x in get("https://duckduckgo.com/i.js", q=web_query, vqd=token[1], o="json", l="us-en", f=",,,,,", p=1).json().get("results", []):
                    yield dict(url=x.get("image"), title=x.get("title", ""), source_url=x.get("url", ""))
    elif provider == "Google":
        try:
            page = get("https://www.google.com/search", q=web_query, tbm="isch").text
            matches = re.findall(r'\["(https?://[^"]+\.(?:jpg|jpeg|png|webp))",\s*(\d+),\s*(\d+)\]', page, re.I)
            for m_url, w, h in matches:
                if any(b in m_url.lower() for b in ("gstatic.com", "google.com", "favicon", "thumbnail", "ytimg.com")) or is_junk_media(m_url):
                    continue
                if int(w) >= 640 and int(h) >= 360:
                    yield dict(url=m_url, title="", source_url=m_url)
        except Exception:
            pass
    elif provider == "Wikipedia":
        req_text = f"{subject} {query}".strip()
        is_venue_query = any(k in req_text.casefold() for k in ("stadium", "ground", "arena", "pitch", "cricket"))
        wiki_q_terms = terms(req_text) - GENERIC_VISUAL_NOISE
        pages = get("https://en.wikipedia.org/w/api.php", custom_headers=WIKI_HEADERS, action="query", generator="search", gsrsearch=subject or query,
                    gsrlimit=6, prop="pageimages|info", inprop="url", piprop="thumbnail|name", pithumbsize=1080, format="json").json()
        for p in pages.get("query", {}).get("pages", {}).values():
            title_low = p["title"].casefold()
            if is_venue_query and not any(k in title_low for k in ("stadium", "ground", "arena", "cricket", "pitch")):
                continue
            title_concrete = terms(title_low) - GENERIC_VISUAL_NOISE
            if not wiki_q_terms or not (wiki_q_terms & title_concrete):
                continue
            thumb = p.get("thumbnail", {}).get("source")
            page_img = p.get("pageimage", "")
            cand_blob = f"{thumb or ''} {title_low} {page_img}"
            if (thumb and not is_junk_media(thumb, cand_blob) and not _has_unrequested_object(cand_blob, req_text)):
                yield dict(url=thumb, title=p["title"] + " " + page_img, source_url=p.get("fullurl"))
    elif provider == "Wikimedia":
        pages = get("https://commons.wikimedia.org/w/api.php", custom_headers=WIKI_HEADERS, action="query", generator="search", gsrsearch=query + " filetype:bitmap",
                    gsrnamespace=6, gsrlimit=10, prop="imageinfo", iiprop="url|mime|extmetadata", iiurlwidth=1400, format="json").json()
        for p in pages.get("query", {}).get("pages", {}).values():
            info = (p.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata", {})
            lic = meta.get("LicenseShortName", {}).get("value", "")
            title_text = p.get("title", "")
            desc_text = str(meta.get("ImageDescription", {}).get("value", ""))
            raw_img_url = info.get("thumburl") or info.get("url") or ""
            wiki_blob = f"{title_text} {desc_text}".casefold()
            if (_STRICT_NEG_RE.search(wiki_blob)
                or BLOCK.search(title_text) or BLOCK.search(desc_text)
                or is_junk_media(raw_img_url, wiki_blob)):
                continue
            if info.get("mime") in ("image/jpeg", "image/png", "image/webp") and re.fullmatch(r"public domain|CC0(?: 1.0)?|CC BY(?:-SA)? [1-4]\.0", lic, re.I):
                yield dict(url=raw_img_url, source_url=info.get("descriptionurl"), title=p["title"],
                           license=lic, attribution=re.sub("<[^>]*>", "", meta.get("Artist", {}).get("value", "")))
    elif provider == "NASA":
        for x in get("https://images-api.nasa.gov/search", q=subject or query, media_type="image").json().get("collection", {}).get("items", []):
            data = (x.get("data") or [{}])[0]
            if x.get("links"):
                yield dict(url=x["links"][0]["href"], title=data.get("title", ""), source_url=x.get("href"), attribution=data.get("center", "NASA"))


def _generated(content, model, dest_dir: Optional[Path] = None):
    path = _save(content, dest_dir=dest_dir)
    meta = analyze_image_framing(path)
    return dict(local_path=path, source_name="AI illustration", attribution=model, credit_domain=model.lower(), mime="image/jpeg", **meta)


def _detect_best_scene_window(video_path: Path, target_dur: float = 3.8) -> Tuple[float, float]:
    """Uses PySceneDetect (ContentDetector) to find an uncut continuous scene segment avoiding mid-cut transitions."""
    try:
        from scenedetect import ContentDetector, SceneManager, open_video
        video = open_video(str(video_path))
        dur_total = float(video.duration.get_seconds()) if video.duration else 0.0
        sm = SceneManager()
        sm.add_detector(ContentDetector(threshold=27.0, min_scene_len=15))
        sm.detect_scenes(video, show_progress=False)
        scenes = sm.get_scene_list()
        if scenes:
            # Prefer longest continuous interior scene >= 1.8s
            parsed = [(float(s[0].get_seconds()), float(s[1].get_seconds())) for s in scenes]
            valid = [seg for seg in parsed if (seg[1] - seg[0]) >= 1.8] or parsed
            best_s, best_e = max(valid, key=lambda seg: seg[1] - seg[0])
            pad_in = 0.12 if (best_e - best_s) > 2.2 else 0.0
            start_t = round(best_s + pad_in, 2)
            end_t = round(min(best_e - (0.10 if (best_e - best_s) > 2.2 else 0.0), start_t + target_dur), 2)
            if (end_t - start_t) >= 1.6:
                return start_t, end_t
        if dur_total > target_dur + 0.5:
            return 0.12, round(0.12 + target_dur, 2)
    except Exception as exc:
        log.debug("[PySceneDetect] fallback continuous trim: %s", exc)
    return 0.0, round(target_dur, 2)


def verify_image_matches_shot(
    image_path: Any,
    topic: str,
    subject: str = "",
    headline: str = "",
    query: str = "",
    visual_aesthetic: str = "",
    timeout_sec: float = 5.0,
    entity: str = "",
    context: str = "",
    year: str = "",
) -> Tuple[bool, str]:
    """
    Vision Verification Gate: shrinks image to <=384px JPEG and asks Flash Vision LLM (<=5.0s)
    whether it accurately depicts the expected person/subject without kitbag clutter, wrong athlete,
    phone UI screenshots, watermarks, or garbled AI text.
    """
    path = Path(image_path) if image_path else None
    if not path or not path.is_file():
        return False, "missing_image"
    gem_key = os.getenv("GEMINI_API_KEY", "").strip()
    nv_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not gem_key and not nv_key:
        return True, "vision_no_api_key"

    try:
        with Image.open(path) as im:
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            rgb.thumbnail((384, 384), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=82)
            b64_img = base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return False, "invalid_image_bytes"

    is_sports_topic = bool(re.search(r"\b(?:cricket|ipl|bcci|icc|match|stadium|football|soccer|athlete|olympics|tennis)\b", topic or "", re.I))
    sports_rule = (
        "(5) it depicts off-topic sports/cricket players, bats, jerseys, or stadiums when the Topic is about finance, tech, culture, medical, or general news; "
        if not is_sports_topic else ""
    )
    expected_ent = (entity or subject or topic).strip()
    prompt = (
        f"Verify this photo for a documentary shot.\n"
        f"Topic: {topic}\nLocked Entity/Person: {expected_ent}\nLocked Event/Context: {context or topic}\n"
        f"Locked Year/Era: {year or 'any relevant era'}\nShot Headline: {headline}\nSearch Intent: {query}\n"
        f"Target Aesthetic: {visual_aesthetic or 'real documentary scene'}\n"
        "Return strictly ONE JSON object: "
        "{\"match\": boolean, \"reason\": \"brief phrase\", \"is_wrong_person\": boolean, "
        "\"is_wrong_context_or_era\": boolean, \"is_kitbag_or_clutter\": boolean, \"is_bad_text_or_watermark\": boolean, "
        "\"is_infographic_or_listicle\": boolean, \"is_news_or_yt_thumbnail\": boolean, "
        "\"is_offtopic_sports\": boolean, \"is_movie_poster_or_film_still\": boolean, "
        "\"is_logo_or_unrelated_building\": boolean}.\n"
        "Set match=false if: "
        "(1) WRONG PERSON OR ENTITY: it depicts a different person than Locked Entity/Person; "
        "(2) WRONG EVENT/CONTEXT/JERSEY/ERA: e.g. wrong jersey/trophy (international World Cup jersey/trophy on a domestic league/IPL beat) or wrong era; "
        "(3) it shows a movie poster, theatrical poster, film still, college PPT / SlideShare presentation deck, dense unreadable roadmap or text table; "
        "(4) it is a Twitter/X screenshot showing reply/retweet/view counters (e.g. '736K'), News/YouTube thumbnail with giant text, or foreign TV app screenshot (betaseries); "
        "(5) it shows watermarks/logos (Getty/Shutterstock/Alamy/Depositphotos) or kit bag/merchandise clutter; "
        "(6) UNRELATED BUILDING OR PIXELATED LOGO: it shows a standalone flat/pixelated corporate/military logo, agency crest/seal (e.g. DRDO logo emblem), OR an unrelated bank building/branch/ATM (e.g. SBI bank building) when the shot is about defense, rockets, technology, or manufacturing; "
        "(7) UNREADABLE CHART / OLD GRAPH / WHITE BLOG SCREENSHOT: it is a dense unreadable chart with tiny labels, a plain white blog/article screenshot, or an outdated 2008-2020 graph on a 2025/2026 topic; "
        "(8) COMPLETELY UNRELATED FOREIGN/RANDOM SCENE: e.g. a random man outside a Western church or US labor slide for an Indian economy/society topic; "
        + sports_rule
    )
    t_budget = max(2.0, min(5.0, float(timeout_sec or 5.0)))

    def _parse_verdict(raw_txt: str) -> Optional[Tuple[bool, str]]:
        cleaned = re.sub(r"^```(?:json)?|```$", "", (raw_txt or "").strip(), flags=re.I).strip()
        m = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not m:
            return None
        obj = json.loads(m.group(0))
        ok = bool(obj.get("match", True))
        if (
            obj.get("is_wrong_person")
            or obj.get("is_wrong_context_or_era")
            or obj.get("is_kitbag_or_clutter")
            or obj.get("is_bad_text_or_watermark")
            or obj.get("is_infographic_or_listicle")
            or obj.get("is_news_or_yt_thumbnail")
            or (not is_sports_topic and obj.get("is_offtopic_sports"))
            or obj.get("is_movie_poster_or_film_still")
            or obj.get("is_logo_or_unrelated_building")
        ):
            ok = False
        reason = str(obj.get("reason") or ("verified" if ok else "vision_mismatch"))[:120]
        return ok, reason

    if gem_key:
        for model in ("gemini-2.5-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"):
            try:
                with httpx.Client(timeout=httpx.Timeout(t_budget, connect=2.5)) as client:
                    r = client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        headers={"x-goog-api-key": gem_key},
                        json={
                            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1, "maxOutputTokens": 180},
                            "contents": [{
                                "parts": [
                                    {"text": prompt},
                                    {"inlineData": {"mimeType": "image/jpeg", "data": b64_img}},
                                ]
                            }],
                        },
                    )
                    if r.status_code == 200:
                        parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                        txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                        parsed = _parse_verdict(txt)
                        if parsed is not None:
                            return parsed
            except Exception:
                continue

    if nv_key:
        try:
            with httpx.Client(timeout=httpx.Timeout(t_budget, connect=2.5)) as client:
                r = client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {nv_key}"},
                    json={
                        "model": "meta/llama-3.2-11b-vision-instruct",
                        "temperature": 0.1,
                        "max_tokens": 180,
                        "messages": [{
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}},
                            ],
                        }],
                    },
                )
                if r.status_code == 200:
                    msg_txt = (((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
                    parsed = _parse_verdict(msg_txt)
                    if parsed is not None:
                        return parsed
        except Exception:
            pass

    return True, "vision_skipped_timeout"


class RealMediaSourcer:
    @classmethod
    def get_api_status(cls):
        return {name: dict(status="ACTIVE" if name != "nvidia_flux" or os.getenv("NVIDIA_API_KEY") else "KEYS_NOT_SET",
                           tier="GENERATIVE" if name == "nvidia_flux" else ("VIDEO_BROLL" if name == "youtube_ytdlp" else "PHOTO_SEARCH"),
                           auth="BEARER_TOKEN" if name == "nvidia_flux" else "NONE_REQUIRED")
                for name in ("trafilatura_editorial", "ddgs_news", "youtube_ytdlp", "bing", "duckduckgo", "google_images", "wikipedia", "wikimedia_commons", "nasa_open_archive", "nvidia_flux")}

    @classmethod
    def _generate_flux_visual(cls, prompt, prefix="flux", dest_dir: Optional[Path] = None, topic: str = ""):
        """
        Generates crisp 9:16 2D flat editorial vector illustration whenever real photos are unavailable:
        1. NVIDIA NIM FLUX.1-schnell (fast 18s timeout)
        2. Gemini Imagen-3 fallback (16s timeout)
        3. Guaranteed zero-latency Local 2D Editorial Vector Renderer (<0.25s, zero text/watermark)
        """
        base_p = str(prompt or "").strip()
        if not base_p:
            return None
        style_cinema = (
            "cinematic ultra-detailed editorial photography, National Geographic documentary realism, "
            "rich vibrant colors, dramatic volumetric lighting, crisp depth of field, 9:16 vertical framing, "
            "clean borderless full-bleed photographic composition"
        )
        clean_prompt = base_p if "no watermark" in base_p.lower() else f"{base_p}, {style_cinema}"

        # 1. NVIDIA NIM FLUX.1-schnell (verified 9:16 schema — zero 422 seed/cfg_scale error)
        nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
        if nv_key:
            try:
                with _FLUX_SLOTS, httpx.Client(
                    timeout=httpx.Timeout(28.0, connect=8.0),
                    headers={"Authorization": "Bearer " + nv_key, "Accept": "application/json"},
                ) as client:
                    payload = {"prompt": clean_prompt, "width": 768, "height": 1344, "steps": 4}
                    r = client.post(FLUX_URL, json=payload)
                    if r.status_code != 200:
                        r = client.post(FLUX_URL, json={"prompt": clean_prompt})
                    if r.status_code == 200:
                        j = r.json()
                        arts = j.get("artifacts") or []
                        b64 = (arts[0].get("base64") if arts else None) or j.get("image") or (j.get("data", [{}])[0].get("b64_json") if j.get("data") else None)
                        reason = (arts[0].get("finishReason") if arts and isinstance(arts[0], dict) else j.get("finishReason")) or "SUCCESS"
                        raw_b = base64.b64decode(b64) if (b64 and reason != "CONTENT_FILTERED") else b""
                        if len(raw_b) >= 15000:
                            return _generated(raw_b, "NVIDIA FLUX 9:16", dest_dir=dest_dir)
            except Exception as exc:
                log.debug("[FLUX-NIM] Skipped cleanly: %s", exc)

        # 2. Gemini Imagen 3 fallback (16s timeout)
        g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        if g_key:
            try:
                with httpx.Client(timeout=16.0) as client:
                    r = client.post(
                        "https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict",
                        headers={"x-goog-api-key": g_key, "Content-Type": "application/json"},
                        json={"instances": [{"prompt": clean_prompt}], "parameters": {"sampleCount": 1, "aspectRatio": "9:16"}},
                    )
                    if r.status_code == 200:
                        preds = r.json().get("predictions") or []
                        b64 = preds[0].get("bytesBase64Encoded") if preds else None
                        if b64:
                            return _generated(base64.b64decode(b64), "Gemini Imagen 2D", dest_dir=dest_dir)
            except Exception as exc:
                log.debug("[Imagen] Skipped cleanly: %s", exc)

        # 3. Local 2D Editorial Vector Illustration (DISABLED in facttechz/ai_hacks Cinema 9:16 mode!)
        if (os.getenv("CONTENT_MODE") or "").strip().lower() in ("facttechz", "ai_hacks"):
            return None
        try:
            from app.core.illustration_2d import render_2d_editorial_illustration
            jpg_bytes = render_2d_editorial_illustration(base_p, topic=topic)
            if jpg_bytes:
                return _generated(jpg_bytes, "Local 2D Editorial", dest_dir=dest_dir)
        except Exception as exc:
            log.warning("[Local2D] Fallback error: %s", exc)

        return None
        flux_suffix = "cinematic documentary photography, dramatic lighting, ultra detailed, 9:16 vertical framing, strictly no text, no letters, no watermark"
        clean_prompt = base_p if "no watermark" in base_p.lower() else f"{base_p}, {flux_suffix}"

        # 1. NVIDIA NIM FLUX.1-schnell (Free tier via NVIDIA_API_KEY)
        nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
        if nv_key:
            try:
                with _FLUX_SLOTS, httpx.Client(
                    timeout=httpx.Timeout(55.0, connect=10.0),
                    headers={"Authorization": "Bearer " + nv_key, "Accept": "application/json"},
                ) as client:
                    payload = {"prompt": clean_prompt, "width": 768, "height": 1344, "steps": 4, "cfg_scale": 0, "seed": 0}
                    r = client.post(FLUX_URL, json=payload)
                    if r.status_code != 200:
                        r = client.post(FLUX_URL, json={"prompt": clean_prompt, "steps": 4})
                    if r.status_code == 200:
                        j = r.json()
                        arts = j.get("artifacts") or []
                        b64 = (arts[0].get("base64") if arts else None) or j.get("image") or (j.get("data", [{}])[0].get("b64_json") if j.get("data") else None)
                        if b64:
                            return _generated(base64.b64decode(b64), "NVIDIA FLUX.1-schnell", dest_dir=dest_dir)
            except Exception as exc:
                log.debug("[FLUX-NIM] Skipped cleanly: %s", exc)

        # 2. Gemini Imagen 3 / Flash-Image fallback (if GEMINI_API_KEY has quota)
        g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        if g_key:
            try:
                with httpx.Client(timeout=30.0) as client:
                    r = client.post(
                        "https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict",
                        headers={"x-goog-api-key": g_key, "Content-Type": "application/json"},
                        json={"instances": [{"prompt": clean_prompt}], "parameters": {"sampleCount": 1, "aspectRatio": "9:16"}},
                    )
                    if r.status_code == 200:
                        preds = r.json().get("predictions") or []
                        b64 = preds[0].get("bytesBase64Encoded") if preds else None
                        if b64:
                            return _generated(base64.b64decode(b64), "Gemini Imagen-3", dest_dir=dest_dir)
            except Exception as exc:
                log.debug("[Imagen] Skipped cleanly: %s", exc)

        return None

    @classmethod
    def generate_local_cutout(
        cls,
        image_path: Path,
        out_path: Optional[Path] = None,
        outline_px: int = 0,
        grayscale_subject: bool = False,
        require_portrait: bool = True,
    ) -> Optional[Path]:
        """
        Generates a transparent RGBA foreground cutout locally via `rembg` + `onnxruntime` CPU
        for 4D multi-layer parallax scenes (`four_d_depth_scene`) or paper cutouts.
        When `require_portrait=True`, strictly verifies OpenCV Haar human face detection first
        so `rembg` NEVER cuts up buildings, landscapes, islands, objects, or standalone caps.
        """
        src = Path(image_path) if image_path else None
        if not src or not src.is_file():
            return None
        if require_portrait and not is_clear_human_portrait(src):
            log.info("[PortraitGuard] Skipping rembg cutout for non-portrait image: %s", src.name)
            return None
        try:
            import numpy as np
            from rembg import new_session, remove

            global _LOCAL_REMBG_SESSION
            with _REMBG_LOCK:
                if _LOCAL_REMBG_SESSION is None:
                    try:
                        _LOCAL_REMBG_SESSION = new_session("u2net", providers=["CPUExecutionProvider"])
                    except Exception:
                        _LOCAL_REMBG_SESSION = new_session("u2netp", providers=["CPUExecutionProvider"])
                session = _LOCAL_REMBG_SESSION

            with Image.open(src) as opened:
                rgb = ImageOps.exif_transpose(opened).convert("RGBA")
                if max(rgb.size) > 1024:
                    rgb.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                cut_rgba = remove(rgb, session=session).convert("RGBA")

            alpha_arr = np.asarray(cut_rgba.getchannel("A"))
            fg_ratio = float((alpha_arr > 40).mean())
            if fg_ratio < 0.03 or fg_ratio > 0.97:
                # Subject segmentation failed or kept almost full solid rectangle
                return None

            if grayscale_subject:
                _, _, _, a_ch = cut_rgba.split()
                gray = ImageOps.autocontrast(cut_rgba.convert("L"), cutoff=1)
                cut_rgba = Image.merge("RGBA", (gray, gray, gray, a_ch))

            if outline_px > 0:
                pad = outline_px + 12
                cw, ch = cut_rgba.width + pad * 2, cut_rgba.height + pad * 2
                exp_a = Image.new("L", (cw, ch), 0)
                exp_a.paste(cut_rgba.getchannel("A"), (pad, pad))
                k = max(3, outline_px * 2 + 1)
                if k % 2 == 0:
                    k += 1
                mask = exp_a.filter(ImageFilter.MaxFilter(k)).point(lambda x: 255 if x > 90 else 0)
                out_canvas = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
                out_canvas.putalpha(mask)
                out_canvas.alpha_composite(cut_rgba, dest=(pad, pad))
                bbox = out_canvas.getbbox()
                cut_rgba = out_canvas.crop(bbox) if bbox else out_canvas

            dest_p = Path(out_path) if out_path else src.with_name(f"{src.stem}_cutout.png")
            dest_p.parent.mkdir(parents=True, exist_ok=True)
            cut_rgba.save(dest_p, format="PNG")
            return dest_p
        except Exception as exc:
            log.info("[rembg] local cutout skipped (%s)", exc)
            return None

    @classmethod
    def _download_and_cache(cls, url, prefix="media", dest_dir: Optional[Path] = None):
        try:
            final, raw, _ = _fetch_public(url, 20_000_000, HEADERS, 4.0)
            final_u = unquote(final)
            if not is_junk_media(final_u):
                return _save(raw, dest_dir=dest_dir)
        except _ERRORS:
            pass
        return None

    @classmethod
    def fetch_youtube_visuals(
        cls,
        topic: str,
        niche: str = "",
        max_items: int = 4,
        include_clip: bool = True,
        timeout_sec: float = 24.0,
        dest_dir: Optional[Path] = None,
    ) -> List[Dict[str, Any]]:
        """
        Fast YouTube actual-frame & muted 3-4s fair-use B-roll extractor using `yt-dlp` + `ffmpeg`.
        NEVER uses clickbait YouTube thumbnails (`i.ytimg.com`); extracts sharp actual video frames
        and aspect-preserved B-roll clips with smart focal-point metadata within `timeout_sec`.
        """
        clean_topic = (topic or "").strip()
        if not clean_topic:
            return []
        budget = max(8.0, min(32.0, float(timeout_sec or 24.0)))
        deadline = time.monotonic() + budget
        target_dir = Path(dest_dir) if dest_dir else (CACHE_DIR / "yt_broll")
        target_dir.mkdir(parents=True, exist_ok=True)

        yt_noise = GENERIC_VISUAL_NOISE | HEADLINE_STOP | {
            "reported", "wins", "win", "deal", "deals", "boosts", "boost", "crore",
            "million", "billion", "lakh", "india", "indian", "why", "how", "what",
        }
        core_tokens = [
            w for w in re.findall(r"[A-Za-z0-9]{2,}", clean_topic)
            if w.casefold() not in yt_noise and not w.isdigit()
        ]
        all_tokens = [w for w in re.findall(r"[A-Za-z0-9]{2,}", clean_topic) if not w.isdigit()]
        compact_q = " ".join((core_tokens or all_tokens)[:5]).strip() or clean_topic[:60]
        topic_words = {w.casefold() for w in (core_tokens or all_tokens)}

        def _yt_search_worker() -> List[Dict[str, Any]]:
            if os.getenv("CLOUD_MODE") == "1": return None
            import yt_dlp
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "ignoreerrors": True,
                "socket_timeout": 6,
                "extract_flat": False,
                "noplaylist": True,
                "format": "best[height<=1080][ext=mp4]/bestvideo[height<=1080][ext=mp4]/best[height<=720]",
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch6:{compact_q} documentary cinematic footage b-roll -podcast -reaction -interview", download=False)
            return [e for e in (info.get("entries") or []) if isinstance(e, dict)] if isinstance(info, dict) else []

        entries: List[Dict[str, Any]] = []
        pool = ThreadPoolExecutor(max_workers=1)
        fut = pool.submit(_yt_search_worker)
        try:
            entries = fut.result(timeout=min(12.0, budget * 0.50))
        except Exception as exc:
            log.info("[YouTubeSourcer] ytsearch6 fallback/timeout (%s)", type(exc).__name__)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        results: List[Dict[str, Any]] = []
        if not entries:
            return results

        try:
            from app.core.audio_engine import ffmpeg_bin
        except Exception:
            ffmpeg_bin = None
        if not ffmpeg_bin:
            return results

        seen_clip_dh64: List[int] = []
        yt_lock = Lock()

        def _extract_segment(ent: Dict[str, Any], ss_sec: float) -> Optional[Dict[str, Any]]:
            v_title = str(ent.get("title") or "").strip()
            channel = str(ent.get("channel") or ent.get("uploader") or ent.get("uploader_id") or "YouTube").strip()
            webpage = str(ent.get("webpage_url") or ent.get("url") or "").strip()
            vid_id = str(ent.get("id") or "").strip()
            if vid_id and not webpage.startswith("http"):
                webpage = f"https://www.youtube.com/watch?v={vid_id}"
            dur_val = float(ent.get("duration") or 0.0)
            stream_url = str(ent.get("url") or "")
            if not stream_url.startswith(("http://", "https://")) or (deadline - time.monotonic()) < 1.8:
                return None

            hdrs = ent.get("http_headers") if isinstance(ent.get("http_headers"), dict) else {}
            ua = str(hdrs.get("User-Agent") or HEADERS["User-Agent"])
            hdr_lines = "".join(f"{k}: {v}\r\n" for k, v in hdrs.items() if k.lower() != "user-agent")
            ffmpeg_in_flags = ["-user_agent", ua]
            if hdr_lines:
                ffmpeg_in_flags += ["-headers", hdr_lines]
            ffmpeg_in_flags += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "2"]

            frame_local: Optional[Path] = None
            clip_local: Optional[Path] = None
            tag = f"{vid_id or uuid.uuid4().hex[:6]}_{int(round(ss_sec))}"
            if include_clip and 4.0 <= dur_val <= 1800.0 and (deadline - time.monotonic()) >= 2.2:
                raw_mp4 = target_dir / f"yt_raw_{tag}.mp4"
                out_mp4 = target_dir / f"yt_{tag}.mp4"
                try:
                    rem_t = max(3.0, min(8.0, deadline - time.monotonic()))
                    grab_dur = min(6.5, max(3.6, dur_val - ss_sec))
                    proc = subprocess.run(
                        [
                            ffmpeg_bin, "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
                            *ffmpeg_in_flags,
                            "-ss", f"{ss_sec:.2f}", "-t", f"{grab_dur:.2f}", "-i", stream_url,
                            "-an", "-vf", "scale='min(1080,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2",
                            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26", "-pix_fmt", "yuv420p",
                            str(raw_mp4),
                        ],
                        capture_output=True,
                        timeout=rem_t,
                    )
                    if proc.returncode == 0 and raw_mp4.is_file() and raw_mp4.stat().st_size > 12000:
                        win_s, win_e = _detect_best_scene_window(raw_mp4, target_dur=3.5)
                        trim_dur = max(1.8, min(4.0, win_e - win_s))
                        trim_proc = subprocess.run(
                            [
                                ffmpeg_bin, "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
                                "-ss", f"{win_s:.2f}", "-t", f"{trim_dur:.2f}", "-i", str(raw_mp4),
                                "-c", "copy", str(out_mp4),
                            ],
                            capture_output=True,
                            timeout=2.5,
                        )
                        if trim_proc.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 10000:
                            clip_local = out_mp4
                        else:
                            shutil.move(str(raw_mp4), str(out_mp4))
                            clip_local = out_mp4
                        raw_mp4.unlink(missing_ok=True)
                        mid_t = round(max(0.4, trim_dur * 0.45), 2)
                        frame_proc = subprocess.run(
                            [
                                ffmpeg_bin, "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
                                "-ss", f"{mid_t:.2f}", "-i", str(clip_local),
                                "-frames:v", "1", "-q:v", "2", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1",
                            ],
                            capture_output=True,
                            timeout=2.5,
                        )
                        if frame_proc.returncode == 0 and len(frame_proc.stdout or b"") > 4000:
                            try:
                                with Image.open(io.BytesIO(frame_proc.stdout)) as raw_yt:
                                    im_yt = ImageOps.exif_transpose(raw_yt).convert("RGB")
                                    if min(im_yt.size) >= 240 and max(ImageStat.Stat(im_yt).stddev) >= 12.0:
                                        kf_p = target_dir / f"yt_kf_{tag}_{uuid.uuid4().hex[:8]}.jpg"
                                        im_yt.save(kf_p, "JPEG", quality=90)
                                        frame_local = kf_p
                            except Exception:
                                frame_local = None
                    else:
                        raw_mp4.unlink(missing_ok=True)
                        out_mp4.unlink(missing_ok=True)
                except _ERRORS + (subprocess.TimeoutExpired,):
                    raw_mp4.unlink(missing_ok=True)
                    out_mp4.unlink(missing_ok=True)
                    frame_local = None

            if not frame_local or not Path(frame_local).is_file() or not clip_local or not Path(clip_local).is_file():
                if clip_local:
                    Path(clip_local).unlink(missing_ok=True)
                return None

            with yt_lock:
                try:
                    dh64 = compute_dhash64(frame_local)
                    if any(bin(dh64 ^ old).count("1") <= 5 for old in seen_clip_dh64):
                        Path(clip_local).unlink(missing_ok=True)
                        Path(frame_local).unlink(missing_ok=True)
                        return None
                    seen_clip_dh64.append(dh64)
                except Exception:
                    pass

            frame_meta = analyze_image_framing(frame_local)
            try:
                import cv2
                cap_v = cv2.VideoCapture(str(clip_local))
                if cap_v.isOpened():
                    fc = int(cap_v.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                    if fc > 2:
                        cap_v.set(cv2.CAP_PROP_POS_FRAMES, fc // 2)
                    ok_v, bgr_v = cap_v.read()
                    if ok_v and bgr_v is not None and bgr_v.size > 0:
                        rgb_v = cv2.cvtColor(bgr_v, cv2.COLOR_BGR2RGB)
                        pil_v = Image.fromarray(rgb_v)
                        smart_v = compute_smart_focal_point(pil_v)
                        vw, vh = pil_v.size
                        frame_meta.update(
                            width=vw,
                            height=vh,
                            aspect_ratio=round(vw / max(1, vh), 4),
                            is_landscape=(vw > int(vh * 1.15)),
                            **smart_v,
                        )
                cap_v.release()
            except Exception:
                pass

            credit_label = f"YouTube / {channel}"
            return {
                "local_path": frame_local,
                "video_path": clip_local,
                "title": v_title,
                "url": f"{webpage}#t={int(round(ss_sec))}" if webpage else stream_url,
                "source_url": webpage,
                "source_name": credit_label,
                "publisher_name": channel,
                "yt_channel": channel,
                "credit_domain": credit_label,
                "mime": "video/mp4",
                **frame_meta,
            }

        qualified: List[Dict[str, Any]] = []
        for ent in entries:
            v_title = str(ent.get("title") or "").strip()
            channel = str(ent.get("channel") or ent.get("uploader") or ent.get("uploader_id") or "").strip()
            meta_blob = f"{v_title} {channel}"
            if topic_words and not (topic_words & terms(meta_blob)):
                continue
            if _has_conflicting_matchup(meta_blob, clean_topic):
                continue
            dur_val = float(ent.get("duration") or 0.0)
            if not (4.0 <= dur_val <= 1800.0):
                continue
            qualified.append(ent)

        # Build non-overlapping candidate segment requests (distinct videos first, then interior cuts of >=45s videos)
        seg_jobs: List[Tuple[Dict[str, Any], float]] = []
        for ent in qualified:
            dur_val = float(ent.get("duration") or 0.0)
            ss0 = min(max(3.5, dur_val * 0.22), max(3.5, dur_val - 6.0)) if dur_val >= 10.0 else 0.5
            seg_jobs.append((ent, ss0))
        for ent in qualified:
            dur_val = float(ent.get("duration") or 0.0)
            if dur_val >= 45.0:
                for frac in (0.52, 0.78):
                    ss_alt = min(max(12.0, dur_val * frac), max(12.0, dur_val - 6.0))
                    seg_jobs.append((ent, ss_alt))

        seg_jobs = seg_jobs[: max(max_items * 2, 6)]
        if seg_jobs and time.monotonic() < deadline:
            ex_pool = ThreadPoolExecutor(max_workers=min(3, len(seg_jobs)))
            try:
                futs = [ex_pool.submit(_extract_segment, e_j, s_j) for e_j, s_j in seg_jobs[:max_items]]
                for fut in as_completed(futs, timeout=max(2.0, deadline - time.monotonic())):
                    try:
                        clip_item = fut.result()
                        if clip_item:
                            results.append(clip_item)
                            if len(results) >= max_items:
                                break
                    except Exception:
                        pass
                # Top up from remaining backup jobs if any primary video returned None
                if len(results) < max_items and len(seg_jobs) > max_items and time.monotonic() < deadline - 1.5:
                    futs2 = [ex_pool.submit(_extract_segment, e_j, s_j) for e_j, s_j in seg_jobs[max_items:]]
                    for fut in as_completed(futs2, timeout=max(1.5, deadline - time.monotonic())):
                        try:
                            clip_item = fut.result()
                            if clip_item:
                                results.append(clip_item)
                                if len(results) >= max_items:
                                    break
                        except Exception:
                            pass
            except Exception:
                pass
            finally:
                ex_pool.shutdown(wait=False, cancel_futures=True)

        return results[:max_items]

    @classmethod
    def _shot_candidates(
        cls,
        topic,
        niche,
        shot,
        dest_dir: Optional[Path] = None,
        tried_urls: Optional[set] = None,
        reserve_url_fn: Optional[Any] = None,
    ):
        entity_val = str(shot.get("entity") or shot.get("visual_subject") or "").strip()
        context_val = str(shot.get("context") or "").strip()
        year_val = str(shot.get("year") or "").strip()
        beat_vq = str(shot.get("visual_query") or "").strip()
        locked_phrase = " ".join(p for p in (entity_val, context_val, year_val) if p).strip()
        query = beat_vq or locked_phrase or str(shot.get("search_query") or "").strip() or topic
        subject = entity_val or str(shot.get("visual_subject") or "").strip()
        visual_mode = shot.get("visual_mode", "real_photo")
        prompt = (f"{topic}. {shot.get('image_prompt') or query}. Cinematic framing, "
                "no text, no letters, no numbers, no watermark, photorealistic editorial photography.")

        real = ("Article", "Bing", "DuckDuckGo", "Google", "Wikimedia", "Wikipedia")
        if re.search(r"\b(?:space|satellite|lunar|nasa|isro|orbit|astronomy|rocket)\b", query + " " + niche, re.I):
            real += ("NASA",)

        force_web = bool(shot.get("_force_web_search"))
        # Real-time news & real-world subjects try live news/web first -> auto-fallback to FLUX AI visual if no clean photo found;
        # Abstract / psychology / historical / ai_scene beats try FLUX AI visual first -> real web backup.
        providers = (*real, "FLUX") if (visual_mode == "real_photo" or force_web) else ("FLUX", *real)

        abstract_metaphor_words = {
            "goal", "target", "twenty", "culture", "meme", "reality", "illusion", "journey",
            "battle", "shift", "future", "phase", "stage", "level", "point", "challenge", "problem",
            "success", "mindset", "growth", "trick", "secret", "truth", "impact", "power",
        }
        raw_noise = GENERIC_VISUAL_NOISE | STOP | HEADLINE_STOP
        topic_tokens = [
            w for w in re.findall(r"[A-Za-z0-9]{2,}", topic or "")
            if w.casefold() not in raw_noise
        ]
        topic_anchor_phrase = " ".join(topic_tokens[:3]).strip()
        topic_anchor_set = {w.casefold() for w in topic_tokens}
        shot_concrete = [
            w for w in re.findall(r"[A-Za-z0-9]{2,}", f"{query} {subject} {locked_phrase}")
            if w.casefold() not in raw_noise and (w.casefold() in topic_anchor_set or w.casefold() not in abstract_metaphor_words)
        ]
        has_anchor_in_q = bool(topic_anchor_set & {w.casefold() for w in shot_concrete})
        is_sports_t = bool(re.search(r"\b(?:cricket|ipl|bcci|icc|match|stadium|football|soccer|olympics|tennis)\b", f"{topic} {niche}", re.I))

        # Strictly anchor beat-specific query with topic entity so generic terms ("debate", "notice", "contract") NEVER fetch off-topic CNN/template.net junk!
        _vague_q_re = re.compile(r"\b(?:debate|notice|contract|clause|agreement|rules|question|impact|future|growth|report|market|strategy|verdict)\b", re.I)
        _vq_has_anchor = bool(topic_anchor_set & {w.casefold() for w in re.findall(r"[A-Za-z0-9]{2,}", beat_vq or "")})
        if beat_vq and len(beat_vq.split()) >= 2:
            anchored_primary = beat_vq if (_vq_has_anchor or not _vague_q_re.search(beat_vq) or not topic_anchor_phrase) else f"{topic_anchor_phrase} {beat_vq}".strip()
        elif locked_phrase and len(locked_phrase.split()) >= 2:
            anchored_primary = " ".join(dict.fromkeys(locked_phrase.split()[:5]))
        elif not topic_anchor_phrase:
            anchored_primary = " ".join(shot_concrete[:4]) or query
        elif has_anchor_in_q and len(shot_concrete) >= 2:
            anchored_primary = " ".join(shot_concrete[:4])
        elif shot_concrete:
            combo_p = list(dict.fromkeys(shot_concrete[:3] + topic_tokens[:2]))
            anchored_primary = " ".join(combo_p[:4])
        else:
            anchored_primary = f"{topic_anchor_phrase} photo".strip()
        query_variants = [anchored_primary]
        if locked_phrase and locked_phrase.casefold() != anchored_primary.casefold():
            query_variants.append(" ".join(dict.fromkeys(locked_phrase.split()[:5])))
        if visual_mode == "real_photo" or force_web:
            if is_sports_t and any(k in query.casefold() for k in ("stadium", "ground")):
                query_variants.append(f"{subject or topic_anchor_phrase or query} stadium pitch view")
            elif is_sports_t and any(k in query.casefold() for k in ("cricket", "ipl", "rcb", "csk", "mi")):
                query_variants.append(f"{subject or topic_anchor_phrase or query} {year_val} match photo".strip())
            else:
                if topic_anchor_phrase and not subject:
                    topic_doc_q = f"{topic_anchor_phrase} editorial photo"
                    if topic_doc_q.casefold() != anchored_primary.casefold():
                        query_variants.append(topic_doc_q)
                if shot_concrete:
                    combo_words = list(dict.fromkeys(shot_concrete[:3] + topic_tokens[:2]))
                    combo_q = " ".join(combo_words[:5])
                    if combo_q.casefold() not in {v.casefold() for v in query_variants}:
                        query_variants.append(combo_q)

        tried = set(tried_urls or set())
        is_us_topic = bool(re.search(r"\b(?:usa|united states|america|american|texas|kansas|washington|new york)\b", f"{topic} {subject}", re.I))
        deadline = float(shot.get("_deadline") or (time.monotonic() + 28.0))
        fast_web = [p for p in ("Article", "Bing", "DuckDuckGo") if p in providers]
        slow_web = [p for p in ("Google", "Wikimedia", "Wikipedia", "NASA") if p in providers]
        if providers and providers[0] == "FLUX":
            # Abstract / psychology / historical / ai_scene beats: try FLUX AI visual FIRST, then web backup
            attempt_plan = [("FLUX", query_variants[0])]
            attempt_plan.extend((p, query_variants[0]) for p in fast_web)
            attempt_plan.extend((p, query_variants[0]) for p in slow_web)
        else:
            # Real-time news & real-world subjects: live editorial web FIRST -> automatic FLUX AI visual fallback
            attempt_plan = [(p, query_variants[0]) for p in fast_web]
            if len(query_variants) > 1:
                attempt_plan.extend((p, query_variants[1]) for p in ("Bing", "DuckDuckGo") if p in providers)
            attempt_plan.extend((p, query_variants[0]) for p in slow_web)
            for v_extra in query_variants[2:]:
                attempt_plan.extend((p, v_extra) for p in ("Bing", "DuckDuckGo") if p in providers)
            if "FLUX" in providers:
                attempt_plan.append(("FLUX", query_variants[0]))

        url_slug_noise = {"https", "http", "www", "com", "org", "net", "html", "htm", "uploads", "upload", "content", "wp", "media", "assets", "thumb", "thumbnail"}
        for provider, q_variant in attempt_plan:
            if time.monotonic() >= deadline:
                return
            try:
                if provider == "FLUX":
                    asset = cls._generate_flux_visual(prompt, dest_dir=dest_dir, topic=topic)
                    if asset:
                        yield asset
                    continue

                rows = shot.get("article_images", []) if provider == "Article" else _records(provider, q_variant, subject)
                for row in itertools.islice(rows, 8):
                    if time.monotonic() >= deadline:
                        return
                    url = row.get("url")
                    if not url or url in tried:
                        continue
                    title = row.get("title") or ""
                    alt = row.get("alt") or ""
                    caption = row.get("caption") or ""
                    parsed_u = urlsplit(url)
                    filename = unquote(parsed_u.path.rsplit("/", 1)[-1]).replace("_", " ").replace("-", " ")
                    info = " ".join(p for p in (caption or title, alt, filename) if p)

                    source_url_check = row.get("source_url") or url
                    raw_blob = f"{info} {url} {source_url_check} {title}"
                    check_blob = re.sub(r"[-_/+.]+", " ", raw_blob.casefold())
                    if (not is_us_topic and re.search(r"\b(?:united[\s_-]*states|north[\s_-]*america|us[\s_-]*political|capitals|texas|kansas)\b", check_blob, re.I)):
                        continue
                    if (_STRICT_NEG_RE.search(check_blob)
                        or is_junk_media(url, raw_blob)
                        or is_junk_media(source_url_check, check_blob)
                        or BLOCK.search(info) or BLOCK.search(url)
                        or _has_conflicting_matchup(check_blob, f"{topic} {subject} {q_variant}")
                        or _has_unrequested_object(check_blob, f"{q_variant} {subject}")):
                        continue

                    if not is_disambiguated(q_variant, subject, info, title, url):
                        continue

                    q_words = (terms(q_variant) | terms(subject)) - raw_noise
                    raw_q_words = terms(q_variant) | terms(subject)
                    effective_q_words = q_words if q_words else raw_q_words
                    slug_blob = unquote(f"{parsed_u.hostname or ''} {parsed_u.path} {urlsplit(source_url_check).path}")
                    cand_words = (terms(info) | terms(re.sub(r"[-_/+.]+", " ", slug_blob))) - url_slug_noise
                    overlap = effective_q_words & cand_words
                    anchor_hit = bool(topic_anchor_set & cand_words) if topic_anchor_set else True
                    strong_single = any(len(w) >= 5 for w in overlap)
                    if effective_q_words and not (
                        len(overlap) >= 2
                        or (len(overlap) == 1 and (len(effective_q_words) <= 2 or anchor_hit or strong_single))
                        or (provider == "Article" and (anchor_hit or bool(overlap)))
                    ):
                        continue

                    if not _context_matches(q_variant, info):
                        continue

                    if reserve_url_fn is not None and not reserve_url_fn(url):
                        continue
                    tried.add(url)
                    path = cls._download_and_cache(url, dest_dir=dest_dir)
                    if path:
                        frame_meta = analyze_image_framing(path)
                        source_url = row.get("source_url") or url
                        source_host = urlsplit(source_url).hostname or provider
                        credit_domain = (row.get("credit_domain") or source_host.replace("www.", "") or "web").strip()
                        pub_name = row.get("publisher_name") or credit_domain
                        yield dict(
                            row,
                            local_path=path,
                            source_name=pub_name if provider == "Article" else credit_domain,
                            credit_domain=credit_domain,
                            publisher_name=pub_name,
                            mime="image/jpeg",
                            **frame_meta,
                        )
            except _ERRORS as exc:
                log.info("Shot source %s unavailable (%s)", provider, type(exc).__name__)

    @classmethod
    def search_and_download_visual(cls, topic, niche, beat_type, beat_num=1, preferred_term=None):
        query = preferred_term or topic
        rows = cls.download_multi_topic_visuals(topic, niche, 1, [dict(search_query=query, image_prompt=query)])
        return rows[0] if rows else None

    @classmethod
    def download_multi_topic_visuals(
        cls,
        topic,
        niche,
        count=5,
        visual_prompts=None,
        timeout_sec: float = 42.0,
        task_dir: Optional[Path] = None,
        relaxed_vision: bool = False,
    ):
        budget = max(2.0, min(60.0, float(timeout_sec or 42.0)))
        deadline = time.monotonic() + budget
        plans = list(visual_prompts or [])[:count]
        for i in range(len(plans), count):
            plans.append(f"{topic} {('wide view','close detail','overhead view')[i%3]}")
        raw_ext_hashes = list(next((s["_existing_hashes"] for s in plans if isinstance(s, dict) and s.get("_existing_hashes")), []))
        seen: List[int] = [h for h in raw_ext_hashes if isinstance(h, int) and h.bit_length() > 64]
        seen_dhash64: List[int] = [h for h in raw_ext_hashes if isinstance(h, int) and h.bit_length() <= 64]
        lock = Lock()

        if count <= 0:
            return []

        results: List[Dict[str, Any]] = []
        used_indices: set[int] = set()

        # Enrich missing article_images dynamically using multi-source trafilatura scraper if absent
        has_article_imgs = any(isinstance(p, dict) and p.get("article_images") for p in plans)
        live_article_imgs: List[Dict[str, Any]] = []
        yt_assets: List[Dict[str, Any]] = []

        def _pre_articles():
            nonlocal live_article_imgs
            if not has_article_imgs:
                live_article_imgs = extract_live_articles_and_photos(topic, max_urls=5, per_url_timeout=3.8, max_images=10).get("images") or []

        def _pre_youtube():
            nonlocal yt_assets
            yt_target_count = min(4, count) if count >= 4 else min(3, count)
            yt_assets = cls.fetch_youtube_visuals(
                topic=topic,
                niche=niche,
                max_items=yt_target_count,
                include_clip=True,
                timeout_sec=min(24.0, max(12.0, budget * 0.55)),
                dest_dir=task_dir,
            )

        pre_pool = ThreadPoolExecutor(max_workers=2)
        pre_futs = [pre_pool.submit(_pre_youtube)]
        if not has_article_imgs:
            pre_futs.append(pre_pool.submit(_pre_articles))
        try:
            cf_wait(pre_futs, timeout=min(25.0, max(12.0, budget * 0.58)))
        finally:
            pre_pool.shutdown(wait=False, cancel_futures=True)

        # Global deduplication trackers (64-bit dHash + 256-bit fingerprint + normalized URL set)
        seen_urls_global: set[str] = set()
        reserved_urls_global: set[str] = set()
        for p_item in plans:
            if isinstance(p_item, dict):
                for u_ex in (p_item.get("_existing_urls") or []):
                    nu = _normalize_media_url(u_ex)
                    if nu:
                        seen_urls_global.add(nu)
                        reserved_urls_global.add(nu)

        def _reserve_url(raw_u: str) -> bool:
            nu = _normalize_media_url(raw_u)
            with lock:
                if nu and nu in reserved_urls_global:
                    return False
                if nu:
                    reserved_urls_global.add(nu)
                return True

        # Assign up to 4 moving YouTube B-roll clips spread cleanly across action slots
        yt_target_slots = [idx for idx in (0, 3, 7, 11, 5, 9, 1, 2, 4, 6, 8, 10) if idx < count]
        for yt_asset, slot_i in zip(yt_assets, yt_target_slots):
            try:
                sig = fingerprint(yt_asset["local_path"])
                dh64 = compute_dhash64(yt_asset["local_path"])
                nu = _normalize_media_url(yt_asset.get("url") or yt_asset.get("source_url"))
                with lock:
                    if nu and nu in seen_urls_global:
                        continue
                    if any(bin(sig ^ old).count("1") <= 8 for old in seen):
                        continue
                    if any(bin(dh64 ^ old64).count("1") <= 5 for old64 in seen_dhash64):
                        continue
                    if nu:
                        seen_urls_global.add(nu)
                        reserved_urls_global.add(nu)
                    seen.append(sig)
                    seen_dhash64.append(dh64)
                    used_indices.add(slot_i)
                    results.append(dict(yt_asset, plan_index=slot_i, dhash64=dh64))
            except _ERRORS:
                pass

        def source(entry):
            i, shot = entry
            if time.monotonic() >= deadline:
                return None
            if not isinstance(shot, dict):
                shot = dict(image_prompt=shot, search_query=shot, _deadline=deadline)
            else:
                shot = dict(shot, _deadline=min(deadline, float(shot.get("_deadline") or deadline)))
            if live_article_imgs and not shot.get("article_images"):
                shot["article_images"] = live_article_imgs
            for asset in cls._shot_candidates(topic, niche, shot, dest_dir=task_dir, tried_urls=seen_urls_global, reserve_url_fn=_reserve_url):
                if time.monotonic() >= deadline:
                    break
                nu = _normalize_media_url(asset.get("url") or asset.get("source_url"))
                try:
                    sig = fingerprint(asset["local_path"])
                    dh64 = compute_dhash64(asset["local_path"])
                except _ERRORS:
                    continue
                with lock:
                    if nu and nu in seen_urls_global:
                        continue
                    if any(bin(sig ^ old).count("1") <= 8 for old in seen):
                        continue
                    if any(bin(dh64 ^ old64).count("1") <= 5 for old64 in seen_dhash64):
                        continue
                # Parallel Vision Verification Gate for real web photos before committing slot
                is_ai = any(k in str(asset.get("attribution") or asset.get("credit_domain") or "").lower() for k in ("flux", "imagen", "2d editorial", "ai illustration"))
                _bad_ad_domains = (
                    "meshy.ai", "canva.com", "behance.net", "dribbble.com", "fiverr.com",
                    "shutterstock", "istockphoto", "alamy", "gettyimages", "dreamstime", "123rf",
                    "ytimg.com", "img.youtube.com", "pinterest.", "pinimg.com", "slideshare",
                    "scribd.com", "quora.com", "quiz", "prediction", "infographic", "screenshot",
                    "thumbnail", "maxresdefault", "hqdefault", "sddefault", "app-store", "play-lh.googleusercontent",
                )
                _cand_meta = (str(asset.get("url") or "") + " " + str(asset.get("credit_domain") or "") + " " + str(asset.get("attribution") or "")).lower()
                if any(bd in _cand_meta for bd in _bad_ad_domains):
                    continue
                _skip_cloud_vis = os.getenv("CLOUD_MODE", "0").strip() == "1" and os.getenv("CLOUD_FAST_MEDIA", "1").strip() != "0"
                if (not _skip_cloud_vis) and (not relaxed_vision) and (not is_ai) and (deadline - time.monotonic()) >= 3.5:
                    ok_vis, vis_reason = verify_image_matches_shot(
                        asset["local_path"],
                        topic=topic,
                        subject=shot.get("entity") or shot.get("visual_subject") or topic,
                        headline=shot.get("headline") or "",
                        query=shot.get("visual_query") or shot.get("search_query") or "",
                        visual_aesthetic=shot.get("visual_aesthetic") or "",
                        timeout_sec=min(5.0, max(2.5, deadline - time.monotonic() - 1.0)),
                        entity=shot.get("entity") or "",
                        context=shot.get("context") or "",
                        year=str(shot.get("year") or ""),
                    )
                    if not ok_vis:
                        log.info("[VisionGate] Rejected shot %s photo (%s) -> trying next candidate / Flux fallback", i + 1, vis_reason)
                        continue
                with lock:
                    if nu and nu in seen_urls_global:
                        continue
                    if any(bin(sig ^ old).count("1") <= 8 for old in seen):
                        continue
                    if any(bin(dh64 ^ old64).count("1") <= 5 for old64 in seen_dhash64):
                        continue
                    if nu:
                        seen_urls_global.add(nu)
                    seen.append(sig)
                    seen_dhash64.append(dh64)
                return dict(asset, plan_index=i, dhash64=dh64)
            log.warning("No qualifying visual for shot %s: %s", i + 1, shot.get("search_query"))

        remaining_entries = [(i, p) for i, p in enumerate(plans) if i not in used_indices]
        for _idx_s, _sh_s in remaining_entries:
            if isinstance(_sh_s, dict):
                _sh_s["search_query"] = _sanitize_cloud_visual_query(_sh_s.get("search_query") or "", topic)
                if _sh_s.get("visual_query"):
                    _sh_s["visual_query"] = _sanitize_cloud_visual_query(_sh_s.get("visual_query") or "", topic)
        if remaining_entries:
            pool = ThreadPoolExecutor(max_workers=min(len(remaining_entries), 10))
            futures = [pool.submit(source, entry) for entry in remaining_entries]
            try:
                rem = max(1.0, deadline - time.monotonic())
                for f in as_completed(futures, timeout=rem):
                    try:
                        res = f.result()
                        if res:
                            results.append(res)
                    except Exception as e:
                        log.info("Media source worker error: %s", e)
            except TimeoutError:
                log.warning("Media sourcing hit strict %.1fs budget; returning %d freshly fetched assets", budget, len(results))
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

        if not relaxed_vision and len(results) < min(count, 2) and (deadline - time.monotonic()) >= 3.0:
            used_pos = {r.get("plan_index") for r in results}
            missing_indices = [idx for idx in range(len(plans)) if idx not in used_pos]
            if missing_indices:
                rem_b = max(3.0, min(12.0, deadline - time.monotonic()))
                extra = cls.download_multi_topic_visuals(
                    topic=topic,
                    niche=niche,
                    count=len(missing_indices),
                    visual_prompts=[plans[idx] for idx in missing_indices],
                    timeout_sec=rem_b,
                    task_dir=task_dir,
                    relaxed_vision=True,
                )
                for item in extra:
                    sub_i = int(item.get("plan_index") or 0)
                    if 0 <= sub_i < len(missing_indices):
                        item["plan_index"] = missing_indices[sub_i]
                        results.append(item)

        return results


def _context_matches(query, info):
    teams = (r"\brcb\b|royal challengers", r"\bcsk\b|chennai super kings", r"\bkkr\b|kolkata knight riders",
            r"\bmumbai indians\b", r"\bindia(?:n)? (?:team|jersey|kit)\b", r"\bengland (?:team|jersey|kit)\b")
    for pattern in teams:
        if re.search(pattern, query, re.I) and not re.search(pattern, info, re.I):
            return False
    return True
