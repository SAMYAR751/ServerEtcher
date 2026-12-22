import json, os, sqlite3
from pathlib import Path

def _data_dir():
    if os.name == "nt":
        root = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    else:
        root = Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    path = root / "ServerEtcher" / "ControlCenter"
    path.mkdir(parents=True, exist_ok=True)
    return path

DATA_DIR = _data_dir()
_legacy_db = DATA_DIR / "vicecraft.db"
DB = _legacy_db if _legacy_db.exists() else DATA_DIR / "serveretcher.db"

def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init():
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS samples (id INTEGER PRIMARY KEY, created_at TEXT, payload TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, created_at TEXT, level TEXT, title TEXT, detail TEXT)")

def save_sample(payload):
    with connect() as c:
        c.execute("INSERT INTO samples(created_at,payload) VALUES(?,?)", (payload["checked_at"], json.dumps(payload, ensure_ascii=False)))
        c.execute("DELETE FROM samples WHERE id NOT IN (SELECT id FROM samples ORDER BY id DESC LIMIT 1000)")

def event(level, title, detail=""):
    from datetime import datetime, timezone
    with connect() as c:
        c.execute("INSERT INTO events(created_at,level,title,detail) VALUES(?,?,?,?)", (datetime.now(timezone.utc).isoformat(), level, title, detail))

def history(limit=60):
    with connect() as c:
        rows = c.execute("SELECT created_at,payload FROM samples ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{"created_at": r["created_at"], "data": json.loads(r["payload"])} for r in reversed(rows)]

def events(limit=100):
    with connect() as c:
        rows = c.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
