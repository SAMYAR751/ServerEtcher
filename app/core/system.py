# app/core/system.py

from __future__ import annotations

import platform
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil


def collect_system_info() -> dict[str, Any]:
    memory = psutil.virtual_memory()

    root = Path.home().anchor or "/"

    try:
        disk = psutil.disk_usage(root)
    except OSError:
        disk = psutil.disk_usage("/")

    boot_timestamp = psutil.boot_time()
    uptime = max(0, int(time.time() - boot_timestamp))

    try:
        cpu = psutil.cpu_percent(interval=0.1)
    except Exception:
        cpu = 0.0

    return {
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "architecture": platform.machine(),
        "processor": platform.processor() or "Unknown",
        "cpu_threads": psutil.cpu_count(logical=True),
        "cpu_percent": round(cpu, 1),
        "ram": {
            "total_gb": round(memory.total / 1024**3, 2),
            "used_gb": round(memory.used / 1024**3, 2),
            "available_gb": round(memory.available / 1024**3, 2),
            "percent": round(memory.percent, 1),
        },
        "disk": {
            "total_gb": round(disk.total / 1024**3, 2),
            "used_gb": round(disk.used / 1024**3, 2),
            "free_gb": round(disk.free / 1024**3, 2),
            "percent": round(disk.percent, 1),
        },
        "boot_time": datetime.fromtimestamp(
            boot_timestamp,
            tz=timezone.utc,
        ).astimezone().isoformat(),
        "uptime_seconds": uptime,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }