import sqlite3
import threading
from datetime import datetime


class OccupancyLog:
    """
    Lightweight SQLite wrapper for storing occupancy readings and alert events.
    A new connection is opened per call (SQLite + threads don't mix well
    with long-lived shared connections), guarded by a lock for write safety.
    """

    _lock = threading.Lock()

    def __init__(self, db_path="occupancy.db"):
        self.db_path = db_path
        self._init_schema()

    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=10)

    def _init_schema(self):
        with self._lock, self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    count INTEGER NOT NULL,
                    timestamp TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    count INTEGER NOT NULL,
                    timestamp TEXT NOT NULL
                )
            """)
            conn.commit()

    def log_count(self, count):
        # Sampling every reading forever would bloat the DB fast at 30fps;
        # keeping this simple for now, see note below on down-sampling.
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO readings (count, timestamp) VALUES (?, ?)",
                (count, datetime.now().isoformat()),
            )
            conn.commit()

    def log_alert(self, count):
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO alerts (count, timestamp) VALUES (?, ?)",
                (count, datetime.now().isoformat()),
            )
            conn.commit()

    def recent_alerts(self, limit=50):
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "SELECT count, timestamp FROM alerts ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            rows = cur.fetchall()
        return [{"count": r[0], "timestamp": r[1]} for r in rows]

    def recent_readings(self, limit=200):
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "SELECT count, timestamp FROM readings ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            rows = cur.fetchall()
        return [{"count": r[0], "timestamp": r[1]} for r in rows]