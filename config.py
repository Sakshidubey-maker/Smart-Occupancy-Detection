import os
from dotenv import load_dotenv

load_dotenv()  # reads .env file in project root if present

# --- Detection settings ---
CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", 0.5))
OCCUPANCY_THRESHOLD = int(os.environ.get("OCCUPANCY_THRESHOLD", 4))
MODEL_PATH = os.environ.get("MODEL_PATH", "yolov8n.pt")

# --- Video source ---
# 0 = default webcam; or a path/URL e.g. "input/sample.mp4" or an RTSP URL
VIDEO_SOURCE = os.environ.get("VIDEO_SOURCE", "0")
try:
    VIDEO_SOURCE = int(VIDEO_SOURCE)  # allow numeric webcam index from .env
except ValueError:
    pass

# --- Gmail alert settings (required — no insecure defaults) ---
SENDER_EMAIL = os.environ.get("ALERT_SENDER_EMAIL")
SENDER_APP_PASSWORD = os.environ.get("ALERT_APP_PASSWORD")
RECEIVER_EMAIL = os.environ.get("ALERT_RECEIVER_EMAIL")

if not all([SENDER_EMAIL, SENDER_APP_PASSWORD, RECEIVER_EMAIL]):
    raise RuntimeError(
        "Missing email configuration. Set ALERT_SENDER_EMAIL, "
        "ALERT_APP_PASSWORD, and ALERT_RECEIVER_EMAIL in your .env file."
    )

ALERT_COOLDOWN_SECONDS = int(os.environ.get("ALERT_COOLDOWN_SECONDS", 300))

# --- Storage ---
DB_PATH = os.environ.get("DB_PATH", "occupancy.db")