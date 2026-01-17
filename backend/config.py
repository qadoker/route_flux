"""
RouteFlux Configuration
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
TEMP_DIR = Path(os.getenv("TEMP_DIR", BASE_DIR / "temp_frames"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", BASE_DIR / "output"))

# Ensure directories exist
TEMP_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Server config
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8000))
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

# Video settings
VIDEO_FPS = int(os.getenv("VIDEO_FPS", 30))
VIDEO_WIDTH = int(os.getenv("VIDEO_WIDTH", 1080))
VIDEO_HEIGHT = int(os.getenv("VIDEO_HEIGHT", 1920))
MAX_VIDEO_DURATION = int(os.getenv("MAX_VIDEO_DURATION_SECONDS", 60))

# Map settings
MAPBOX_TOKEN = os.getenv("MAPBOX_TOKEN", "")
OSM_TILE_URL = os.getenv(
    "OPENSTREETMAP_TILE_URL",
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
)

# Storage
STORAGE_TYPE = os.getenv("STORAGE_TYPE", "local")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_BUCKET_NAME = os.getenv("AWS_BUCKET_NAME", "")
AWS_REGION = os.getenv("AWS_REGION", "eu-central-1")

# Redis
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


class VideoPresets:
    """Video format presets for different platforms"""
    
    INSTAGRAM_REELS = {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "max_duration": 60,
        "codec": "libx264",
        "audio_codec": "aac"
    }
    
    TIKTOK = {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "max_duration": 60,
        "codec": "libx264",
        "audio_codec": "aac"
    }
    
    YOUTUBE_SHORTS = {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "max_duration": 60,
        "codec": "libx264",
        "audio_codec": "aac"
    }
    
    STANDARD_LANDSCAPE = {
        "width": 1920,
        "height": 1080,
        "fps": 30,
        "max_duration": 300,
        "codec": "libx264",
        "audio_codec": "aac"
    }
