"""SQLite persistence (standard-library sqlite3). Stores analysis sessions, agent logs and ingestion logs.
Deviation from the spec: SQLAlchemy was not installable in the build environment, so it is not used here.
The Gemini API key is never stored."""
from __future__ import annotations

import json
import contextlib
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings

_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Repository:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else get_settings().data_dir / "situation2rights.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._c() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, created_at TEXT, updated_at TEXT, status TEXT, state_json TEXT);
            CREATE TABLE IF NOT EXISTS agent_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, ts TEXT, agent TEXT, status TEXT, detail TEXT);
            CREATE TABLE IF NOT EXISTS ingestion_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, doc_id TEXT, level TEXT, message TEXT);
            """)

    @contextlib.contextmanager
    def _c(self):
        """Open a connection, commit on success / roll back on error, and ALWAYS close it.
        (sqlite3's own `with connection` only commits - it never closes, which keeps the file locked on Windows.)"""
        con = sqlite3.connect(self.path, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    # sessions
    def new_session(self, state: dict) -> str:
        sid = uuid.uuid4().hex[:16]
        state["id"] = sid
        with _lock, self._c() as c:
            c.execute("INSERT INTO sessions VALUES (?,?,?,?,?)", (sid, _now(), _now(), state.get("status", "new"), json.dumps(state)))
        return sid

    def save_session(self, state: dict) -> None:
        with _lock, self._c() as c:
            c.execute("UPDATE sessions SET updated_at=?, status=?, state_json=? WHERE id=?",
                      (_now(), state.get("status", ""), json.dumps(state), state["id"]))

    def get_session(self, sid: str) -> dict | None:
        with self._c() as c:
            r = c.execute("SELECT state_json FROM sessions WHERE id=?", (sid,)).fetchone()
        return json.loads(r["state_json"]) if r else None

    # logs
    def log_agent(self, sid: str, agent: str, status: str, detail: dict | str = "") -> None:
        with _lock, self._c() as c:
            c.execute("INSERT INTO agent_logs(session_id, ts, agent, status, detail) VALUES (?,?,?,?,?)",
                      (sid, _now(), agent, status, json.dumps(detail) if not isinstance(detail, str) else detail))

    def agent_logs(self, sid: str) -> list[dict]:
        with self._c() as c:
            return [dict(r) for r in c.execute("SELECT ts, agent, status, detail FROM agent_logs WHERE session_id=? ORDER BY id", (sid,))]

    def log_ingestion(self, doc_id: str, level: str, message: str) -> None:
        with _lock, self._c() as c:
            c.execute("INSERT INTO ingestion_logs(ts, doc_id, level, message) VALUES (?,?,?,?)", (_now(), doc_id, level, message))

    def ingestion_logs(self, limit: int = 200) -> list[dict]:
        with self._c() as c:
            return [dict(r) for r in c.execute("SELECT ts, doc_id, level, message FROM ingestion_logs ORDER BY id DESC LIMIT ?", (limit,))]
