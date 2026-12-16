"""Fast behavioral verification for the 6 root-cause bug fixes."""
import re, sys, os
sys.path.insert(0, os.path.dirname(__file__))

PASS = 0
FAIL = 0

def check(name, condition):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ FAIL: {name}")

# --- 1. Script sanitizer blocks model-name leaks & repetition loops ---
print("\n[1] Script Sanitizer")
from app.core.agentic_brain import sanitize_narration_script, _MODEL_LEAK_RE, _has_repetition_loop
shots = [
    {"spoken_devanagari": "nemotron nahi karta yeh sab", "caption_hinglish": "normal text"},
    {"spoken_devanagari": "clean text", "caption_hinglish": "as an ai model I will help"},
    {"spoken_devanagari": "yeh baat yeh baat yeh baat yeh baat repeat", "caption_hinglish": "ok"},
]
sanitized = sanitize_narration_script(shots)
check("'nemotron' stripped from spoken_devanagari", "nemotron" not in sanitized[0]["spoken_devanagari"].lower())
check("'as an ai' stripped from caption_hinglish", "as an ai" not in sanitized[1]["caption_hinglish"].lower())
check("Repetition loop detected", _has_repetition_loop("yeh baat yeh baat yeh baat yeh baat"))
check("No false positive on clean text", not _has_repetition_loop("yeh baat hai clean text here"))
check("Model leak regex catches 'nvidia'", bool(_MODEL_LEAK_RE.search("powered by nvidia tech")))
check("Model leak regex catches 'claude'", bool(_MODEL_LEAK_RE.search("claude said something")))

# --- 2. Domain filter blocks off-topic domains ---
print("\n[2] Domain Blocklist")
from app.core.media_sourcer import DOMAIN_BLOCK
check("Blocks zigwheels.com", bool(DOMAIN_BLOCK.search("https://www.zigwheels.com/bikes/hero")))
check("Blocks billboard.com", bool(DOMAIN_BLOCK.search("https://billboard.com/charts")))
check("Blocks cardekho.com", bool(DOMAIN_BLOCK.search("https://cardekho.com/cars")))
check("Blocks amazon.", bool(DOMAIN_BLOCK.search("https://amazon.in/product")))
check("Blocks flipkart.", bool(DOMAIN_BLOCK.search("https://www.flipkart.com/item")))
check("Blocks shutterstock.", bool(DOMAIN_BLOCK.search("https://shutterstock.com/image")))
check("Allows wikipedia.org", not DOMAIN_BLOCK.search("https://en.wikipedia.org/wiki/Test"))
check("Allows wikimedia.org", not DOMAIN_BLOCK.search("https://commons.wikimedia.org/file"))

# --- 3. Archetype caps in remotion_engine ---
print("\n[3] Archetype Caps (code inspection)")
with open("app/core/remotion_engine.py", encoding="utf-8") as f:
    re_code = f.read()
check("kinetic_impact_text cap: interior_text_count >= 1", "interior_text_count >= 1" in re_code)
check("news_highlight_cutout cap: news_card_count >= 2", "news_card_count >= 2" in re_code)
check("Trailing buffer 0.35s (not 2.0s)", "total_audio_sec + 0.35" in re_code)
check("No 'Part 2' in remotion_engine", "Part 2" not in re_code)

# --- 4. No hardcoded 'dark history' in script contract ---
print("\n[4] Hardcoded Niche Leaks")
with open("app/core/research_engine.py", encoding="utf-8") as f:
    re_eng = f.read()
check("No hardcoded 'dark history' CTA fallback", "Aise hi dark history facts" not in re_eng)
check("'Part 2' replaced with 'Continued'", 'Part 2"' not in re_eng)
check("Topic-related CTA guidance present", "[topic-related]" in re_eng)

# --- 5. Frontend timeout ---
print("\n[5] Frontend Timeout")
with open("app/static/js/app.js", encoding="utf-8") as f:
    js_code = f.read()
check("Poll timeout >= 1200s", "1200000" in js_code or "1200 * 1000" in js_code)
check("No 480s timeout", "480000" not in js_code and "480 * 1000" not in js_code)

# --- 6. Audio pacing ---
print("\n[6] Audio Pacing")
with open("app/core/audio_engine.py", encoding="utf-8") as f:
    ae_code = f.read()
check("Breath pause 0.3s (9 frames)", "BREATH_FRAMES = 9" in ae_code)
check("No hardcoded 54/114 frame ranges", "lows=[54" not in ae_code and "highs=[84" not in ae_code)

# --- Summary ---
total = PASS + FAIL
print(f"\n{'='*50}")
print(f"Results: {PASS}/{total} passed, {FAIL} failed")
if FAIL:
    sys.exit(1)
else:
    print("ALL BEHAVIORAL CHECKS PASSED ✓")
