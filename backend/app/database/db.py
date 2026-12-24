import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class Database:
    """Thread-safe SQLite wrapper for event logging and snapshot storage."""

    def __init__(self, db_path: Path, snapshots_dir: Path) -> None:
        self.db_path = db_path
        self.snapshots_dir = snapshots_dir
        self._lock = threading.Lock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        severity TEXT NOT NULL,
                        previous_state TEXT,
                        new_state TEXT NOT NULL,
                        reason TEXT NOT NULL,
                        mq2_raw INTEGER,
                        fire_confidence REAL,
                        smoke_confidence REAL,
                        frame_id INTEGER,
                        snapshot_path TEXT,
                        source_mode TEXT NOT NULL,
                        temperature_c REAL,
                        humidity_pct REAL
                    )
                    """
                )
                for col_def in ("temperature_c REAL", "humidity_pct REAL"):
                    try:
                        conn.execute(f"ALTER TABLE events ADD COLUMN {col_def}")
                    except sqlite3.OperationalError:
                        pass
                conn.commit()

    def save_snapshot(self, jpeg_bytes: Optional[bytes], frame_id: Optional[int]) -> Optional[str]:
        if not jpeg_bytes:
            return None
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        fid = frame_id if frame_id is not None else 0
        filename = f"alarm_{ts}_f{fid}.jpg"
        target = self.snapshots_dir / filename
        target.write_bytes(jpeg_bytes)
        return filename

    def insert_event(
        self,
        *,
        event_type: str,
        severity: str,
        previous_state: Optional[str],
        new_state: str,
        reason: str,
        mq2_raw: Optional[int],
        fire_confidence: Optional[float],
        smoke_confidence: Optional[float],
        frame_id: Optional[int],
        snapshot_path: Optional[str],
        source_mode: str,
        temperature_c: Optional[float] = None,
        humidity_pct: Optional[float] = None,
        timestamp: Optional[str] = None,
    ) -> int:
        ts = timestamp or datetime.now(timezone.utc).isoformat()
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO events (
                        timestamp, event_type, severity, previous_state, new_state,
                        reason, mq2_raw, fire_confidence, smoke_confidence,
                        frame_id, snapshot_path, source_mode, temperature_c, humidity_pct
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ts,
                        event_type,
                        severity,
                        previous_state,
                        new_state,
                        reason,
                        mq2_raw,
                        fire_confidence,
                        smoke_confidence,
                        frame_id,
                        snapshot_path,
                        source_mode,
                        temperature_c,
                        humidity_pct,
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)

    def get_events(self, limit: int = 50, offset: int = 0) -> Tuple[List[Dict[str, Any]], int]:
        with self._lock:
            with self._connect() as conn:
                total_row = conn.execute("SELECT COUNT(*) AS cnt FROM events").fetchone()
                total = int(total_row["cnt"]) if total_row else 0
                rows = conn.execute(
                    """
                    SELECT id, timestamp, event_type, severity, previous_state, new_state,
                           reason, mq2_raw, fire_confidence, smoke_confidence,
                           frame_id, snapshot_path, source_mode, temperature_c, humidity_pct
                    FROM events
                    ORDER BY id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                ).fetchall()
                return [dict(r) for r in rows], total
