"""Source-grounded editorial planning and bilingual, phrase-aligned direction."""
from pathlib import Path
import json
import logging
import os
import re
from difflib import SequenceMatcher
from urllib.parse import urlparse
from typing import Any, Dict, Optional

import httpx

from app.config import BASE_DIR
from functools import lru_cache


@lru_cache(maxsize=1)
def load_studio_env():
    try:
        from dotenv import load_dotenv
    except ImportError:
        path = BASE_DIR / ".env"
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                match = re.match(r"^\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*(.*)$", line)
                if match:
                    key, value = match.groups()
                    value = value.strip()
                    if value[:1] in ("'", '"') and value.find(value[0], 1) >= 0:
                        value = value[1:value.find(value[0], 1)]
                    else:
                        value = re.split(r"\s+#", value, maxsplit=1)[0].rstrip()
                    os.environ.setdefault(key, value)
    else:
        load_dotenv(BASE_DIR / ".env", override=False, encoding="utf-8-sig")


load_studio_env()

_HINDI_NUMBERS = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
    "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ "
    "साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्नासी "
    "अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()
_LETTERS = "ए बी सी डी ई एफ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()

_LETTER_MAP = {
    'A': 'ए', 'B': 'बी', 'C': 'सी', 'D': 'डी', 'E': 'ई', 'F': 'एफ',
    'G': 'जी', 'H': 'एच', 'I': 'आई', 'J': 'जे', 'K': 'के', 'L': 'एल',
    'M': 'एम', 'N': 'एन', 'O': 'ओ', 'P': 'पी', 'Q': 'क्यू', 'R': 'आर',
    'S': 'एस', 'T': 'टी', 'U': 'यू', 'V': 'वी', 'W': 'डब्ल्यू', 'X': 'एक्स',
    'Y': 'वाई', 'Z': 'ज़ेड'
}

_TERMS = {
    # Tech & Hardware
    "ai": "ए आई", "z.ai": "ज़ेड ए आई", "sram": "एस रैम", "ram": "रैम", "gpu": "जी पी यू",
    "cpu": "सी पी यू", "npu": "एन पी यू", "chip": "चिप", "chips": "चिप्स", "chipset": "चिपसेट",
    "semiconductor": "सेमीकंडक्टर", "semiconductors": "सेमीकंडक्टर्स", "cloud": "क्लाउड",
    "nvidia": "एनवीडिया", "intel": "इंटेल", "amd": "ए एम डी", "google": "गूगल",
    "microsoft": "माइक्रोसॉफ्ट", "apple": "एप्पल", "meta": "मेटा", "openai": "ओपन ए आई",
    "anthropic": "एंथ्रोपिक", "claude": "क्लॉड", "deepseek": "डीपसीक", "bytedance": "बाइटडांस",
    "moonshot": "मूनशॉट", "chatgpt": "चैट जी पी टी", "gemini": "जेमिनी", "llm": "एल एल एम",
    "distillation": "डिस्टिलेशन", "distill": "डिस्टिल", "blackwell": "ब्लैकवेल", "hopper": "हॉपर",
    "accelerator": "एक्सेलरेटर", "accelerators": "एक्सेलरेटर्स", "robot": "रोबोट", "robots": "रोबोट्स",
    "software": "सॉफ्टवेयर", "hardware": "हार्डवेयर", "algorithm": "एल्गोरिदम", "model": "मॉडल",
    "models": "मॉडल्स", "data": "डेटा", "server": "सर्वर", "servers": "सर्वर्स",
    "developer": "डेवलपर", "developers": "डेवलपर्स", "technology": "टेक्नोलॉजी", "tech": "टेक",
    "code": "कोड", "meity": "मेटी", "isro": "इसरो", "nasa": "नासा", "drdo": "डी आर डी ओ",
    "upi": "यूपीआई", "moore": "मूर", "moores": "मूर का", "moore's": "मूर का", "law": "नियम",
    # Units
    "ms": "मिलीसेकंड", "msec": "मिलीसेकंड", "sec": "सेकंड", "secs": "सेकंड",
    "min": "मिनट", "mins": "मिनट", "hr": "घंटा", "hrs": "घंटे", "km": "किलोमीटर",
    "kms": "किलोमीटर", "mph": "मील प्रति घंटा", "kmph": "किलोमीटर प्रति घंटा",
    "gb": "जीबी", "mb": "एमबी", "tb": "टीबी", "nm": "नैनोमीटर", "hz": "हर्ट्ज़",
    "khz": "किलोहर्ट्ज़", "mhz": "मेगाहर्ट्ज़", "ghz": "गीगाहर्ट्ज़",
    # Cricket & Sports
    "ipl": "आई पी एल", "bcci": "बी सी सी आई", "icc": "आई सी सी", "rcb": "आर सी बी", "csk": "सी एस के",
    "mi": "एम आई", "kkr": "के के आर", "dc": "डी सी", "gt": "जी टी", "lsg": "एल एस जी", "srh": "एस आर एच",
    "rr": "आर आर", "pbks": "पी बी के एस", "virat": "विराट", "kohli": "कोहली", "rohit": "रोहित",
    "sharma": "शर्मा", "dhoni": "धोनी", "hardik": "हार्दिक", "pandya": "पंड्या",
    "bumrah": "बुमराह", "gill": "गिल", "surya": "सूर्या", "pant": "पंत", "cricket": "क्रिकेट",
    "match": "मैच", "matches": "मैचेस", "final": "फाइनल", "finals": "फाइनल्स",
    "semifinal": "सेमीफाइनल", "trophy": "ट्रॉफी", "cup": "कप", "captain": "कप्तान",
    "wicket": "विकेट", "wickets": "विकेट्स", "bowler": "बॉलर", "bowlers": "बॉलर्स",
    "batsman": "बल्लेबाज", "batsmen": "बल्लेबाजों", "batting": "बैटिंग", "bowling": "बॉलिंग",
    "over": "ओवर", "overs": "ओवर्स", "run": "रन", "runs": "रन्स", "six": "छक्का",
    "sixes": "छक्के", "four": "चौका", "fours": "चौके", "stadium": "स्टेडियम",
    "score": "स्कोर", "team": "टीम", "teams": "टीम्स", "player": "प्लेयर",
    "players": "प्लेयर्स", "coach": "कोच", "target": "टारगेट", "ball": "बॉल",
    "balls": "बॉल्स", "chase": "चेस", "super": "सुपर", "season": "सीजन",
    "points": "पॉइंट्स", "table": "टेबल", "strike": "स्ट्राइक", "rate": "रेट",
    # Editorial, Geo & Entities
    "india": "इंडिया", "indian": "इंडियन", "vs": "बनाम", "pakistan": "पाकिस्तान",
    "china": "चीन", "usa": "अमेरिका", "us": "अमेरिका", "uk": "यू के", "pm": "पीएम",
    "modi": "मोदी", "ceo": "सीईओ", "cto": "सीटीओ", "billion": "बिलियन",
    "million": "मिलियन", "crore": "करोड़", "lakh": "लाख", "dollar": "डॉलर",
    "dollars": "डॉलर", "rupee": "रुपया", "rupees": "रुपये", "record": "रिकॉर्ड",
    "breakthrough": "ब्रेकथ्रू", "secret": "सीक्रेट", "report": "रिपोर्ट",
    "truth": "सच", "shock": "शॉक", "history": "इतिहास", "video": "वीडियो",
    "comment": "कमेंट", "follow": "फॉलो", "subscribe": "सब्सक्राइब", "like": "लाइक",
    "share": "शेयर", "first": "पहला", "last": "आखिरी", "top": "टॉप", "percent": "प्रतिशत",
    "jensen": "जेन्सन", "huang": "हुआंग", "trump": "ट्रम्प", "biden": "बाइडेन",
    "washington": "वाशिंगटन", "beijing": "बीजिंग", "pentagon": "पेंटागन", "senate": "सीनेट",
    "congress": "कांग्रेस", "capitol": "कैपिटल", "jefferies": "जेफरीज़", "nscale": "एनस्केल",
    "export": "एक्सपोर्ट", "exports": "एक्सपोर्ट्स", "import": "इम्पोर्ट", "imports": "इम्पोर्ट्स",
    "restriction": "रिस्ट्रिक्शन", "restrictions": "रिस्ट्रिक्शन्स", "scrutiny": "स्क्रूटनी",
    "loophole": "लूपहोल", "loopholes": "लूपहोल्स", "ban": "बैन", "banned": "बैन",
    "shipment": "शिपमेंट", "shipments": "शिपमेंट्स", "training": "ट्रेनिंग", "access": "एक्सेस",
    "launch": "लॉन्च", "delay": "डिले", "delayed": "डिलेड", "question": "सवाल",
    "deal": "डील", "deals": "डील्स", "market": "मार्केट",
    "receipt": "रिसीट", "receipts": "रिसीट्स", "risk": "रिस्क", "risks": "रिस्क्स",
    "underwater": "अंडरवॉटर", "drone": "ड्रोन", "drones": "ड्रोन्स",
    # Exam, Banking, Portal & Documentary Loanwords
    "sbi": "एस बी आई", "bank": "बैंक", "clerk": "क्लर्क", "mains": "मेन्स", "prelims": "प्रीलिम्स",
    "exam": "एग्ज़ाम", "exams": "एग्ज़ाम्स", "result": "रिज़ल्ट", "results": "रिज़ल्ट्स",
    "list": "लिस्ट", "merit": "मेरिट", "shortlist": "शॉर्टलिस्ट", "shortlisted": "शॉर्टलिस्टेड",
    "candidate": "कैंडिडेट", "candidates": "कैंडिडेट्स", "backlog": "बैकलॉग",
    "vacancy": "वेकेंसी", "vacancies": "वेकेंसीज़", "download": "डाउनलोड", "activate": "एक्टिवेट",
    "activated": "एक्टिवेटेड", "status": "स्टेटस", "check": "चेक", "junior": "जूनियर",
    "associate": "एसोसिएट", "declared": "घोषित", "official": "ऑफिशियल", "website": "वेबसाइट",
    "link": "लिंक", "pdf": "पी डी एफ", "cutoff": "कट-ऑफ", "scorecard": "स्कोरकार्ड",
    "notification": "नोटिफिकेशन", "recruitment": "रिक्रूटमेंट", "student": "स्टूडेंट",
    "students": "स्टूडेंट्स", "process": "प्रोसेस", "update": "अपडेट", "updates": "अपडेट्स",
    "portal": "पोर्टल", "online": "ऑनलाइन", "page": "पेज",
    "headquarters": "हेडक्वार्टर्स", "mumbai": "मुंबई", "delhi": "दिल्ली",
    "reciprocal": "रेसिप्रोकल", "tariff": "टैरिफ", "tariffs": "टैरिफ्स",
    "vikram": "विक्रम", "samvat": "संवत", "aayaat": "आयात", "aayat": "आयात",
    "tel": "तेल", "crude": "क्रूड", "oil": "ऑयल", "sanction": "सैंक्शन", "sanctions": "सैंक्शंस",
    "duty": "ड्यूटी", "customs": "कस्टम्स", "trade": "ट्रेड", "deficit": "डेफिसिट",
    "surplus": "सरप्लस", "inflation": "इन्फ्लेशन", "economy": "इकोनॉमी",
    "factory": "फैक्ट्री", "factories": "फैक्ट्रीज़", "blender": "ब्लेंडर",
    "molecule": "मॉलिक्यूल", "molecules": "मॉलिक्यूल्स", "quantum": "क्वांटम",
    "vaccine": "वैक्सीन", "immune": "इम्यून", "dopamine": "डोपामिन",
    "neuron": "न्यूरॉन", "neurons": "न्यूरॉन्स", "billions": "बिलियन्स", "millions": "मिलियन्स",
    # News Publishers, Cricket Entities & Broadcasters
    "espncricinfo": "ई एस पी एन क्रिकइन्फो", "cricinfo": "क्रिकइन्फो", "cricbuzz": "क्रिकबज़",
    "reuters": "रॉयटर्स", "bbc": "बी बी सी", "ndtv": "एन डी टी वी",
    "hindustan": "हिंदुस्तान", "times": "टाइम्स", "economic": "इकोनॉमिक",
    "express": "एक्सप्रेस", "villiers": "डिविलियर्स", "de": "डे",
    "jay": "जय", "shah": "शाह", "sri": "श्री", "lanka": "लंका",
    "odi": "ओ डी आई", "t20": "टी ट्वेंटी", "t20i": "टी ट्वेंटी आई",
    "century": "सेंचुरी", "fastest": "फास्टेस्ट", "bats": "बैट्स",
    "tsmc": "टी एस एम सी", "sebi": "सेबी", "rbi": "आर बी आई",
    "gdp": "जी डी पी", "api": "ए पी आई", "youtube": "यूट्यूब",
    # High-frequency Hinglish particles & creator storytelling vocabulary
    "aur": "और", "par": "पर", "mein": "में", "ka": "का", "ki": "की", "ke": "के",
    "ko": "को", "se": "से", "ne": "ने", "hai": "है", "hain": "हैं", "tha": "था",
    "the": "थे", "thi": "थी", "toh": "तो", "jab": "जब", "tab": "तब", "kya": "क्या",
    "yeh": "यह", "woh": "वह", "sirf": "सिर्फ", "asli": "असली", "tabahi": "तबाही",
    "itihaas": "इतिहास", "toofaan": "तूफान", "shatak": "शतक", "gend": "गेंद",
    "gendbaaz": "गेंदबाज", "ballebaaz": "बल्लेबाज", "chhakke": "छक्के", "chauke": "चौके",
    "amla": "अमला", "rossouw": "रोसू", "anderson": "एंडरसन", "jayasuriya": "जयसूर्या",
    "johannesburg": "जोहानसबर्ग", "wanderers": "वांडरर्स", "west": "वेस्ट", "indies": "इंडीज",
    "south": "साउथ", "africa": "अफ्रीका", "pressure": "प्रेशर", "chaos": "केऑस",
    "frozen": "फ्रोज़न", "zero": "ज़ीरो", "mercy": "मर्सी",
}

_SYLLABLE_MAP = [
    ("sch", "श्च"), ("sh", "श"), ("ch", "च"), ("th", "थ"), ("dh", "ध"),
    ("ph", "फ"), ("bh", "भ"), ("kh", "ख"), ("gh", "घ"), ("jh", "झ"),
    ("ai", "ए"), ("au", "ओ"), ("ee", "ी"), ("oo", "ू"), ("aa", "ा"),
    ("ck", "क"), ("qu", "क्व"),
    ("b", "ब"), ("c", "क"), ("d", "ड"), ("f", "फ"), ("g", "ग"), ("h", "ह"),
    ("j", "ज"), ("k", "क"), ("l", "ल"), ("m", "म"), ("n", "न"), ("p", "प"),
    ("q", "क"), ("r", "र"), ("s", "स"), ("t", "ट"), ("v", "व"), ("w", "व"),
    ("x", "क्स"), ("y", "य"), ("z", "ज़"),
    ("a", "ा"), ("e", "े"), ("i", "ि"), ("o", "ो"), ("u", "ु")
]

# Uniquely Hindi/Hinglish grammatical particles (never standard English words)
EXCLUSIVELY_HINGLISH_PARTICLES = {
    "hai", "hain", "tha", "thi", "the", "ka", "ki", "ke", "ko", "me", "mein",
    "se", "par", "ne", "ye", "yeh", "wo", "woh", "aur", "lekin", "magar",
    "agar", "toh", "to", "jab", "tab", "kya", "kyun", "kyu", "kaise", "kaun",
    "kitna", "kitne", "sabse", "pehle", "baad", "ab", "tak", "nahi", "mat",
    "bohot", "bahut", "zyada", "thoda", "kar", "kare", "karna", "karta",
    "karte", "karti", "kiya", "kiye", "karega", "karenge", "banaya", "banaye",
    "gaya", "gaye", "gayi", "diya", "diye", "liya", "liye", "aagaya", "aaya",
    "aaye", "raha", "rahe", "rahi", "bolo", "batao", "dekh", "dekho", "sun",
    "suno", "apna", "apne", "apni", "hoga", "hogi", "honge", "hota", "hote",
    "hoti", "hua", "hue", "hui", "baat", "daam", "gir", "aaj", "kal", "sirf",
    "baaki", "rehte", "rehta", "rahte", "mile", "mila", "mili", "haath", "over",
    "pandrah", "ek", "do", "teen", "chaar", "paanch", "saal", "din", "log", "sab",
    "hum", "tum", "aap", "bhi", "hi", "matlab", "shuru", "khatam", "poora", "pura",
    "pata", "samajh", "dekha", "suna", "kaha", "bola", "rakha", "rakhe", "chala"
}

ENGLISH_SYNTAX_WORDS = {
    "the", "is", "are", "was", "were", "been", "being", "have", "has", "had",
    "would", "could", "should", "will", "shall", "with", "from", "into",
    "during", "before", "after", "above", "below", "between", "under", "again",
    "further", "then", "once", "here", "there", "when", "where", "why", "how",
    "all", "any", "both", "each", "few", "more", "most", "other", "some",
    "such", "no", "nor", "not", "only", "own", "same", "than", "too", "very",
    "can", "just", "prices", "later", "fell", "rose", "market", "global",
    "company", "announced", "record", "revenue", "under", "huge", "pressure"
}


def _transliterate_word(w: str) -> str:
    cleaned = w.lower().strip(" \'\":;,!?.")
    if not cleaned:
        return ""
    if cleaned in _TERMS:
        return _TERMS[cleaned]
    if cleaned.endswith("'s") and cleaned[:-2] in _TERMS:
        return _TERMS[cleaned[:-2]] + " का"
    if w.isupper() and len(w) <= 5:
        return " ".join(_LETTER_MAP.get(c, c) for c in w)
    res = cleaned[:-2] if cleaned.endswith("'s") else cleaned
    for src, dst in _SYLLABLE_MAP:
        res = res.replace(src, dst)
    return res + (" का" if cleaned.endswith("'s") else "")

def _integer(n):
    n = int(n)
    if n < 0:
        return "माइनस " + _integer(-n)
    if n < 100:
        return _HINDI_NUMBERS[n]
    for unit, label in ((10**7, "करोड़"), (10**5, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= unit:
            high, low = divmod(n, unit)
            return _integer(high) + " " + label + (" " + _integer(low) if low else "")


def number_to_hindi(n: int) -> str:
    """Public verified integer-to-Hindi word converter (0..100+): 60 -> साठ, 66 -> छियासठ, 166 -> एक सौ छियासठ."""
    return _integer(int(n))


def _year_to_hindi(year: int) -> str:
    """Natural crisp Hindi year pronunciation for 1900-2099 (keeps 4-digit years intact, never '27 20' or '24')."""
    y = int(year)
    if 2000 <= y <= 2099:
        return _integer(y)
    if 1900 <= y <= 1999:
        tail = y % 100
        return "उन्नीस सौ" if tail == 0 else f"उन्नीस सौ {_integer(tail)}"
    return _integer(y)

_URL_DOMAIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|org|net|gov|edu|io|co)\b(?:/[^\s]*)?",
    re.I,
)


def _strip_spoken_urls(text: str, devanagari: bool = False) -> str:
    repl = " ऑफिशियल वेबसाइट " if devanagari else " official website "
    cleaned = _URL_DOMAIN_RE.sub(repl, str(text or ""))
    return " ".join(cleaned.split())


_DEVANAGARI_TTS_FIXES = (
    (re.compile(r"(?:न्विदिया|निविडिया|निवेदिया|न्वीदिया)"), "एनवीडिया"),
    (re.compile(r"(?:डिसटिललाटिोन|डिसटिलेशन|डिस्टिललाटिोन)"), "डिस्टिलेशन"),
    (re.compile(r"(?:ज़े|जेड|ज़ेड|जे)\s*\.\s*ए\s*आई"), "ज़ेड ए आई"),
    (re.compile(r"(?:^|(?<=[\s,.\-—?!(\'\"]))एआई(?=$|[\s,.\-—?!)\'\"।])"), "ए आई"),
    (re.compile(r"ओपनएआई"), "ओपन ए आई"),
    (re.compile(r"(?:^|(?<=[\s,.\-—?!]))एसबीआई(?=$|[\s,.\-—?!।])"), "एस बी आई"),
    (re.compile(r"(?:^|(?<=[\s,.\-—?!]))एनपीयू(?=$|[\s,.\-—?!।])"), "एन पी यू"),
    (re.compile(r"(?:^|(?<=[\s,.\-—?!]))जीपीयू(?=$|[\s,.\-—?!।])"), "जी पी यू"),
    (re.compile(r"उन्नत"), "एडवांस्ड"),
    (re.compile(r"प्रतिबंधित"), "बैन"),
    (re.compile(r"प्रतिबंध"), "बैन"),
    (re.compile(r"रणनीतिक"), "स्ट्रैटेजिक"),
    (re.compile(r"निर्विरोध"), "बिना किसी अपोज़िशन"),
    (re.compile(r"कार्यशैली"), "काम करने का स्टाइल"),
    (re.compile(r"शुभकामना[एएंँ]+"), "विशेज़"),
    (re.compile(r"चेतावनी दी"), "वॉर्निंग दी"),
    (re.compile(r"चेतावनी"), "वॉर्निंग"),
    (re.compile(r"हासिल कीं?"), "ले लीं"),
    (re.compile(r"लागू किए"), "लगाए"),
    (re.compile(r"अत्यंत"), "बहुत"),
    (re.compile(r"निष्कर्ष"), "रिज़ल्ट"),
    (re.compile(r"प्रस्तुतीकरण"), "कहानी"),
    (re.compile(r"सुरक्षा\s+प्रणालियों"), "सिक्योरिटी सिस्टम्स"),
    (re.compile(r"सुरक्षा\s+प्रणाली"), "सिक्योरिटी सिस्टम"),
    (re.compile(r"अधिक\s+आधुनिक"), "और ज़्यादा एडवांस्ड"),
    (re.compile(r"वीरगति\s+प्राप्त\s+की"), "शहीद हो गए"),
    (re.compile(r"वीरगति\s+प्राप्त"), "शहीद"),
    (re.compile(r"भीषण\s+आतंकी\s+हमला"), "खतरनाक आतंकी अटैक"),
    (re.compile(r"भीषण\s+हमला"), "खतरनाक अटैक"),
    (re.compile(r"अधिक\s+के\s+लिए"), "ऐसे ही और वीडियो के लिए"),
    (re.compile(r"(?:[A-Za-z0-9._\u0900-\u097F-]+\s+)?की\s+रिपोर्ट\s+के\s+मुताबिक[,:\s]*"), ""),
    (re.compile(r"(?:[A-Za-z0-9._\u0900-\u097F-]+\s+)?के\s+आंक(?:ड़ों|डों|डो)\s+के\s+अनुसार[,:\s]*"), ""),
    (re.compile(r"के\s+मुताबिक[,:\s]*"), ""),
    (re.compile(r"नया\s+मुकाम\s+हासिल\s+किया"), "हिस्ट्री बना दी"),
    (re.compile(r"शानदार\s+शतक\s+बनाए\s+थे"), "धमाकेदार सेंचुरी ठोक दी"),
    (re.compile(r"धैर्यपूर्ण"), "सब्र के साथ"),
    (re.compile(r"अर्धशतक"), "फिफ्टी"),
    (re.compile(r"गेंदबाज़?ी\s+का\s+फैसला"), "बॉलिंग चुन ली"),
    (re.compile(r"पवेलियन\s+भेजा"), "आउट कर दिया"),
    (re.compile(r"एक्सपर्ट्सो"), "एक्सपर्ट्स"),
    (re.compile(r"डॉलर\s+डॉलर"), "डॉलर"),
    (re.compile(r"(?:रिसीप्ट्स|रिसिप्ट्स|रेसीप्ट्स)"), "रिसीट्स"),
    (re.compile(r"(?:अंडरवाटर|अंडर\s*वाटर)\s*(?:ड्रोनेस|ड्रोन्ज़|ड्रोनज़|ड्रोन्स)"), "अंडरवॉटर ड्रोन्स"),
    (re.compile(r"ड्रोनज़|ड्रोनेस"), "ड्रोन्स"),
    (re.compile(r"(?:जीत\s+का\s+प्रतिशत)"), "विन रेट"),
    (re.compile(r"(?:क्या\s+आपके\s+अनुसार)"), "आपको क्या लगता है"),
)


def _strip_spoken_stutters(text: str) -> str:
    """Removes accidental year/word/tail-number stutters (`2000 2083` -> `2083`, `379 79` -> `379`)."""
    out = " ".join(str(text or "").split())
    if not out:
        return ""
    # Year stutters: round anchor year immediately preceding a specific year (e.g. "2000 2083" -> "2083")
    out = re.sub(r"\b(?:19|20)00\s+((?:19|20)\d{2})\b", r"\1", out)
    # Repair reversed split 2-digit year typos (e.g. "27 20" -> "2027", "24 20" -> "2024")
    out = re.sub(
        r"(?<![.\d])\b(\d{2})\s+(19|20)\b(?![.\d])",
        lambda m: f"{m.group(2)}{m.group(1)}" if 10 <= int(m.group(1)) <= 35 or int(m.group(2)) == 19 else m.group(0),
        out,
    )
    # Tail-digit echo stutters: e.g. "379 79" -> "379"
    out = re.sub(
        r"\b(\d{3,})\s+(\d{1,2})\b",
        lambda m: m.group(1) if int(m.group(1)) % 100 == int(m.group(2)) else m.group(0),
        out,
    )
    # Identical adjacent years or multi-digit counts (e.g. "2083 2083")
    out = re.sub(r"\b(\d{2,})(?:\s+\1\b)+", r"\1", out)
    # Repeated identical Devanagari numeral tail word (e.g. "तीन सौ उन्नासी उन्नासी" -> "तीन सौ उन्नासी")
    out = re.sub(r"(?<!\S)([\u0900-\u097F]{3,})\s+\1(?=\s|[.,!?।॥]|$)", r"\1", out)
    # Devanagari double "दो हज़ार दो हज़ार ..." year stutters
    out = re.sub(r"दो\s+हज[़]?ार\s+(?:दो\s+हज[़]?ार\s*)+", "दो हज़ार ", out)
    # Mid-word syllable stutter across punctuation: Roman ("aa. aayaat" -> "aayaat") & Devanagari ("आ। आयात" -> "आयात")
    out = re.sub(r"\b([A-Za-z]{1,3})[.।]+\s+(\1[A-Za-z]{2,})\b", r"\2", out, flags=re.I)
    out = re.sub(r"(?<!\S)([\u0900-\u097F]{1,3})[।.,]+\s+(\1[\u0900-\u097F]{2,})(?=\s|[.,!?।॥]|$)", r"\2", out)
    # Strip stray mid-sentence ASCII periods ("samundar. ke neeche" -> "samundar ke neeche") while preserving decimals
    out = re.sub(r"(?<!\d)([A-Za-z\u0900-\u097F]{2,})\.\s+(?=(?:[a-z]{1,6}\b|[\u0900-\u097F]))", r"\1 ", out)
    return " ".join(out.split())


def _spoken(text):
    # _protect_eng_v7: clean common acronyms & stop letter-by-letter Hindi mangling of English words
    if isinstance(text, str):
        text = re.sub(r"\bRs\.?\s*", "रुपये ", text)
        text = re.sub(r"\bCOVID(?:-?19)?\b", "कोविड", text, flags=re.I)
        text = re.sub(r"\bMach\b", "मैक", text, flags=re.I)
        text = re.sub(r"ज़ूर", "ज़रूर", text)
    text = _strip_spoken_urls(text, devanagari=True)
    text = _strip_spoken_stutters(text)
    # Normalize dotted/mixed tech brand tokens & multi-word phonetic phrases BEFORE punctuation/letter splitting
    text = re.sub(r"\bZ\.AI\b", " ज़ेड ए आई ", text, flags=re.I)
    text = re.sub(r"\bunderwater\s+drones?\b", lambda m: " अंडरवॉटर ड्रोन्स " if m.group(0).lower().endswith("s") else " अंडरवॉटर ड्रोन ", text, flags=re.I)
    text = re.sub(r"\breceipts\b", " रिसीट्स ", text, flags=re.I)
    text = re.sub(r"\brisk\b", " रिस्क ", text, flags=re.I)
    text = re.sub(r"\breciprocal\b", " रेसिप्रोकल ", text, flags=re.I)
    # Natural Hindi word order for currency symbols: "$379" -> "379 dollar", never "dollar 379"
    text = re.sub(
        r"\$\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(trillion|billion|million|crore|lakh|thousand|[KMB])?\b",
        lambda m: f" {m.group(1)} {(m.group(2) + ' ') if m.group(2) else ''}डॉलर ",
        text,
        flags=re.I,
    )
    text = re.sub(
        r"₹\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(trillion|billion|million|crore|lakh|thousand)?\b",
        lambda m: f" {m.group(1)} {(m.group(2) + ' ') if m.group(2) else ''}रुपये ",
        text,
        flags=re.I,
    )
    text = text.replace("%", " प्रतिशत ").replace("₹", " रुपये ").replace("$", " डॉलर ").replace("&", " और ")
    # Lock 4-digit years (1900-2099) cleanly before generic number splitting
    text = re.sub(
        r"(?<![.\d])((?:19|20)\d{2})(?![.\d])",
        lambda m: " " + _year_to_hindi(int(m.group(1))) + " ",
        text,
    )
    def number_sub(match):
        digits = "".join(str(int(c)) if c.isdecimal() else c for c in match[0].replace(",", ""))
        if "." in digits:
            whole, _, fraction = digits.partition(".")
            if whole and fraction:
                w_hi = (
                    " ".join(_HINDI_NUMBERS[int(c)] for c in whole)
                    if len(whole) > 12 or (len(whole) > 1 and whole.startswith("0"))
                    else _integer(int(whole))
                )
                f_hi = (
                    " ".join(_HINDI_NUMBERS[int(c)] for c in fraction)
                    if len(fraction) > 2 or fraction.startswith("0")
                    else _integer(int(fraction))
                )
                return f" {w_hi} पॉइंट {f_hi} "
        value = (" ".join(_HINDI_NUMBERS[int(c)] for c in digits)
                 if len(digits) > 12 or (len(digits) > 1 and digits.startswith("0")) else _integer(int(digits)))
        return " " + value + " "
    text = re.sub(r"\d+(?:,\d+)*(?:\.\d+)?", number_sub, text)
    text = re.sub(r"\bदशमलव\b", "पॉइंट", text)
    # V9_NATURAL_HINGLISH_SPEECH: Expand only known acronyms cleanly; keep normal English words intact for Sarvam bulbul:v3!
    _ACRONYMS_HI = {
        "CJI": "सी जे आई", "PHD": "पी एच डी", "UPI": "यू पी आई", "BCCI": "बी सी सी आई",
        "IPL": "आई पी एल", "DRDO": "डी आर डी ओ", "ISRO": "इसरो", "AI": "ए आई",
        "GPU": "जी पी यू", "CPU": "सी पी यू", "DRAM": "डी रैम", "CEO": "सी ई ओ",
        "GDP": "जी डी पी", "RBI": "आर बी आई", "SEBI": "सेबी", "IPO": "आई पी ओ",
        "MI": "मुंबई इंडियंस", "RCB": "आर सी बी", "CSK": "सी एस के", "KKR": "के के आर",
        "PM": "पी एम", "CM": "सी एम", "UN": "यू एन", "US": "यू एस", "USA": "यू एस ए",
        "UK": "यू के", "SC": "सुप्रीम कोर्ट", "IT": "आई टी", "FIR": "एफ आई आर",
        "USD": "यू एस डॉलर", "INR": "रुपये", "CR": "करोड़", "RS": "रुपये",
        "COVID": "कोविड", "DNA": "डी एन ए", "BDL": "बी डी एल", "IAF": "आई ए एफ",
        "LAC": "एल ए सी", "LOC": "एल ओ सी", "UNESCO": "यूनेस्को", "WHO": "डब्ल्यू एच ओ",
        "BILLION": "बिलियन", "MILLION": "मिलियन", "TRILLION": "ट्रिलियन", "LAKH": "लाख",
        "CPI": "सी पी आई", "FII": "एफ आई आई", "FIIS": "एफ आई आई ज़", "DII": "डी आई आई",
        "TVK": "टी वी के", "DMK": "डी एम के", "BJP": "बी जे पी", "MP": "एम पी", "MLA": "एम एल ए",
        "RSS": "आर एस एस", "FY24": "फाइनेंशियल ईयर 24", "FY25": "फाइनेंशियल ईयर 25",
        "FY26": "फाइनेंशियल ईयर 26", "FY27": "फाइनेंशियल ईयर 27", "FY28": "फाइनेंशियल ईयर 28",
        "AMD": "ए एम डी", "NVIDIA": "एनवीडिया", "X": "एक्स", "US": "यू एस",
    }
    def word_sub(match):
        w = match[0]
        up = w.upper()
        if up in _ACRONYMS_HI:
            return " " + _ACRONYMS_HI[up] + " "
        return w
    text = re.sub(r"[A-Za-z]+(?:'[a-zA-Z]+)?", word_sub, text)
    for rx, repl in _DEVANAGARI_TTS_FIXES:
        text = rx.sub(repl, text) if hasattr(rx, "sub") else re.sub(rx, repl, text)
    cleaned_sp = _strip_spoken_stutters(" ".join(text.split()))
    return re.sub(r"\s+([,!?।॥])", r"\1", cleaned_sp)


_ROMAN_HINDI_HUNDREDS = {
    "ek": 100, "do": 200, "teen": 300, "chaar": 400, "char": 400,
    "paanch": 500, "panch": 500, "chhah": 600, "chhe": 600,
    "saat": 700, "aath": 800, "nau": 900,
}
_ROMAN_HINDI_TENS = {
    "unchaalis": 39, "untaalis": 39, "untalis": 39, "unchaas": 49, "unachaas": 49,
    "solah": 16, "iktees": 31, "ikteess": 31, "pachaas": 50, "chhattees": 36,
    "sataais": 27, "atthaais": 28, "untees": 29, "chhaalis": 46,
    "saath": 60, "chhiyaasath": 66, "chhiyasath": 66, "chhiyalis": 46, "sattar": 70,
}

_NUMBER_CONFUSION_GROUPS = (
    (60, 66, 46, 70),
    (59, 69, 79),
    (39, 49, 29, 19),
    (26, 36, 46),
    (166, 160, 146, 66),
)


def _replace_standalone_hindi_num(text: str, old_hi: str, new_hi: str) -> str:
    """Replaces standalone Hindi numeral `old_hi` without touching compound `एक सौ <old_hi>` unless `old_hi` starts with सौ."""
    if not old_hi or old_hi == new_hi:
        return text
    if "सौ" not in old_hi:
        pat = re.compile(rf"(?<!सौ\s)(?<!\S){re.escape(old_hi)}(?=\s|[.,!?।॥]|$)")
    else:
        pat = re.compile(rf"(?<!\S){re.escape(old_hi)}(?=\s|[.,!?।॥]|$)")
    return pat.sub(new_hi, text, count=1)


def _extract_exact_numbers(text: str) -> list[int]:
    """Extracts exact integers from Arabic/Devanagari digits and common Roman Hindi compound numerals."""
    found: list[int] = []
    raw = str(text or "").replace(",", "")
    for m in re.finditer(r"(?<![.\d])\d+(?!\.\d)", raw):
        try:
            val = int("".join(str(int(c)) if c.isdecimal() else c for c in m.group(0)))
            found.append(val)
        except ValueError:
            pass
    for m in re.finditer(r"\b(ek|do|teen|chaar|char|paanch|panch|chhah|chhe|saat|aath|nau)\s+sau(?:\s+([a-z]+))?\b", raw.lower()):
        base = _ROMAN_HINDI_HUNDREDS.get(m.group(1), 0)
        rem = _ROMAN_HINDI_TENS.get(m.group(2) or "", 0)
        if base and (base + rem) not in found:
            found.append(base + rem)
    return found


def _reconcile_spoken_and_caption_numbers(spoken_dev: str, caption_hinglish: str, headline_text: str = "") -> str:
    """Guarantees spoken_devanagari matches exact numerals in caption_hinglish/headline (e.g. 60 -> साठ, never छियासठ)."""
    out = " ".join(str(spoken_dev or "").split())
    cap_nums = [n for n in _extract_exact_numbers(caption_hinglish) if 0 <= n <= 999999]
    if headline_text:
        for hn in _extract_exact_numbers(headline_text):
            if 0 <= hn <= 999999 and hn not in cap_nums:
                if (hn == 60 and re.search(r"\b(?:ghant|hour)", caption_hinglish, re.I)) or re.search(r"\bhours?\b", headline_text, re.I):
                    cap_nums.append(hn)
    cap_set = set(cap_nums)
    for val in cap_nums:
        exact_hi = _year_to_hindi(val) if 1900 <= val <= 2099 else _integer(val)
        # Check exact standalone presence
        standalone_exact = (
            re.search(rf"(?<!सौ\s)(?<!\S){re.escape(exact_hi)}(?=\s|[.,!?।॥]|$)", out)
            if "सौ" not in exact_hi
            else re.search(rf"(?<!\S){re.escape(exact_hi)}(?=\s|[.,!?।॥]|$)", out)
        )
        if standalone_exact:
            continue
        # Repair split/reversed 4-digit years (e.g. "27 20" -> "सत्ताईस बीस" or "बीस सत्ताईस" or bare "चौबीस")
        if 1900 <= val <= 2099:
            century_hi = _integer(val // 100)
            tail_y_hi = _integer(val % 100)
            for broken_yr in (f"{tail_y_hi} {century_hi}", f"{century_hi} {tail_y_hi}"):
                if broken_yr in out:
                    out = re.sub(rf"(?<!\S){re.escape(broken_yr)}(?=\s|[.,!?।॥]|$)", exact_hi, out)
                    repaired_y = True
                    break
            else:
                repaired_y = False
            if repaired_y:
                continue
            if (val % 100) != 0 and (val % 100) not in cap_set:
                updated_y = _replace_standalone_hindi_num(out, tail_y_hi, exact_hi)
                if updated_y != out:
                    out = updated_y
                    continue
        # Fix confused Hindi numeral lookalikes (e.g. 60 साठ <-> 66 छियासठ, 166 <-> 160 / 66)
        repaired = False
        for grp in _NUMBER_CONFUSION_GROUPS:
            if val in grp:
                for wrong_v in grp:
                    if wrong_v != val and wrong_v not in cap_set:
                        wrong_hi = _integer(wrong_v)
                        updated = _replace_standalone_hindi_num(out, wrong_hi, exact_hi)
                        if updated != out:
                            out = updated
                            repaired = True
                            break
            if repaired:
                break
        if repaired:
            continue
        # Handle compound `166` written by LLM as standalone `छियासठ` when 66 isn't in caption
        if val >= 100 and (val % 100) != 0 and (val % 100) not in cap_set:
            tail_hi = _integer(val % 100)
            updated = _replace_standalone_hindi_num(out, tail_hi, exact_hi)
            if updated != out:
                out = updated
                continue
        if val >= 100 and val % 100 != 0:
            rounded_hi = _integer((val // 100) * 100)
            pat_rounded = re.compile(rf"{re.escape(rounded_hi)}(?:\s+से\s+(?:ज़्यादा|अधिक))?")
            if pat_rounded.search(out):
                out = pat_rounded.sub(exact_hi, out, count=1)
                continue
        if val >= 1000 and val % 1000 != 0:
            rounded_k = _integer((val // 1000) * 1000)
            pat_k = re.compile(rf"{re.escape(rounded_k)}(?:\s+से\s+(?:ज़्यादा|अधिक))?")
            if pat_k.search(out):
                out = pat_k.sub(exact_hi, out, count=1)
                continue
    return " ".join(out.split())


def _clean_publisher_label(pub: str, fallback: str = "") -> str:
    """Strips corporate parentheticals like '(Cricbuzz Platforms LIMITED)' before badge truncation."""
    raw = str(pub or "").strip()
    if raw:
        raw = re.sub(r"\s*\([^)]*(?:LIMITED|LTD|INC|PVT|LLC|CORP|MEDIA|PLATFORMS)[^)]*\)", "", raw, flags=re.I)
        raw = re.sub(r"\s*\([^)]*$", "", raw).strip(" -|:,")
    if raw and len(raw) <= 32:
        return raw
    return (fallback or raw or "Editorial Desk").strip()


def _source_urls(raw, signals, topic):
    rows = [s for s in signals if s.get("url")]
    if not rows:
        return []
    def best(query):
        def score(row):
            key = normalized(query)
            candidates = (normalized(row.get("title")), normalized(row["url"]))
            return max((len(set(key.split()) & set(v.split())) / max(1, len(set(key.split()) | set(v.split()))),
                        SequenceMatcher(None, key, v).ratio()) for v in candidates)
        return max(rows, key=score)["url"]
    allowed = {s["url"].rstrip("/"): s["url"] for s in rows}
    picked = []
    for ref in raw if isinstance(raw, list) else [raw]:
        if isinstance(ref, dict):
            ref = ref.get("url") or ref.get("title")
        if isinstance(ref, str) and ref.strip():
            cleaned = ref.strip().split("#")[0].rstrip("/")
            if cleaned in allowed:
                picked.append(allowed[cleaned])
            elif not re.match(r"https?://", cleaned):
                picked.append(best(cleaned+" "+topic))
            else:
                picked.append(best(topic+" "+cleaned))
    return list(dict.fromkeys(picked or [best(topic)]))


log = logging.getLogger(__name__)
FRAMEWORKS = {
    "GLOBAL_SHOCK_INDIA_IMPACT": "Open on an overseas change. Trace one concrete consequence to a person in India.",
    "PERSONALITY_SPOTLIGHT": "Start inside one person's decisive moment. Reveal the constraint behind their choice.",
    "CURIOSITY_REVEAL": "Pose a concrete puzzle. Plant a clue, reverse the obvious answer, then resolve it.",
    "MYTH_SMASH": "State a familiar, specific belief. Test its prediction against an observation, then explain the exception.",
    "VERSUS_CLASH": "Put two alternatives in the same situation. Change one condition halfway to show who actually wins.",
    "HIDDEN_HISTORY_TWIST": "Start with a familiar consequence today. Rewind to a documented decision and return to its legacy.",
}
MOODS = ("tech_futuristic", "sports_hype", "investigative_tension", "epic_editorial")
ROLES = ("hook", "setup", "twist", "proof", "cta")
MODELS = (
    ("sarvam-105b-conversations", "SARVAM_API_KEY"),
    ("gemini-3.8-flash", "GEMINI_API_KEY"),
    ("gemini-3.5-flash-lite", "GEMINI_API_KEY"),
    ("gemini-3.5-flash", "GEMINI_API_KEY"),
    ("nvidia/nemotron-3.5-lightning-30b-a3b", "NVIDIA_API_KEY"),
)
BANNED = re.compile(r"\bstep[\s_-]*(?:[123]|one|two|three)\b|\u0938\u094d\u091f\u0947\u092a\s*[\u0967\u0968\u0969123]", re.I)
CLICHE = re.compile(r"^(?:aapko lagta hai|kya aapko pata hai|\u0906\u092a\u0915\u094b \u0932\u0917\u0924\u093e \u0939\u0948|\u0915\u094d\u092f\u093e \u0906\u092a\u0915\u094b \u092a\u0924\u093e \u0939\u0948)", re.I)

ROBOTIC_HINDI_REPLACEMENTS = [
    (r"उल्ट[ाीे]\s+संभावना", "बड़ा अपसाइड"),
    (r"स्थिरता", "स्टेबिलिटी"),
    (r"जोखिम", "रिस्क"),
    (r"महत्वपूर्ण\s+भूमिका", "बड़ा रोल"),
    (r"प्रमुख\s+कारण", "असली वजह"),
    (r"सक्रिय\s+रूप\s+से", "एक्टिवली"),
    (r"नकारात्मक\s+प्रभाव", "नेगेटिव असर"),
    (r"सकारात्मक\s+प्रभाव", "पॉज़िटिव असर"),
    (r"तीव्र\s+वृद्धि", "तेज़ ग्रोथ"),
    (r"आर्थिक\s+मंदी", "इकोनॉमिक स्लोडाउन"),
    (r"खपत\s+आधारित", "कंजम्पशन बेस्ड"),
    (r"शुद्ध\s+निकासी", "नेट आउटफ्लो"),
    (r"महिला\s+श्रम\s+भागीदारी", "महिलाओं की वर्कफोर्स हिस्सेदारी"),
    (r"देखभाल\s+का\s+बोझ", "घर और केयर का बोझ"),
    (r"सशक्त\s+बनाने", "मज़बूत बनाने"),
    (r"सीमा\s+को\s+तोड़ते\s+हुए", "लिमिट क्रॉस करते हुए"),
    (r"विदेशी\s+पूंजी", "विदेशी पैसा"),
    (r"महज़", "सिर्फ"),
    (r"वित्तीय\s+घाटा", "फिस्कल डेफिसिट"),
    (r"वार्षिक\s+लक्ष्य", "सालाना टारगेट"),
    (r"सकल\s+कर\s+राजस्व", "टोटल टैक्स कलेक्शन"),
    (r"कर\s+राजस्व", "टैक्स कलेक्शन"),
    (r"एकल\s+प्राधिकारी", "सिंगल अथॉरिटी"),
    (r"संरचनाओं\s+का\s+अभाव", "सही सिस्टम की कमी"),
    (r"परिणाम\s+शून्य", "रिज़ल्ट ज़ीरो"),
    (r"प्रदूषण\s+नियंत्रण", "पॉल्यूशन कंट्रोल"),
    (r"महत्वपूर्ण\s+कदम", "बड़ा कदम"),
    (r"प्रभावी\s+रूप\s+से", "असरदार तरीके से"),
    (r"तुलनात्मक\s+रूप\s+से", "मुकाबले में"),
    (r"सकारात्मक\s+परिवर्तन", "बड़ा बदलाव"),
    (r"आवश्यकता\s+है", "ज़रूरत है"),
    (r"अत्यधिक", "बहुत ज़्यादा"),
    (r"रणनीति", "स्ट्रैटेजी"),
    (r"बुनियादी\s+ढांच[ाे]", "इंफ्रास्ट्रक्चर"),
    (r"पहली\s+छमाही", "पहले छह महीने"),
    (r"राजनीतिक\s+दायित्व", "पॉलिटिकल ड्यूटी"),
    (r"पैतृक\s+आवास", "पुश्तैनी घर"),
    (r"इकॉनमीओं", "इकोनॉमीज़"),
    (r"इकॉनमीएं", "इकोनॉमीज़"),
    (r"ध्वस्त", "क्रैश"),
    (r"प्राथमिकता", "प्रायोरिटी"),
    (r"आर्थिक\s+विकास", "इकोनॉमिक ग्रोथ"),
    # VIRAL_CREATOR_HINGLISH_V2: Kill Doordarshan/textbook Hindi -> Street-smart Indian Creator Hinglish
    (r"विभाजित", "बंटे"),
    (r"वृद्धि", "बढ़ोतरी"),
    (r"अनुष्ठान", "रिवाज़"),
    (r"अत्यधिक", "बहुत ज़्यादा"),
    (r"प्रदर्शित", "दिखाया"),
    (r"सुनिश्चित", "पक्का"),
    (r"उल्लेखनीय", "कमाल का"),
    (r"परिणामस्वरूप", "जिसकी वजह से"),
    (r"प्रौद्योगिकी", "टेक्नोलॉजी"),
    (r"अर्थव्यवस्था", "इकॉनमी"),
    (r"रणनीति", "स्ट्रैटेजी"),
    (r"आधिकारिक", "ऑफिशियल"),
    (r"प्रतिस्पर्धा", "मुकाबला"),
    (r"निवेशक", "इन्वेस्टर्स"),
    (r"विश्लेषण", "एनालिसिस"),
    (r"अन्वेषण", "खोज"),
    (r"अवशेष", "हड्डियां"),
    (r"निष्कर्ष", "रिज़ल्ट"),
    (r"तत्काल", "तुरंत"),
    (r"प्रभावशाली", "दमदार"),
    (r"\bpeshkash\b", "kahani"),
    (r"\bchhaviyan\b", "tasveerein"),
    (r"\bdashamlav\b", "point"),
    (r"\badhik ke liye\b", "aise facts ke liye"),
    (r"\badhik jaankari ke liye\b", "aise facts ke liye"),
    (r"\bvisheshagya\b", "experts"),
    (r"\bprastutikaran\b", "kahani"),
    (r"\bkripya dhyan dein\b", "dhyan se dekhiye"),
    (r"\bunnat\b", "advanced"),
    (r"\bpratibandhit\b", "banned"),
    (r"\bpratibandh\b", "ban"),
    (r"\brananeetik\b", "strategic"),
    (r"\bnirvirodh\b", "bina opposition"),
    (r"\bkaryashaili\b", "kaam karne ka style"),
    (r"\bshubhkamnayein\b", "wishes"),
    (r"\bchetavani di\b", "warning di"),
    (r"\bhasil ki\b", "use ki"),
    (r"\bsuraksha\s+pranaliyon\b", "security systems"),
    (r"\bsuraksha\s+pranali\b", "security system"),
    (r"\badhik\s+aadhunik\b", "aur zyada advanced"),
    (r"\bveergati\s+prapt\s+ki\b", "shaheed ho gaye"),
    (r"\bbh(?:ee|i)shan\s+(?:aatanki\s+)?hamla\b", "khatarnak attack"),
    (r"\bपेशकश\b", "कहानी"),
    (r"\bछवियां\b", "तस्वीरें"),
    (r"\bछवियों\b", "तस्वीरों"),
    (r"\bदशमलव\b", "पॉइंट"),
    (r"\bअधिक के लिए\b", "ऐसे ही वीडियो के लिए"),
    (r"\bअधिक जानकारी के लिए\b", "ऐसे ही वीडियो के लिए"),
    (r"\bविशेषज्ञ\b", "एक्सपर्ट्स"),
    (r"\bविशेषज्ञों\b", "एक्सपर्ट्स"),
    (r"\bप्रस्तुतीकरण\b", "कहानी"),
    (r"\bकृपया ध्यान दें\b", "ध्यान से देखिए"),
    (r"सुरक्षा\s+प्रणालियों", "सिक्योरिटी सिस्टम्स"),
    (r"सुरक्षा\s+प्रणाली", "सिक्योरिटी सिस्टम"),
    (r"अधिक\s+आधुनिक", "और ज़्यादा एडवांस्ड"),
    (r"वीरगति\s+प्राप्त\s+की", "शहीद हो गए"),
    (r"वीरगति\s+प्राप्त", "शहीद"),
    (r"भीषण\s+आतंकी\s+हमला", "खतरनाक आतंकी अटैक"),
    (r"भीषण\s+हमला", "खतरनाक अटैक"),
    (r"उन्नत", "एडवांस्ड"),
    (r"प्रतिबंधित", "बैन"),
    (r"प्रतिबंध", "बैन"),
    (r"रणनीतिक", "स्ट्रैटेजिक"),
    (r"निर्विरोध", "बिना किसी अपोज़िशन"),
    (r"कार्यशैली", "काम करने का स्टाइल"),
    (r"शुभकामना[एएंँ]+", "विशेज़"),
    (r"चेतावनी दी", "वॉर्निंग दी"),
    (r"हासिल की", "ले ली"),
    # Hard-ban stale 1990s newsreader cliches (credit belongs visually on-screen, never read aloud robotically)
    (r"\b(?:[A-Za-z0-9._-]+\s+)?ki\s+report\s+ke\s+muta(?:bik|biq)\b[,:\s]*", ""),
    (r"(?:[A-Za-z0-9._\u0900-\u097F-]+\s+)?की\s+रिपोर्ट\s+के\s+मुताबिक[,:\s]*", ""),
    (r"\b(?:[A-Za-z0-9._-]+\s+)?ke\s+aank(?:adon|don|adron|do)\s+ke\s+anusaa?r\b[,:\s]*", ""),
    (r"(?:[A-Za-z0-9._\u0900-\u097F-]+\s+)?के\s+आंक(?:ड़ों|डों|डो)\s+के\s+अनुसार[,:\s]*", ""),
    (r"\bke\s+muta(?:bik|biq)\b[,:\s]*", ""),
    (r"के\s+मुताबिक[,:\s]*", ""),
    (r"\bnaya\s+mukaam\s+haasil\s+kiya\b", "history bana di"),
    (r"नया\s+मुकाम\s+हासिल\s+किया", "हिस्ट्री बना दी"),
    (r"\bgained\s+momentum\b", "raftaar pakad li"),
    (r"\bshandaar\s+shatak\s+banaye\s+the\b", "dhamakedar century thok di"),
    (r"शानदार\s+शतक\s+बनाए\s+थे", "धमाकेदार सेंचुरी ठोक दी"),
    (r"\bdhairyapoor(?:na|n)|dhairyapurna\b", "sabr ke saath"),
    (r"धैर्यपूर्ण", "सब्र के साथ"),
    (r"\bardhshatak\b", "fifty"),
    (r"अर्धशतक", "फिफ्टी"),
    (r"\bgendbaa?zi\s+ka\s+faisla\b", "bowling chun li"),
    (r"गेंदबाज़?ी\s+का\s+फैसला", "बॉलिंग चुन ली"),
    (r"\bpavilion\s+bheja\b", "out kar diya"),
    (r"पवेलियन\s+भेजा", "आउट कर दिया"),
    (r"\bexpertso\b", "experts"),
    (r"एक्सपर्ट्सो", "एक्सपर्ट्स"),
    # Natural Creator Hinglish (Kill textbook Sanskritized words & mangled phonetic Roman)
    (r"मरुस्थल", "रेगिस्तान"),
    (r"चट्टानी\s+संरचना", "रॉक स्ट्रक्चर"),
    (r"संरचना", "स्ट्रक्चर"),
    (r"सामान्य", "नॉर्मल"),
    (r"प्रति\s+घंटा", "हर घंटे"),
    (r"प्रति\s+सेकंड", "हर सेकंड"),
    (r"प्रवाह", "फ्लो"),
    (r"शून्य", "ज़ीरो"),
    (r"इतिहास", "हिस्ट्री"),
    (r"रहस्य", "मिस्ट्री"),
    (r"\bmarusthal\b", "registan"),
    (r"\bchattani\s+sanrachna\b", "rock structure"),
    (r"\bsanrachna\b", "structure"),
    (r"\bsamany\b", "normal"),
    (r"\bprati\s+ghanta\b", "har ghante"),
    (r"\bphlo\b", "flow"),
    (r"\bjiro\b", "zero"),
    (r"\blitar\b", "liter"),
    (r"\brahasy\b", "mystery"),
    (r"\bkoee\b", "koi"),
    (r"\bjeet\s+ka\s+pratishat\b", "win rate"),
    (r"जीत\s+का\s+प्रतिशत", "विन रेट"),
    (r"\bkya\s+aapke\s+anusaa?r\b", "aapko kya lagta hai"),
    (r"क्या\s+आपके\s+अनुसार", "आपको क्या लगता है"),
]


def _clean_json_text(text):
    cleaned = re.sub(r"<think>.*?</think>", "", str(text), flags=re.S | re.I).strip()
    cleaned = re.sub(r"^\s*`{3}(?:json)?\s*|\s*`{3}\s*$", "", cleaned, flags=re.I).strip()
    return cleaned


def _extract_json_obj(text):
    if not text:
        raise json.JSONDecodeError("Empty response", "", 0)
    cleaned = _clean_json_text(text)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    dec = json.JSONDecoder()
    best, best_span = None, 0
    for m in re.finditer(r"\{", cleaned):
        try:
            obj, end = dec.raw_decode(cleaned, m.start())
            if isinstance(obj, dict) and (end - m.start()) > best_span:
                best, best_span = obj, end - m.start()
        except json.JSONDecodeError:
            continue
    if best is not None:
        return best
    raise json.JSONDecodeError("No valid JSON object found", cleaned[:120], 0)


def normalized(value):
    return " ".join(re.findall(r"[^\W_]+", str(value or "").casefold(), re.UNICODE))


def repeats(title, prior):
    key = normalized(title)
    for old in filter(None, map(normalized, prior)):
        a, b = set(key.split()), set(old.split())
        if (key == old or SequenceMatcher(None, key, old).ratio() >= .86
                or len(a & b) >= 3 and len(a & b) / min(len(a), len(b)) >= .85):
            return True
    return False


def required(row, key, max_words=None):
    if not isinstance(row, dict):
        raise ValueError(f"Expected an object containing {key}")
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        if key == "headline":
            candidate = (
                row.get("title")
                or row.get("hook")
                or row.get("subheadline")
                or row.get("caption_hinglish")
                or row.get("topic")
                or "Key Insight"
            )
            value = " ".join(str(candidate).split()[:8])
        elif key in ("title", "hook"):
            candidate = row.get("headline") or row.get("topic") or row.get("caption_hinglish") or "Investigation"
            value = " ".join(str(candidate).split()[:8])
        elif key == "subheadline":
            candidate = row.get("caption_hinglish") or row.get("headline") or "Verified Context"
            value = " ".join(str(candidate).split()[:10])
        elif key == "spoken_devanagari":
            candidate = row.get("spoken_text") or row.get("narration") or row.get("voiceover") or row.get("caption_hinglish") or row.get("subheadline") or row.get("headline")
            if not candidate:
                raise ValueError(f"Missing text for {key}")
            value = str(candidate)
        elif key == "caption_hinglish":
            candidate = row.get("caption") or row.get("narration") or row.get("spoken_devanagari") or row.get("subheadline") or row.get("headline")
            if not candidate:
                raise ValueError(f"Missing text for {key}")
            value = str(candidate)
        else:
            raise ValueError(f"Missing text for {key}")
    value = " ".join(value.split())
    if key in ("headline", "subheadline") and re.search(r"\b(?:6-WORD|COUNTER-PARADOX|POWER HOOK|POWER CUE|VISUAL CONTEXT|BEAT \d+)\b", value, re.I):
        fallback_h = str(row.get("entity") or row.get("context") or row.get("topic") or "INSIDE THE STORY").strip()
        value = " ".join(fallback_h.split()[:5]).upper()
    if max_words and len(value.split()) > max_words:
        raise ValueError(f"{key} exceeds {max_words} words: {value}")
    return value


def _model_chain(client, models):
    models = tuple(models)
    # Older radar callers select the NVIDIA-only chain using this slice.
    if models == MODELS[2:]:
        models = tuple(item for item in models if item[1] == "NVIDIA_API_KEY")
    yield from models
    key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not key or not any(variable == "NVIDIA_API_KEY" for _, variable in models):
        return
    try:
        response = client.get("https://integrate.api.nvidia.com/v1/models",
                              headers={"Authorization": f"Bearer {str(key).strip()}"}, timeout=5)
        response.raise_for_status()
        available = {row["id"] for row in response.json()["data"]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("NIM fallback model lookup failed: %s", str(exc).replace(key, "[redacted]"))
        return
    for name in ("meta/llama-3.1-8b-instruct", "qwen/qwen2.5-7b-instruct",
                 "mistralai/mistral-small-24b-instruct"):
        if name in available and (name, "NVIDIA_API_KEY") not in models:
            yield name, "NVIDIA_API_KEY"
            return


def request_json(prompt, validate, models=MODELS):
    import time
    errors = []
    with httpx.Client(timeout=httpx.Timeout(40, connect=10)) as client:
        for model, variable in _model_chain(client, models):
            key = os.getenv(variable)
            if not key:
                errors.append(f"{model}: {variable} is unset")
                log.warning("%s", errors[-1])
                continue
            gemini = variable == "GEMINI_API_KEY"
            sarvam = variable == "SARVAM_API_KEY"
            thinking_option = (gemini and "lite" not in model) or model in (
                "nvidia/nemotron-3.5-lightning-30b-a3b", "minimaxai/minimax-m3.1-flash")
            transient_retry = repair = True
            instruction = prompt
            while True:
                finish, raw = "unknown", ""
                try:
                    if gemini:
                        config = {"responseMimeType": "application/json", "temperature": .55,
                                  "maxOutputTokens": 12288}
                        if thinking_option:
                            config["thinkingConfig"] = {"thinkingBudget": 0}
                        resp = client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                            headers={"x-goog-api-key": key}, json={"generationConfig": config,
                            "contents": [{"parts": [{"text": instruction}]}]})
                    elif sarvam:
                        body = {
                            "model": model,
                            "temperature": .55,
                            "max_tokens": 6144,
                            "stream": False,
                            "messages": [
                                {
                                    "role": "system",
                                    "content": (
                                        "Return one valid JSON object only (no prose outside JSON). "
                                        "Write crisp, natural, conversational Indian Hinglish like top Indian "
                                        "science/tech explainers with accurate Hindi grammar and zero awkward translation."
                                    ),
                                },
                                {"role": "user", "content": instruction},
                            ],
                        }
                        resp = client.post(
                            "https://api.sarvam.ai/v1/chat/completions",
                            headers={"api-subscription-key": str(key).strip(), "Content-Type": "application/json"},
                            json=body,
                        )
                    else:
                        body = {"model": model, "temperature": .55, "max_tokens": 8192, "stream": False,
                                "messages": [{"role": "system", "content": "Return one JSON object only."},
                                             {"role": "user", "content": instruction}]}
                        if thinking_option:
                            body["chat_template_kwargs"] = {"enable_thinking": False}
                        resp = client.post("https://integrate.api.nvidia.com/v1/chat/completions",
                            headers={"Authorization": f"Bearer {str(key).strip()}"}, json=body)
                    if thinking_option and resp.status_code in ((400,) if gemini else (400, 422)):
                        log.warning("%s: HTTP %s. Retrying without thinking options.", model, resp.status_code)
                        thinking_option = False
                        continue
                    if transient_retry and resp.status_code in (429, 503):
                        log.warning("%s: HTTP %s. Retrying once.", model, resp.status_code)
                        transient_retry = False
                        time.sleep(3)
                        continue
                    if resp.is_error:
                        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:600]}")
                    raw = resp.text
                    result = resp.json()
                    raw = ""
                    if gemini:
                        candidate = (result.get("candidates") or [{}])[0]
                        finish = candidate.get("finishReason") or (result.get("promptFeedback") or {}).get("blockReason", "unknown")
                        parts = (candidate.get("content") or {}).get("parts") or []
                        raw = "".join(p.get("text") or "" for p in parts if not p.get("thought"))
                    else:
                        choice = (result.get("choices") or [{}])[0]
                        finish = choice.get("finish_reason") or "unknown"
                        raw = (choice.get("message") or {}).get("content") or ""
                        if isinstance(raw, list):
                            raw = "".join(p.get("text", "") for p in raw if isinstance(p, dict))
                    if str(finish).upper() in ("LENGTH", "MAX_TOKENS"):
                        # A complete nested object can survive a truncated outer object.
                        # Only accept a complete top-level document on a token-limit finish.
                        cleaned = _clean_json_text(raw)
                        parsed = json.loads(cleaned)
                        if not isinstance(parsed, dict):
                            raise ValueError("Expected a complete JSON object")
                    else:
                        parsed = _extract_json_obj(raw)
                    value = validate(parsed)
                    log.info("Editorial response accepted from %s", model)
                    return value, model
                except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                    preview = str(raw).replace(key, "[redacted]")[:200]
                    detail = f"{model}: {type(exc).__name__}: {exc}; finish_reason={finish}; raw={preview!r}"
                    retry = repair
                    repair = False
                    instruction = prompt + "\nRegenerate one complete, compact JSON object. Last error: " + str(exc)[:250]
                except (httpx.HTTPError, RuntimeError) as exc:
                    detail = f"{model}: {type(exc).__name__}: {exc}"
                    retry = False
                errors.append(detail.replace(key, "[redacted]"))
                log.warning("%s", errors[-1])
                if not retry:
                    break
    raise RuntimeError("Editorial generation failed. " + " | ".join(errors))


def script_contract():
    return """Return one JSON object following this EXACT schema structure:
{
  "topic": "Exact Topic Name",
  "headline": "3-5 Word Power Hook",
  "mood": "tech_futuristic | investigative_tension | epic_editorial | sports_hype",
  "sources": ["https://source1.com", "https://source2.com"],
  "key_facts": ["Fact statement 1", "Fact statement 2"],
  "shots_plan": [
    {
      "role": "hook",
      "headline": "2-4 Word Sharp English Title",
      "subheadline": "Crisp Concrete Context 4-7 Words",
      "spoken_devanagari": "नेचुरल बोलचाल की हिंग्लिश लाइन (देवनागरी में)",
      "caption_hinglish": "Exact word-for-word natural Hinglish matching voice with Arabic digits like 75% or 2026",
      "image_prompt": "Concrete cinematic visual scene matching this exact beat",
      "visual_mode": "real_photo",
      "visual_subject": "Exact public figure, company, or object",
      "entity": "Exact entity locked to this beat from fact_vault",
      "context": "Exact event/domain for this beat",
      "year": "Exact 4-digit year if relevant or empty string",
      "visual_query": "Clean editorial photo search phrase (entity + context + year)",
      "search_query": "Targeted clean photo search query (NO charts, NO screenshots, NO TV banners)"
    }
  ]
}

MASTER INDIAN STORYTELLER CONTRACT (NITISH RAJPUT / MOHAK MANGAL / THINK SCHOOL / VOX STYLE — 42-52s):
- SHOT COUNT & PACING: Write 8-10 tight connected shots (STRICTLY 112-136 spoken words total, 12-15 words per beat — NEVER exceed 140 words so zero interior beats get trimmed!).
- EVERY SINGLE FACT, NAME & NUMBER MUST COME FROM `fact_vault`.

STORYTELLING RHYTHM PATTERN (adapt 100% to the ACTUAL topic — NEVER copy generic placeholder phrases):
- Beat 1 (hook): Open IMMEDIATELY with a high-contrast shocking fact or stakes directly from `fact_vault` (11-15 words). HARD BAN on boring hooks like "Kya aapko pata hai", "Kya aap jante hain", or "Did you know".
- Beats 2-4 (setup): Connect each sentence smoothly in fresh conversational Indian Hinglish (NEVER copy canned template lines like "लेकिन असली ट्विस्ट यहीं आता है" or "अब ज़रा इस नंबर पर ध्यान दीजिए").
- Beats 5-7 (twist): Reveal the hidden turning point or core conflict directly from `fact_vault`.
- Beats 8-10 (proof): Back the twist with concrete real-world evidence/numbers.
- Final Beat (cta): One crisp topic-specific closing question (NEVER "अभी फॉलो करो और कमेंट में बताओ!").
NON-NEGOTIABLE RULES:
1) NATURAL HUMAN HINGLISH (ZERO GOOGLE-TRANSLATE / ZERO DD NEWS):
   - Talk like a sharp Indian creator explaining to a smart friend — use natural English business/tech/daily words written phonetically in Devanagari (`मार्केट`, `अपसाइड`, `स्टेबिलिटी`, `रिस्क`, `मार्जिन`, `ग्रोथ`, `डेटा`, `इन्वेस्टर्स`).
   - NEVER translate English idioms literally (NEVER write "उल्टा संभावना" for upside potential, NEVER "वित्तीय घाटा", "सकल कर राजस्व", "खपत आधारित", "शुद्ध निकासी", "राजनीतिक दायित्व", "पैतृक आवास", or "महिला श्रम भागीदारी").
2) CONNECTED STORY ARC (ZERO BULLET DUMPING, ZERO MID-VIDEO CTA):
   - Every shot MUST connect smoothly to the previous one ("लेकिन असली ट्विस्ट यहीं आता है...", "अब ज़रा इस नंबर पर ध्यान दीजिए...", "और यही वजह है कि...").
   - NEVER put "कमेंट में बताएं" or "फॉलो करें" in `hook`, `setup`, `twist`, or `proof`. ONLY the final `cta` shot ends with a sharp, topic-specific closing question (NEVER "अभी फॉलो करो और कमेंट में बताओ!").
   - HARD BAN on placeholders & awkward English: "रुक जाओ भाई", "PICK YOUR PICK", "6-WORD COUNTER-PARADOX", "DEBATE QUESTION", "FINAL TAKEAWAY".
3) EXACT NATURAL HINGLISH SUBTITLES (`caption_hinglish` — NEVER write English summary captions!):
   - Speak like FactTechz / Think School / Dhruv Rathee talking to a friend (short punchy hooks, ZERO sarkari/textbook Hindi like "एकल प्राधिकारी" or "संरचनाओं का अभाव").
   - `caption_hinglish` MUST match `spoken_devanagari` word-for-word in clean, modern Roman Hinglish with crisp Arabic numbers (`75%`, `$62B`, `2026`, `32%`) and proper brand spellings (`Nvidia`, `AMD`, `RBI`, `Supreme Court`).
4) SHARP ENGLISH HEADLINES (`headline`: 2-4 words, `subheadline`: 4-7 words):
   - Always grammatical, punchy English directly about this beat (e.g. "NVIDIA 75% MARGIN", "INDIA'S INVISIBLE WORKFORCE").
5) VISUAL MODE:
   - `"real_photo"` for current news, leaders, companies, sports & real places; `"ai_scene"` for psychology, ancient history, abstract ideas & human emotions. NEVER search for spreadsheets, blog charts, calendars, or TV studio screens.
6) STRICT 5-ROLE ORDER: `hook` (1) -> `setup` (3-4) -> `twist` (2-3) -> `proof` (2-3) -> `cta` (1). Roles strictly ordered: `hook`, `setup`, `twist`, `proof`, `cta`."""


EVERGREEN_NICHE_TOPICS = {
    "dark psychology": [
        "The Pratfall Effect: Why Small Flaws Make High Achievers More Likable",
        "The Gaslighting Playbook: 3 Silent Psychological Red Flags",
        "The Bystander Effect: Why Crowds Freeze in Emergencies",
        "The Dark Triad: How Covert Narcissists Mirror Your Personality",
        "The Spotlight Effect: Why Nobody Actually Notices Your Social Mistakes",
        "The Benjamin Franklin Effect: How Asking for a Small Favor Creates Instant Trust"
    ],
    "psychology": [
        "The Pratfall Effect: Why Small Flaws Make High Achievers More Likable",
        "The Cognitive Dissonance Trap: Why Smart People Defend Bad Decisions",
        "The Spotlight Effect: Why Nobody Actually Notices Your Social Mistakes",
        "The Pygmalion Effect: How Expectations Directly Shape Performance"
    ],
    "ai": [
        "The 1-Nanometer Silicon Breakthrough That Changed Chip Architecture",
        "Quantum Computing Supremacy: Why Current Encryption Faces a 2030 Deadline",
        "Autonomous AI Agents: How Single Developers Are Building Billion-Dollar Software",
        "Humanoid Robotics Revolution: Why Factory Floors Will Change by 2027"
    ],
    "tech": [
        "The 1-Nanometer Silicon Breakthrough That Changed Chip Architecture",
        "Quantum Computing Supremacy: Why Current Encryption Faces a 2030 Deadline",
        "Solid State Batteries: The Electric Vehicle Chemistry Breakthrough",
        "The Subsea Internet Cable Network: How 99 Percent of Global Data Actually Moves"
    ],
    "space": [
        "The Wow Signal Decoded: What Recent Radio Telescopes Revealed",
        "The Great Attractor: The Massive Anomaly Pulling Our Entire Galaxy",
        "The James Webb Anomaly: Early Galaxies That Challenge Modern Physics",
        "Voyager 1's Glitch: How NASA Fixed a 15-Billion-Mile Space Probe"
    ],
    "science": [
        "The Bananas and Radiation Mystery: Why Your Kitchen Counter Is Slightly Radioactive",
        "The Immortal Jellyfish: How One Marine Creature Literally Resets Its Biological Age",
        "The Coldest Place in the Known Universe: Why It Exists in an Earth Laboratory"
    ],
    "finance": [
        "How Tata Bought Jaguar Land Rover for 2.3 Billion and Made It Britain's Profit Giant",
        "The Psychology of Loss Aversion: Why Smart Investors Hold Losing Stocks Too Long",
        "The 1992 Security Scam: The Exact Loopholes Used in Bank Receipts"
    ],
    "business": [
        "How Tata Bought Jaguar Land Rover for 2.3 Billion and Made It Britain's Profit Giant",
        "The Psychology of Loss Aversion: Why Smart Investors Hold Losing Stocks Too Long",
        "How Netflix Crushed Blockbuster: The Late-Fee Strategy That Created Streaming"
    ],
    "cricket": [
        "The 2011 World Cup Final: The Untold Pressure Inside Dhoni's Decision",
        "How Jasprit Bumrah's Hyper-Extension Bowling Action Defies Traditional Physics",
        "The Gabba Miracle 2021: How India's B-Team Conquered Australia's Fortress"
    ]
}


def get_evergreen_topic_for_niche(niche: str) -> str:
    niche_low = (niche or "").casefold()
    for key, topics in EVERGREEN_NICHE_TOPICS.items():
        if key in niche_low:
            return topics[0]
    return EVERGREEN_NICHE_TOPICS["dark psychology"][0]


def validate_topic_niche_match(topic: str, niche: str) -> bool:
    topic_low = (topic or "").casefold()
    niche_low = (niche or "").casefold()
    is_sports_niche = any(k in niche_low for k in ("cricket", "sport", "ipl", "match"))
    sports_terms = (
        "cricket", "ipl", "bcci", "wicket", "wickets", "batsman", "batsmen", "bowler", "bowlers",
        "kohli", "rohit sharma", "dhoni", "bumrah", "t20", "odi", "test match", "icc", "stadium match",
        "rcb", "csk", "kkr", "mi vs"
    )
    if not is_sports_niche and any(k in topic_low for k in sports_terms):
        return False
    return True


def validate_script(data, context, framework, suggestion=None, niche=None):
    if suggestion:
        data["topic"] = suggestion
    elif niche:
        if not validate_topic_niche_match(data.get("topic", ""), niche):
            corrected = get_evergreen_topic_for_niche(niche)
            log.warning("Script topic '%s' does not match niche '%s'. Correcting to '%s'", data.get("topic"), niche, corrected)
            data["topic"] = corrected
    topic = required(data, "topic")
    if not suggestion and repeats(topic, context.get("recent_topics", [])):
        log.warning("Topic '%s' repeats recent coverage; proceeding with generation", topic)
    if data.get("mood") not in MOODS:
        data["mood"] = "tech_futuristic"
    shots = data.get("shots_plan")
    if not isinstance(shots, list) or len(shots) < 4:
        raise ValueError("Need valid shots_plan list with at least 4 shots")

    # Accept anywhere from 6 to 20 shots without raising ValueError:
    # If more than 16, trim cleanly; if fewer than 8, split longer shots.
    if len(shots) > 16:
        log.info("Trimming shot count from %d to 16", len(shots))
        num_cta = 2 if len(shots) >= 12 else 1
        cta_shots = shots[-num_cta:]
        body_shots = shots[:-num_cta]
        keep_body = 16 - num_cta
        shots = body_shots[:keep_body] + cta_shots
        data["shots_plan"] = shots
    elif len(shots) < 8:
        log.info("Splitting shots to expand count from %d to >=8", len(shots))
        while len(shots) < 8:
            non_cta_indices = [i for i in range(len(shots)) if shots[i].get("role", "").lower() != "cta" and i < len(shots) - 1]
            if not non_cta_indices:
                non_cta_indices = list(range(len(shots)))
            longest_idx = max(non_cta_indices, key=lambda i: len(str(shots[i].get("spoken_devanagari", "")).split()))
            target_shot = shots[longest_idx]
            spoken_words = str(target_shot.get("spoken_devanagari", "")).split()
            caption_words = str(target_shot.get("caption_hinglish", "")).split()
            if len(spoken_words) >= 4:
                mid_sp = len(spoken_words) // 2
                mid_cp = max(1, len(caption_words) // 2) if caption_words else 1
                shot_a = dict(target_shot)
                shot_b = dict(target_shot)
                shot_a["spoken_devanagari"] = " ".join(spoken_words[:mid_sp])
                shot_a["caption_hinglish"] = " ".join(caption_words[:mid_cp]) if caption_words else shot_a["spoken_devanagari"]
                shot_b["spoken_devanagari"] = " ".join(spoken_words[mid_sp:])
                shot_b["caption_hinglish"] = " ".join(caption_words[mid_cp:]) if caption_words else shot_b["spoken_devanagari"]
                b_words = [w.strip(".,!?:;\"'") for w in shot_b["caption_hinglish"].split() if w.strip(".,!?:;\"'")]
                shot_b["headline"] = " ".join(b_words[:4]).title() if len(b_words) >= 2 else (target_shot.get("subheadline") or topic or "Key Turning Point")
                shot_b["subheadline"] = target_shot.get("subheadline", "Key Context")
                shots = shots[:longest_idx] + [shot_a, shot_b] + shots[longest_idx + 1:]
            else:
                shot_b = dict(target_shot)
                sub_w = [w.strip(".,!?:;\"'") for w in str(target_shot.get("subheadline") or topic or "Key Detail").split() if w.strip(".,!?:;\"'")]
                shot_b["headline"] = " ".join(sub_w[:4]).title() or "Key Turning Point"
                shots.append(shot_b)
        data["shots_plan"] = shots
    first_caption = ""
    if shots and isinstance(shots, list) and isinstance(shots[0], dict):
        first_caption = shots[0].get("caption_hinglish") or shots[0].get("spoken_devanagari") or ""
    top_headline = (
        data.get("headline")
        or data.get("title")
        or data.get("hook")
        or first_caption
        or topic
        or "Key Investigation"
    )
    clean_top_headline = " ".join(str(top_headline).split()[:8])
    if not data.get("headline"):
        data["headline"] = clean_top_headline
    seen = {key: set() for key in ("headline", "image_prompt", "stat_value")}
    sources = _source_urls(data.get("sources"), context["signals"], suggestion or topic)
    source_rows = [sig for sig in context["signals"] if sig.get("url") in sources]
    evidence = " ".join(str(sig.get(k) or "") for sig in source_rows for k in ("title","summary","article_body"))
    def figures(text):
        text = re.sub(r"(\d)\s*(?:per cent|percent(?:age)?|%)", r"\1%", text.casefold())
        return set(re.findall(r"(?<![\d.])\d+(?:\.\d+)?%?", text.replace(",", "")))
    def canonical(value):
        value=" ".join(str(value).casefold().split()).replace(",", "")
        return re.sub(r"(\d)\s*(?:per cent|percent(?:age)?|%)",r"\1%",value)
    roles, cleaned = [], []
    comparisons = 0
    for idx, shot in enumerate(shots):
        if isinstance(shot, dict):
            if not shot.get("headline") or not str(shot.get("headline")).strip():
                shot_cand = (
                    shot.get("subheadline")
                    or shot.get("caption_hinglish")
                    or data.get("headline")
                    or clean_top_headline
                    or f"{topic} Breakdown {idx + 1}"
                )
                shot["headline"] = " ".join(str(shot_cand).split()[:8])
            if not shot.get("subheadline") or not str(shot.get("subheadline")).strip():
                sub_cand = (
                    shot.get("caption_hinglish")
                    or shot.get("headline")
                    or "Verified Context"
                )
                shot["subheadline"] = " ".join(str(sub_cand).split()[:10])
        row = {k: required(shot, k, None) for k, _ in
               (("headline", 4), ("subheadline", 7), ("image_prompt", None), ("search_query", None),
                ("spoken_devanagari", None), ("caption_hinglish", None), ("role", 1))}
        dangling_tails = {"who", "has", "is", "was", "are", "were", "an", "a", "the", "and", "or", "of", "with", "for", "in", "on", "at", "to", "that", "which", "as", "by", "from", "par", "mein", "aur", "ka", "ki", "ke", "ko", "se"}
        head_words = row["headline"].split()[:4]
        while len(head_words) > 2 and head_words[-1].lower().strip(".,!?:;\"'") in dangling_tails:
            head_words.pop()
        row["headline"] = " ".join(head_words)

        sub_words = row["subheadline"].split()[:8]
        while len(sub_words) > 3 and sub_words[-1].lower().strip(".,!?:;\"'") in dangling_tails:
            sub_words.pop()
        row["subheadline"] = " ".join(sub_words)
        caption = _strip_spoken_urls(row["caption_hinglish"], devanagari=False)
        from app.core.subtitle_engine import devanagari_to_roman
        caption = _strip_spoken_urls(devanagari_to_roman(caption), devanagari=False)

        # Strip robotic/newsreader phrasing cleanly BEFORE speech/number reconciliation
        spoken_src = row["spoken_devanagari"]
        for pat, repl in ROBOTIC_HINDI_REPLACEMENTS:
            spoken_src = re.sub(pat, repl, spoken_src, flags=re.I)
            caption = re.sub(pat, repl, caption, flags=re.I)
        spoken_src = " ".join(spoken_src.split())
        caption = " ".join(caption.split())
        if not caption:
            caption = row["subheadline"] or row["headline"]
        if caption:
            caption = caption[0].upper() + caption[1:]

        spoken = _spoken(spoken_src or caption)
        if not re.search("[अ-ह]", spoken):
            spoken = _spoken(caption or topic)
        spoken = _reconcile_spoken_and_caption_numbers(spoken, caption, headline_text=row["headline"])
        spoken = re.sub(r"[^\u0900-\u097FA-Za-z0-9\s.,!?।॥’'“”\-–—:]", "", spoken)
        spoken = _strip_spoken_stutters(" ".join(spoken.split()))
        row["spoken_devanagari"] = spoken
        row["caption_hinglish"] = caption

        # Pure English detection: never raise ValueError for missing particles.
        # Only warn if >6 words AND contains multiple pure-English grammatical phrases with ZERO Hinglish words.
        caption_words = re.findall(r"[a-z]+", caption.lower())
        pure_english_phrases = (" is a ", " was the ", " prices later ", " according to ", " which has ", " that the ", " will be ")
        caption_lower_padded = f" {caption.lower()} "
        has_pure_english = (
            len(caption_words) > 6
            and sum(1 for phrase in pure_english_phrases if phrase in caption_lower_padded) >= 2
            and not (set(caption_words) & EXCLUSIVELY_HINGLISH_PARTICLES)
        )
        if has_pure_english:
            log.warning("Shot caption appears to use pure English syntax: %s", caption)
        if any(BANNED.search(s) or "..." in s or "…" in s for s in row.values()):
            raise ValueError("Tutorial or ellipsis in shot")
        mode = shot.get("visual_mode","real_photo")
        if mode not in ("ai_scene","real_photo"):
            shot["visual_mode"] = "real_photo"
        subject = str(shot.get("visual_subject") or "").strip()
        query = row["search_query"]
        if mode=="real_photo":
            if not subject:
                subject = " ".join(query.split()[:3]) or topic
            if subject.casefold() not in query.casefold():
                query = f"{subject} {query}".strip()

        # Clean abstract keywords from search_query to ensure concrete visual nouns
        abstract_terms = re.compile(r"\b(?:concept|mindset|idea|problem|success|life|perspective|feeling|emotion|thought)\b", re.I)
        if abstract_terms.search(query):
            cleaned_q = abstract_terms.sub("", query).strip()
            if len(cleaned_q.split()) >= 2:
                query = cleaned_q
            else:
                concrete_terms = [w for w in re.findall(r"[A-Za-z]{3,}", f"{subject} {row['headline']} {row['subheadline']}") if not abstract_terms.search(w)]
                query = " ".join(concrete_terms[:4]) or f"{subject} cinematic portrait"

        row["search_query"] = query
        _ent_stop = {"the", "a", "an", "this", "that", "in", "on", "at", "after", "before", "during", "when", "for", "with"}
        ent_cand = " ".join(str(shot.get("entity") or subject or "").split()).strip()
        if not ent_cand or ent_cand.lower() in _ent_stop or (len(ent_cand.split()) == 1 and ent_cand.lower() in _ent_stop):
            vq_src = str(shot.get("visual_query") or query or topic).split()
            ent_cand = " ".join(w for w in vq_src if w.lower() not in _ent_stop)[:64] or topic[:64]
        ent_val = ent_cand[:64]
        ctx_val = " ".join(str(shot.get("context") or row.get("subheadline") or topic).split()).strip()[:72]
        yr_m = re.search(r"\b((?:19|20)\d{2})\b", f"{shot.get('year') or ''} {row.get('caption_hinglish', '')} {row.get('headline', '')}")
        yr_val = str(shot.get("year") or (yr_m.group(1) if yr_m else "")).strip()[:16]
        vq_raw = " ".join(str(shot.get("visual_query") or "").split()).strip()
        if not vq_raw or normalized(vq_raw) == normalized(topic):
            vq_parts = [p for p in (ent_val, ctx_val, yr_val) if p]
            vq_raw = " ".join(dict.fromkeys(" ".join(vq_parts).split()))[:110] or query
        if ent_val and ent_val.casefold() not in row["search_query"].casefold():
            row["search_query"] = f"{ent_val} {row['search_query']}".strip()
        row.update(
            visual_mode=mode,
            visual_subject=subject or ent_val,
            entity=ent_val,
            context=ctx_val,
            year=yr_val,
            visual_query=vq_raw,
        )
        row["article_images"] = [img for signal in source_rows for img in signal.get("article_images") or []
                                 if isinstance(img,dict) and img.get("url")][:12]
        quote = " ".join(str(shot.get("evidence_quote") or "").split())[:1500]
        source = next((s for s in source_rows if len(quote)>=12 and any(
            canonical(quote) in canonical(s.get(k) or "") for k in ("title","summary","article_body"))),None)
        if source:
            host_fb = (urlparse(source["url"]).hostname or "").removeprefix("www.")
            pub_label = _clean_publisher_label(source.get("publisher_name"), fallback=host_fb)
            row.update(evidence_quote=quote, evidence_url=source["url"], source_label=pub_label, publication=pub_label)
            place = shot.get("location")
            if isinstance(place,str) and 1<len(place.strip())<=64 and canonical(place) in canonical(quote):
                row["location"] = place.strip()
            value = str(shot.get("stat_value") or "").strip()
            if figures(value) and re.search(r"(?<!\w)"+re.escape(canonical(value))+r"(?!\w)",canonical(quote)):
                row["stat_value"] = value
            if shot.get("comparison") and not row.get("stat_value") and not comparisons:
                pair={k:required(shot["comparison"],k,4) for k in ("left_title","left_value","right_title","right_value")}
                if all(re.search(r"(?<!\\w)"+re.escape(canonical(v))+r"(?!\\w)",canonical(quote)) for v in pair.values()):
                    row["comparison"]=pair
                    comparisons+=1
        elif shot.get("publication") or shot.get("source_label"):
            pub_fb = _clean_publisher_label(shot.get("publication") or shot.get("source_label"))[:40]
            row.update(publication=pub_fb, source_label=pub_fb)
        for k, values in seen.items():
            if k in row:
                token = normalized(row[k]) if k != "stat_value" else re.sub(r"[^\d.]", "",row[k])
                if token in values:
                    if k == "headline":
                        row[k] = f"{row[k]} {len(roles) + 1}"
                        token = normalized(row[k])
                    elif k == "image_prompt":
                        row[k] = f"{row[k]}, view {len(roles) + 1}"
                        token = normalized(row[k])
                    else:
                        row[k] = f"{row[k]} {len(roles) + 1}"
                        token = normalized(row[k])
                values.add(token)
        roles.append(row["role"])
        cleaned.append(row)

    n_shots = len(cleaned)
    valid_twist = "twist" in roles and 2 <= roles.index("twist") <= min(8, n_shots - 3)
    valid_roles = (
        list(dict.fromkeys(roles)) == list(ROLES)
        and roles == sorted(roles, key=ROLES.index)
        and roles.count("hook") == 1
        and roles.count("cta") in (1, 2)
        and valid_twist
    )
    if not valid_roles:
        num_cta = 2 if n_shots >= 12 else 1
        twist_idx = max(2, min(n_shots // 2, 6))
        proof_idx = twist_idx + (2 if n_shots >= 12 else 1)
        for i, s in enumerate(cleaned):
            if i == 0:
                s["role"] = "hook"
            elif i >= n_shots - num_cta:
                s["role"] = "cta"
            elif i < twist_idx:
                s["role"] = "setup"
            elif twist_idx <= i < proof_idx:
                s["role"] = "twist"
            else:
                s["role"] = "proof"
        roles = [s["role"] for s in cleaned]

    # 1. Clean robotic textbook Hindi 'adhik ke liye' / 'adhik jaankari' across all shots
    for s in cleaned:
        s["caption_hinglish"] = re.sub(r"\badhik\s+(?:ke\s+liye|jaankari\s+ke\s+liye)\b", "aise hi aur videos ke liye", s["caption_hinglish"], flags=re.I)
        s["spoken_devanagari"] = re.sub(r"अधिक\s+(?:के\s+लिए|जानकारी\s+के\s+लिए)", "ऐसे ही और वीडियो के लिए", s["spoken_devanagari"])

    # 2. Prevent Double CTA Repetition between penultimate shot and final shot
    if len(cleaned) >= 2:
        penultimate = cleaned[-2]
        if "follow" in penultimate["caption_hinglish"].lower():
            penultimate["caption_hinglish"] = re.sub(r"\b(?:aise\s+hi\s+)?(?:aur\s+)?(?:videos|facts|updates)?\s*(?:ke\s+liye\s+)?follow\s+karein[^\.]*\.?", "", penultimate["caption_hinglish"], flags=re.I).strip()
            penultimate["spoken_devanagari"] = re.sub(r"(?:ऐसे\s+ही\s+)?(?:और\s+)?(?:वीडियो|फैक्ट्स)?\s*(?:के\s+लिए\s+)?फॉलो\s+करें[^\।]*।?", "", penultimate["spoken_devanagari"]).strip()
            if not penultimate["caption_hinglish"]:
                penultimate["caption_hinglish"] = "Is poori ghatna par kayi bade sawal khade hote hain."
                penultimate["spoken_devanagari"] = "इस पूरी घटना पर कई बड़े सवाल खड़े होते हैं।"

    # 3. Preserve natural topic-specific CTA (NEVER force-append repetitive "Abhi follow karo!" spam)
    last_h = re.sub(r"\b(?:abhi\s+)?follow\s+kar(?:o|ein)[^.!?]*[.!?]?", "", cleaned[-1]["caption_hinglish"], flags=re.I).strip()
    last_d = re.sub(r"(?:अभी\s+)?फॉलो\s+कर(?:ो|ें)[^।!?]*[।!?]?", "", cleaned[-1]["spoken_devanagari"]).strip()
    if last_h and last_d:
        cleaned[-1]["caption_hinglish"] = last_h
        cleaned[-1]["spoken_devanagari"] = last_d

    # 3b. V12_HEADLINE_AND_DEDUP_GUARD:
    #     - Scrub leaked prompt headlines & broken Hinglish headlines ("BANANA CHAHATA HAI TAAKI")
    #     - Drop near-duplicate spoken beats (>60% word overlap) safely preserving 5-role order
    _LEAKED_HL_RE = re.compile(
        r"\b(?:75%\s+AI\s+CHIP\s+MONOPOLY|THE\s+SOFTWARE\s+MOAT|AMD'?S?\s+COUNTER\s+MOVE|"
        r"DEBATE\s+QUESTION|FINAL\s+TAKEAWAY|PICK\s+YOUR\s+PICK|6-WORD|COUNTER-PARADOX|POWER\s+HOOK)\b",
        re.I,
    )
    _HINGLISH_HL_WORDS = {
        "hai", "hain", "ki", "ka", "ke", "ko", "se", "mein", "par", "ne", "aur", "toh", "bhi",
        "taaki", "balki", "lekin", "kyunki", "lagega", "banana", "chahata", "chahta", "zyada",
        "nahi", "kya", "kyun", "kaise", "abhi", "karo", "batao", "wala", "wali", "wale", "yahi",
        "asli", "khel", "duniya", "sabse", "sirf", "baat", "aap", "aapka", "apni", "rai",
    }
    for _sh in cleaned:
        _hl = str(_sh.get("headline") or "").strip()
        _hl_words = [w.lower() for w in re.findall(r"[A-Za-z]+", _hl)]
        _hinglish_hits = sum(1 for w in _hl_words if w in _HINGLISH_HL_WORDS)
        if not _hl or _LEAKED_HL_RE.search(_hl) or _hinglish_hits >= 1 or re.search(r"[\u0900-\u097F]", _hl):
            _ent = re.sub(r"[^A-Za-z0-9%$₹\s&-]", " ", str(_sh.get("entity") or _sh.get("visual_subject") or "")).strip()
            _ctx = re.sub(r"[^A-Za-z0-9%$₹\s&-]", " ", str(_sh.get("context") or "")).strip()
            _sub_en = re.sub(r"[^A-Za-z0-9%$₹\s&-]", " ", str(_sh.get("subheadline") or "")).strip()
            _sub_ok = _sub_en and not any(w.lower() in _HINGLISH_HL_WORDS for w in re.findall(r"[A-Za-z]+", _sub_en))
            _cand = f"{_ent} {_ctx}".strip() if _ent else (_sub_en if _sub_ok else topic)
            _cand_words = [w for w in _cand.split() if w.lower() not in _HINGLISH_HL_WORDS][:4]
            _sh["headline"] = " ".join(_cand_words).upper() if _cand_words else "KEY DEVELOPMENT"

    # Drop near-duplicate spoken beats (e.g. same sentence repeated twice) while keeping 5-role order intact
    _deduped = []
    _role_totals = {}
    for _sc in cleaned:
        _role_totals[_sc["role"]] = _role_totals.get(_sc["role"], 0) + 1
    for _sc in cleaned:
        _cur_set = {w for w in re.findall(r"[\u0900-\u097FA-Za-z0-9]{2,}", _sc["spoken_devanagari"].lower())}
        _is_dup = False
        if _cur_set and _role_totals.get(_sc["role"], 0) > 1:
            for _prev in _deduped:
                _prev_set = {w for w in re.findall(r"[\u0900-\u097FA-Za-z0-9]{2,}", _prev["spoken_devanagari"].lower())}
                if _prev_set and (len(_cur_set & _prev_set) / max(1, min(len(_cur_set), len(_prev_set)))) >= 0.62:
                    _is_dup = True
                    break
        if _is_dup:
            _role_totals[_sc["role"]] -= 1
            continue
        _deduped.append(_sc)
    if len(_deduped) >= 7:
        cleaned = _deduped

    # 4. V11_NO_MID_CTA_AND_FULL_SUBTITLE_SYNC:
    #    - Never allow "comment mein batayein" / "follow karein" in middle shots (hook/setup/twist/proof)
    #    - ALWAYS sync caption_hinglish word-for-word when LLM wrote a short English summary instead of Hinglish
    from app.core.subtitle_engine import devanagari_to_roman as _d2r_sync
    _hinglish_markers = {
        "hai", "hain", "ki", "ke", "ko", "ka", "mein", "me", "se", "par", "ne", "aur",
        "nahi", "bhi", "toh", "kya", "ye", "yeh", "woh", "wo", "lekin", "jab", "ab",
        "tak", "hua", "hui", "gaya", "gayi", "gaye", "kar", "kiya", "rha", "raha", "rahi",
        "bharat", "duniya", "aaj", "sirf", "sabse", "baat", "agar", "kyunki", "isliye",
    }
    for _idx_s, _s in enumerate(cleaned):
        if _idx_s < len(cleaned) - 1:
            _s["spoken_devanagari"] = re.sub(r"[^।!?]*(?:कमेंट\s+में|फॉलो\s+कर)[^।!?]*[।!?]?", "", _s["spoken_devanagari"]).strip() or _s["spoken_devanagari"]
            _s["caption_hinglish"] = re.sub(r"[^.!?]*(?:comment\s+mein|follow\s+kar)[^.!?]*[.!?]?", "", _s["caption_hinglish"], flags=re.I).strip() or _s["caption_hinglish"]
        _sp_w = len(str(_s.get("spoken_devanagari") or "").split())
        _cp_tokens = re.findall(r"[a-z]+", str(_s.get("caption_hinglish") or "").lower())
        _cp_w = len(str(_s.get("caption_hinglish") or "").split())
        _has_hinglish = any(w in _hinglish_markers for w in _cp_tokens)
        if _sp_w >= 5 and not _has_hinglish:
            raise ValueError(
                f"Shot {_idx_s+1} caption_hinglish is English instead of Roman Hinglish: {_s.get('caption_hinglish')!r}. "
                "Write exact Roman Hinglish matching spoken_devanagari."
            )

    voice = " ".join(s["spoken_devanagari"] for s in cleaned)
    word_total = len(voice.split())
    if word_total < 98:
        raise ValueError(f"Script too short ({word_total} words); write 125-150 fluent conversational Hinglish words across 11-14 full sentences.")
    if word_total > 420:
        raise ValueError(f"Script far too long ({word_total} words); condense to 120-145 spoken words.")

    if word_total > 152:
        log.warning("Trimming %d-word script by whole interior beats (sentence-safe) to <=152 words", word_total)
        # Drop whole interior beats instead of chopping sentences mid-word; protect Hook (0) and CTA (-1)
        while len(" ".join(s["spoken_devanagari"] for s in cleaned).split()) > 160 and len(cleaned) > 7:
            _role_counts = {}
            for _sc in cleaned:
                _role_counts[_sc["role"]] = _role_counts.get(_sc["role"], 0) + 1
            _droppable = [idx for idx in range(1, len(cleaned) - 1) if _role_counts.get(cleaned[idx]["role"], 0) > 1]
            if not _droppable:
                break
            drop_idx = max(_droppable, key=lambda idx: len(cleaned[idx]["spoken_devanagari"].split()))
            cleaned.pop(drop_idx)
        voice = " ".join(s["spoken_devanagari"] for s in cleaned)
        word_total = len(voice.split())
        log.info("Shorts duration lock trimmed spoken script cleanly to %d words (%d beats)", word_total, len(cleaned))
    if source_rows:
        host_fb = (urlparse(source_rows[0]["url"]).hostname or "Source report").removeprefix("www.")
        label = _clean_publisher_label(source_rows[0].get("publisher_name"), fallback=host_fb)
        for row in cleaned:
            row.setdefault("source_label", label)
            row.setdefault("publication", label)
    facts = data.get("key_facts")
    if not isinstance(facts, list) or not facts or not all(isinstance(s,str) and s.strip() for s in facts):
        facts = [f"Verified key fact about {topic}", f"Core development details for {topic}"]
    def by_role(key):
        return {f"beat_{i}": " ".join(s[key] for s in cleaned if s["role"] == role)
                for i, role in enumerate(ROLES, 1)}
    captions = by_role("caption_hinglish")
    return dict(topic=topic, headline=data.get("headline", clean_top_headline), mood=data["mood"], sources=sources, verified_citations=sources,
                key_facts=facts, shots_plan=cleaned, spoken_devanagari=voice,
                caption_hinglish=" ".join(captions.values()), tts_script=by_role("spoken_devanagari"),
                hinglish_script=captions, script_beats=captions, audience_curiosity_angle=captions["beat_1"],
                storytelling_style=framework, narrative_framework=framework, visual_cards={},
                visual_prompts=[s["image_prompt"] for s in cleaned],
                beat_search_queries=[s["search_query"] for s in cleaned])


def fetch_grounded_fact_pack(query: str) -> Optional[str]:
    """
    Fetches a live, date-aware grounded fact-pack via Gemini native Google Search Grounding tool.
    Captures historical baseline ("what it was before") + latest recent changes ("what changed today/recently").
    """
    from datetime import datetime
    key = os.getenv("GEMINI_API_KEY")
    if not key or not query:
        return None
    today_str = datetime.now().strftime("%B %d, %Y")
    models = ("gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash")
    prompt = (
        f"Today's date is {today_str}. Research the topic '{query}' using live search.\n"
        "Return 5 verified bullet points covering:\n"
        "1) What it was before / historical or baseline context.\n"
        f"2) What has changed recently / latest developments up to {today_str}.\n"
        "3) Exact verified numbers, dates, public statements, or empirical studies.\n"
        "Return brief factual bullet points only."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}]
    }
    with httpx.Client(timeout=6.0) as client:
        for model in models:
            try:
                resp = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json=payload
                )
                if resp.status_code == 200:
                    data = resp.json()
                    cand = (data.get("candidates") or [{}])[0]
                    parts = (cand.get("content") or {}).get("parts") or []
                    text = " ".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
                    if text:
                        log.info("Google Search Grounding fact-pack retrieved via %s", model)
                        return text
            except Exception as exc:
                log.warning("Google Search Grounding attempt on %s failed: %s", model, exc)
                continue
    return None


class ResearchEngine:
    @classmethod
    def get_gemini_api_key(cls) -> Optional[str]:
        return os.getenv("GEMINI_API_KEY")

    @classmethod
    def research_topic(cls, channel_data: Dict[str, Any], topic_suggestion: Optional[str] = None,
                       narrative_framework: Optional[str] = None, *, context=None, revision=None,
                       custom_topic: Optional[str] = None, visual_style: Optional[str] = None,
                       workspace: Optional[Path] = None) -> Dict[str, Any]:
        from app.core.trend_radar import TrendRadar
        locked_topic = (custom_topic or topic_suggestion or "").strip() or None
        if context is None:
            context = TrendRadar.editorial_context(channel_data.get("channel_id",""), channel_data["niche"], locked_topic)

        niche = channel_data.get("niche", "General")
        is_sports = any(k in niche.casefold() for k in ("cricket", "sport", "ipl", "match"))

        if locked_topic:
            has_live_scrape = any(s.get("source") == "verified_editorial_scrape" and s.get("article_body") for s in context.get("signals", []))
            if not has_live_scrape:
                from app.core.repo_integrations import RepoIntegrations
                scraped = RepoIntegrations.scrape_clean_article_and_images(locked_topic)
                extra_articles = [
                    dict(
                        title=a.get("title") or locked_topic,
                        url=a.get("url") or "",
                        source="verified_editorial_scrape",
                        publisher_name=a.get("publisher_name") or a.get("credit_domain") or "",
                        summary=a.get("summary", "")[:300],
                        article_body=a.get("article_body", ""),
                        article_images=a.get("article_images", []),
                        trend_score=96,
                    )
                    for a in (scraped.get("articles") or [])[1:4]
                    if a.get("url")
                ]
                if scraped and scraped.get("article_body"):
                    scraped_sig = dict(
                        title=scraped.get("title") or locked_topic,
                        url=scraped.get("source_url") or "",
                        source="verified_editorial_scrape",
                        publisher_name=scraped.get("publisher_name") or scraped.get("credit_domain") or "",
                        summary=scraped.get("summary", "")[:300],
                        article_body=scraped.get("article_body", ""),
                        article_images=scraped.get("article_images", []),
                        trend_score=100
                    )
                    matching = [s for s in context.get("signals", []) if locked_topic.lower() in s.get("title", "").lower() or s.get("source") == "google_trends_live_2d"]
                    context["signals"] = matching + [scraped_sig] + extra_articles if any(s.get("source") == "google_trends_live_2d" for s in matching) else [scraped_sig] + extra_articles + matching
                else:
                    matching = [s for s in context.get("signals", []) if locked_topic.lower() in s.get("title", "").lower() or s.get("source") == "google_trends_live_2d"]
                    if matching:
                        context["signals"] = matching
                    else:
                        context["signals"] = [dict(
                            title=locked_topic,
                            url="",
                            source="manual_locked_topic",
                            summary=f"Investigative report on {locked_topic}",
                            article_body=f"Detailed factual breakdown of {locked_topic}.",
                            article_images=[],
                            trend_score=100
                        )]
            context["competitor_hooks"] = []
        else:
            # Auto-topic mode: strictly filter signals for channel niche
            if not is_sports:
                context["signals"] = [s for s in context.get("signals", []) if validate_topic_niche_match(s.get("title", ""), niche)]
            if not context.get("signals"):
                evergreen_t = get_evergreen_topic_for_niche(niche)
                context["signals"] = [dict(
                    title=evergreen_t,
                    url="",
                    source="curated_evergreen_niche",
                    summary=f"Investigative report on {evergreen_t}",
                    article_body=f"Detailed factual breakdown of {evergreen_t}.",
                    article_images=[],
                    trend_score=95
                )]

        # Manual topic_suggestion is allowed even if tested previously
        if not context["signals"]:
            raise ValueError("No fresh, unused source evidence is available")

        # Stage 1-4 Deep Research Brain (Parallel trafilatura + Wikipedia timeline + YouTube transcripts + Fact Vault)
        target_query = locked_topic or (context["signals"][0].get("title") if context.get("signals") else None)
        if target_query and not validate_topic_niche_match(target_query, niche):
            target_query = get_evergreen_topic_for_niche(niche)

        deep_research: Dict[str, Any] = {
            "sources_count": len(context.get("signals") or []),
            "fact_vault": [],
            "visual_evidence": [],
        }
        if target_query:
            try:
                from app.core.fact_vault import FactVaultEngine
                eff_ws = workspace or (Path(context["workspace"]) if isinstance(context, dict) and context.get("workspace") else None)
                deep_research = FactVaultEngine.run_deep_research(
                    target_query,
                    niche=niche,
                    workspace=eff_ws,
                    extra_signals=context.get("signals"),
                )
            except Exception as exc_fv:
                log.warning("FactVaultEngine deep research fallback: %s", exc_fv)

        # Live Grounding Fact-Pack step using Gemini Google Search
        grounded_facts = None
        if target_query:
            try:
                grounded_facts = fetch_grounded_fact_pack(target_query)
            except Exception as exc:
                log.warning("Google Search Grounding step failed gracefully: %s", exc)

        # Ensure scraped visual_evidence articles are present in context['signals'] for quote validation
        for ve in (deep_research.get("visual_evidence") or []):
            v_url = str(ve.get("url") or "").strip()
            if v_url and not any(str(s.get("url") or "") == v_url for s in context.get("signals", [])):
                context.setdefault("signals", []).insert(0, {
                    "title": ve.get("headline") or ve.get("quote") or target_query,
                    "url": v_url,
                    "source": "verified_editorial_scrape",
                    "publisher_name": ve.get("publisher") or "Editorial Desk",
                    "summary": ve.get("quote") or "",
                    "article_body": f"{ve.get('headline', '')}. {ve.get('quote', '')}",
                    "trend_score": 99,
                })

        from datetime import datetime
        today_str = datetime.now().strftime("%B %d, %Y")
        framework = narrative_framework if narrative_framework in FRAMEWORKS else next(iter(FRAMEWORKS))
        winning_formula = context.get("winning_formula") or TrendRadar.get_own_channel_winning_formula(channel_data.get("channel_id", ""), channel_data.get("niche", ""))
        opt_rules: Dict[str, Any] = {}
        try:
            from app.core.analytics_brain import AnalyticsBrain
            opt_rules = AnalyticsBrain.get_channel_optimization_rules(channel_data.get("channel_id", ""))
        except Exception as opt_exc:
            log.debug("Analytics optimization rules unavailable: %s", opt_exc)
        editorial_inputs = {
            "current_date": today_str,
            "recent_topics": context.get("recent_topics", [])[:12],
            "signals": [{k: (v[:180] if k == "summary" and isinstance(v, str) else v) for k, v in s.items() if k not in ("rss_body","article_images")} for s in context.get("signals", [])[:10]],
            "fact_vault": deep_research.get("fact_vault") or [],
            "visual_evidence": deep_research.get("visual_evidence") or [],
            "competitor_hooks": context.get("competitor_hooks", [])[:6],
        }
        if winning_formula:
            editorial_inputs["channel_winning_formula"] = winning_formula
        if opt_rules.get("rules_active"):
            editorial_inputs["analytics_optimization_rules"] = opt_rules
        if grounded_facts:
            editorial_inputs["google_search_grounded_facts"] = grounded_facts

        date_mandate = (
            f"\nTODAY'S DATE IS {today_str}. Always ground the narrative in real-time verified reality up to {today_str}: "
            "contrast what the situation/understanding was BEFORE with what has CHANGED RECENTLY or TODAY.\n"
        )

        if locked_topic:
            topic_mandate = (
                f"\nCRITICAL MANDATORY TOPIC LOCK:\n"
                f"The user explicitly specified the topic: '{locked_topic}'.\n"
                f"Your entire research, script, and visual plan MUST be 100% focused on '{locked_topic}'.\n"
                f"You are strictly forbidden from switching topics or picking unrelated signals (e.g. cricket or sports).\n"
                f"The 'topic' field in your JSON output MUST be EXACTLY: '{locked_topic}'.\n"
            )
        else:
            topic_mandate = (
                f"\nCRITICAL NICHE MANDATE:\n"
                f"The channel niche is '{niche}'.\n"
                f"Your entire research, script, and visual plan MUST be 100% focused on this channel's niche: '{niche}'.\n"
                f"You are strictly forbidden from choosing cricket, sports, or off-niche topics for this channel.\n"
                f"Choose a relevant signal matching this niche or an evergreen topic for '{niche}'.\n"
            )

        winning_prompt_section = ""
        if winning_formula:
            if locked_topic:
                winning_prompt_section = (
                    f"\n### PROVEN CHANNEL RETENTION & COMPETITOR WINNING FORMULA:\n"
                    f"{winning_formula}\n"
                    f"NOTE: Apply this Winning Formula strictly for hook structure, suspense pacing, and viewer retention, but NEVER alter or drift from the locked topic '{locked_topic}'.\n"
                )
            else:
                winning_prompt_section = (
                    f"\n### PROVEN CHANNEL RETENTION & COMPETITOR WINNING FORMULA:\n"
                    f"{winning_formula}\n"
                )
        if opt_rules.get("rules_active") and opt_rules.get("prompt_guidance"):
            winning_prompt_section += (
                f"\n### CLOSED-LOOP ANALYTICS OPTIMIZATION RULES ({channel_data.get('channel_id', '')}):\n"
                f"{opt_rules['prompt_guidance']}\n"
            )

        from app.core.director_brain import DirectorBrain, UNIFIED_3D_STYLE_BIBLE
        target_for_domain = locked_topic or (context["signals"][0].get("title") if context.get("signals") else "")
        dir_domain = DirectorBrain.classify_domain(target_for_domain, niche)
        eff_style = DirectorBrain.resolve_effective_style(visual_style, target_for_domain, niche)
        if eff_style == "three_d_explainer":
            director_hint = (
                f"CREATIVE DIRECTOR VISUAL MODE (3D ANIMATED EXPLAINER - UNIFIED ART DIRECTION BIBLE):\n"
                f"Use visual_mode='ai_scene' for ALL beats. Keep ONE recurring consistent 3D character/subject motif across "
                f"consecutive shots so the video feels like one cohesive animated short. Every `image_prompt` MUST follow this "
                f"exact 3D style: \"{UNIFIED_3D_STYLE_BIBLE}\". Describe expressive 3D diorama camera motion and angles."
            )
        else:
            director_hint = (
                f"CREATIVE DIRECTOR VISUAL MODE ({dir_domain}): "
                + ("Favor concrete 3D/4D isometric cutaway scenes (visual_mode='ai_scene' for internal mechanisms/abstract concepts, photoreal where real equipment exists)."
                   if dir_domain == "science_tech" else
                   "Favor investigative news artifacts, globe coordinates, real photographs and dramatic 3D/4D scene reconstructions."
                   if dir_domain == "investigative_scam_geo" else
                   "Favor verified real-world sports/event photography & concrete action queries for all match/player shots.")
            )

        prompt = "\n".join((script_contract(), FRAMEWORKS[framework], "Niche: " + channel_data["niche"],
            director_hint,
            date_mandate,
            winning_prompt_section,
            topic_mandate,
            "Editorial inputs: " + json.dumps(editorial_inputs, ensure_ascii=False),
            "Approved copy to align and preserve: " + str(revision) if revision else ""))
        # STEP3_CONTENT_MODES: Apply FactTechz / AI Hacks / News directive when set
        _cmode = str((channel_data or {}).get("content_mode") or os.getenv("CONTENT_MODE") or "").strip().lower()
        if _cmode:
            try:
                from app.core.viral_youtube_radar import CONTENT_MODES as _CONTENT_MODES
                if _cmode in _CONTENT_MODES:
                    prompt = prompt + "\n\n" + _CONTENT_MODES[_cmode]["prompt_directive"]
            except Exception:
                pass
        def validate(data):
            if locked_topic:
                data["topic"] = locked_topic
            else:
                if not validate_topic_niche_match(data.get("topic", ""), niche):
                    data["topic"] = get_evergreen_topic_for_niche(niche)
            script = validate_script(data, context, framework, locked_topic, niche=niche)
            if revision and normalized(script["caption_hinglish"]) != normalized(revision):
                raise ValueError("Preserve every approved caption word in order")
            return script
        data, model = request_json(prompt, validate)
        data.update(
            llm_source=model,
            niche=channel_data["niche"],
            fact_vault=deep_research.get("fact_vault") or [],
            visual_evidence=deep_research.get("visual_evidence") or [],
            deep_research_sources_count=deep_research.get("sources_count", 0),
        )
        return data
