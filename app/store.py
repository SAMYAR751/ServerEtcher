# app/store.py

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _data_dir() -> Path:
    if os.name == "nt":
        root = Path(
            os.getenv(
                "LOCALAPPDATA",
                str(Path.home() / "AppData" / "Local"),
            )
        )
    else:
        root = Path(
            os.getenv(
                "XDG_DATA_HOME",
                str(Path.home() / ".local" / "share"),
            )
        )

    directory = root / "ServerEtcher" / "ControlCenter"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


DATA_DIR = _data_dir()

# Keep the old database available to preserve existing user data.
LEGACY_DB = DATA_DIR / "vicecraft.db"
DB = LEGACY_DB if LEGACY_DB.is_file() else DATA_DIR / "serveretcher.db"

MAX_SAMPLES = 1000
MAX_EVENTS = 2000
MAX_HISTORY_LIMIT = 500
MAX_EVENT_LIMIT = 500


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(
        DB,
        timeout=15,
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 15000")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA synchronous = NORMAL")
    return connection


def init() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                level TEXT NOT NULL,
                title TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT ''
            )
            """
        )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_samples_created "
            "ON samples(created_at)"
        )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_created "
            "ON events(created_at)"
        )


def _safe_limit(value: int, maximum: int) -> int:
    try:
        limit = int(value)
    except (TypeError, ValueError):
        limit = 60

    return max(1, min(limit, maximum))


def save_sample(payload: dict[str, Any]) -> None:
    if not isinstance(payload, dict):
        return

    created_at = payload.get("checked_at")

    if not isinstance(created_at, str):
        created_at = datetime.now(timezone.utc).isoformat()

    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )

    with connect() as connection:
        connection.execute(
            """
            INSERT INTO samples (created_at, payload)
            VALUES (?, ?)
            """,
            (created_at, serialized),
        )

        connection.execute(
            """
            DELETE FROM samples
            WHERE id NOT IN (
                SELECT id
                FROM samples
                ORDER BY id DESC
                LIMIT ?
            )
            """,
            (MAX_SAMPLES,),
        )


def event(
    level: str,
    title: str,
    detail: str = "",
) -> None:
    allowed_levels = {"info", "warning", "error", "success"}

    if level not in allowed_levels:
        level = "info"

    title = str(title)[:300]
    detail = str(detail)[:3000]

    created_at = datetime.now(timezone.utc).isoformat()

    with connect() as connection:
        connection.execute(
            """
            INSERT INTO events (
                created_at,
                level,
                title,
                detail
            )
            VALUES (?, ?, ?, ?)
            """,
            (created_at, level, title, detail),
        )

        connection.execute(
            """
            DELETE FROM events
            WHERE id NOT IN (
                SELECT id
                FROM events
                ORDER BY id DESC
                LIMIT ?
            )
            """,
            (MAX_EVENTS,),
        )


def history(limit: int = 60) -> list[dict[str, Any]]:
    limit = _safe_limit(limit, MAX_HISTORY_LIMIT)

    with connect() as connection:
        rows = connection.execute(
            """
            SELECT created_at, payload
            FROM samples
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    result: list[dict[str, Any]] = []

    for row in reversed(rows):
        try:
            payload = json.loads(row["payload"])

            if not isinstance(payload, dict):
                continue

            result.append(
                {
                    "created_at": row["created_at"],
                    "data": payload,
                }
            )
        except (json.JSONDecodeError, TypeError, ValueError):
            continue

    return result


def events(limit: int = 100) -> list[dict[str, Any]]:
    limit = _safe_limit(limit, MAX_EVENT_LIMIT)

    with connect() as connection:
        rows = connection.execute(
            """
            SELECT id, created_at, level, title, detail
            FROM events
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [dict(row) for row in rows]