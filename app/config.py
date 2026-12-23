# app/config.py

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def load_env() -> None:
    if not ENV_FILE.is_file():
        return

    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return

    for raw_line in lines:
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if not key or not key.replace("_", "").isalnum():
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]

        os.environ.setdefault(key, value)


def _int_env(
    name: str,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    try:
        value = int(os.getenv(name, str(default)).strip())
    except (TypeError, ValueError):
        value = default

    return max(minimum, min(maximum, value))


@dataclass(frozen=True, slots=True)
class Settings:
    name: str = "ServerEtcher"
    version: str = "1.0.0"
    build: str = "360"

    # The internal dashboard must remain loopback-only.
    host: str = "127.0.0.1"

    port: int = 8765
    interval: int = 10

    paper_host: str = "127.0.0.1"
    paper_port: int = 25565

    website_host: str = "127.0.0.1"
    website_port: int = 8088


load_env()

settings = Settings(
    name=os.getenv("APP_NAME", "ServerEtcher").strip() or "ServerEtcher",
    version="1.0.0",
    build="360",
    host="127.0.0.1",
    port=_int_env("PORT", 8765, 1024, 65535),
    interval=_int_env("CHECK_INTERVAL", 10, 5, 300),
    paper_host="127.0.0.1",
    paper_port=_int_env("PAPER_PORT", 25565, 1, 65535),
    website_host="127.0.0.1",
    website_port=_int_env("WEBSITE_PORT", 8088, 1024, 65535),
)