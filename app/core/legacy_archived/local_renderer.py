"""
Ultra-Lightweight Local Video Renderer (₹0 Budget).
Combines OpenCV procedural graphics synthesis with static_ffmpeg
for rock-solid, lightning-fast 1080x1920 vertical video generation
with zero RAM bloat on 8GB laptops.
"""
import os
import subprocess
from pathlib import Path
from typing import Dict, Any, List
import cv2
import numpy as np
import static_ffmpeg
from app.config import (
    VIDEO_WIDTH, VIDEO_HEIGHT, DEFAULT_FPS,
    STAGING_DIR, READY_DIR
)

# Niche aesthetic color themes (BGR for OpenCV)
NICHE_THEMES_BGR = {
    "Dark Psychology & Human Behaviour": {
        "bg_top": (15, 5, 20),
        "bg_bottom": (5, 2, 8),
        "accent": (68, 68, 239),    # Crimson Red
        "card_bg": (30, 10, 25),
        "card_border": (100, 30, 60),
        "text_primary": (250, 250, 255),
        "text_muted": (180, 160, 175)
    },
    "AI, Future Tech & Gadgets": {
        "bg_top": (35, 15, 2),
        "bg_bottom": (12, 6, 2),
        "accent": (212, 182, 6),    # Cyan Neon
        "card_bg": (45, 25, 10),
        "card_border": (180, 120, 20),
        "text_primary": (255, 255, 255),
        "text_muted": (200, 190, 160)
    },
    "Space, Universe & Unsolved Mysteries": {
        "bg_top": (28, 5, 10),
        "bg_bottom": (10, 2, 5),
        "accent": (248, 140, 129),  # Cosmic Indigo / Lavender
        "card_bg": (40, 15, 25),
        "card_border": (160, 80, 100),
        "text_primary": (255, 255, 255),
        "text_muted": (210, 190, 210)
    },
    "Mind-Blowing Facts & Science Explainers": {
        "bg_top": (15, 35, 5),
        "bg_bottom": (5, 15, 2),
        "accent": (129, 185, 16),   # Emerald / Electric Green
        "card_bg": (25, 45, 15),
        "card_border": (60, 140, 40),
        "text_primary": (255, 255, 255),
        "text_muted": (180, 215, 190)
    },
    "Business Case Studies & Money Psychology": {
        "bg_top": (8, 18, 25),
        "bg_bottom": (4, 8, 12),
        "accent": (11, 158, 245),   # Gold / Amber
        "card_bg": (15, 30, 45),
        "card_border": (30, 110, 180),
        "text_primary": (255, 255, 255),
        "text_muted": (180, 200, 220)
    }
}

class LocalRenderer:
    """Renders 1080x1920 vertical shorts locally with zero RAM overhead."""

    @staticmethod
    def get_ffmpeg_paths() -> tuple[str, str]:
        """Resolves static_ffmpeg platform binaries."""
        ffmpeg, ffprobe = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
        return ffmpeg, ffprobe

    @classmethod
    def render_package(cls, task_data: Dict[str, Any], output_dir: Path = None, is_preview: bool = False) -> Dict[str, Any]:
        """
        Renders complete video package:
        - 1080x1920 vertical MP4
        - High-resolution poster thumbnail
        """
        if output_dir is None:
            output_dir = STAGING_DIR

        task_id = task_data.get("task_id", "demo_task")
        channel_name = task_data.get("channel_name", "Empire Channel")
        niche = task_data.get("niche", "Mind-Blowing Facts & Science Explainers")
        topic = task_data.get("topic", "Viral Phenomenon Explained")
        hook = task_data.get("hook", "You will never look at this the same way again...")

        duration = 10 if is_preview else int(task_data.get("duration_sec", 45))
        duration = max(5, min(60, duration))

        theme = NICHE_THEMES_BGR.get(niche, NICHE_THEMES_BGR["Mind-Blowing Facts & Science Explainers"])
        ffmpeg_bin, _ = cls.get_ffmpeg_paths()

        video_filename = f"{task_id}.mp4"
        thumb_filename = f"{task_id}_thumb.jpg"
        poster_frame_path = output_dir / f"{task_id}_poster.jpg"
        video_path = output_dir / video_filename
        thumb_path = output_dir / thumb_filename

        # 1. Synthesize Procedural 1080x1920 High-Retention Poster Frame
        cls._generate_poster_frame(
            output_path=poster_frame_path,
            channel_name=channel_name,
            niche=niche,
            topic=topic,
            hook=hook,
            theme=theme
        )

        # 2. Encode into Vertical 1080x1920 MP4 with audio pulse using static_ffmpeg
        # Audio frequency tuned per niche (e.g. 196Hz to 240Hz calming harmonic tone)
        audio_freq = 216 if "Dark" in niche else (240 if "AI" in niche else 196)
        cmd_video = [
            ffmpeg_bin, "-y",
            "-loop", "1",
            "-i", str(poster_frame_path),
            "-f", "lavfi",
            "-i", f"sine=frequency={audio_freq}:duration={duration}",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "stillimage",
            "-crf", "23",
            "-t", str(duration),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            str(video_path)
        ]

        subprocess.run(cmd_video, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # Copy/rename poster frame to final thumbnail path
        if poster_frame_path.exists():
            if thumb_path.exists():
                thumb_path.unlink()
            poster_frame_path.rename(thumb_path)

        file_size = video_path.stat().st_size if video_path.exists() else 0

        return {
            "task_id": task_id,
            "video_path": str(video_path),
            "thumbnail_path": str(thumb_path),
            "video_filename": video_filename,
            "thumbnail_filename": thumb_filename,
            "duration_sec": duration,
            "file_size_bytes": file_size,
            "file_size_mb": round(file_size / (1024 * 1024), 2),
            "render_engine": "local_ffmpeg"
        }

    @classmethod
    def _generate_poster_frame(
        cls,
        output_path: Path,
        channel_name: str,
        niche: str,
        topic: str,
        hook: str,
        theme: Dict[str, Any]
    ):
        """Builds a high-impact 1080x1920 vertical canvas using OpenCV."""
        h, w = VIDEO_HEIGHT, VIDEO_WIDTH
        frame = np.zeros((h, w, 3), dtype=np.uint8)

        # 1. Gradient Background
        for y in range(h):
            ratio = y / float(h)
            color = [
                int(theme["bg_top"][c] * (1 - ratio) + theme["bg_bottom"][c] * ratio)
                for c in range(3)
            ]
            frame[y, :] = color

        # 2. Channel Branding Top Pill
        top_y = 180
        pill_w, pill_h = 860, 90
        pill_x = (w - pill_w) // 2
        cv2.rectangle(frame, (pill_x, top_y), (pill_x + pill_w, top_y + pill_h), theme["card_bg"], -1)
        cv2.rectangle(frame, (pill_x, top_y), (pill_x + pill_w, top_y + pill_h), theme["card_border"], 2)

        header_text = f"{channel_name.upper()}"
        cv2.putText(
            frame, header_text, (pill_x + 30, top_y + 58),
            cv2.FONT_HERSHEY_DUPLEX, 1.1, theme["accent"], 2, cv2.LINE_AA
        )

        niche_pill = f"[{niche[:28]}]"
        cv2.putText(
            frame, niche_pill, (pill_x + 520, top_y + 55),
            cv2.FONT_HERSHEY_SIMPLEX, 0.75, theme["text_muted"], 1, cv2.LINE_AA
        )

        # 3. Main Topic Card (Upper Safe Zone)
        card1_y = 380
        card1_h = 320
        card1_w = 940
        card1_x = (w - card1_w) // 2
        cv2.rectangle(frame, (card1_x, card1_y), (card1_x + card1_w, card1_y + card1_h), theme["card_bg"], -1)
        cv2.rectangle(frame, (card1_x, card1_y), (card1_x + card1_w, card1_y + card1_h), theme["accent"], 3)

        cv2.putText(
            frame, "TRENDING BREAKTHROUGH", (card1_x + 40, card1_y + 60),
            cv2.FONT_HERSHEY_SIMPLEX, 0.8, theme["accent"], 2, cv2.LINE_AA
        )

        # Topic Title Multi-line Wrapping
        topic_lines = cls._wrap_text(topic, max_chars=28)
        line_offset = card1_y + 130
        for line in topic_lines[:3]:
            cv2.putText(
                frame, line, (card1_x + 40, line_offset),
                cv2.FONT_HERSHEY_DUPLEX, 1.4, theme["text_primary"], 3, cv2.LINE_AA
            )
            line_offset += 65

        # 4. Central Visual Graphic Ring / Icon
        center_y = 860
        cv2.circle(frame, (w // 2, center_y), 90, theme["card_border"], 3)
        cv2.circle(frame, (w // 2, center_y), 70, theme["card_bg"], -1)
        cv2.circle(frame, (w // 2, center_y), 50, theme["accent"], -1)
        cv2.putText(
            frame, "9:16", (w // 2 - 32, center_y + 10),
            cv2.FONT_HERSHEY_DUPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA
        )

        # 5. High-Retention Hook / Script Card (Lower Center)
        card2_y = 1040
        card2_h = 420
        card2_w = 940
        card2_x = (w - card2_w) // 2
        cv2.rectangle(frame, (card2_x, card2_y), (card2_x + card2_w, card2_y + card2_h), theme["card_bg"], -1)
        cv2.rectangle(frame, (card2_x, card2_y), (card2_x + card2_w, card2_y + card2_h), theme["card_border"], 2)

        cv2.putText(
            frame, "VIRAL RETENTION HOOK", (card2_x + 40, card2_y + 60),
            cv2.FONT_HERSHEY_SIMPLEX, 0.8, theme["accent"], 2, cv2.LINE_AA
        )

        hook_lines = cls._wrap_text(f'"{hook}"', max_chars=32)
        hook_offset = card2_y + 130
        for line in hook_lines[:4]:
            cv2.putText(
                frame, line, (card2_x + 40, hook_offset),
                cv2.FONT_HERSHEY_SIMPLEX, 1.15, theme["text_primary"], 2, cv2.LINE_AA
            )
            hook_offset += 60

        # 6. Bottom Safe-Zone Watermark & Progress Bar
        footer_y = 1750
        cv2.putText(
            frame, "SHORTS & REELS EMPIRE  |  AI PRODUCTION ENGINE",
            (w // 2 - 380, footer_y),
            cv2.FONT_HERSHEY_SIMPLEX, 0.75, (120, 135, 150), 2, cv2.LINE_AA
        )

        # Progress bar
        pbar_y = 1810
        pbar_w = 880
        pbar_x = (w - pbar_w) // 2
        cv2.rectangle(frame, (pbar_x, pbar_y), (pbar_x + pbar_w, pbar_y + 10), (50, 50, 60), -1)
        cv2.rectangle(frame, (pbar_x, pbar_y), (pbar_x + int(pbar_w * 0.75), pbar_y + 10), theme["accent"], -1)

        cv2.imwrite(str(output_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])

    @staticmethod
    def _wrap_text(text: str, max_chars: int = 30) -> List[str]:
        """Splits string into wrapped lines for clean on-screen display."""
        words = text.split()
        lines = []
        current = []
        cur_len = 0
        for w in words:
            if cur_len + len(w) + 1 <= max_chars:
                current.append(w)
                cur_len += len(w) + 1
            else:
                if current:
                    lines.append(" ".join(current))
                current = [w]
                cur_len = len(w)
        if current:
            lines.append(" ".join(current))
        return lines
