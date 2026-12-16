"""
V3 Studio Phase 2 Design System Proof Generator
Renders 6 actual 1080x1920 Remotion frames (all visual modules in the unified dark obsidian aesthetic)
and stitches them into `v3_output/phase2_design_sheet.jpg` for instant visual sign-off before Phase 3!
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageStat

ROOT = Path(__file__).resolve().parents[1]
REM = ROOT / "engines" / "remotion_studio"
OUT_DIR = ROOT / "v3_output"


def _make_demo_photo(dst: Path) -> None:
    """Create a rich dark architectural data-center gradient placeholder so Beat 1 photo preview works offline."""
    w, h = 1080, 1920
    img = Image.new("RGB", (w, h), (7, 13, 25))
    dr = ImageDraw.Draw(img)
    for y in range(h):
        r = int(8 + 18 * (1 - abs(y - 780) / 1100))
        g = int(18 + 46 * (1 - abs(y - 780) / 1100))
        b = int(34 + 82 * (1 - abs(y - 780) / 1100))
        dr.line([(0, y), (w, y)], fill=(max(5, r), max(10, g), max(22, b)))
    # Crisp server-rack silhouettes & glowing cyan/gold indicator bars
    for i in range(6):
        x0 = 70 + i * 165
        dr.rounded_rectangle([x0, 380, x0 + 130, 1460], radius=12, fill=(10, 18, 32), outline=(38, 86, 132), width=2)
        for row in range(18):
            ry = 420 + row * 54
            col = (56, 189, 248) if (i + row) % 3 != 0 else (250, 204, 21)
            dr.rectangle([x0 + 18, ry, x0 + 112, ry + 8], fill=(18, 34, 58))
            dr.ellipse([x0 + 22, ry + 1, x0 + 30, ry + 9], fill=col)
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, "JPEG", quality=92)


def build_phase2_design_sheet() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pub_tmp = REM / "public" / "_v3_p2_demo"
    pub_tmp.mkdir(parents=True, exist_ok=True)
    demo_jpg = pub_tmp / "demo_datacenter.jpg"
    _make_demo_photo(demo_jpg)

    # 6 Beats showcasing ALL 6 unified V3 visual modules (100% real data from Phase 1 + global examples)
    spec = {
        "title": "V3 Phase 2 Visual Design System",
        "domain": "tech_ai",
        "hook_top": "NVIDIA'S $24M",
        "hook_accent": "INDIA AI BET",
        "accent_mood": "cyan_tech",
        "fps": 30,
        "total_frames": 360,
        "beats": [
            {
                "beat_id": 1, "role": "hook", "visual_need": "real_media",
                "caption_text": "Nvidia ne India ke L&T AI unit mein seedha $24M laga diye!",
                "start_frame": 0, "end_frame": 60, "duration_frames": 60,
                "image_url": "_v3_p2_demo/demo_datacenter.jpg",
                "lower_third_tag": "NVIDIA × L&T COMPUTE",
                "source_credit": "REUTERS",
            },
            {
                "beat_id": 2, "role": "proof", "visual_need": "data_graphic",
                "caption_text": "Is deal ke badle Nvidia ko mila 14.04% minority stake!",
                "start_frame": 60, "end_frame": 120, "duration_frames": 60,
                "source_credit": "ECONOMIC TIMES",
                "data_graphic": {
                    "chart_type": "stat_focus",
                    "eyebrow": "EQUITY STAKE",
                    "title": "NVIDIA STAKE IN LTN",
                    "primary_value": "14.04%",
                    "primary_label": "MINORITY EQUITY STAKE",
                    "sub_badge": "$24M  =  ₹218.6 CRORE",
                },
            },
            {
                "beat_id": 3, "role": "mechanism", "visual_need": "mechanism_diagram",
                "caption_text": "Capital Nvidia se, data center L&T ka, aur power Nvidia GPUs ki!",
                "start_frame": 120, "end_frame": 180, "duration_frames": 60,
                "mechanism_diagram": {
                    "eyebrow": "STRATEGIC FLYWHEEL",
                    "title": "THE AI ECOSYSTEM LOCK",
                    "steps": [
                        {"tag": "01 CAPITAL", "text": "$24M FROM NVIDIA"},
                        {"tag": "02 INFRASTRUCTURE", "text": "L&T DATA CENTERS"},
                        {"tag": "03 COMPUTE LOCK", "text": "NVIDIA GPU POWER"},
                    ],
                },
            },
            {
                "beat_id": 4, "role": "proof", "visual_need": "editorial_quote",
                "caption_text": "Reuters kehta hai yeh India ke AI hardware ko agle level par le jayega.",
                "start_frame": 180, "end_frame": 240, "duration_frames": 60,
                "editorial_quote": {
                    "publisher": "REUTERS",
                    "date_label": "14 DEC 2026",
                    "headline": "Nvidia invests $24 million in L&T's AI unit to expand India's sovereign compute infrastructure.",
                    "highlight_phrase": "$24 million in L&T's AI unit",
                },
            },
            {
                "beat_id": 5, "role": "comparison", "visual_need": "data_graphic",
                "caption_text": "Global AI chip market mein Nvidia abhi bhi sabse aage hai.",
                "start_frame": 240, "end_frame": 300, "duration_frames": 60,
                "data_graphic": {
                    "chart_type": "leaderboard",
                    "eyebrow": "MARKET SHARE BENCHMARK",
                    "title": "AI ACCELERATOR LEADERS",
                    "unit": "%",
                    "points": [
                        {"label": "NVIDIA", "value": 88, "display": "88%", "highlight": True},
                        {"label": "AMD", "value": 8, "display": "8%"},
                        {"label": "INTEL", "value": 4, "display": "4%"},
                    ],
                },
            },
            {
                "beat_id": 6, "role": "geo", "visual_need": "geo_map",
                "caption_text": "Hormuz chokepoint crisis se global oil corridor par seedha asar.",
                "start_frame": 300, "end_frame": 360, "duration_frames": 60,
                "map_from": "INDIA",
                "map_to": "HORMUZ",
                "map_label": "INDIA ↔ STRAIT OF HORMUZ",
            },
        ],
        "captions": [
            {"text": "SEEDHA $24M LAGA DIYE", "start_frame": 0, "end_frame": 60},
            {"text": "14.04% MINORITY STAKE", "start_frame": 60, "end_frame": 120},
            {"text": "NVIDIA GPU POWER", "start_frame": 120, "end_frame": 180},
            {"text": "INDIA AI ECOSYSTEM", "start_frame": 180, "end_frame": 240},
            {"text": "88% MARKET DOMINANCE", "start_frame": 240, "end_frame": 300},
            {"text": "STRAIT OF HORMUZ LINK", "start_frame": 300, "end_frame": 360},
        ],
    }

    tmp = Path(tempfile.mkdtemp(prefix="v3_p2_stills_"))
    try:
        props_p = tmp / "props.json"
        props_p.write_text(json.dumps({"spec": spec}, ensure_ascii=False), encoding="utf-8")

        panels = [
            ("1. HOOK + REAL MEDIA", 36),
            ("2. STAT FOCUS (14.04%)", 96),
            ("3. MECHANISM FLOW", 156),
            ("4. EDITORIAL QUOTE", 216),
            ("5. DARK LEADERBOARD", 276),
            ("6. TACTICAL GEO MAP", 336),
        ]
        rendered = []
        for idx, (lbl, fr) in enumerate(panels, 1):
            out_png = tmp / f"panel_{idx}.png"
            cmd = [
                "npx", "remotion", "still",
                "src/index.ts", "V3ShortStudio", str(out_png),
                f"--props={props_p}",
                f"--frame={fr}",
                "--scale=0.5",
                "--log=error",
            ]
            r = subprocess.run(cmd, cwd=str(REM), shell=(os.name == "nt"), capture_output=True, text=True, timeout=180)
            if r.returncode != 0 or not out_png.is_file():
                raise RuntimeError(f"Remotion still failed on panel {idx} ({lbl}):\n{r.stdout[-400:]}\n{r.stderr[-400:]}")
            with Image.open(out_png).convert("RGB") as im:
                st = ImageStat.Stat(im)
                assert sum(st.stddev) / 3.0 > 12.0, f"Panel {idx} rendered blank!"
                rendered.append((lbl, im.copy()))
            print(f"  [P2 Still OK] Panel {idx}/6: {lbl}")

        # Stitch 3x2 high-res Design Review Contact Sheet (1740 x 2040)
        pw, ph = 540, 960
        pad = 24
        sheet_w = pad * 4 + pw * 3
        sheet_h = pad * 3 + ph * 2 + 56
        sheet = Image.new("RGB", (sheet_w, sheet_h), (4, 7, 14))
        dr = ImageDraw.Draw(sheet)
        dr.text((pad, 16), "V3 STUDIO PHASE 2 — UNIFIED TOP-0.01% OBSIDIAN VISUAL SYSTEM (6 MODULES)", fill=(56, 189, 248))
        for idx, (lbl, im) in enumerate(rendered):
            col = idx % 3
            row = idx // 3
            x = pad + col * (pw + pad)
            y = 56 + pad + row * (ph + pad)
            sheet.paste(im.resize((pw, ph), Image.LANCZOS), (x, y))
            dr.rectangle([x, y, x + pw - 1, y + ph - 1], outline=(56, 189, 248), width=2)

        final_sheet = OUT_DIR / "phase2_design_sheet.jpg"
        sheet.save(final_sheet, "JPEG", quality=93)
        print(f"[P2 SHEET READY] {final_sheet} ({final_sheet.stat().st_size // 1024} KB)")
        return final_sheet
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(pub_tmp, ignore_errors=True)


if __name__ == "__main__":
    build_phase2_design_sheet()
