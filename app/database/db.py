import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "gateway.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checked_at TEXT NOT NULL,
            online INTEGER NOT NULL,
            host TEXT NOT NULL,
            port INTEGER NOT NULL,
            latency_ms REAL,
            message TEXT NOT NULL
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            level TEXT NOT NULL,
            message TEXT NOT NULL
        )''')

def add_check(result):
    with connect() as conn:
        conn.execute(
            "INSERT INTO checks (checked_at, online, host, port, latency_ms, message) VALUES (?, ?, ?, ?, ?, ?)",
            (result["checked_at"], int(result["online"]), result["host"], result["port"], result["latency_ms"], result["message"])
        )

def add_event(level, message):
    with connect() as conn:
        conn.execute(
            "INSERT INTO events (created_at, level, message) VALUES (?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), level, message)
        )

def get_history(limit=100):
    with connect() as conn:
        rows = conn.execute("SELECT * FROM checks ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

def get_events(limit=100):
    with connect() as conn:
        rows = conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
