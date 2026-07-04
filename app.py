import cv2
import time
import threading
import logging
from flask import Flask, render_template, Response, jsonify

from detector import PersonDetector
from mailer import AlertManager
from db import OccupancyLog
import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app")

app = Flask(__name__)

# Shared state — protected by a lock since it's read (Flask request thread)
# and written (background capture thread) concurrently.
state_lock = threading.Lock()
state = {
    "count": 0,
    "camera_ok": False,
    "last_frame_time": None,
    "model_ok": False,
}

latest_jpeg = None
frame_lock = threading.Lock()


def get_state():
    with state_lock:
        return dict(state)


def set_state(**kwargs):
    with state_lock:
        state.update(kwargs)


class CameraStream:
    """Wraps VideoCapture with automatic reconnect on failure."""

    def __init__(self, source, retry_seconds=3):
        self.source = source
        self.retry_seconds = retry_seconds
        self.cap = None
        self._open()

    def _open(self):
        try:
            self.cap = cv2.VideoCapture(self.source)
            ok = self.cap.isOpened()
            set_state(camera_ok=ok)
            if ok:
                logger.info("Camera source opened: %s", self.source)
            else:
                logger.warning("Camera source failed to open: %s", self.source)
        except Exception as e:
            logger.exception("Exception opening camera source: %s", e)
            set_state(camera_ok=False)

    def read(self):
        if self.cap is None or not self.cap.isOpened():
            self._open()
            time.sleep(self.retry_seconds)
            return False, None

        success, frame = self.cap.read()
        if not success:
            logger.warning("Frame read failed — attempting reconnect.")
            set_state(camera_ok=False)
            self.cap.release()
            self._open()
            time.sleep(self.retry_seconds)
            return False, None

        return True, frame

    def release(self):
        if self.cap is not None:
            self.cap.release()


def capture_loop():
    """Background thread: continuously reads frames, runs detection,
    updates shared state, and checks alert conditions."""
    global latest_jpeg

    try:
        detector = PersonDetector(config.MODEL_PATH)
        set_state(model_ok=True)
    except Exception as e:
        logger.exception("Failed to load detection model: %s", e)
        set_state(model_ok=False)
        return

    alert_manager = AlertManager()
    db = OccupancyLog(config.DB_PATH)
    stream = CameraStream(config.VIDEO_SOURCE)

    last_db_log = 0
    DB_LOG_INTERVAL_SECONDS = 5  # avoid writing a row per frame

    while True:
        success, frame = stream.read()
        if not success:
            continue

        try:
            frame, count = detector.detect_and_count(frame)
        except Exception as e:
            logger.exception("Detection failed on frame: %s", e)
            continue

        now = time.time()
        set_state(count=count, last_frame_time=now)

        if now - last_db_log >= DB_LOG_INTERVAL_SECONDS:
            db.log_count(count)
            last_db_log = now

        if count > config.OCCUPANCY_THRESHOLD:
            sent = alert_manager.send_alert(count)
            if sent:
                db.log_alert(count)

        cv2.putText(frame, f"People Count: {count}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

        ok, buffer = cv2.imencode(".jpg", frame)
        if ok:
            with frame_lock:
                latest_jpeg = buffer.tobytes()


def generate_frames():
    """Serves whatever the capture thread most recently produced."""
    while True:
        with frame_lock:
            frame_bytes = latest_jpeg
        if frame_bytes is None:
            time.sleep(0.1)
            continue
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n")
        time.sleep(0.03)  # cap at ~30fps serving rate


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    return Response(generate_frames(),
                     mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/count")
def get_count():
    s = get_state()
    return jsonify({
        "count": s["count"],
        "threshold": config.OCCUPANCY_THRESHOLD,
        "camera_ok": s["camera_ok"],
    })


@app.route("/health")
def health():
    """Basic health check — useful for uptime monitors, Docker healthcheck, etc."""
    s = get_state()
    healthy = s["camera_ok"] and s["model_ok"]
    status_code = 200 if healthy else 503
    return jsonify({
        "status": "ok" if healthy else "degraded",
        "camera_ok": s["camera_ok"],
        "model_ok": s["model_ok"],
        "last_frame_time": s["last_frame_time"],
    }), status_code


@app.route("/history")
def history():
    db = OccupancyLog(config.DB_PATH)
    return jsonify(db.recent_alerts(limit=50))


if __name__ == "__main__":
    t = threading.Thread(target=capture_loop, daemon=True)
    t.start()
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)