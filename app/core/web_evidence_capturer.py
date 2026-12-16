import logging
import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict, Optional

log = logging.getLogger(__name__)

BOT_BLOCK_RE = re.compile(
    r"(just a moment|attention required|cloudflare|access denied|403 forbidden|"
    r"are you a robot|captcha|enable javascript and cookies|subscribe to continue|"
    r"page not found|404 not found)",
    re.I,
)

CLEANUP_JS = """
() => {
  const selectors = [
    '[id*="cookie" i]', '[class*="cookie" i]', '[id*="consent" i]', '[class*="consent" i]',
    '[class*="modal" i]', '[class*="popup" i]', '[class*="newsletter" i]', '[class*="subscribe" i]',
    '[class*="banner" i]', '[class*="ad-container" i]', '[class*="advert" i]', 'aside',
    '[role="dialog"]', '.fc-consent-root', '#onetrust-consent-sdk'
  ];
  for (const sel of selectors) {
    try {
      document.querySelectorAll(sel).forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.height > 40 && r.height < window.innerHeight * 0.95) {
          el.style.display = 'none';
        }
      });
    } catch (e) {}
  }
  document.documentElement.style.overflow = 'auto';
  if (document.body) document.body.style.overflow = 'auto';
}
"""


def _launch_browser(pw):
    launch_args = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-blink-features=AutomationControlled",
    ]
    # 1. Try pre-installed system google-chrome / chromium first (fastest & guaranteed on ubuntu-latest CI)
    for bin_name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        exe = shutil.which(bin_name)
        if exe:
            try:
                return pw.chromium.launch(headless=True, executable_path=exe, args=launch_args)
            except Exception:
                continue
    # 2. Try Playwright's bundled Chromium
    try:
        return pw.chromium.launch(headless=True, args=launch_args)
    except Exception:
        pass
    # 3. Try Chrome / Edge channel (Windows)
    for ch in ("chrome", "msedge"):
        try:
            return pw.chromium.launch(headless=True, channel=ch, args=launch_args)
        except Exception:
            continue
    # 3. Try Remotion's pre-downloaded headless Chromium (guaranteed present on GitHub Actions!)
    remotion_root = Path(__file__).resolve().parent.parent.parent / "engines" / "remotion_studio" / "node_modules" / ".remotion"
    if remotion_root.is_dir():
        for cand_name in ("chrome-headless-shell", "chrome", "headless_shell"):
            for found in remotion_root.rglob(cand_name):
                if found.is_file() and os.access(found, os.X_OK):
                    try:
                        return pw.chromium.launch(headless=True, executable_path=str(found), args=launch_args)
                    except Exception:
                        continue
    # 4. Try explicit system binaries
    for bin_name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        exe = shutil.which(bin_name)
        if exe:
            try:
                return pw.chromium.launch(headless=True, executable_path=exe, args=launch_args)
            except Exception:
                continue
    return None


def capture_web_evidence_screenshot(
    url: str,
    output_path: Path,
    highlight_hint: str = "",
    timeout_ms: int = 12000,
) -> Dict[str, Any]:
    """
    Captures a clean high-DPI (920x620) editorial webpage crop for real proof beats.
    Automatically detects Cloudflare/paywall blocks and returns ok=False so the studio
    cleanly switches to an Authentic Editorial Source Card instead of showing a broken page.
    """
    clean_url = str(url or "").strip()
    if not clean_url.startswith(("http://", "https://")):
        return {"ok": False, "reason": "invalid_url"}
    if os.getenv("DISABLE_PLAYWRIGHT_CAPTURE", "0").strip() == "1":
        return {"ok": False, "reason": "disabled_by_env"}

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return {"ok": False, "reason": f"playwright_missing: {exc}"}

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            if browser is None:
                return {"ok": False, "reason": "no_chromium_binary"}
            try:
                context = browser.new_context(
                    viewport={"width": 960, "height": 760},
                    device_scale_factor=1.5,
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                    ),
                )
                page = context.new_page()
                resp = page.goto(clean_url, wait_until="domcontentloaded", timeout=timeout_ms)
                status = resp.status if resp else 0
                if status >= 400:
                    return {"ok": False, "reason": f"http_{status}"}

                page.wait_for_timeout(900)
                title = (page.title() or "").strip()
                body_snippet = ""
                try:
                    body_snippet = (page.inner_text("body") or "")[:900]
                except Exception:
                    pass

                if BOT_BLOCK_RE.search(title) or BOT_BLOCK_RE.search(body_snippet[:350]):
                    return {"ok": False, "reason": "bot_or_paywall_blocked"}
                if len(body_snippet.strip()) < 160:
                    return {"ok": False, "reason": "thin_page_content"}

                # Strip cookie popups / sticky overlays
                try:
                    page.evaluate(CLEANUP_JS)
                    page.wait_for_timeout(200)
                except Exception:
                    pass

                # Scroll slightly to focus main article headline/body
                try:
                    page.evaluate(
                        """() => {
                            const h1 = document.querySelector('h1, article h1, .firstHeading');
                            if (h1) {
                                const y = Math.max(0, h1.getBoundingClientRect().top + window.scrollY - 36);
                                window.scrollTo(0, y);
                            }
                        }"""
                    )
                    page.wait_for_timeout(200)
                except Exception:
                    pass

                page.screenshot(
                    path=str(output_path),
                    clip={"x": 20, "y": 10, "width": 920, "height": 620},
                )
                if output_path.is_file() and output_path.stat().st_size > 18000:
                    return {
                        "ok": True,
                        "path": str(output_path),
                        "title": title,
                        "bytes": output_path.stat().st_size,
                    }
                return {"ok": False, "reason": "screenshot_too_small"}
            finally:
                browser.close()
    except Exception as exc:
        print(f"[WebEvidence] Capture fallback ({clean_url[:50]}): {str(exc)[:100]}")
        return {"ok": False, "reason": str(exc)[:140]}
