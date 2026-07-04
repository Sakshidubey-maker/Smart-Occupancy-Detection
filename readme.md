# Smart Occupancy Detection & Alert System

Real-time occupancy monitoring using YOLO object detection, with automated
email alerts when a configurable occupancy threshold is exceeded.

## Features

- Live person detection and counting from a webcam, video file, or RTSP stream
- Web dashboard with live video feed and real-time occupancy count
- Automatic camera reconnection on stream failure
- Email alerts (Gmail SMTP) with cooldown to prevent alert spam
- Persistent history of occupancy readings and alerts (SQLite)
- `/health` endpoint for uptime monitoring
- Fully configurable via `.env` — no hardcoded secrets

## Architecture

```
┌─────────────┐      ┌──────────────────┐      ┌─────────────┐
│  Video Src  │─────▶│  Detection Thread │─────▶│ Shared State│
│ (cam/file)  │      │  (YOLO + count)   │      │  (locked)   │
└─────────────┘      └────────┬─────────┘      └──────┬──────┘
                               │                        │
                       threshold exceeded         Flask routes
                               │                  (/,/video_feed,
                               ▼                   /count,/health)
                      ┌─────────────────┐                │
                      │  Alert Manager  │                ▼
                      │ (cooldown+SMTP) │         ┌─────────────┐
                      └────────┬────────┘         │  Browser UI │
                               │                   └─────────────┘
                               ▼
                      ┌─────────────────┐
                      │  SQLite (db.py) │
                      │ readings/alerts │
                      └─────────────────┘
```

Detection runs in a dedicated background thread, decoupled from Flask's
request-handling threads, so a slow model inference never blocks the
dashboard and a stalled dashboard client never blocks detection.

## Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # then fill in your Gmail app password, etc.
python app.py
```

Visit `http://localhost:5000`.

### Gmail app password

1. Enable 2-Step Verification on the sending Gmail account.
2. Google Account → Security → App Passwords → generate one for "Mail".
3. Put it in `.env` as `ALERT_APP_PASSWORD`.

## Configuration (`.env`)

| Variable | Description | Default |
|---|---|---|
| `OCCUPANCY_THRESHOLD` | People count that triggers an alert | 4 |
| `CONFIDENCE_THRESHOLD` | Minimum detection confidence | 0.5 |
| `VIDEO_SOURCE` | `0` for webcam, or a file/RTSP path | 0 |
| `ALERT_COOLDOWN_SECONDS` | Minimum gap between repeat alerts | 300 |
| `MODEL_PATH` | YOLO weights file | yolov8n.pt |

## Running with Docker

```bash
docker compose up --build
```

## Testing

```bash
pytest tests/ -v
```

Tests cover alert cooldown logic and the persistence layer without requiring
a camera or GPU.

## Design decisions

- **Threshold-based cooldown, not a one-shot flag**: an alert can fire again
  after the cooldown window even if the violation never resolved, so a
  sustained overcrowding event still gets escalated periodically rather than
  going silent after the first email.
- **SQLite over a heavier DB**: sufficient for single-site deployments and
  zero-config; swap for Postgres if this grows into a multi-site product.
- **Detection in a background thread, not per-request**: keeps the video
  feed and count endpoint responsive even under slow inference.

## Known limitations / next steps

- Single camera per instance (see "Scaling to multiple cameras" below)
- No user authentication on the dashboard
- SQLite is not suited to concurrent writers across multiple app instances

## Scaling to multiple cameras/sites (future work)

- Run one `capture_loop` per camera, keyed by camera ID, writing to shared
  state and DB tables partitioned by `camera_id`
- Move to Postgres/Redis if running multiple app instances
- Add a login layer (Flask-Login) before exposing beyond localhost