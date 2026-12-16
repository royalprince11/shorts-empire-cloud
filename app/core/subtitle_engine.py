"""Active-word ASS captions on the same local clock as the decoded narration."""
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

DEVANAGARI_MAP = {
    'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'ng',
    'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'ny',
    'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
    'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
    'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm',
    'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh',
    'ष': 'sh', 'स': 's', 'ह': 'h', 'क्ष': 'ksh', 'त्र': 'tr', 'ज्ञ': 'gya',
    'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo',
    'ऋ': 'ri', 'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au',
    'ा': 'a', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'ृ': 'ri',
    'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au', 'ं': 'n', 'ँ': 'n', 'ः': 'h',
    '्': '', '़': '', '।': '.', '॥': '.',
    '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
    '५': '5', '६': '6', '७': '7', '८': '8', '९': '9'
}

def devanagari_to_roman(text: str) -> str:
    """
    Studio-grade Devanagari -> Clean Modern Hinglish romanizer for Shorts/Reels subtitles:
    1. Converts spoken Hindi number phrases ("दो हज़ार छब्बीस", "पचहत्तर प्रतिशत") -> crisp digits ("2026", "75%").
    2. Maps 240+ common Hindi, Hinglish, tech, finance, India & brand words to exact natural spellings
       (fixes "enavidiya" -> "Nvidia", "kariba" -> "kareeb", "taqati" -> "taqat", "sarakar" -> "sarkar").
    3. Applies proper Hindi medial schwa deletion so unseen words read cleanly too.
    """
    if not text:
        return ""
    s = str(text)
    DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
    s = s.translate(DIGITS).replace("।", ".").replace("॥", ".")

    # --- STEP 1: Convert spoken Hindi number phrases to crisp Arabic digits for subtitles ---
    _HI_NUMS = {
        "शून्य": 0, "ज़ीरो": 0, "जीरो": 0,
        "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
        "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19,
        "बीस": 20, "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25, "छब्बीस": 26, "सत्ताईस": 27, "अट्ठाईस": 28, "उनतीस": 29,
        "तीस": 30, "इकतीस": 31, "बत्तीस": 32, "तैंतीस": 33, "चौंतीस": 34, "पैंतीस": 35, "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38, "उनतालीस": 39,
        "चालीस": 40, "इकतालीस": 41, "बयालीस": 42, "तैंतालीस": 43, "चवालीस": 44, "पैंतालीस": 45, "छियालीस": 46, "सैंतालीस": 47, "अड़तालीस": 48, "उनचास": 49,
        "पचास": 50, "इक्यावन": 51, "बावन": 52, "तिरेपन": 53, "चौवन": 54, "पचपन": 55, "छप्पन": 56, "सत्तावन": 57, "अट्ठावन": 58, "उनसठ": 59,
        "साठ": 60, "इकसठ": 61, "बासठ": 62, "तिरेसठ": 63, "चौंसठ": 64, "पैंसठ": 65, "छियासठ": 66, "सड़सठ": 67, "अड़सठ": 68, "उनहत्तर": 69,
        "सत्तर": 70, "इकहत्तर": 71, "बहत्तर": 72, "तिहत्तर": 73, "चौहत्तर": 74, "पचहत्तर": 75, "छिहत्तर": 76, "सतहत्तर": 77, "अठहत्तर": 78, "उनासी": 79,
        "अस्सी": 80, "इक्यासी": 81, "बयासी": 82, "तिरासी": 83, "चौरासी": 84, "पचासी": 85, "छियासी": 86, "सत्तासी": 87, "अट्ठासी": 88, "नवासी": 89,
        "नब्बे": 90, "इक्यानबे": 91, "बानवे": 92, "तिरानवे": 93, "चौरानवे": 94, "पचानवे": 95, "छियानवे": 96, "सत्तानवे": 97, "अट्ठानवे": 98, "निन्यानवे": 99,
    }
    _NUM_KEYS = "|".join(sorted(_HI_NUMS.keys(), key=len, reverse=True))
    # 20xx years: "दो हज़ार छब्बीस" -> "2026"
    s = re.sub(
        rf"(?:दो\s+(?:हज़ार|हजार))\s+({_NUM_KEYS})\b",
        lambda m: str(2000 + _HI_NUMS[m.group(1)]),
        s,
    )
    # 19xx years: "उन्नीस सौ अठहत्तर" -> "1978"
    s = re.sub(
        rf"(?:उन्नीस\s+सौ)\s+({_NUM_KEYS})\b",
        lambda m: str(1900 + _HI_NUMS[m.group(1)]),
        s,
    )
    # Decimals: "सात पॉइंट एक" -> "7.1"
    s = re.sub(
        rf"\b({_NUM_KEYS})\s+पॉइंट\s+({_NUM_KEYS})(?:\s+({_NUM_KEYS}))?\b",
        lambda m: f"{_HI_NUMS[m.group(1)]}.{_HI_NUMS[m.group(2)]}{_HI_NUMS[m.group(3)] if m.group(3) else ''}",
        s,
    )
    # Standalone number before प्रतिशत / बिलियन / मिलियन / ट्रिलियन / करोड़ / लाख / डॉलर / रुपये / मिनट / साल / बार
    s = re.sub(
        rf"\b({_NUM_KEYS})(?=\s+(?:प्रतिशत|परसेंट|बिलियन|मिलियन|ट्रिलियन|करोड़|लाख|(?:हज़ार|हजार)|डॉलर|रुपये|मिनट|घंटे|साल|दिन|महीने|बार|गुना|मैच|ट्रॉफी|सीट|सांसद))",
        lambda m: str(_HI_NUMS[m.group(1)]),
        s,
    )
    # "75 प्रतिशत" -> "75%"
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(?:प्रतिशत|परसेंट)\b", r"\1%", s)

    # Multi-word phonetic acronyms -> crisp uppercase abbreviations
    for pat, rep in (
        (r"ए\s+आई", "AI"), (r"जी\s+पी\s+यू", "GPU"), (r"सी\s+पी\s+यू", "CPU"),
        (r"ए\s+एम\s+डी", "AMD"), (r"आर\s+बी\s+आई", "RBI"), (r"सी\s+पी\s+आई", "CPI"),
        (r"जी\s+डी\s+पी", "GDP"), (r"एफ\s+आई\s+आई\s*ज़?", "FIIs"), (r"डी\s+आई\s+आई", "DII"),
        (r"बी\s+सी\s+सी\s+आई", "BCCI"), (r"आई\s+पी\s+एल", "IPL"), (r"सी\s+जे\s+आई", "CJI"),
        (r"यू\s+पी\s+आई", "UPI"), (r"डी\s+आर\s+डी\s+ओ", "DRDO"), (r"टी\s+वी\s+के", "TVK"),
        (r"डी\s+एम\s+के", "DMK"), (r"बी\s+जे\s+पी", "BJP"), (r"आर\s+एस\s+एस", "RSS"),
        (r"यू\s+एस\s+डॉलर", "USD"), (r"यू\s+एस\s+ए", "USA"), (r"यू\s+एस", "US"),
        (r"यू\s+के", "UK"), (r"पी\s+एम", "PM"), (r"सी\s+एम", "CM"),
        (r"पी\s+एच\s+डी", "PhD"), (r"डी\s+रैम", "DRAM"),
    ):
        s = re.sub(pat, rep, s)

    CONS = {
        "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
        "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
        "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
        "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
        "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
        "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
        "ष": "sh", "स": "s", "ह": "h",
        "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
    }
    VOWELS = {
        "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
        "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ॲ": "a",
    }
    MATRAS = {
        "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri",
        "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "a",
    }
    _W_MAP = {
        # High-frequency Hinglish grammar & connectors
        "में": "mein", "हैं": "hain", "है": "hai", "नहीं": "nahi", "मैं": "main",
        "और": "aur", "की": "ki", "के": "ke", "को": "ko", "का": "ka", "से": "se",
        "पर": "par", "ने": "ne", "भी": "bhi", "ये": "ye", "वो": "wo", "यह": "yeh",
        "वह": "woh", "तो": "toh", "ही": "hi", "था": "tha", "थी": "thi", "थे": "the",
        "हो": "ho", "गया": "gaya", "गई": "gayi", "गए": "gaye", "हुआ": "hua", "हुई": "hui",
        "हुए": "hue", "कर": "kar", "किया": "kiya", "किए": "kiye", "करने": "karne", "करता": "karta",
        "करती": "karti", "करते": "karte", "रहा": "raha", "रही": "rahi", "रहे": "rahe",
        "होगी": "hogi", "होगा": "hoga", "होंगे": "honge", "सकता": "sakta", "सकती": "sakti",
        "सकते": "sakte", "क्योंकि": "kyunki", "इसलिए": "isliye", "लेकिन": "lekin", "बल्कि": "balki",
        "जबकि": "jabki", "जब": "jab", "तब": "tab", "अब": "ab", "आज": "aaj", "कल": "kal",
        "अभी": "abhi", "यहीं": "yahin", "यही": "yahi", "वहीं": "wahin", "सिर्फ": "sirf",
        "बस": "bas", "फिर": "phir", "यानी": "yaani", "आखिर": "aakhir", "असली": "asli",
        "सबसे": "sabse", "ज़्यादा": "zyada", "ज्यादा": "zyada", "बहुत": "bahut", "थोड़ा": "thoda",
        "पूरी": "poori", "पूरा": "poora", "पूरे": "poore", "अकेली": "akeli", "अकेले": "akele",
        "बड़ा": "bada", "बड़ी": "badi", "बड़े": "bade", "छोटा": "chhota", "छोटी": "chhoti",
        "नया": "naya", "नई": "nayi", "नयी": "nayi", "नए": "naye", "पुराना": "purana",
        "सबको": "sabko", "इसके": "iske", "इसकी": "iski", "इसका": "iska", "इसमें": "ismein",
        "उनके": "unke", "उनकी": "unki", "उनका": "unka", "अपने": "apne", "अपनी": "apni", "अपना": "apna",
        "हमारे": "hamare", "हमारी": "hamari", "हमारा": "hamara", "आपके": "aapke", "आप": "aap", "आपको": "aapko", "आपसे": "aapse", "सोचते": "sochte", "लगता": "lagta", "हार्दिक": "Hardik", "पांड्या": "Pandya", "कवाला": "Kwala", "नोटिस": "notice", "कॉन्ट्रैक्ट": "contract", "ट्रेडर्स": "traders", "ट्रेडर": "trader", "रिटेल": "retail", "इंस्टीट्यूशनल": "institutional", "क्रिकेटर": "cricketer", "फ्रैंचाइज़ी": "franchise",  "आपकी": "aapki", "आपका": "aapka",
        "क्या": "kya", "क्यों": "kyun", "कैसे": "kaise", "कहाँ": "kahan", "कब": "kab", "कौन": "kaun",
        "किस": "kis", "किसे": "kise", "जिस": "jis", "जिसे": "jise", "जिसके": "jiske", "जिसकी": "jiski",
        "भाई": "bhai", "यार": "yaar", "देखो": "dekho", "देखिए": "dekhiye", "सोचिए": "sochiye",
        "समझिए": "samajhiye", "जानते": "jaante", "बताता": "batata", "बताती": "batati",
        # Everyday Hindi nouns often mangled by schwa
        "भारत": "Bharat", "दुनिया": "duniya", "देश": "desh", "सरकार": "sarkar", "संसद": "sansad",
        "करीब": "kareeb", "ताकत": "taqat", "कब्ज़ा": "kabza", "कब्जा": "kabza", "खेल": "khel",
        "दांव": "daav", "असर": "asar", "वजह": "wajah", "बदलाव": "badlav", "तरीका": "tareeka",
        "कहानी": "kahani", "सच": "sach", "सच्चाई": "sachai", "सवाल": "sawal", "जवाब": "jawab",
        "पैसा": "paisa", "पैसे": "paise", "कीमत": "keemat", "फायदा": "fayda", "नुकसान": "nuksan",
        "खतरा": "khatra", "भविष्य": "bhavishya", "इतिहास": "itihas", "रिकॉर्ड": "record",
        "महिला": "mahila", "महिलाएं": "mahilayein", "महिलाओं": "mahilaon", "पुरुष": "purush", "पुरुषों": "purushon",
        "लोग": "log", "लोगों": "logon", "जनता": "janta", "परिवार": "parivar", "काम": "kaam",
        "समय": "samay", "साल": "saal", "महीने": "mahine", "दिन": "din", "बार": "baar",
        "पहली": "pehli", "पहला": "pehla", "दूसरी": "doosri", "दूसरा": "doosra", "तीसरी": "teesri",
        "तीसरा": "teesra", "आखिरी": "aakhiri", "कदम": "kadam", "फैसला": "faisla", "नतीजा": "nateeja",
        "लाख": "lakh", "करोड़": "crore", "हज़ार": "hazaar", "हजार": "hazaar", "रुपये": "rupees",
        "गरीबी": "gareebi", "महंगाई": "mehangai", "मजबूत": "majboot", "मज़बूत": "majboot",
        "तैयारी": "taiyari", "हिस्सेदारी": "hissedari", "भागीदारी": "bhagidari", "ज़िम्मेदारी": "zimmedari",
        # Tech, Finance, News & Global English loanwords in Devanagari
        "एनवीडिया": "Nvidia", "एनविडिया": "Nvidia", "गूगल": "Google", "एप्पल": "Apple", "माइक्रोसॉफ्ट": "Microsoft",
        "अमेज़न": "Amazon", "टेस्ला": "Tesla", "मेटा": "Meta", "ओपनएआई": "OpenAI", "इंटेल": "Intel",
        "कंपनी": "company", "कंपनियां": "companies", "कंपनियों": "companies", "मार्केट": "market", "मार्कीट": "market",
        "इकोनॉमी": "economy", "इकॉनमी": "economy", "इकोनॉमीज़": "economies", "इकॉनमीज़": "economies",
        "इकोनॉमिक": "economic", "स्लोडाउन": "slowdown", "ग्रोथ": "growth", "मार्जिन": "margin", "मार्जिन्स": "margins",
        "रेवेन्यू": "revenue", "प्रॉफिट": "profit", "स्टॉक": "stock", "स्टॉक्स": "stocks", "शेयर": "share",
        "इन्वेस्टर्स": "investors", "इन्वेस्टर": "investor", "इन्वेस्टमेंट": "investment", "वैल्यूएशन": "valuation",
        "अपसाइड": "upside", "स्टेबिलिटी": "stability", "रिस्क": "risk", "रिटर्न": "return", "फिस्कल": "fiscal",
        "डेफिसिट": "deficit", "टारगेट": "target", "टैक्स": "tax", "कलेक्शन": "collection", "आउटफ्लो": "outflow",
        "इनफ्लो": "inflow", "नेट": "net", "डॉलर": "dollar", "बिलियन": "billion", "मिलियन": "million", "ट्रिलियन": "trillion",
        "चिप": "chip", "चिप्स": "chips", "सेमीकंडक्टर": "semiconductor", "सॉफ्टवेयर": "software", "हार्डवेयर": "hardware",
        "इकोसिस्टम": "ecosystem", "डेटा": "data", "सेंटर": "center", "क्लाउड": "cloud", "मॉडल": "model",
        "टेक्नोलॉजी": "technology", "डिजिटल": "digital", "प्राइवेसी": "privacy", "ऑनलाइन": "online", "इंटरनेट": "internet",
        "ग्लोबल": "global", "गेम": "game", "रेस": "race", "रूल": "rule", "रूल्स": "rules", "रोल": "role",
        "लेवल": "level", "नंबर": "number", "नंबर्स": "numbers", "रिपोर्ट": "report", "रिपोर्ट्स": "reports",
        "रिसर्च": "research", "स्टडी": "study", "प्रोजेक्ट": "project", "प्लान": "plan", "स्ट्रैटेजी": "strategy",
        "मोनोपॉली": "monopoly", "कॉम्पिटिशन": "competition", "ट्रेंड": "trend", "सिस्टम": "system",
        "सुप्रीम": "Supreme", "हाईकोर्ट": "High Court", "कोर्ट": "Court", "बिल": "Bill", "पॉलिसी": "policy",
        "पॉलिटिक्स": "politics", "पॉलिटिकल": "political", "इलेक्शन": "election", "रिज़र्वेशन": "reservation",
        "डिलिमिटेशन": "delimitation", "कॉन्स्टिट्यूशन": "Constitution", "बेंच": "Bench", "ऑर्डर": "order",
        "डिफेंस": "defence", "आर्मी": "army", "नेवी": "navy", "मिसाइल": "missile", "बॉर्डर": "border",
        "कॉरिडोर": "corridor", "क्रिकेट": "cricket", "कैप्टन": "captain", "टूर्नामेंट": "tournament", "ऑक्शन": "auction",
        "टीम": "team", "मैच": "match", "ट्रॉफी": "trophy", "वर्ल्ड": "world", "कप": "cup", "स्कोर": "score",
        "साइकोलॉजी": "psychology", "फ्रॉड": "fraud", "स्कैम": "scam", "दिमाग": "dimaag", "ब्रेन": "brain",
        "होममेकर": "homemaker", "वर्कफोर्स": "workforce", "गिग": "gig", "केयर": "care", "अदृश्य": "invisible",
        "कॉमेंट": "comment", "कमेंट": "comment", "वीडियो": "video", "चैनल": "channel", "स्टोरी": "story",
        "ट्विस्ट": "twist", "पॉइंट": "point", "फैक्ट": "fact", "फैक्ट्स": "facts", "डबल": "double",
        "स्टैक": "stack", "ट्रेन": "train", "लॉजिस्टिक्स": "logistics", "ट्रांजैक्शन": "transaction",
        "पेमेंट": "payment", "कोविड": "COVID", "मोदी": "Modi", "स्टालिन": "Stalin", "सावरकर": "Savarkar",
        "रोहित": "Rohit", "शर्मा": "Sharma", "विराट": "Virat", "कोहली": "Kohli", "इसरो": "ISRO",
    }

    def _conv_word(w: str) -> str:
        if w in _W_MAP:
            return _W_MAP[w]
        out = []
        n = len(w)
        i = 0
        # Track previous emitted char to apply natural Hindi medial schwa deletion
        prev_was_vowel = False
        while i < n:
            ch = w[i]
            if i + 1 < n and w[i + 1] == "़" and (ch + "़") in CONS:
                c_rom = CONS[ch + "़"]
                i += 2
            elif ch in CONS:
                c_rom = CONS[ch]
                i += 1
            elif ch in VOWELS:
                out.append(VOWELS[ch])
                prev_was_vowel = True
                i += 1
                continue
            elif ch in MATRAS:
                out.append(MATRAS[ch])
                prev_was_vowel = True
                i += 1
                continue
            elif ch in ("ं", "ँ"):
                out.append("n")
                prev_was_vowel = False
                i += 1
                continue
            elif ch == "ः":
                out.append("h")
                prev_was_vowel = False
                i += 1
                continue
            elif ch in ("्", "़"):
                i += 1
                continue
            elif "\u0900" <= ch <= "\u097F":
                i += 1
                continue
            else:
                out.append(ch)
                prev_was_vowel = False
                i += 1
                continue

            # After consonant: halant / matra / smart Hindi schwa rule
            if i < n and w[i] == "्":
                out.append(c_rom)
                prev_was_vowel = False
                i += 1
            elif i < n and w[i] in MATRAS:
                out.append(c_rom + MATRAS[w[i]])
                prev_was_vowel = True
                i += 1
            else:
                # Check if next is another consonant followed by a matra/vowel (VC_CV medial schwa deletion)
                next_is_cons_with_matra = (
                    i + 1 < n
                    and w[i] in CONS
                    and (w[i + 1] in MATRAS or (i + 2 < n and w[i + 1] == "़" and w[i + 2] in MATRAS))
                )
                has_more_dev = any("\u0900" <= c <= "\u097F" for c in w[i:])
                if has_more_dev and not (prev_was_vowel and next_is_cons_with_matra):
                    out.append(c_rom + "a")
                    prev_was_vowel = True
                else:
                    out.append(c_rom)
                    prev_was_vowel = False
        return "".join(out)

    parts = re.split("([^\u0900-\u097FA-Za-z0-9%]+)", s)
    res = "".join(_conv_word(p) if any("\u0900" <= c <= "\u097F" for c in p) else p for p in parts)
    res = re.sub("[\u0900-\u097F]+", "", res)
    res = re.sub(r"\s+", " ", res).strip()
    return res


def _font():
    choices = ("Poppins ExtraBold", "Poppins Bold", "Montserrat ExtraBold", "Impact", "Segoe UI Black", "DejaVu Sans")
    if shutil.which("fc-list"):
        installed = subprocess.run(["fc-list", "--format", "%{family} %{style}\n"],
                                   capture_output=True, text=True).stdout.lower()
        for name in choices:
            if name.lower() in installed:
                return name
    elif __import__("os").name == "nt":
        fonts = Path(__import__("os").environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name, pattern in zip(choices, ("*Poppins*ExtraBold*", "*Poppins*Bold*", "*Montserrat*ExtraBold*", "impact.*", "seguibl.*")):
            if next(fonts.glob(pattern), None):
                return name
    return "Impact"


def _weighted(words, start, end):
    weights = [max(1, len(w.strip(".,!?"))) for w in words]
    total, cursor = sum(weights), start
    for word, weight in zip(words, weights):
        stop = cursor + (end-start)*weight/total
        yield cursor, stop
        cursor = stop


def _timings(words, boundaries, duration):
    def spans(kind):
        out = []
        for b in sorted((b for b in boundaries if b.get("type")==kind), key=lambda b:b.get("offset_sec",0)):
            start = max(out[-1][1] if out else 0, float(b.get("offset_sec",0)))
            end = min(duration, float(b.get("offset_sec",0))+float(b.get("duration_sec",0)))
            if end > start:
                out.append((start,end,b.get("text","")))
        return out
    ticks = spans("WordBoundary")
    if len(ticks) == len(words):
        return [(a,b) for a,b,_ in ticks]
    if len(ticks) >= len(words):
        # An acronym such as NPU may occupy three separate Hindi word boundaries.
        count, left = len(ticks), 0
        out = []
        for i,w in enumerate(words):
            spare = count-left-(len(words)-i)
            n = min(1+spare,len(w)) if re.fullmatch(r"[A-Z]{2,6}",w.strip("?!,.")) else 1
            if i == len(words)-1:
                n = count-left
            out.append((ticks[left][0],ticks[left+n-1][1]))
            left += n
        return out
    # Partition by spoken sentence/word anchors first, then weight the Roman words inside each interval.
    anchors = ticks or spans("SentenceBoundary")
    if not anchors:
        return list(_weighted(words,0,duration))
    weights = [max(1,len(t.split())) for _,_,t in anchors]
    total, used, pos = sum(weights), 0, 0
    out = []
    for i,((a,b,_), weight) in enumerate(zip(anchors,weights)):
        used += weight
        end = round(len(words)*used/total)
        if len(anchors) <= len(words):
            end = min(len(words)-len(anchors)+i+1,max(pos+1,end))
        out.extend(_weighted(words[pos:end],a,b))
        pos = end
    return out


_CAPTION_STYLE_HIGHLIGHT = {
    "noir_crimson_outline": "&H004444EF",
    "cyan_edge_stroke": "&H00F8BD38",
    "gold_ledger_outline": "&H0024BFFB",
    "parchment_ink_stroke": "&H000BF59E",
    "broadcast_slam_stroke": "&H0015CCFA",
    "tactical_amber_stroke": "&H003CB9F5",
    "lab_clean_stroke": "&H0035E6A3",
    "viral_yellow_outline": "&H0047E0FD",
    "cinema_warm_outline": "&H003CB9F5",
    "breaking_high_contrast": "&H0015CCFA",
}


class SubtitleEngine:
    @staticmethod
    def format_ass_time(seconds: float) -> str:
        seconds, cs = divmod(round(max(0,seconds)*100),100)
        h, rest = divmod(seconds,3600)
        m,s = divmod(rest,60)
        return f"{h}:{m:02}:{s:02}.{cs:02}"

    @classmethod
    def generate_ass_file(cls,timed_sentences,output_path,font_name=None,font_size=60,
                          primary_color="&H00FFFFFF",highlight_color="&H003CB9F5",
                          outline_color="&H00000000",margin_v=390,caption_style=None):
        _style_line = ('Style: Pop,Arial,58,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,40,40,260,1')
        if caption_style and caption_style in _CAPTION_STYLE_HIGHLIGHT:
            highlight_color = _CAPTION_STYLE_HIGHLIGHT[caption_style]
        font = font_name or _font()
        # EDITORIAL_PRO_BLUE_PILL: Clean royal-blue bar + crisp uppercase white/yellow pop captions
        _is_editorial_pro = (
            (os.getenv('CONTENT_MODE') or '').strip().lower() in ('facttechz', 'ai_hacks')
            and os.getenv('EDITORIAL_PRO_ASS_PILL', '0').strip() == '1'
        )
        if _is_editorial_pro:
            font_size = 54
            margin_v = 255
            primary_color = '&H00FFFFFF'
            highlight_color = '&H0000EAFF'
            _style_line = f'Style: Pop,{font},{font_size},{primary_color},{highlight_color},&H14C84214,&H00000000,-1,0,0,0,100,100,1,0,3,13,0,2,65,65,{margin_v},1'
        else:
            _style_line = f'{_style_line}'
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Pop,{font},{font_size},{primary_color},{highlight_color},{outline_color},&H90000000,-1,0,0,0,100,100,0,0,1,7,3,2,70,70,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
        events = [header]
        color = "&H"+highlight_color.strip("&").removeprefix("H")[-6:]+"&"
        for row in timed_sentences:
            start = float(row.get("start_sec",0))
            duration = float(row["end_sec"])-start
            words = re.sub(r"[{}\\]", "", devanagari_to_roman(row.get("text",""))).split()
            if _is_editorial_pro:
                words = [w.upper() for w in words]
            if not words or duration <= 0:
                continue
            timings = _timings(words,row.get("boundaries") or [],duration)
            offset = 0
            while offset < len(words):
                size = 2 if len(words)-offset in (2,4) else 3
                chunk = words[offset:offset+size]
                for i,_ in enumerate(chunk):
                    a,b = timings[offset+i]
                    if round((start+a)*100)>=round((start+b)*100):
                        continue
                    formatted = chunk.copy()
                    rise = max(1,min(80,round((b-a)*400)))
                    formatted[i] = (rf"{{\1c{color}\t(0,{rise},\fscx114\fscy114)}}"
                                    +chunk[i]+r"{\rPop}")
                    ta,tb = cls.format_ass_time(start+a),cls.format_ass_time(start+b)
                    events.append(f"Dialogue: 0,{ta},{tb},Pop,,0,0,0,,{' '.join(formatted)}")
                offset += len(chunk)
        path = Path(output_path)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text("\n".join(events)+"\n",encoding="utf-8")
        return path

    @classmethod
    def generate_karaoke_ass(cls,*args,**kwargs):
        return cls.generate_ass_file(*args,**kwargs)
