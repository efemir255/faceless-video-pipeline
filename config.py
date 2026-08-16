"""
config.py — Central configuration for the Faceless Video Pipeline.

Stores API keys, default paths, video resolution, TTS voice settings,
RGB color settings, and Playwright browser context paths. Values can be overridden via
environment variables where noted.
"""

import asyncio
import logging
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

# Set the event loop policy to Proactor on Windows as early as possible.
# This is required for Playwright to manage subprocesses correctly.
if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

# ─── Load .env file (if present) ────────────────────────────────────────
_THIS_DIR = Path(__file__).resolve().parent
load_dotenv(_THIS_DIR / ".env")

# ─── Logging ─────────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s",
    datefmt="%H:%M:%S",
)

# ─── Project Root ────────────────────────────────────────────────────────
PROJECT_ROOT = _THIS_DIR

# ─── Output Directories ─────────────────────────────────────────────────
OUTPUT_DIR = PROJECT_ROOT / "output"
AUDIO_DIR = OUTPUT_DIR / "audio"
VIDEO_DIR = OUTPUT_DIR / "video"
FINAL_DIR = OUTPUT_DIR / "final"

# Create directories on import so other modules never hit FileNotFoundError
for _dir in (AUDIO_DIR, VIDEO_DIR, FINAL_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# ─── Pexels API ──────────────────────────────────────────────────────────
# Get a free key at https://www.pexels.com/api/
# Set as env var PEXELS_API_KEY in your .env file.
PEXELS_API_KEY: str = os.getenv("PEXELS_API_KEY", "")

if not PEXELS_API_KEY:
    logging.getLogger(__name__).warning(
        "PEXELS_API_KEY is not set. Video fetching will fail. "
        "Create a .env file with your key (see .env.example)."
    )

# ─── Video Settings ──────────────────────────────────────────────────────
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30

# ─── RGB Color Settings ──────────────────────────────────────────────────
DEFAULT_BACKGROUND_RGB = (18, 18, 24)
DEFAULT_TEXT_RGB = (255, 255, 255)

_NAMED_COLORS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "navy": (0, 0, 128),
    "dark": (18, 18, 24),
}


def parse_rgb_color(color_val, default: tuple[int, int, int] = DEFAULT_BACKGROUND_RGB) -> tuple[int, int, int]:
    """
    Parse and validate various RGB color representations into a valid (R, G, B) integer tuple.

    Supports:
    - Tuple/List of ints: (255, 0, 0) or [255, 0, 0] or RGBA (255, 0, 0, 255)
    - Hex string: "#FF5733" or "FF5733" or "#F00"
    - Named color strings: "black", "white", "navy", "dark", "red", etc.
    """
    if color_val is None:
        return default

    try:
        if isinstance(color_val, (tuple, list)):
            if len(color_val) >= 3:
                r = max(0, min(255, int(color_val[0])))
                g = max(0, min(255, int(color_val[1])))
                b = max(0, min(255, int(color_val[2])))
                return (r, g, b)

        if isinstance(color_val, str):
            clean_val = color_val.strip().lower()
            if clean_val in _NAMED_COLORS:
                return _NAMED_COLORS[clean_val]

            hex_val = clean_val.lstrip("#")
            if len(hex_val) == 6:
                r = int(hex_val[0:2], 16)
                g = int(hex_val[2:4], 16)
                b = int(hex_val[4:6], 16)
                return (r, g, b)
            elif len(hex_val) == 3:
                r = int(hex_val[0] * 2, 16)
                g = int(hex_val[1] * 2, 16)
                b = int(hex_val[2] * 2, 16)
                return (r, g, b)

            # Try parsing string like "(18, 18, 24)"
            numbers = [int(n) for n in re.findall(r"\d+", clean_val)]
            if len(numbers) >= 3:
                return (
                    max(0, min(255, numbers[0])),
                    max(0, min(255, numbers[1])),
                    max(0, min(255, numbers[2])),
                )
    except Exception as exc:
        logging.getLogger(__name__).warning("Failed to parse RGB color '%s': %s", color_val, exc)

    return default

# ─── TTS (edge-tts) ─────────────────────────────────────────────────────
# Full list of voices:  edge-tts --list-voices
DEFAULT_TTS_VOICE = "en-US-ChristopherNeural"

# ─── Playwright / Browser Automation ────────────────────────────────────
BROWSER_USER_DATA_DIR = str(PROJECT_ROOT / ".browser_profile")
PLAYWRIGHT_TIMEOUT_MS = 120_000  # 2 minutes

# ─── Reddit API ──────────────────────────────────────────────────────────
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "FacelessVideoPipeline/0.1.0")

HEADLESS_BROWSER = os.getenv("HEADLESS_BROWSER", "false").lower() == "true"

# ─── Platform URLs ───────────────────────────────────────────────────────
YOUTUBE_STUDIO_UPLOAD_URL = "https://studio.youtube.com"
TIKTOK_UPLOAD_URL = "https://www.tiktok.com/creator#/upload?scene=creator_center"
