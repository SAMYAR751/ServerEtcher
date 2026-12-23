# app/core/health.py

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Any


def dependency_status() -> dict[str, Any]:
    commands = {
        "python": sys.executable,
        "java": shutil.which("java"),
        "php": shutil.which("php"),
        "mysql": shutil.which("mysql"),
        "apache": shutil.which("httpd"),
    }

    return {
        name: {
            "installed": bool(path),
            "path": path,
        }
        for name, path in commands.items()
    }


def directory_status(path: str | Path) -> dict[str, Any]:
    target = Path(path).expanduser()

    try:
        resolved = target.resolve()
        exists = resolved.exists()
        is_directory = resolved.is_dir()

        return {
            "path": str(resolved),
            "exists": exists,
            "is_directory": is_directory,
            "readable": os.access(resolved, os.R_OK) if exists else False,
            "writable": os.access(resolved, os.W_OK) if exists else False,
        }
    except (OSError, RuntimeError):
        return {
            "path": str(target),
            "exists": False,
            "is_directory": False,
            "readable": False,
            "writable": False,
        }